class AIError(Exception):
    """Base error for all AI intelligence failures."""

    retryable: bool = False
    http_status: int = 500
    error_code: str = "ai_error"

    def __init__(self, message: str, *, provider: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider


class AIConfigurationError(AIError):
    """Raised when the selected AI provider is misconfigured or missing a key."""

    retryable = False
    http_status = 503
    error_code = "ai_configuration_error"


class AIAuthenticationError(AIError):
    """Raised when provider authentication fails (non-retryable)."""

    retryable = False
    http_status = 502
    error_code = "ai_authentication_error"


class AIRateLimitError(AIError):
    """Raised when the provider rate limit is exceeded (retryable)."""

    retryable = True
    http_status = 429
    error_code = "ai_rate_limit_error"


class AITimeoutError(AIError):
    """Raised when a provider request times out (retryable)."""

    retryable = True
    http_status = 504
    error_code = "ai_timeout_error"


class AIProviderUnavailableError(AIError):
    """Raised when the provider encounters a transient outage (retryable)."""

    retryable = True
    http_status = 503
    error_code = "ai_provider_unavailable"


class AIInvalidResponseError(AIError):
    """Raised when provider output is malformed or fails schema validation."""

    retryable = False
    http_status = 502
    error_code = "ai_invalid_response"


class AIPayloadTooLargeError(AIError):
    """Raised when an event payload exceeds configured size limits."""

    retryable = False
    http_status = 413
    error_code = "ai_payload_too_large"
