import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

client = TestClient(app)


@pytest.fixture
def production_with_key(monkeypatch: pytest.MonkeyPatch):
    """Simulate production with a configured service key."""

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SERVICE_API_KEY", "test-key")

    get_settings.cache_clear()

    yield "test-key"

    get_settings.cache_clear()


@pytest.mark.usefixtures("production_with_key")
def test_health_is_public() -> None:
    response = client.get("/health")
    assert response.status_code == 200


@pytest.mark.usefixtures("production_with_key")
def test_suggestions_without_key_is_rejected() -> None:
    response = client.post("/suggestions", json={})
    assert response.status_code == 401


@pytest.mark.usefixtures("production_with_key")
def test_suggestions_with_wrong_key_is_rejected() -> None:
    response = client.post("/suggestions", json={}, headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_suggestions_with_valid_key_passes_auth(production_with_key: str) -> None:
    response = client.post("/suggestions", json={}, headers={"X-API-Key": production_with_key})
    assert response.status_code == 422


def test_production_without_configured_key_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SERVICE_API_KEY", "")

    get_settings.cache_clear()

    response = client.post("/suggestions", json={})
    get_settings.cache_clear()

    assert response.status_code == 503
