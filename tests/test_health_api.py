"""Unit tests for Health and Version inspection endpoints."""

from app import create_app
from app.utils.compat import TestClient


def test_health_endpoint():
    """Verify GET /health returns status ok."""
    app = create_app("config.json")
    client = TestClient(app)

    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "Nextora Print Service"
    assert "timestamp" in data


def test_version_endpoint():
    """Verify GET /version returns correct version metadata."""
    app = create_app("config.json")
    client = TestClient(app)

    response = client.get("/version")
    assert response.status_code == 200
    data = response.json()
    assert data["version"] == "1.0.0"
    assert data["service"] == "Nextora Print Service"
