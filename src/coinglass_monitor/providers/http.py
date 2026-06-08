from __future__ import annotations

import json
import logging
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


logger = logging.getLogger(__name__)


def get_json(
    url: str,
    params: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
    *,
    opener=urlopen,
    retries: int = 3,
    retry_delay: float = 0.5,
) -> dict[str, object]:
    full_url = url
    if params:
        full_url = f"{url}?{urlencode(params)}"
    request = Request(full_url, headers=headers or {})
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with opener(request, timeout=15) as response:
                payload = response.read().decode("utf-8")
            return json.loads(payload)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            logger.warning("HTTP request failed on attempt %s/%s for %s: %s", attempt, retries, full_url, exc)
            if attempt == retries:
                break
            if retry_delay:
                time.sleep(retry_delay)
    assert last_error is not None
    raise last_error
