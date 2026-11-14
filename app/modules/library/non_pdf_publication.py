"""Verified extraction-object uploads and bounded anonymous-access checks.

Callers own publication locks, counters, cleanup and catalog commits.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Mapping

import requests

from app.runtime_config import config_integer
from app.s3_transfer import sequential_transfer_config
from app.task_runtime.logging import log_message


def ensure_extraction_object(
    s3: Any, *, source: Path, bucket: str, key: str, metadata: Mapping[str, str],
    content_type: str, label: str, cache_control: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Return the verified HEAD and whether this call uploaded the object."""
    identity = dict(bucket=bucket, key=key, source_md5=metadata["source-md5"],
                    extractor_version=metadata["extractor-version"])
    head = _matching_object(s3, **identity)
    uploaded = head is None
    if head is None:
        extra = {"ContentType": content_type, "Metadata": dict(metadata)}
        if cache_control is not None:
            extra["CacheControl"] = cache_control
        s3.upload_file(str(source), bucket, key, ExtraArgs=extra, Config=sequential_transfer_config())
        head = _matching_object(s3, **identity)
        if head is None:
            raise RuntimeError(f"{label} verification failed: {key}")
    return head, uploaded


def _matching_object(
    s3: Any,
    *,
    bucket: str,
    key: str,
    source_md5: str,
    extractor_version: str,
) -> dict[str, Any] | None:
    try:
        head = s3.head_object(Bucket=bucket, Key=key)
    except Exception as exc:  # noqa: BLE001
        response = getattr(exc, "response", {})
        code = (
            str(response.get("Error", {}).get("Code") or "")
            if isinstance(response, dict)
            else ""
        )
        if code in {"404", "NoSuchKey", "NotFound"}:
            return None
        raise
    metadata = head.get("Metadata") if isinstance(head.get("Metadata"), dict) else {}
    if (
        str(metadata.get("source-md5") or "").lower() != source_md5.lower()
        or str(metadata.get("extractor-version") or "") != extractor_version
        or int(head.get("ContentLength") or 0) <= 0
    ):
        return None
    return head


def require_public_object(url: str, *, label: str, key: str) -> None:
    """Verify anonymous access, allowing bounded retries for transient failures."""
    attempts = config_integer("non_pdf", "link_total_attempts", maximum=10)
    backoff = config_integer("non_pdf", "link_retry_backoff_seconds", maximum=60)
    timeout = (
        config_integer("non_pdf", "link_connect_timeout_seconds"),
        config_integer("non_pdf", "link_read_timeout_seconds"),
    )
    for attempt in range(1, attempts + 1):
        try:
            with requests.head(url, allow_redirects=True, timeout=timeout) as response:
                status = response.status_code
            if status == 200:
                return
            reason = f"HTTP {status}"
            # A newly uploaded object can briefly be unavailable anonymously.
            retryable = status in {403, 404, 408, 425, 429} or 500 <= status < 600
        except requests.RequestException as exc:
            # Exception messages can contain credential-bearing redirect URLs.
            reason = type(exc).__name__
            retryable = isinstance(exc, (requests.ConnectionError, requests.Timeout))
        if not retryable or attempt == attempts:
            raise RuntimeError(
                f"{label} is not publicly readable: {key}; "
                f"{reason} after {attempt} attempt(s)"
            )
        delay = min(backoff * 2 ** (attempt - 1), 60)
        log_message(
            f"Public access check retry key={key} attempt={attempt}/{attempts} "
            f"reason={reason} delay_seconds={delay}",
            level="WARNING",
        )
        time.sleep(delay)
