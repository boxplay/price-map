from urllib.error import URLError

from coinglass_monitor.providers.http import get_json


class FakeResponse:
    def __init__(self, payload: bytes):
        self.payload = payload

    def read(self) -> bytes:
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_get_json_retries_and_succeeds():
    attempts = {"count": 0}

    def fake_opener(request, timeout=15):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise URLError("temporary")
        return FakeResponse(b'{"ok": true}')

    payload = get_json("https://example.com", opener=fake_opener, retries=3, retry_delay=0.0)
    assert payload["ok"] is True
    assert attempts["count"] == 3
