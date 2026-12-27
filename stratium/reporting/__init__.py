"""E0 vs E1 performance reporting, factor ablation, drawdown tracing, and CSV/JSON export."""

from stratium.reporting.ablation import (
    DEFAULT_ABLATIONS_DIR,
    AblationReport,
    EvidenceTraceItem,
    FactorAblationVariant,
    ThresholdComparison,
    build_ablation_fixture_report,
    list_ablation_trials,
    load_ablation_report,
    run_factor_ablation,
    save_ablation_report,
)
from stratium.reporting.performance import (
    AnnualPerformanceRow,
    ComparisonCurvePoint,
    DrawdownEpisode,
    E0E1ComparisonReport,
    MonthlyPerformanceRow,
    build_e0_e1_report,
    build_performance_fixture_report,
    export_report_csv,
)

__all__ = [
    "DEFAULT_ABLATIONS_DIR",
    "AblationReport",
    "AnnualPerformanceRow",
    "ComparisonCurvePoint",
    "DrawdownEpisode",
    "E0E1ComparisonReport",
    "EvidenceTraceItem",
    "FactorAblationVariant",
    "MonthlyPerformanceRow",
    "ThresholdComparison",
    "build_ablation_fixture_report",
    "build_e0_e1_report",
    "build_performance_fixture_report",
    "export_report_csv",
    "list_ablation_trials",
    "load_ablation_report",
    "run_factor_ablation",
    "save_ablation_report",
]
