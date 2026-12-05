import sys
from pathlib import Path
from dataclasses import replace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest
from fastapi.testclient import TestClient
from voxguard import api
from voxguard import db, llm
from voxguard.config import settings
from voxguard.db import init_db


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_settings = replace(settings, database_path=str(tmp_path / "test.db"), api_key="test-secret", llm_api_key="")
    monkeypatch.setattr(api, "settings", test_settings)
    monkeypatch.setattr(db, "settings", test_settings)
    monkeypatch.setattr(llm, "settings", test_settings)
    init_db()
    with TestClient(api.app) as test_client:
        yield test_client


@pytest.fixture()
def auth():
    return {"X-API-Key": "test-secret"}
