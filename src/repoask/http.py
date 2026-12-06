from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

JSON = dict[str, Any]


class HTTPError(RuntimeError):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}: {body[:500]}")
        self.status = status


def post_json(
    url: str,
    payload: JSON,
    headers: dict[str, str],
    timeout: float = 60.0,
    retries: int = 3,
) -> JSON:
    data = json.dumps(payload).encode()
    attempt = 0
    while True:
        request = urllib.request.Request(
            url, data=data, headers={"content-type": "application/json", **headers}, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result: JSON = json.loads(response.read())
                return result
        except urllib.error.HTTPError as error:
            body = error.read().decode(errors="replace")
            retryable = error.code in {429, 500, 502, 503, 529}
            if not retryable or attempt >= retries:
                raise HTTPError(error.code, body) from error
        except urllib.error.URLError:
            if attempt >= retries:
                raise
        attempt += 1
        time.sleep(min(2**attempt, 20))
