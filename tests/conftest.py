from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "aegis-test.db"
    monkeypatch.setenv("AEGIS_DB_PATH", str(db_file))
    monkeypatch.delenv("AEGIS_LLM_API_KEY", raising=False)
    from backend.app import create_app

    app = create_app(str(db_file))
    app.state.runtime.tick_interval_s = 0.01
    with TestClient(app) as test_client:
        yield test_client
