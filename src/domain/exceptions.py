class LogisFlowError(Exception):
    """Base application error."""


class AIValidationError(LogisFlowError):
    """Raised when AI output cannot be parsed or validated."""


class GmailError(LogisFlowError):
    """Raised when Gmail API operations fail."""


class DatabaseError(LogisFlowError):
    """Raised when database operations fail."""
