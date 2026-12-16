# Backend/api_v2/app/core/llm_errors.py

"""Turns an exception of the LLM call into a user-safe message and a stable code.

The text of the original exception (provider messages, model ids, request details) must never reach
the browser; it is logged on the server together with the request id that the user sees.
"""

import uuid

import openai

LLM_AUTH_FAILED = "LLM_AUTH_FAILED"
LLM_CREDITS_EXHAUSTED = "LLM_CREDITS_EXHAUSTED"
LLM_RATE_LIMITED = "LLM_RATE_LIMITED"
LLM_REQUEST_REJECTED = "LLM_REQUEST_REJECTED"
LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
LLM_TIMEOUT = "LLM_TIMEOUT"
LLM_NOT_CONFIGURED = "LLM_NOT_CONFIGURED"
INTERNAL_ERROR = "INTERNAL_ERROR"

_MESSAGES = {
    LLM_AUTH_FAILED: "The language model provider did not accept the API key.",
    LLM_CREDITS_EXHAUSTED: "The language model provider reports that no credits are left.",
    LLM_RATE_LIMITED: "The language model provider is rate limiting requests. Wait a moment and try again.",
    LLM_REQUEST_REJECTED: "The language model provider rejected the request.",
    LLM_UNAVAILABLE: "The language model provider had a problem. Please try again later.",
    LLM_TIMEOUT: "The language model provider did not answer in time. Please try again.",
    LLM_NOT_CONFIGURED: "The assistant is not configured. Please contact the operator.",
    INTERNAL_ERROR: "An internal error occurred. Please try again; if it keeps happening, contact the operator.",
}


def new_request_id() -> str:
    return uuid.uuid4().hex[:8]


def classify_llm_error(exc: BaseException) -> tuple[str, str]:
    """Returns (code, user-safe message) for an exception raised while calling the LLM."""
    code = INTERNAL_ERROR
    if isinstance(exc, openai.APITimeoutError):
        code = LLM_TIMEOUT
    elif isinstance(exc, openai.APIConnectionError):
        code = LLM_UNAVAILABLE
    elif isinstance(exc, openai.APIStatusError):
        status = exc.status_code
        if status in (401, 403):
            code = LLM_AUTH_FAILED
        elif status == 402:
            code = LLM_CREDITS_EXHAUSTED
        elif status == 429:
            code = LLM_RATE_LIMITED
        elif status >= 500:
            code = LLM_UNAVAILABLE
        elif status >= 400:
            code = LLM_REQUEST_REJECTED
    elif isinstance(exc, RuntimeError) and "OPENROUTER_API_KEY" in str(exc):
        code = LLM_NOT_CONFIGURED
    return code, _MESSAGES[code]
