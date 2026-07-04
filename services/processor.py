import asyncio
import json
import os
from datetime import datetime, timezone
from typing import Any, Optional

import database.repository as repository
from .ai_service import generate_resolution
from .email_service import EmailService

def build_resolution_prompt(row: Any, payload: str) -> str:
    return f"""
    You are a senior backend engineer.

    Analyze the API failure below.

    Error Code:
    {row.error_code}

    Error Message:
    {row.error_message}

    Error Description:
    {row.error_description}

    Request Payload:
    {payload}

    Provide:

    1. Root Cause
    2. Resolution
    3. Whether retrying the API is recommended
    4. Confidence score (0-100)

    Return ONLY JSON in this format:

    {{
        "root_cause":"",
        "resolution":"",
        "retryable":true,
        "confidence":95
    }}
    """


def _run_if_coroutine(value):
    if asyncio.iscoroutine(value):
        return asyncio.run(value)
    return value


def _extract_resolution_text(result):
    if isinstance(result, dict):
        return result.get("text") or result

    candidates = getattr(result, "candidates", None)
    if candidates:
        first_candidate = candidates[0]
        content = getattr(first_candidate, "content", None)
        if content:
            parts = getattr(content, "parts", None)
            if parts:
                resolution_text = getattr(parts[0], "text", None)
                if resolution_text:
                    return resolution_text

    resolution_text = getattr(result, "text", None)
    return resolution_text if resolution_text is not None else result


def process_pending() -> Optional[str]:
    row = _run_if_coroutine(repository.fetch_pending())
    if row is None:
        return None

    payload = json.dumps(row.request_payload, default=str)
    prompt = build_resolution_prompt(row, payload)
    result = generate_resolution(prompt)
    resolution_text = _extract_resolution_text(result)

    if not resolution_text:
        current_retry = getattr(row, "retry_count", 0) or 0
        next_retry_count = current_retry + 1
        max_retries = int(os.getenv("MAX_RETRIES", "5"))

        if next_retry_count >= max_retries:
            try:
                email_service = EmailService()
                subject = f"Manual review required for error {row.error_code}"
                body = (
                    f"Error {row.error_code} has reached {next_retry_count} retry attempts. "
                    f"Please investigate manually. Payload: {payload}"
                )
                email_status = email_service.send_resolution(
                    resolution=body,
                    row={
                        "id": row.id,
                        "error_code": row.error_code,
                        "error_message": row.error_message,
                        "error_description": row.error_description,
                        "request_payload": row.request_payload,
                    },
                    subject=subject,
                )
                email_sent = (
                    isinstance(email_status, dict)
                    and isinstance(email_status.get("accepted"), list)
                    and len(email_status.get("accepted")) > 0
                )
                email_sent_at = datetime.now(timezone.utc).isoformat() if email_sent else None
                _run_if_coroutine(
                    repository.incrementRetry(
                        row.id, emailSent=email_sent, emailSentAt=email_sent_at
                    )
                )
                return
            except Exception:
                _run_if_coroutine(
                    repository.incrementRetry(row.id, emailSent=False, emailSentAt=None)
                )
                return

        _run_if_coroutine(repository.incrementRetry(row.id))
        return

    email_service = EmailService()
    email_service.send_resolution(
        resolution=resolution_text,
        row={
            "id": row.id,
            "error_code": row.error_code,
            "error_message": row.error_message,
            "error_description": row.error_description,
            "request_payload": row.request_payload,
        },
    )

    _run_if_coroutine(
        repository.markResolved(
            id=row.id,
            resolutionText=resolution_text,
            rawResponse=_serialize_llm_response(result),
            emailSent=True,
            emailSentAt=datetime.now(timezone.utc).isoformat(),
        )
    )


def _serialize_llm_response(response):
    if response is None:
        return None
    if isinstance(response, str):
        return response
    for method in ("json", "to_json", "to_dict", "serialize"):
        if hasattr(response, method):
            try:
                data = getattr(response, method)()
                if isinstance(data, str):
                    return data
                return json.dumps(data, default=str)
            except Exception:
                pass
    return json.dumps(response, default=str)
