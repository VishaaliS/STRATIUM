"""Read-only FastAPI service exposing permitted STRATIUM runs and receipts."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from stratium import SCHEMA_VERSION, __version__
from stratium.core.contracts import RunManifest, TradeReceipt
from stratium.core.errors import InvalidConfigError, PartitionDeniedError, RunNotFoundError
from stratium.data import (
    DEFAULT_CACHE_DIR,
    WARMUP_START,
    CoverageReport,
    ExposureRecord,
    PartitionBoundary,
    get_exposure_inventory,
    get_partition_policy,
    load_cached_series,
    query_permitted_bars,
)
from stratium.data.reconcile import ReconciliationReport, build_reconciliation_demo
from stratium.factors import DailyScoreExplanation, compute_s3_daily_score
from stratium.portfolio import (
    PortfolioReplayResult,
    SessionScanResult,
    build_competing_buys_fixture,
    load_fixed_universe_bars,
    replay_fixed_universe,
    scan_session,
)
from stratium.simulation import (
    PositionTimeline,
    build_s5_gap_overshoot_timeline,
    build_s5_halt_timeline,
    build_s5_round_trip_timeline,
    replay_single_stock,
)
from stratium.storage.store import DEFAULT_RUNS_DIR, RunStore

ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)


def create_app(
    runs_dir: Path | str | None = None,
    cache_dir: Path | str | None = None,
) -> FastAPI:
    resolved_dir = Path(runs_dir or os.environ.get("STRATIUM_RUNS_DIR", str(DEFAULT_RUNS_DIR)))
    resolved_cache_dir = Path(
        cache_dir or os.environ.get("STRATIUM_CACHE_DIR", str(DEFAULT_CACHE_DIR))
    )
    store = RunStore(resolved_dir)

    service = FastAPI(
        title="STRATIUM API",
        version=__version__,
        description="Read-only service for permitted STRATIUM simulation runs and decision receipts.",
    )
    service.add_middleware(
        CORSMiddleware,
        allow_origins=list(ALLOWED_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept"],
    )

    @service.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "stratium-api", "schema_version": SCHEMA_VERSION}

    @service.get("/api/v1/runs", response_model=list[RunManifest])
    def list_runs() -> list[RunManifest]:
        return store.list_runs()

    def _call_store(fn):
        try:
            return fn()
        except InvalidConfigError:
            raise HTTPException(status_code=400, detail="Invalid run identifier format.") from None
        except RunNotFoundError:
            raise HTTPException(status_code=404, detail="Requested run was not found.") from None
        except PartitionDeniedError:
            raise HTTPException(status_code=403, detail="Requested run is not permitted.") from None

    @service.get("/api/v1/runs/{run_id}", response_model=RunManifest)
    def get_run(run_id: str) -> RunManifest:
        return _call_store(lambda: store.load_manifest(run_id))

    @service.get("/api/v1/runs/{run_id}/receipt", response_model=TradeReceipt)
    def get_receipt(run_id: str) -> TradeReceipt:
        return _call_store(lambda: store.load_receipt(run_id))

    @service.get("/api/v1/data/exposure")
    def get_data_exposure() -> dict[str, list[PartitionBoundary] | list[ExposureRecord]]:
        return {
            "partitions": get_partition_policy(),
            "exposure_inventory": get_exposure_inventory(),
        }

    @service.get("/api/v1/data/coverage", response_model=list[CoverageReport])
    def list_data_coverage() -> list[CoverageReport]:
        reports: list[CoverageReport] = []
        for sym in ("INFY", "NIFTY50"):
            try:
                reports.append(load_cached_series(sym, cache_dir=resolved_cache_dir).coverage)
            except RunNotFoundError:
                continue
        return reports

    @service.get("/api/v1/data/range")
    def get_permitted_range(symbol: str, start: str, end: str) -> dict[str, object]:
        try:
            bars = query_permitted_bars(
                symbol, start, end, cache_dir=resolved_cache_dir
            )
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except RunNotFoundError:
            raise HTTPException(
                status_code=404, detail="Requested cached symbol was not found."
            ) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return {
            "symbol": symbol.upper(),
            "start": start,
            "end": end,
            "count": len(bars),
            "first_date": bars[0].session_date.isoformat() if bars else None,
            "last_date": bars[-1].session_date.isoformat() if bars else None,
            "partition_note": "Authorized warm-up/development window only (no raw vendor files redistributed).",
        }

    @service.get("/api/v1/data/reconcile-demo", response_model=ReconciliationReport)
    def get_reconcile_demo() -> ReconciliationReport:
        return build_reconciliation_demo()

    @service.get("/api/v1/factors/score", response_model=DailyScoreExplanation)
    def get_factor_score(symbol: str = "INFY", as_of_date: str = "2022-12-30") -> DailyScoreExplanation:
        try:
            stock_bars = query_permitted_bars(
                symbol, WARMUP_START, as_of_date, cache_dir=resolved_cache_dir
            )
            bench_bars = query_permitted_bars(
                "NIFTY50", WARMUP_START, as_of_date, cache_dir=resolved_cache_dir
            )
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except RunNotFoundError:
            raise HTTPException(
                status_code=404, detail="Requested cached symbol was not found."
            ) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return compute_s3_daily_score(symbol, stock_bars, bench_bars, as_of_date)

    @service.get("/api/v1/sim/fixtures")
    def get_sim_fixtures() -> dict[str, PositionTimeline]:
        return {
            "round_trip": build_s5_round_trip_timeline(),
            "gap_overshoot": build_s5_gap_overshoot_timeline(),
            "permanent_halt": build_s5_halt_timeline(),
        }

    @service.get("/api/v1/sim/replay", response_model=PositionTimeline)
    def get_sim_replay(
        symbol: str = "INFY",
        start: str = "2017-01-01",
        end: str = "2022-12-30",
    ) -> PositionTimeline:
        try:
            stock_bars = query_permitted_bars(
                symbol, WARMUP_START, end, cache_dir=resolved_cache_dir
            )
            bench_bars = query_permitted_bars(
                "NIFTY50", WARMUP_START, end, cache_dir=resolved_cache_dir
            )
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except RunNotFoundError:
            raise HTTPException(
                status_code=404, detail="Requested cached symbol was not found."
            ) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return replay_single_stock(
            symbol,
            stock_bars,
            bench_bars,
            start_date=start,
            end_date=end,
            name=f"{symbol.upper()} S3 Replay ({start} → {end})",
        )

    @service.get("/api/v1/portfolio/fixture")
    def get_portfolio_fixture() -> dict[str, object]:
        return build_competing_buys_fixture()

    @service.get("/api/v1/portfolio/scan", response_model=SessionScanResult)
    def get_portfolio_scan(as_of_date: str = "2022-12-30") -> SessionScanResult:
        try:
            snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                WARMUP_START, as_of_date
            )
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return scan_session(
            as_of_date,
            uni_bars,
            bench_bars,
            universe_id=snapshot.universe_id,
            missing_symbols=snapshot.missing_symbols,
        )

    @service.get("/api/v1/portfolio/replay", response_model=PortfolioReplayResult)
    def get_portfolio_replay(
        start: str = "2022-01-03",
        end: str = "2022-12-30",
        symbols: str = "INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK",
    ) -> PortfolioReplayResult:
        sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()] or None
        try:
            snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                WARMUP_START, end, symbols=sym_list
            )
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return replay_fixed_universe(
            uni_bars,
            bench_bars,
            start_date=start,
            end_date=end,
            universe_id=snapshot.universe_id,
            missing_symbols=snapshot.missing_symbols,
        )

    return service


app = create_app()
