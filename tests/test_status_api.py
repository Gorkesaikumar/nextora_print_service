"""Unit tests for runtime Status endpoint."""

from app import create_app
from app.utils.compat import TestClient


def test_status_endpoint():
    """Verify GET /status returns application status details."""
    app = create_app("config.json")
    client = TestClient(app)

    response = client.get("/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("running", "degraded")
    assert data["database_connected"] is True
    assert "uptime_seconds" in data
    assert data["service_name"] == "Nextora Print Service"
