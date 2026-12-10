"""Custom exceptions, so the web app can tell user mistakes apart from real bugs."""


class StudyFlowError(Exception):
    """Base class for every error StudyFlow raises on purpose."""


class ValidationError(StudyFlowError):
    """Raised when input breaks a rule, e.g. a weight above 100%."""


class NotFoundError(StudyFlowError):
    """Raised when a course or assessment id does not exist."""


class StorageError(StudyFlowError):
    """Raised when saved data cannot be read back."""
