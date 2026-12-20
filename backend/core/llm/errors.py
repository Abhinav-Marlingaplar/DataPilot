class Unsupported(Exception):
    """The question cannot be answered with the supported operations."""


class LlmError(Exception):
    """Permanent LLM failure (bad key, rejected request). Retrying will not help."""


class LlmTransientError(LlmError):
    """Temporary LLM failure (rate limit, timeout, 5xx). Safe to retry later."""
