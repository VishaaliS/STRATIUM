"""Read-only FastAPI service exposing permitted STRATIUM runs and receipts."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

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
    AllocationComparisonReport,
    MembershipSensitivityReport,
    PortfolioReplayResult,
    SessionScanResult,
    TargetAllocationReport,
    build_allocation_failure_fixture,
    build_allocation_success_fixture,
    build_competing_buys_fixture,
    build_membership_failure_fixture,
    build_membership_intervals,
    build_membership_success_fixture,
    build_target_allocation_report,
    compare_membership_sensitivity,
    get_symbol_aliases,
    get_verified_dev_events,
    load_fixed_universe_bars,
    replay_fixed_universe,
    scan_session,
)
from stratium.reporting import (
    DEFAULT_ABLATIONS_DIR,
    AblationReport,
    NetWorthReport,
    build_ablation_fixture_report,
    build_e0_e1_report,
    build_net_worth_report,
    build_performance_fixture_report,
    export_report_csv,
    list_ablation_trials,
    load_ablation_report,
    run_factor_ablation,
    save_ablation_report,
)
from stratium.simulation import (
    ExecutionStressReport,
    ExitSizingComparisonReport,
    MarketReplayReport,
    PortfolioRiskPolicy,
    PositionTimeline,
    RiskCentreReport,
    build_execution_stress_failure_fixture,
    build_execution_stress_success_fixture,
    build_exit_sizing_failure_fixture,
    build_exit_sizing_success_fixture,
    build_market_replay_report,
    build_risk_halt_fixture,
    build_risk_veto_fixture,
    build_s5_gap_overshoot_timeline,
    build_s5_halt_timeline,
    build_s5_round_trip_timeline,
    compute_sizing_attribution,
    default_variant_configs,
    replay_single_stock,
)
from stratium.reporting.performance import E0E1ComparisonReport
from stratium.research import (
    DEFAULT_FLAGSHIP_DIR,
    DEFAULT_LAB_DIR,
    AdaptationReplayReport,
    AssistantContextResponse,
    AssistantFixtureBundle,
    AssistantQueryRequest,
    AssistantResponse,
    ChallengeDecisionReport,
    ExperimentConfig,
    ExternalSignalsReport,
    FactorSubstitutionReport,
    FlagshipDecisionReport,
    ForecastComparisonReport,
    LabelAuditReport,
    PairedComparisonReport,
    PublicStagingReport,
    ReleaseRehearsalReport,
    ValidationCentreReport,
    answer_research_question,
    assert_public_path_permitted,
    assert_sealed_report_locked,
    attempt_final_evaluation_release,
    attempt_public_publish,
    build_adaptation_failure_fixture,
    build_adaptation_success_fixture,
    build_assistant_context,
    build_assistant_fixture_bundle,
    build_challenge_decision_report,
    build_external_signals_failure_fixture,
    build_external_signals_success_fixture,
    build_flagship_success_fixture,
    build_flagship_zero_change_fixture,
    build_forecast_failure_fixture,
    build_forecast_success_fixture,
    build_frozen_manifest,
    build_lab_comparison_fixture,
    build_label_audit_failure_fixture,
    build_label_audit_success_fixture,
    build_public_staging_report,
    build_release_rehearsal_report,
    build_substitutions_failure_fixture,
    build_substitutions_success_fixture,
    build_validation_failure_fixture,
    build_validation_success_fixture,
    evaluate_flagship_hypothesis,
    list_allowed_configs,
    list_cached_comparisons,
    load_cached_comparison,
    run_controlled_comparison,
    save_comparison_report,
    save_flagship_report,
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
    ablations_dir: Path | str | None = None,
    lab_dir: Path | str | None = None,
) -> FastAPI:
    resolved_dir = Path(runs_dir or os.environ.get("STRATIUM_RUNS_DIR", str(DEFAULT_RUNS_DIR)))
    resolved_cache_dir = Path(
        cache_dir or os.environ.get("STRATIUM_CACHE_DIR", str(DEFAULT_CACHE_DIR))
    )
    resolved_ablations_dir = Path(
        ablations_dir or os.environ.get("STRATIUM_ABLATIONS_DIR", str(DEFAULT_ABLATIONS_DIR))
    )
    resolved_lab_dir = Path(
        lab_dir or os.environ.get("STRATIUM_LAB_DIR", str(DEFAULT_LAB_DIR))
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
        allow_methods=["GET", "POST"],
        allow_headers=["Accept", "Content-Type"],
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

    @service.get("/api/v1/reports/fixture", response_model=E0E1ComparisonReport)
    def get_performance_fixture() -> E0E1ComparisonReport:
        return build_performance_fixture_report()

    @service.get("/api/v1/reports/e0e1", response_model=E0E1ComparisonReport)
    def get_e0_e1_report(
        start: str = "2020-01-01",
        end: str = "2022-12-30",
        symbols: str = "INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK",
    ) -> E0E1ComparisonReport:
        sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()] or None
        try:
            snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                WARMUP_START, end, symbols=sym_list
            )
            replay = replay_fixed_universe(
                uni_bars,
                bench_bars,
                start_date=start,
                end_date=end,
                universe_id=snapshot.universe_id,
                missing_symbols=snapshot.missing_symbols,
            )
            return build_e0_e1_report(replay, bench_bars, require_two_years=True)
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    @service.get("/api/v1/reports/e0e1/export", response_class=PlainTextResponse)
    def export_e0_e1_csv(
        start: str = "2020-01-01",
        end: str = "2022-12-30",
        symbols: str = "INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK",
    ) -> PlainTextResponse:
        report = get_e0_e1_report(start=start, end=end, symbols=symbols)
        return PlainTextResponse(
            content=export_report_csv(report),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=stratium-e0-e1-monthly.csv"},
        )

    @service.get("/api/v1/reports/ablation/fixture", response_model=AblationReport)
    def get_ablation_fixture(after_threshold: float = 0.70) -> AblationReport:
        return build_ablation_fixture_report(after_threshold=after_threshold)

    @service.get("/api/v1/reports/ablation/trials")
    def get_ablation_trials() -> list[dict[str, object]]:
        return list_ablation_trials(base_dir=resolved_ablations_dir)

    @service.get("/api/v1/reports/ablation", response_model=AblationReport)
    def get_ablation_report(
        trial_id: str | None = None,
        start: str = "2020-01-01",
        end: str = "2022-12-30",
        threshold: float = 0.60,
        after_threshold: float = 0.70,
        symbols: str = "INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK",
        recompute: bool = False,
    ) -> AblationReport:
        try:
            if trial_id is not None:
                return load_ablation_report(trial_id=trial_id, base_dir=resolved_ablations_dir)
            if not recompute:
                try:
                    cached = load_ablation_report(base_dir=resolved_ablations_dir)
                    if (
                        abs(cached.buy_threshold - threshold) < 1e-6
                        and cached.threshold_comparison is not None
                        and abs(cached.threshold_comparison.after_threshold - after_threshold) < 1e-6
                    ):
                        return cached
                except RunNotFoundError:
                    pass
            sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()] or None
            snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                WARMUP_START, end, symbols=sym_list
            )
            report = run_factor_ablation(
                uni_bars,
                bench_bars,
                start_date=start,
                end_date=end,
                universe_id=snapshot.universe_id,
                buy_threshold=threshold,
                after_threshold=after_threshold,
            )
            save_ablation_report(report, base_dir=resolved_ablations_dir)
            return report
        except RunNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    @service.get("/api/v1/lab/configs", response_model=list[ExperimentConfig])
    def get_lab_configs() -> list[ExperimentConfig]:
        return list_allowed_configs()

    @service.get("/api/v1/lab/fixture", response_model=PairedComparisonReport)
    def get_lab_fixture() -> PairedComparisonReport:
        return build_lab_comparison_fixture()

    @service.get("/api/v1/lab/comparisons")
    def get_lab_comparisons() -> list[dict[str, object]]:
        return list_cached_comparisons(base_dir=resolved_lab_dir)

    @service.get("/api/v1/lab/flagship/fixture", response_model=FlagshipDecisionReport)
    def get_flagship_fixture(mode: str = "changed") -> FlagshipDecisionReport:
        if mode == "zero_change":
            return build_flagship_zero_change_fixture()
        return build_flagship_success_fixture()

    @service.get("/api/v1/lab/flagship", response_model=FlagshipDecisionReport)
    def get_flagship_report(
        start: str = "2020-01-01",
        end: str = "2022-12-30",
        symbols: str = "INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK",
    ) -> FlagshipDecisionReport:
        try:
            sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()] or None
            snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                WARMUP_START, end, symbols=sym_list
            )
            report = evaluate_flagship_hypothesis(
                uni_bars,
                bench_bars,
                start_date=start,
                end_date=end,
                universe_id=snapshot.universe_id,
            )
            save_flagship_report(report, base_dir=resolved_lab_dir / "flagship")
            return report
        except RunNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    @service.get("/api/v1/membership/intervals")
    def get_membership_intervals() -> dict[str, object]:
        events = get_verified_dev_events()
        syms = sorted({s for ev in events for s in (*ev.removed_symbols, *ev.added_symbols)} | {"TATAMOTORS"})
        intervals = build_membership_intervals(syms, events)
        return {
            "events": [ev.model_dump(mode="json") for ev in events],
            "intervals": [iv.model_dump(mode="json") for iv in intervals],
            "aliases": [a.model_dump(mode="json") for a in get_symbol_aliases()],
        }

    @service.get("/api/v1/membership/fixture", response_model=MembershipSensitivityReport)
    def get_membership_fixture(mode: str = "success") -> MembershipSensitivityReport:
        if mode == "failure":
            return build_membership_failure_fixture()
        return build_membership_success_fixture()

    @service.get("/api/v1/membership/compare", response_model=MembershipSensitivityReport)
    def get_membership_compare(
        start: str = "2019-03-29",
        end: str = "2022-12-30",
    ) -> MembershipSensitivityReport:
        try:
            return compare_membership_sensitivity(start_date=start, end_date=end)
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    @service.get("/api/v1/risk/policy", response_model=PortfolioRiskPolicy)
    def get_risk_policy() -> PortfolioRiskPolicy:
        return PortfolioRiskPolicy()

    @service.get("/api/v1/risk/fixture", response_model=RiskCentreReport)
    def get_risk_fixture(mode: str = "veto") -> RiskCentreReport:
        if mode == "halt":
            return build_risk_halt_fixture()
        return build_risk_veto_fixture()

    @service.get("/api/v1/exits-sizing/fixture", response_model=ExitSizingComparisonReport)
    def get_exits_sizing_fixture(mode: str = "success") -> ExitSizingComparisonReport:
        if mode == "failure":
            return build_exit_sizing_failure_fixture()
        return build_exit_sizing_success_fixture()

    @service.get("/api/v1/exits-sizing/zero-shares-demo")
    def get_exits_sizing_zero_shares_demo() -> dict[str, object]:
        from datetime import date as _date

        cfg = default_variant_configs()[1]  # FIXED_10 · FIXED_RISK
        sizing = compute_sizing_attribution(
            symbol="PAGEIND",
            entry_date=_date(2022, 6, 6),
            entry_price_inr=12000.0,
            equity_inr=1_000_000.0,
            available_cash_inr=10_000.0,
            config=cfg,
            atr_inr=None,
        )
        return sizing.model_dump(mode="json")

    @service.get("/api/v1/stress/fixture", response_model=ExecutionStressReport)
    def get_stress_fixture(mode: str = "success") -> ExecutionStressReport:
        if mode == "failure":
            return build_execution_stress_failure_fixture()
        return build_execution_stress_success_fixture()

    @service.get("/api/v1/labels/fixture", response_model=LabelAuditReport)
    def get_labels_fixture(mode: str = "success") -> LabelAuditReport:
        if mode == "failure":
            return build_label_audit_failure_fixture()
        return build_label_audit_success_fixture()

    @service.get("/api/v1/forecasts/fixture", response_model=ForecastComparisonReport)
    def get_forecasts_fixture(mode: str = "success") -> ForecastComparisonReport:
        if mode == "failure":
            return build_forecast_failure_fixture()
        return build_forecast_success_fixture()

    @service.get("/api/v1/adaptation/fixture", response_model=AdaptationReplayReport)
    def get_adaptation_fixture(mode: str = "success") -> AdaptationReplayReport:
        if mode == "failure":
            return build_adaptation_failure_fixture()
        return build_adaptation_success_fixture()

    @service.get("/api/v1/allocation/fixture", response_model=AllocationComparisonReport)
    def get_allocation_fixture(mode: str = "success") -> AllocationComparisonReport:
        if mode == "failure":
            return build_allocation_failure_fixture()
        return build_allocation_success_fixture()

    @service.get("/api/v1/substitutions/fixture", response_model=FactorSubstitutionReport)
    def get_substitutions_fixture(mode: str = "success") -> FactorSubstitutionReport:
        if mode == "failure":
            return build_substitutions_failure_fixture()
        return build_substitutions_success_fixture()

    @service.get("/api/v1/external-signals/fixture", response_model=ExternalSignalsReport)
    def get_external_signals_fixture(mode: str = "success") -> ExternalSignalsReport:
        if mode == "failure":
            return build_external_signals_failure_fixture()
        return build_external_signals_success_fixture()

    @service.get("/api/v1/validation/fixture", response_model=ValidationCentreReport)
    def get_validation_fixture(mode: str = "success") -> ValidationCentreReport:
        if mode == "failure":
            return build_validation_failure_fixture()
        return build_validation_success_fixture()

    @service.get("/api/v1/net-worth/fixture", response_model=NetWorthReport)
    def get_net_worth_fixture(
        mode: str = "success",
        start_date: str | None = None,
        as_of_date: str | None = None,
    ) -> NetWorthReport:
        from datetime import date as _date

        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        try:
            parsed_start = _date.fromisoformat(start_date) if start_date else None
            parsed_as_of = _date.fromisoformat(as_of_date) if as_of_date else None
            return build_net_worth_report(
                mode,  # type: ignore[arg-type]
                start_date=parsed_start,
                as_of_date=parsed_as_of,
            )
        except (ValueError, InvalidConfigError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None

    @service.get("/api/v1/allocation-view/fixture", response_model=TargetAllocationReport)
    def get_allocation_view_fixture(mode: str = "success") -> TargetAllocationReport:
        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        return build_target_allocation_report(mode)  # type: ignore[arg-type]

    @service.get("/api/v1/market-replay/fixture", response_model=MarketReplayReport)
    def get_market_replay_fixture(mode: str = "success") -> MarketReplayReport:
        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        return build_market_replay_report(mode)  # type: ignore[arg-type]

    @service.get("/api/v1/counterfactual/fixture", response_model=ChallengeDecisionReport)
    def get_counterfactual_fixture(
        mode: str = "success",
        sector_cap_pct: float = 35.0,
        policy_mode: str = "ALL_OR_NOTHING",
        buy_threshold: float = 0.60,
        other_veto_active: bool = False,
    ) -> ChallengeDecisionReport:
        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        if policy_mode not in ("ALL_OR_NOTHING", "PARTIAL_CAP"):
            raise HTTPException(status_code=400, detail=f"Unsupported policy_mode: {policy_mode!r}")
        try:
            return build_challenge_decision_report(
                mode,  # type: ignore[arg-type]
                sector_cap_pct=sector_cap_pct,
                policy_mode=policy_mode,  # type: ignore[arg-type]
                buy_threshold=buy_threshold,
                other_veto_active=other_veto_active,
            )
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None

    @service.get("/api/v1/assistant/context", response_model=AssistantContextResponse)
    def get_assistant_context() -> AssistantContextResponse:
        return build_assistant_context()

    @service.get("/api/v1/assistant/fixture", response_model=AssistantFixtureBundle)
    def get_assistant_fixture(mode: str = "success") -> AssistantFixtureBundle:
        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        return build_assistant_fixture_bundle(mode)  # type: ignore[arg-type]

    @service.post("/api/v1/assistant/query", response_model=AssistantResponse)
    def post_assistant_query(request: AssistantQueryRequest) -> AssistantResponse:
        try:
            return answer_research_question(request, lab_dir=resolved_lab_dir)
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    @service.get("/api/v1/release/fixture", response_model=ReleaseRehearsalReport)
    def get_release_fixture(mode: str = "success") -> ReleaseRehearsalReport:
        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        return build_release_rehearsal_report(mode)  # type: ignore[arg-type]

    @service.post("/api/v1/release/final")
    def post_release_final() -> dict[str, str]:
        manifest = build_frozen_manifest(owner_approval_status="PENDING")
        try:
            attempt_final_evaluation_release(manifest, owner_approved=False)
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return {"status": "released"}

    @service.get("/api/v1/staging/fixture", response_model=PublicStagingReport)
    def get_staging_fixture(mode: str = "success") -> PublicStagingReport:
        if mode not in ("success", "failure"):
            raise HTTPException(status_code=400, detail=f"Unsupported mode: {mode!r}")
        return build_public_staging_report(mode, allowed_origins=ALLOWED_ORIGINS)  # type: ignore[arg-type]

    @service.post("/api/v1/staging/publish")
    def post_staging_publish() -> dict[str, str]:
        try:
            attempt_public_publish(authorized=False)
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return {"status": "published"}

    @service.get("/api/v1/staging/private-check")
    def get_staging_private_check(path: str = "final_sealed/2025.json") -> dict[str, object]:
        try:
            assert_public_path_permitted(path)
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        return {"path": path, "permitted": True}

    @service.get("/api/v1/validation/sealed")
    def get_validation_sealed() -> dict[str, str]:
        try:
            assert_sealed_report_locked(owner_released=False)
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return {"status": "released"}

    @service.get("/api/v1/lab/compare", response_model=PairedComparisonReport)
    def get_lab_compare(
        config_a: str = "e1-base-t60",
        config_b: str = "e1-strict-t70",
        pair_id: str | None = None,
        start: str = "2020-01-01",
        end: str = "2022-12-30",
        symbols: str = "INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK",
    ) -> PairedComparisonReport:
        try:
            if pair_id is not None:
                return load_cached_comparison(pair_id, base_dir=resolved_lab_dir)
            sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()] or None
            snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                WARMUP_START, end, symbols=sym_list
            )
            report = run_controlled_comparison(
                config_a,
                config_b,
                uni_bars,
                bench_bars,
                start_date=start,
                end_date=end,
                universe_id=snapshot.universe_id,
            )
            save_comparison_report(report, base_dir=resolved_lab_dir)
            return report
        except RunNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        except InvalidConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except PartitionDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    return service


app = create_app()
