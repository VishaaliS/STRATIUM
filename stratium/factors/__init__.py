"""Five-factor scoring engine implementing SPEC.md §S3 controls."""

from stratium.factors.s3_controls import (
    BUY_THRESHOLD,
    S3_VERSION,
    DailyScoreExplanation,
    FactorContribution,
    compute_s3_daily_score,
)

__all__ = [
    "BUY_THRESHOLD",
    "DailyScoreExplanation",
    "FactorContribution",
    "S3_VERSION",
    "compute_s3_daily_score",
]
