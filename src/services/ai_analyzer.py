import json
import re
from typing import Any

import httpx
from google import genai
from google.genai import types
from google.genai.errors import ClientError, ServerError
from pydantic import ValidationError

from src.core.logging import get_logger
from src.core.retry import with_api_retry
from src.domain.exceptions import AIValidationError
from src.domain.models import ExtractedIssue

logger = get_logger(__name__)

SYSTEM_PROMPT = """You extract structured delivery issue data from customer emails.
Return ONLY valid JSON with exactly these keys:
- tracking_id: alphanumeric string or null
- customer_name: string or null
- issue_category: one of DELAY, ADDRESS_CHANGE, DAMAGED, OTHER
- summary: short problem summary, maximum 100 characters

Examples:
Email: "Hi, my package LF12345 is late. Regards, Ana."
JSON: {"tracking_id":"LF12345","customer_name":"Ana","issue_category":"DELAY","summary":"Package LF12345 delivery is late"}

Email: "Please update address for order AB9876. Thanks, Carlos."
JSON: {"tracking_id":"AB9876","customer_name":"Carlos","issue_category":"ADDRESS_CHANGE","summary":"Customer requests delivery address update for AB9876"}

Email: "Box arrived broken. No tracking number. Maria."
JSON: {"tracking_id":null,"customer_name":"Maria","issue_category":"DAMAGED","summary":"Package arrived damaged"}
"""


class AIAnalyzerService:
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash") -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required")
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def analyze(self, email_body: str) -> ExtractedIssue:
        return await self._analyze_with_retry(email_body)

    @with_api_retry
    async def _analyze_with_retry(self, email_body: str) -> ExtractedIssue:
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=[
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(text=SYSTEM_PROMPT),
                            types.Part(text=f"Email body:\n{email_body}"),
                        ],
                    )
                ],
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
        except httpx.HTTPError as exc:
            raise AIValidationError(f"Gemini API network error: {exc}") from exc
        except (ClientError, ServerError) as exc:
            if _is_retryable_gemini_error(exc):
                raise
            raise AIValidationError(f"Gemini API error: {exc}") from exc
        except Exception as exc:
            if _is_retryable_gemini_error(exc):
                raise
            raise AIValidationError(f"Gemini API error: {exc}") from exc

        raw_text = (response.text or "").strip()
        if not raw_text:
            raise AIValidationError("Gemini returned an empty response")

        payload = _parse_json_payload(raw_text)
        try:
            return ExtractedIssue.model_validate(payload)
        except ValidationError as exc:
            raise AIValidationError(f"Invalid AI payload: {exc}") from exc


def _parse_json_payload(raw_text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", raw_text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise AIValidationError(f"Malformed JSON from AI: {exc}") from exc

    raise AIValidationError("Unable to parse JSON from AI response")


def _is_retryable_gemini_error(exc: Exception) -> bool:
    if isinstance(exc, (ClientError, ServerError)):
        status = getattr(exc, "code", None)
        if isinstance(status, int):
            return status == 429 or status >= 500
    message = str(exc).lower()
    return "429" in message or "500" in message or "503" in message or "timeout" in message
