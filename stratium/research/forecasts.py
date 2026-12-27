"""Out-of-fold forecast vs outcome evaluation with regression and boosting controls (STR-015).

Covers SPEC.md §S4 (training-only preprocessing, linear & logistic baselines,
gradient boosting benchmark, Brier score, calibration, q10 downside quantile loss,
interval coverage, sparse-fold fallback, unavailable horizons), §S7, and §S9 (Q14, Q16, Q20).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType

DEFAULT_FORECASTS_DIR = Path("data/forecasts")

ModelFamily = Literal["LINEAR_LOGISTIC", "GRADIENT_BOOSTING_STUMPS"]


class ForecastSample(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str
    symbol: str
    fold_id: str
    horizon_sessions: int = Field(ge=1)
    training_cutoff: date
    model_id: str
    expected_net_return_pct: float | None = None
    prob_positive: float | None = Field(default=None, ge=0.0, le=1.0)
    downside_q10_pct: float | None = None
    interval_low_pct: float | None = None
    interval_high_pct: float | None = None
    observed_net_return_pct: float | None = None
    observed_positive: bool | None = None
    in_interval: bool | None = None
    fallback_active: bool = False
    fallback_reason: str | None = None


class ModelDiagnostics(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    family: ModelFamily
    seed: int
    training_cutoff: date
    train_count: int = Field(ge=0)
    eval_count: int = Field(ge=0)
    mae_pct: float | None = None
    rmse_pct: float | None = None
    spearman_rank_corr: float | None = None
    brier_score: float | None = None
    calibration_gap: float | None = None
    q10_pinball_loss: float | None = None
    interval_coverage_pct: float | None = None
    target_coverage_pct: float = 0.80
    prediction_vs_profit_note: str = (
        "Forecast diagnostics measure statistical error/calibration only; trading profit depends on sizing, costs, and stops."
    )
    fallback_active: bool = False
    fallback_reason: str | None = None


class HorizonCoverageRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    horizon_sessions: int = Field(ge=1)
    status: Literal["OK", "UNAVAILABLE"]
    sample_count: int = Field(ge=0)
    target_coverage_pct: float = 0.80
    observed_coverage_pct: float | None = None
    q10_pinball_loss: float | None = None
    note: str


class ForecastComparisonReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.SYNTHETIC
    scenario_name: str
    checksum: str
    seed: int
    min_train_samples: int
    models: tuple[ModelDiagnostics, ...]
    horizon_coverage: tuple[HorizonCoverageRow, ...]
    samples: tuple[ForecastSample, ...]
    score_is_not_probability_note: str = (
        "Factor scores are normalized signals, NOT probabilities. Only calibrated logistic/boosted probability heads are reported as prob_positive."
    )
    failure_flags: tuple[str, ...] = ()
    summary_notes: tuple[str, ...] = ()


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _fit_scaler(x: list[float]) -> tuple[float, float]:
    mean = sum(x) / len(x)
    var = sum((v - mean) ** 2 for v in x) / max(1, len(x))
    return mean, (math.sqrt(var) if var > 0 else 1.0)


def _fit_linear_1d(x_train: list[float], y_train: list[float], ridge: float = 1e-2) -> tuple[float, float]:
    mean_y = sum(y_train) / len(y_train)
    mean_x = sum(x_train) / len(x_train)
    cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x_train, y_train))
    var = sum((xi - mean_x) ** 2 for xi in x_train) + ridge
    slope = cov / var
    intercept = mean_y - slope * mean_x
    return intercept, slope


def _fit_logistic_1d(x_train: list[float], y_bin: list[float], lr: float = 0.2, steps: int = 200) -> tuple[float, float]:
    w0 = 0.0
    w1 = 0.0
    n = len(x_train)
    for _ in range(steps):
        g0 = 0.0
        g1 = 0.0
        for xi, yi in zip(x_train, y_bin):
            p = _sigmoid(w0 + w1 * xi)
            err = p - yi
            g0 += err
            g1 += err * xi
        w0 -= lr * (g0 / n)
        w1 -= lr * (g1 / n)
    return w0, w1


def _fit_gbdt_stumps_1d(
    x_train: list[float],
    y_train: list[float],
    *,
    n_estimators: int = 8,
    learning_rate: float = 0.25,
) -> tuple[float, list[tuple[float, float, float]]]:
    base = sum(y_train) / len(y_train)
    preds = [base for _ in y_train]
    thresholds = sorted(set(x_train))
    if len(thresholds) > 12:
        step = max(1, len(thresholds) // 10)
        thresholds = thresholds[::step]

    stumps: list[tuple[float, float, float]] = []
    for _ in range(n_estimators):
        resids = [y - p for y, p in zip(y_train, preds)]
        best_loss = float("inf")
        best_stump = (0.0, 0.0, 0.0)
        for thr in thresholds:
            left = [r for xi, r in zip(x_train, resids) if xi <= thr]
            right = [r for xi, r in zip(x_train, resids) if xi > thr]
            if not left or not right:
                continue
            lm = sum(left) / len(left)
            rm = sum(right) / len(right)
            loss = sum((r - lm) ** 2 for r in left) + sum((r - rm) ** 2 for r in right)
            if loss < best_loss:
                best_loss = loss
                best_stump = (thr, lm, rm)
        thr, lm, rm = best_stump
        stumps.append((thr, lm * learning_rate, rm * learning_rate))
        preds = [
            p + (lm * learning_rate if xi <= thr else rm * learning_rate)
            for xi, p in zip(x_train, preds)
        ]
    return base, stumps


def _predict_gbdt_stumps(base: float, stumps: list[tuple[float, float, float]], x: float) -> float:
    out = base
    for thr, lv, rv in stumps:
        out += lv if x <= thr else rv
    return out


def _rank(vals: list[float]) -> list[float]:
    indexed = sorted(enumerate(vals), key=lambda pair: pair[1])
    ranks = [0.0] * len(vals)
    for r, (idx, _) in enumerate(indexed, start=1):
        ranks[idx] = float(r)
    return ranks


def _spearman(a: list[float], b: list[float]) -> float:
    if len(a) < 2:
        return 0.0
    ra = _rank(a)
    rb = _rank(b)
    ma = sum(ra) / len(ra)
    mb = sum(rb) / len(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return round(num / den, 4) if den > 0 else 0.0


def _pinball_loss(y_true: list[float], q_pred: list[float], q: float = 0.10) -> float:
    losses = []
    for y, qp in zip(y_true, q_pred):
        diff = y - qp
        losses.append(max(q * diff, (q - 1.0) * diff))
    return round(sum(losses) / max(1, len(losses)), 6)


def _synth_dataset(n_train: int, n_eval: int) -> tuple[list[tuple[str, str, date, float, float]], list[tuple[str, str, date, float, float]]]:
    """Generate deterministic (sample_id, symbol, date, score_feature, net_return_pct)."""
    rows: list[tuple[str, str, date, float, float]] = []
    cur = date(2022, 6, 1)
    total = n_train + n_eval
    for i in range(total):
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        sym = "INFY" if i % 2 == 0 else "TCS"
        feat = round(-1.5 + 3.0 * ((i * 7) % 19) / 18.0, 4)
        noise = 0.008 * math.sin(i * 1.37) + 0.004 * math.cos(i * 0.73)
        ret = round(0.012 * feat + 0.003 + noise, 6)
        rows.append((f"S-{i+1:03d}", sym, cur, feat, ret))
        cur += timedelta(days=1)
    return rows[:n_train], rows[n_train:]


def _evaluate_family(
    *,
    family: ModelFamily,
    model_id: str,
    seed: int,
    fold_id: str,
    horizon: int,
    cutoff: date,
    train_rows: list[tuple[str, str, date, float, float]],
    eval_rows: list[tuple[str, str, date, float, float]],
    min_train_samples: int,
) -> tuple[ModelDiagnostics, list[ForecastSample]]:
    if len(train_rows) < min_train_samples:
        reason = f"SPARSE_FOLD_INSUFFICIENT_HISTORY ({len(train_rows)} < {min_train_samples} matured train samples)"
        samples = [
            ForecastSample(
                sample_id=sid,
                symbol=sym,
                fold_id=fold_id,
                horizon_sessions=horizon,
                training_cutoff=cutoff,
                model_id=model_id,
                expected_net_return_pct=0.0,
                prob_positive=0.50,
                downside_q10_pct=None,
                interval_low_pct=None,
                interval_high_pct=None,
                observed_net_return_pct=ret,
                observed_positive=ret > 0,
                in_interval=None,
                fallback_active=True,
                fallback_reason=reason,
            )
            for sid, sym, _, _, ret in eval_rows
        ]
        diag = ModelDiagnostics(
            model_id=model_id,
            family=family,
            seed=seed,
            training_cutoff=cutoff,
            train_count=len(train_rows),
            eval_count=len(eval_rows),
            fallback_active=True,
            fallback_reason=reason,
        )
        return diag, samples

    # Training-only scaling (strictly no eval leakage).
    raw_x_tr = [r[3] for r in train_rows]
    y_tr = [r[4] for r in train_rows]
    y_tr_bin = [1.0 if y > 0 else 0.0 for y in y_tr]
    mu_x, std_x = _fit_scaler(raw_x_tr)
    x_tr = [(v - mu_x) / std_x for v in raw_x_tr]

    if family == "LINEAR_LOGISTIC":
        b0, b1 = _fit_linear_1d(x_tr, y_tr)
        l0, l1 = _fit_logistic_1d(x_tr, y_tr_bin)
        tr_preds = [b0 + b1 * xi for xi in x_tr]
        predict_ret = lambda xi: b0 + b1 * xi
        predict_prob = lambda xi: _sigmoid(l0 + l1 * xi)
    else:
        base, stumps = _fit_gbdt_stumps_1d(x_tr, y_tr)
        l0, l1 = _fit_logistic_1d(x_tr, y_tr_bin)
        tr_preds = [_predict_gbdt_stumps(base, stumps, xi) for xi in x_tr]
        predict_ret = lambda xi: _predict_gbdt_stumps(base, stumps, xi)
        predict_prob = lambda xi: _sigmoid(l0 + l1 * xi)

    tr_resids = [y - p for y, p in zip(y_tr, tr_preds)]
    resid_std = math.sqrt(sum(r * r for r in tr_resids) / max(1, len(tr_resids)))
    half_width_80 = 1.2816 * resid_std

    samples: list[ForecastSample] = []
    y_ev: list[float] = []
    p_ev: list[float] = []
    pr_ev: list[float] = []
    q10_ev: list[float] = []
    covered = 0

    for sid, sym, _, raw_x, y_true in eval_rows:
        xi = (raw_x - mu_x) / std_x
        pred_r = round(predict_ret(xi), 6)
        prob_p = round(max(0.0, min(1.0, predict_prob(xi))), 4)
        q10 = round(pred_r - half_width_80, 6)
        hi90 = round(pred_r + half_width_80, 6)
        in_iv = q10 <= y_true <= hi90
        if in_iv:
            covered += 1

        y_ev.append(y_true)
        p_ev.append(pred_r)
        pr_ev.append(prob_p)
        q10_ev.append(q10)
        samples.append(
            ForecastSample(
                sample_id=sid,
                symbol=sym,
                fold_id=fold_id,
                horizon_sessions=horizon,
                training_cutoff=cutoff,
                model_id=model_id,
                expected_net_return_pct=pred_r,
                prob_positive=prob_p,
                downside_q10_pct=q10,
                interval_low_pct=q10,
                interval_high_pct=hi90,
                observed_net_return_pct=y_true,
                observed_positive=y_true > 0,
                in_interval=in_iv,
            )
        )

    mae = round(sum(abs(y - p) for y, p in zip(y_ev, p_ev)) / len(y_ev), 6)
    rmse = round(math.sqrt(sum((y - p) ** 2 for y, p in zip(y_ev, p_ev)) / len(y_ev)), 6)
    rank_corr = _spearman(p_ev, y_ev)
    y_bin_ev = [1.0 if y > 0 else 0.0 for y in y_ev]
    brier = round(sum((pr - yb) ** 2 for pr, yb in zip(pr_ev, y_bin_ev)) / len(y_ev), 6)
    cal_gap = round((sum(pr_ev) - sum(y_bin_ev)) / len(y_ev), 6)
    pinball = _pinball_loss(y_ev, q10_ev, q=0.10)
    cov_pct = round(covered / len(y_ev), 4)

    diag = ModelDiagnostics(
        model_id=model_id,
        family=family,
        seed=seed,
        training_cutoff=cutoff,
        train_count=len(train_rows),
        eval_count=len(eval_rows),
        mae_pct=mae,
        rmse_pct=rmse,
        spearman_rank_corr=rank_corr,
        brier_score=brier,
        calibration_gap=cal_gap,
        q10_pinball_loss=pinball,
        interval_coverage_pct=cov_pct,
        target_coverage_pct=0.80,
    )
    return diag, samples


def _checksum(payload: dict[str, object]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def build_forecast_success_fixture() -> ForecastComparisonReport:
    train_rows, eval_rows = _synth_dataset(n_train=40, n_eval=20)
    cutoff = train_rows[-1][2]
    d_lin, s_lin = _evaluate_family(
        family="LINEAR_LOGISTIC",
        model_id="lin-log-h10-s42",
        seed=42,
        fold_id="fold-2022-q3",
        horizon=10,
        cutoff=cutoff,
        train_rows=train_rows,
        eval_rows=eval_rows,
        min_train_samples=20,
    )
    d_gb, s_gb = _evaluate_family(
        family="GRADIENT_BOOSTING_STUMPS",
        model_id="gbdt-stump-h10-s42",
        seed=42,
        fold_id="fold-2022-q3",
        horizon=10,
        cutoff=cutoff,
        train_rows=train_rows,
        eval_rows=eval_rows,
        min_train_samples=20,
    )
    horizons = (
        HorizonCoverageRow(
            horizon_sessions=10,
            status="OK",
            sample_count=len(eval_rows),
            target_coverage_pct=0.80,
            observed_coverage_pct=d_lin.interval_coverage_pct,
            q10_pinball_loss=d_lin.q10_pinball_loss,
            note="Matured 10-session out-of-fold evaluation window.",
        ),
        HorizonCoverageRow(
            horizon_sessions=20,
            status="UNAVAILABLE",
            sample_count=0,
            target_coverage_pct=0.80,
            observed_coverage_pct=None,
            q10_pinball_loss=None,
            note="20-session horizon unavailable for this cutoff (immature labels censored).",
        ),
    )
    samples = tuple(s_lin[:6] + s_gb[:6])
    cs = _checksum({"report_id": "fx-str-015-oof-forecasts", "models": [d_lin.model_dump(mode="json"), d_gb.model_dump(mode="json")]})
    return ForecastComparisonReport(
        report_id="fx-str-015-oof-forecasts",
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        scenario_name="Success · Out-of-Fold Linear/Logistic vs Gradient Boosting (h=10d)",
        checksum=cs,
        seed=42,
        min_train_samples=20,
        models=(d_lin, d_gb),
        horizon_coverage=horizons,
        samples=samples,
        summary_notes=(
            "Both model families use identical training-only scaling and identical held-out evaluation rows.",
            "20-session horizon is explicitly marked UNAVAILABLE rather than imputed.",
        ),
    )


def build_forecast_failure_fixture() -> ForecastComparisonReport:
    train_rows, eval_rows = _synth_dataset(n_train=6, n_eval=8)
    cutoff = train_rows[-1][2]
    d_lin, s_lin = _evaluate_family(
        family="LINEAR_LOGISTIC",
        model_id="lin-log-h10-s42",
        seed=42,
        fold_id="fold-2022-sparse",
        horizon=10,
        cutoff=cutoff,
        train_rows=train_rows,
        eval_rows=eval_rows,
        min_train_samples=20,
    )
    d_gb, _ = _evaluate_family(
        family="GRADIENT_BOOSTING_STUMPS",
        model_id="gbdt-stump-h10-s42",
        seed=42,
        fold_id="fold-2022-sparse",
        horizon=10,
        cutoff=cutoff,
        train_rows=train_rows,
        eval_rows=eval_rows,
        min_train_samples=20,
    )
    horizons = (
        HorizonCoverageRow(
            horizon_sessions=10,
            status="UNAVAILABLE",
            sample_count=0,
            target_coverage_pct=0.80,
            observed_coverage_pct=None,
            q10_pinball_loss=None,
            note="Sparse fold triggered fallback (< 20 train samples); no model fit performed.",
        ),
    )
    cs = _checksum({"report_id": "fx-str-015-sparse-fallback", "models": [d_lin.model_dump(mode="json"), d_gb.model_dump(mode="json")]})
    return ForecastComparisonReport(
        report_id="fx-str-015-sparse-fallback",
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        scenario_name="Failure · Sparse-Fold Fallback (No Peeking at Later Observations)",
        checksum=cs,
        seed=42,
        min_train_samples=20,
        models=(d_lin, d_gb),
        horizon_coverage=horizons,
        samples=tuple(s_lin),
        failure_flags=("SPARSE_FOLD_FALLBACK_ACTIVE", "HORIZON_UNAVAILABLE"),
        summary_notes=(
            "Only 6 matured training samples (< 20 minimum); both models emit neutral fallback (0.0% return, 0.50 prob).",
            "Later evaluation observations are NEVER used to backfill sparse training folds.",
        ),
    )


def save_forecast_report(
    report: ForecastComparisonReport,
    base_dir: Path | str = DEFAULT_FORECASTS_DIR,
) -> Path:
    target_dir = Path(base_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{report.report_id}.json"
    payload = json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".fc-", suffix=".tmp", dir=str(target_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return target_path
