import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIX = Path(__file__).parent / "fixtures"


class Resp:
    def __init__(self, body: bytes = b"", status=200, ctype="text/html", js=None):
        self.status_code, self.headers, self._js = status, {"Content-Type": ctype}, js
        self.raw = type("R", (), {"read": lambda _s, n, decode_content=True: body[:n]})()

    def json(self):
        return self._js

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


@pytest.fixture
def web(monkeypatch):
    routes = {}

    def fake_get(url, **kw):
        for key, resp in routes.items():
            if key in url:
                return resp
        return Resp(b"", 404)
    monkeypatch.setattr(requests, "get", fake_get)
    return routes


