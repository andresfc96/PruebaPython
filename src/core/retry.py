from collections.abc import Callable
from typing import TypeVar

import httpx
from google.genai.errors import ClientError, ServerError
from googleapiclient.errors import HttpError
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

T = TypeVar("T")


def _is_retryable_http_error(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or status >= 500
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
        return True
    if isinstance(exc, HttpError):
        status = getattr(exc.resp, "status", None)
        if status is None:
            return False
        return status == 429 or status >= 500
    if isinstance(exc, (ClientError, ServerError)):
        status = getattr(exc, "code", None)
        if status is None:
            message = str(exc).lower()
            return "429" in message or "500" in message or "503" in message
        return status == 429 or status >= 500
    return False


def with_api_retry(func: Callable[..., T]) -> Callable[..., T]:
    return retry(
        retry=retry_if_exception(_is_retryable_http_error),
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=2, max=30),
        reraise=True,
    )(func)
