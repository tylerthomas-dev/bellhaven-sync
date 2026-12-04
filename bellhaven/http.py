"""Tiny HTTP helper on top of urllib (no third-party dependencies).

Retries only safe/idempotent requests (GET, PATCH) on network errors, 429 and 5xx.
POST is never retried automatically, so a lost response can't create a record twice.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "bellhaven-sync/1.0 (+ownership reconciliation)"
RETRYABLE_METHODS = {"GET", "HEAD", "PATCH", "PUT"}


class HTTPError(Exception):
    def __init__(self, status: int, url: str, body: str):
        self.status = status
        self.url = url
        self.body = body
        super().__init__(f"HTTP {status} for {url}: {body[:300]}")


def build_url(url: str, params: dict[str, Any] | None = None) -> str:
    if not params:
        return url
    clean = {k: v for k, v in params.items() if v is not None and v != ""}
    if not clean:
        return url
    sep = "&" if "?" in url else "?"
    return url + sep + urllib.parse.urlencode(clean)


def request(
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: Any = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
    retries: int = 2,
) -> tuple[int, str]:
    """Return (status, text). Raises HTTPError for 4xx/5xx after retries."""
    method = method.upper()
    full_url = build_url(url, params)
    data = None
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9, */*;q=0.5"}
    if headers:
        hdrs.update(headers)
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"

    attempts = 1 + (retries if method in RETRYABLE_METHODS else 0)
    last_error: Exception | None = None
    for attempt in range(attempts):
        req = urllib.request.Request(full_url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            last_error = HTTPError(exc.code, full_url, body)
            if exc.code not in (429, 500, 502, 503, 504):
                raise last_error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_error = exc
        if attempt < attempts - 1:
            time.sleep(0.5 * (2 ** attempt))
    assert last_error is not None
    raise last_error


def get_text(url: str, **kwargs: Any) -> str:
    return request("GET", url, **kwargs)[1]
