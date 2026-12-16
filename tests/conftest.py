import re
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from app import create_app  # noqa: E402

HARI_INI = date(2026, 12, 18)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv("PIN_PANITIA", raising=False)
    monkeypatch.delenv("PIN_PETUGAS", raising=False)
    return create_app(tmp_path, hari_ini=lambda: HARI_INI)


@pytest.fixture
def sistem(app):
    return app.sistem


@pytest.fixture
def token(sistem):
    return sistem.terbitkan("Budi Santoso", "Konser Kampus", "Reguler", HARI_INI.isoformat())[1]


class Peramban:
    """Klien uji yang menyertakan token CSRF seperti browser."""

    def __init__(self, app):
        self.c = app.test_client()
        self.csrf = re.search(r'name="csrf" content="([^"]+)"', self.c.get("/").text)[1]

    def get(self, url):
        return self.c.get(url)

    def post(self, url, **isian):
        return self.c.post(url, data={**isian, "csrf": self.csrf})

    def api(self, url, data=None):
        return self.c.post(url, json=data or {}, headers={"X-CSRF-Token": self.csrf})


@pytest.fixture
def peramban(app):
    return Peramban(app)
