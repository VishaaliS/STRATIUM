"""Controlled Research Lab runs, passive/simple controls, and paired comparisons (STR-008).

Guarantees:
- Only allowlisted, versioned configurations may be executed; arbitrary parameters are rejected.
- Sealed/validation partitions are blocked before reading any bars.
- Workloads are bounded (max symbols cap).
- Incompatible runs (mismatched dates, universe, partition, capital, or seed) are rejected.
- Passive & simple controls (Equal-Weight, Retrospective Exposure-Matched, SMA50/200)
  are aligned on identical dates, initial capital, and costs.
- Exposure-matched control is explicitly labelled retrospective and non-executable.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType
from stratium.core.errors import InvalidConfigError, RunNotFoundError
from stratium.data.cache import MarketBar
from stratium.data.exposure import enforce_permitted_date_range
from stratium.portfolio.replay import PortfolioReplayResult, replay_fixed_universe
from stratium.reporting.performance import build_e0_e1_report
from stratium.simulation.risk import RiskConfig

DEFAULT_LAB_DIR = Path("data/research_lab")
MAX_LAB_SYMBOLS = 10
SOURCE_REVISION = "str-008-lab-v1"


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    config_id: str
    config_version: str = "1.0.0"
    label: str
    description: str
    buy_threshold: float = Field(gt=-1.0, le=1.0)
    fee_rate: float = Field(ge=0.0, lt=0.05)
    max_stock_weight: float = Field(gt=0.0, le=1.0)
    max_hold_sessions: int = Field(ge=1, le=252)
    stop_distance_pct: float = Field(gt=0.0, le=0.50)
    starting_cash_inr: float = Field(gt=0.0)
    seed: int = 42


ALLOWED_CONFIGS: dict[str, ExperimentConfig] = {
    "e1-base-t60": ExperimentConfig(
        config_id="e1-base-t60",
        label="E1 Baseline (thr 0.60, 10bps)",
        description="Default five-factor equal-weight baseline with 0.60 entry threshold and 10bps/side costs.",
        buy_threshold=0.60,
        fee_rate=0.001,
        max_stock_weight=0.25,
        max_hold_sessions=20,
        stop_distance_pct=0.05,
        starting_cash_inr=100_000.0,
        seed=42,
    ),
    "e1-strict-t70": ExperimentConfig(
        config_id="e1-strict-t70",
        label="E1 Strict (thr 0.70, 10bps)",
        description="Higher conviction threshold (0.70) reducing trade frequency and turnover.",
        buy_threshold=0.70,
        fee_rate=0.001,
        max_stock_weight=0.25,
        max_hold_sessions=20,
        stop_distance_pct=0.05,
        starting_cash_inr=100_000.0,
        seed=42,
    ),
    "e1-relaxed-t50": ExperimentConfig(
        config_id="e1-relaxed-t50",
        label="E1 Relaxed (thr 0.50, 10bps)",
        description="Lower entry threshold (0.50) increasing participation and turnover costs.",
        buy_threshold=0.50,
        fee_rate=0.001,
        max_stock_weight=0.25,
        max_hold_sessions=20,
        stop_distance_pct=0.05,
        starting_cash_inr=100_000.0,
        seed=42,
    ),
    "e1-low-cost": ExperimentConfig(
        config_id="e1-low-cost",
        label="E1 Low Cost (thr 0.60, 5bps)",
        description="Cost sensitivity check with 5bps per side instead of 10bps.",
        buy_threshold=0.60,
        fee_rate=0.0005,
        max_stock_weight=0.25,
        max_hold_sessions=20,
        stop_distance_pct=0.05,
        starting_cash_inr=100_000.0,
        seed=42,
    ),
    "e1-high-cost": ExperimentConfig(
        config_id="e1-high-cost",
        label="E1 High Cost (thr 0.60, 20bps)",
        description="Stress cost sensitivity check with 20bps per side.",
        buy_threshold=0.60,
        fee_rate=0.002,
        max_stock_weight=0.25,
        max_hold_sessions=20,
        stop_distance_pct=0.05,
        starting_cash_inr=100_000.0,
        seed=42,
    ),
}


def list_allowed_configs() -> list[ExperimentConfig]:
    return [ALLOWED_CONFIGS[k] for k in sorted(ALLOWED_CONFIGS)]


def get_allowed_config(config_id: str) -> ExperimentConfig:
    if config_id not in ALLOWED_CONFIGS:
        raise InvalidConfigError(
            f"Configuration '{config_id}' is not allowlisted. "
            f"Allowed: {sorted(ALLOWED_CONFIGS)}."
        )
    return ALLOWED_CONFIGS[config_id]


def _canonical_checksum(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _atomic_write_json(target: Path, data: dict[str, object]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


class ExperimentRunRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    run_id: str
    config: ExperimentConfig
    partition: PartitionType = PartitionType.DEVELOPMENT
    universe_id: str
    symbols: tuple[str, ...]
    start_date: date
    end_date: date
    aligned_sessions: int = Field(ge=1)
    source_revision: str = SOURCE_REVISION
    data_checksum: str
    artifact_checksum: str
    status: Literal["SUCCEEDED", "FAILED"] = "SUCCEEDED"
    error_detail: str | None = None
    total_return: float
    benchmark_return: float
    excess_return: float
    max_drawdown: float
    turnover: float
    avg_exposure: float
    total_costs_inr: float
    total_fills: int = Field(ge=0)
    realized_sales: int = Field(ge=0)
    win_rate: float | None = None
    profit_factor: float | None = None
    sharpe_ratio: float | None = None
    cash_reconciled: bool


class ControlResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    control_id: str
    label: str
    kind: Literal["PASSIVE_BENCHMARK", "PASSIVE_EQUAL_WEIGHT", "RETROSPECTIVE_EXPOSURE_MATCHED", "SIMPLE_MA"]
    retrospective: bool
    executable: bool
    warning: str | None = None
    total_return: float
    max_drawdown: float
    avg_exposure: float
    total_costs_inr: float
    excess_vs_e1_a: float


class ConfigDiffItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    field: str
    value_a: float | int | str
    value_b: float | int | str


class PairedComparisonReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    pair_id: str
    created_at_utc: str
    universe_id: str
    partition: PartitionType = PartitionType.DEVELOPMENT
    start_date: date
    end_date: date
    aligned_sessions: int = Field(ge=1)
    starting_cash_inr: float
    seed: int
    checksum: str
    run_a: ExperimentRunRecord
    run_b: ExperimentRunRecord
    config_diff: tuple[ConfigDiffItem, ...]
    metric_deltas: dict[str, float | int | None]
    controls: tuple[ControlResult, ...]
    notes: tuple[str, ...] = ()


def assert_control_executable(control: ControlResult) -> None:
    """Prevent retrospective exposure-matched controls from being used as executable rules."""
    if control.retrospective or not control.executable:
        raise InvalidConfigError(
            f"Control '{control.control_id}' is retrospective and cannot be used as an executable trading rule."
        )


def _compute_avg_exposure(replay: PortfolioReplayResult) -> float:
    if not replay.equity_curve:
        return 0.0
    ratios = [
        (pt.holdings_inr / pt.equity_inr) if pt.equity_inr > 0 else 0.0
        for pt in replay.equity_curve
    ]
    return round(sum(ratios) / len(ratios), 6)


def _compute_turnover(replay: PortfolioReplayResult) -> float:
    if replay.starting_cash_inr <= 0 or not replay.fills:
        return 0.0
    traded = sum(f.quantity * f.price_inr for f in replay.fills)
    return round(traded / (2.0 * replay.starting_cash_inr), 6)


def _compute_max_dd(equities: list[float]) -> float:
    if not equities:
        return 0.0
    peak = equities[0]
    best = 0.0
    for eq in equities:
        if eq > peak:
            peak = eq
        if peak > 0:
            best = max(best, (peak - eq) / peak)
    return round(best, 6)


def _run_single_experiment(
    cfg: ExperimentConfig,
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    start_date: date,
    end_date: date,
    universe_id: str,
    data_checksum: str,
) -> tuple[ExperimentRunRecord, PortfolioReplayResult]:
    risk_cfg = RiskConfig(
        starting_equity_inr=cfg.starting_cash_inr,
        max_stock_weight=cfg.max_stock_weight,
        fee_rate=cfg.fee_rate,
        stop_distance_pct=cfg.stop_distance_pct,
        max_hold_sessions=cfg.max_hold_sessions,
    )
    replay = replay_fixed_universe(
        universe_bars,
        benchmark_bars,
        start_date=start_date,
        end_date=end_date,
        config=risk_cfg,
        universe_id=universe_id,
        buy_threshold=cfg.buy_threshold,
    )
    perf = build_e0_e1_report(replay, benchmark_bars, require_two_years=False)
    turnover = _compute_turnover(replay)
    avg_exp = _compute_avg_exposure(replay)
    artifact_checksum = _canonical_checksum(
        {
            "config_id": cfg.config_id,
            "data_checksum": data_checksum,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_return": perf.e1_total_return,
            "total_fills": perf.total_fills,
            "total_costs_inr": perf.total_costs_inr,
        }
    )
    record = ExperimentRunRecord(
        run_id=f"lab-{cfg.config_id}-{artifact_checksum[:8]}",
        config=cfg,
        partition=PartitionType.DEVELOPMENT,
        universe_id=universe_id,
        symbols=tuple(sorted(universe_bars)),
        start_date=perf.start_date,
        end_date=perf.end_date,
        aligned_sessions=perf.aligned_sessions,
        data_checksum=data_checksum,
        artifact_checksum=artifact_checksum,
        total_return=perf.e1_total_return,
        benchmark_return=perf.e0_total_return,
        excess_return=perf.excess_total_return,
        max_drawdown=perf.drawdown_episode.max_drawdown,
        turnover=turnover,
        avg_exposure=avg_exp,
        total_costs_inr=perf.total_costs_inr,
        total_fills=perf.total_fills,
        realized_sales=perf.realized_sales,
        win_rate=perf.win_rate,
        profit_factor=perf.profit_factor,
        sharpe_ratio=perf.sharpe_ratio,
        cash_reconciled=perf.cash_reconciled,
    )
    return record, replay


def _build_controls(
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    aligned_dates: list[date],
    starting_cash_inr: float,
    fee_rate: float,
    e1_a: ExperimentRunRecord,
) -> tuple[ControlResult, ...]:
    bench_map = {b.session_date: b.close for b in benchmark_bars}
    bench_series = [bench_map[d] for d in aligned_dates if d in bench_map]
    e0_eq = [starting_cash_inr * (p / bench_series[0]) for p in bench_series]
    e0_ret = round((e0_eq[-1] - starting_cash_inr) / starting_cash_inr, 6)
    e0_dd = _compute_max_dd(e0_eq)

    # 1. Equal-weight buy-and-hold across the basket with matching entry/exit fees
    syms = sorted(universe_bars)
    per_sym = starting_cash_inr / len(syms)
    ew_eq: list[float] = []
    sym_maps = {s: {b.session_date: b.close for b in universe_bars[s]} for s in syms}
    first_prices: dict[str, float] = {}
    for s in syms:
        for d in aligned_dates:
            if d in sym_maps[s]:
                first_prices[s] = sym_maps[s][d]
                break
    for i, d in enumerate(aligned_dates):
        total = 0.0
        for s in syms:
            p0 = first_prices.get(s)
            p_now = sym_maps[s].get(d, p0)
            if p0 and p_now:
                gross = per_sym * (p_now / p0)
                if i == len(aligned_dates) - 1:
                    gross *= (1.0 - fee_rate)
                total += gross
        if i == 0:
            total *= (1.0 - fee_rate)
        ew_eq.append(total)
    ew_ret = round((ew_eq[-1] - starting_cash_inr) / starting_cash_inr, 6)
    ew_costs = round(starting_cash_inr * fee_rate + (ew_eq[-1] / (1.0 - fee_rate) * fee_rate if fee_rate < 1 else 0.0), 2)

    # 2. Retrospective exposure-matched benchmark (NON-EXECUTABLE)
    exp_ratio = e1_a.avg_exposure
    em_eq = [starting_cash_inr * (1.0 + exp_ratio * ((p / bench_series[0]) - 1.0)) for p in bench_series]
    em_ret = round((em_eq[-1] - starting_cash_inr) / starting_cash_inr, 6)
    em_dd = _compute_max_dd(em_eq)

    # 3. Simple causal SMA50 > SMA200 benchmark rule (NIFTY50)
    full_bench = sorted(benchmark_bars, key=lambda b: b.session_date)
    b_closes = [b.close for b in full_bench]
    b_idx = {b.session_date: i for i, b in enumerate(full_bench)}
    in_mkt = False
    pending_target = False
    ma_eq: list[float] = []
    ma_cash = starting_cash_inr
    ma_units = 0.0
    ma_costs = 0.0
    ma_exposed_days = 0
    for d in aligned_dates:
        idx = b_idx.get(d)
        if idx is None:
            continue
        px = full_bench[idx].close
        if pending_target and not in_mkt:
            fee = ma_cash * fee_rate
            ma_costs += fee
            ma_units = (ma_cash - fee) / px
            ma_cash = 0.0
            in_mkt = True
        elif not pending_target and in_mkt:
            gross = ma_units * px
            fee = gross * fee_rate
            ma_costs += fee
            ma_cash = gross - fee
            ma_units = 0.0
            in_mkt = False
        if in_mkt:
            ma_exposed_days += 1
        ma_eq.append(ma_cash + (ma_units * px if in_mkt else 0.0))
        if idx >= 199:
            sma50 = sum(b_closes[idx - 49 : idx + 1]) / 50.0
            sma200 = sum(b_closes[idx - 199 : idx + 1]) / 200.0
            pending_target = sma50 > sma200
        else:
            pending_target = False
    ma_ret = round((ma_eq[-1] - starting_cash_inr) / starting_cash_inr, 6) if ma_eq else 0.0
    ma_dd = _compute_max_dd(ma_eq)
    ma_exp = round(ma_exposed_days / len(ma_eq), 6) if ma_eq else 0.0

    return (
        ControlResult(
            control_id="e0-nifty50",
            label="E0 Passive NIFTY 50",
            kind="PASSIVE_BENCHMARK",
            retrospective=False,
            executable=True,
            total_return=e0_ret,
            max_drawdown=e0_dd,
            avg_exposure=1.0,
            total_costs_inr=0.0,
            excess_vs_e1_a=round(e1_a.total_return - e0_ret, 6),
        ),
        ControlResult(
            control_id="ctrl-equal-weight",
            label="Passive Equal-Weight Basket",
            kind="PASSIVE_EQUAL_WEIGHT",
            retrospective=False,
            executable=True,
            total_return=ew_ret,
            max_drawdown=_compute_max_dd(ew_eq),
            avg_exposure=1.0,
            total_costs_inr=ew_costs,
            excess_vs_e1_a=round(e1_a.total_return - ew_ret, 6),
        ),
        ControlResult(
            control_id="ctrl-exposure-matched-retro",
            label="Exposure-Matched NIFTY 50 (Retrospective)",
            kind="RETROSPECTIVE_EXPOSURE_MATCHED",
            retrospective=True,
            executable=False,
            warning="Uses realized full-period average exposure ex post. Diagnostic only; NOT executable.",
            total_return=em_ret,
            max_drawdown=em_dd,
            avg_exposure=exp_ratio,
            total_costs_inr=0.0,
            excess_vs_e1_a=round(e1_a.total_return - em_ret, 6),
        ),
        ControlResult(
            control_id="ctrl-sma-50-200",
            label="Simple Moving Average (NIFTY SMA50>SMA200)",
            kind="SIMPLE_MA",
            retrospective=False,
            executable=True,
            total_return=ma_ret,
            max_drawdown=ma_dd,
            avg_exposure=ma_exp,
            total_costs_inr=round(ma_costs, 2),
            excess_vs_e1_a=round(e1_a.total_return - ma_ret, 6),
        ),
    )


def compare_experiment_runs(
    run_a: ExperimentRunRecord,
    run_b: ExperimentRunRecord,
    controls: tuple[ControlResult, ...] = (),
) -> PairedComparisonReport:
    """Validate compatibility between two runs and compute exact config/metric differences."""
    if run_a.partition != run_b.partition:
        raise InvalidConfigError("Incompatible runs: partition mismatch.")
    if run_a.universe_id != run_b.universe_id or run_a.symbols != run_b.symbols:
        raise InvalidConfigError("Incompatible runs: universe/symbols mismatch.")
    if run_a.start_date != run_b.start_date or run_a.end_date != run_b.end_date:
        raise InvalidConfigError("Incompatible runs: date window mismatch.")
    if not math.isclose(run_a.config.starting_cash_inr, run_b.config.starting_cash_inr, rel_tol=1e-9):
        raise InvalidConfigError("Incompatible runs: starting capital mismatch.")
    if run_a.config.seed != run_b.config.seed:
        raise InvalidConfigError("Incompatible runs: seed mismatch.")

    diff_fields = (
        "buy_threshold",
        "fee_rate",
        "max_stock_weight",
        "max_hold_sessions",
        "stop_distance_pct",
    )
    config_diff = tuple(
        ConfigDiffItem(
            field=f,
            value_a=getattr(run_a.config, f),
            value_b=getattr(run_b.config, f),
        )
        for f in diff_fields
        if getattr(run_a.config, f) != getattr(run_b.config, f)
    )
    deltas: dict[str, float | int | None] = {
        "total_return": round(run_b.total_return - run_a.total_return, 6),
        "max_drawdown": round(run_b.max_drawdown - run_a.max_drawdown, 6),
        "turnover": round(run_b.turnover - run_a.turnover, 6),
        "avg_exposure": round(run_b.avg_exposure - run_a.avg_exposure, 6),
        "total_costs_inr": round(run_b.total_costs_inr - run_a.total_costs_inr, 2),
        "total_fills": run_b.total_fills - run_a.total_fills,
        "realized_sales": run_b.realized_sales - run_a.realized_sales,
        "sharpe_ratio": (
            round(run_b.sharpe_ratio - run_a.sharpe_ratio, 4)
            if run_a.sharpe_ratio is not None and run_b.sharpe_ratio is not None
            else None
        ),
    }
    checksum = _canonical_checksum(
        {
            "run_a": run_a.artifact_checksum,
            "run_b": run_b.artifact_checksum,
            "controls": [(c.control_id, c.total_return) for c in controls],
        }
    )
    pair_id = f"pair-{run_a.config.config_id}-vs-{run_b.config.config_id}-{checksum[:8]}"
    return PairedComparisonReport(
        pair_id=pair_id,
        created_at_utc=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        universe_id=run_a.universe_id,
        partition=run_a.partition,
        start_date=run_a.start_date,
        end_date=run_a.end_date,
        aligned_sessions=run_a.aligned_sessions,
        starting_cash_inr=run_a.config.starting_cash_inr,
        seed=run_a.config.seed,
        checksum=checksum,
        run_a=run_a,
        run_b=run_b,
        config_diff=config_diff,
        metric_deltas=deltas,
        controls=controls,
        notes=(
            "Historical simulation on permitted DEVELOPMENT window only.",
            "Exposure-matched control is retrospective and blocked from executable use.",
        ),
    )


def run_controlled_comparison(
    config_a_id: str,
    config_b_id: str,
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    start_date: date | str = "2020-01-01",
    end_date: date | str = "2022-12-30",
    universe_id: str = "NIFTY50-DEV-5",
) -> PairedComparisonReport:
    cfg_a = get_allowed_config(config_a_id)
    cfg_b = get_allowed_config(config_b_id)
    s_date = start_date if isinstance(start_date, date) else date.fromisoformat(start_date)
    e_date = end_date if isinstance(end_date, date) else date.fromisoformat(end_date)
    # Enforce sealed/validation partition boundary strictly before reading bars.
    enforce_permitted_date_range(s_date, e_date)
    if len(universe_bars) > MAX_LAB_SYMBOLS:
        raise InvalidConfigError(
            f"Requested {len(universe_bars)} symbols exceeds bounded Research Lab limit of {MAX_LAB_SYMBOLS}."
        )
    if not universe_bars:
        raise InvalidConfigError("Universe has no symbols to compare.")

    data_checksum = _canonical_checksum(
        {
            "universe_id": universe_id,
            "symbols": sorted(universe_bars),
            "counts": {k: len(v) for k, v in sorted(universe_bars.items())},
            "benchmark_count": len(benchmark_bars),
        }
    )
    run_a, replay_a = _run_single_experiment(
        cfg_a,
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        universe_id=universe_id,
        data_checksum=data_checksum,
    )
    run_b, _ = _run_single_experiment(
        cfg_b,
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        universe_id=universe_id,
        data_checksum=data_checksum,
    )
    bench_dates = {b.session_date for b in benchmark_bars}
    aligned_dates = [pt.session_date for pt in replay_a.equity_curve if pt.session_date in bench_dates]
    controls = _build_controls(
        universe_bars,
        benchmark_bars,
        aligned_dates=aligned_dates,
        starting_cash_inr=cfg_a.starting_cash_inr,
        fee_rate=cfg_a.fee_rate,
        e1_a=run_a,
    )
    return compare_experiment_runs(run_a, run_b, controls=controls)


def save_comparison_report(
    report: PairedComparisonReport,
    base_dir: Path | str = DEFAULT_LAB_DIR,
) -> Path:
    root = Path(base_dir)
    runs_dir = root / "runs"
    comps_dir = root / "comparisons"
    _atomic_write_json(runs_dir / f"{report.run_a.run_id}.json", report.run_a.model_dump(mode="json"))
    _atomic_write_json(runs_dir / f"{report.run_b.run_id}.json", report.run_b.model_dump(mode="json"))
    target = comps_dir / f"{report.pair_id}.json"
    _atomic_write_json(target, report.model_dump(mode="json"))
    return target


def load_cached_comparison(
    pair_id: str,
    base_dir: Path | str = DEFAULT_LAB_DIR,
) -> PairedComparisonReport:
    path = Path(base_dir) / "comparisons" / f"{pair_id}.json"
    if not path.is_file():
        raise RunNotFoundError(f"Cached comparison '{pair_id}' was not found.")
    return PairedComparisonReport.model_validate_json(path.read_text(encoding="utf-8"))


def list_cached_comparisons(base_dir: Path | str = DEFAULT_LAB_DIR) -> list[dict[str, object]]:
    comps_dir = Path(base_dir) / "comparisons"
    if not comps_dir.exists():
        return []
    rows: list[dict[str, object]] = []
    for p in sorted(comps_dir.glob("*.json")):
        rep = PairedComparisonReport.model_validate_json(p.read_text(encoding="utf-8"))
        rows.append(
            {
                "pair_id": rep.pair_id,
                "config_a": rep.run_a.config.config_id,
                "config_b": rep.run_b.config.config_id,
                "start_date": rep.start_date.isoformat(),
                "end_date": rep.end_date.isoformat(),
                "return_a": rep.run_a.total_return,
                "return_b": rep.run_b.total_return,
                "checksum": rep.checksum[:12],
            }
        )
    return rows


def build_lab_comparison_fixture() -> PairedComparisonReport:
    """Deterministic STR-008 fixture pairing e1-base-t60 vs e1-strict-t70 with all 4 controls."""
    cfg_a = get_allowed_config("e1-base-t60")
    cfg_b = get_allowed_config("e1-strict-t70")
    data_sha = "d" * 64
    run_a = ExperimentRunRecord(
        run_id="fx-lab-e1-base-t60",
        config=cfg_a,
        universe_id="SYNTHETIC-LAB-5",
        symbols=("HDFCBANK", "ICICIBANK", "INFY", "RELIANCE", "TCS"),
        start_date=date(2020, 1, 1),
        end_date=date(2022, 12, 30),
        aligned_sessions=746,
        data_checksum=data_sha,
        artifact_checksum="1" * 64,
        total_return=0.0688,
        benchmark_return=0.4862,
        excess_return=-0.4174,
        max_drawdown=0.0409,
        turnover=13.42,
        avg_exposure=0.312,
        total_costs_inr=26856.34,
        total_fills=252,
        realized_sales=126,
        win_rate=0.5079,
        profit_factor=1.29,
        sharpe_ratio=0.65,
        cash_reconciled=True,
    )
    run_b = ExperimentRunRecord(
        run_id="fx-lab-e1-strict-t70",
        config=cfg_b,
        universe_id="SYNTHETIC-LAB-5",
        symbols=("HDFCBANK", "ICICIBANK", "INFY", "RELIANCE", "TCS"),
        start_date=date(2020, 1, 1),
        end_date=date(2022, 12, 30),
        aligned_sessions=746,
        data_checksum=data_sha,
        artifact_checksum="2" * 64,
        total_return=0.0622,
        benchmark_return=0.4862,
        excess_return=-0.424,
        max_drawdown=0.0365,
        turnover=10.18,
        avg_exposure=0.258,
        total_costs_inr=20360.0,
        total_fills=190,
        realized_sales=95,
        win_rate=0.5263,
        profit_factor=1.34,
        sharpe_ratio=0.68,
        cash_reconciled=True,
    )
    controls = (
        ControlResult(
            control_id="e0-nifty50",
            label="E0 Passive NIFTY 50",
            kind="PASSIVE_BENCHMARK",
            retrospective=False,
            executable=True,
            total_return=0.4862,
            max_drawdown=0.384,
            avg_exposure=1.0,
            total_costs_inr=0.0,
            excess_vs_e1_a=-0.4174,
        ),
        ControlResult(
            control_id="ctrl-equal-weight",
            label="Passive Equal-Weight Basket",
            kind="PASSIVE_EQUAL_WEIGHT",
            retrospective=False,
            executable=True,
            total_return=0.621,
            max_drawdown=0.351,
            avg_exposure=1.0,
            total_costs_inr=262.1,
            excess_vs_e1_a=-0.5522,
        ),
        ControlResult(
            control_id="ctrl-exposure-matched-retro",
            label="Exposure-Matched NIFTY 50 (Retrospective)",
            kind="RETROSPECTIVE_EXPOSURE_MATCHED",
            retrospective=True,
            executable=False,
            warning="Uses realized full-period average exposure ex post. Diagnostic only; NOT executable.",
            total_return=0.1517,
            max_drawdown=0.1198,
            avg_exposure=0.312,
            total_costs_inr=0.0,
            excess_vs_e1_a=-0.0829,
        ),
        ControlResult(
            control_id="ctrl-sma-50-200",
            label="Simple Moving Average (NIFTY SMA50>SMA200)",
            kind="SIMPLE_MA",
            retrospective=False,
            executable=True,
            total_return=0.314,
            max_drawdown=0.162,
            avg_exposure=0.72,
            total_costs_inr=410.2,
            excess_vs_e1_a=-0.2452,
        ),
    )
    return compare_experiment_runs(run_a, run_b, controls=controls)
