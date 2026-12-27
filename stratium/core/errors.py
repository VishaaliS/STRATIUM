"""Domain error types for STRATIUM."""


class StratiumError(Exception):
    """Base error for domain failures."""


class InvalidConfigError(StratiumError):
    """Raised when a run configuration or identifier is invalid."""


class RunNotFoundError(StratiumError):
    """Raised when a requested run ID does not exist."""


class PartitionDeniedError(StratiumError):
    """Raised when a caller requests an unpermitted or sealed partition."""
