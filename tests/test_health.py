"""Phase 0 exit check: /health works without corpus or API key."""

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_health_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
