import pytest
from unittest.mock import Mock
from app.updater.update_service import UpdateService, UpdateState
from app.updater.update_client import UpdateClient

def test_update_service_state_machine():
    class MockAppService:
        class Config:
            class App:
                service_port = 9100
            class Database:
                import pathlib
                path = pathlib.Path("fake/db.sqlite")
        config = Config()

    us = UpdateService(app_service=MockAppService())
    
    # Replace client with mock
    mock_client = Mock(spec=UpdateClient)
    us.client = mock_client
    
    # Test checking for updates (No update)
    mock_client.check_for_updates.return_value = {
        "latest_version": "1.0.0",
        "download_url": "http://fake/1.0.0.zip"
    }
    
    us.check_for_updates()
    assert us.state == UpdateState.IDLE
    
    # Test checking for updates (Update available)
    mock_client.check_for_updates.return_value = {
        "latest_version": "1.1.0",
        "download_url": "http://fake/1.1.0.zip",
        "checksum": "fake_hash",
        "signature": "fake_sig"
    }
    
    info = us.check_for_updates()
    assert info is not None
    assert us.state == UpdateState.UPDATE_AVAILABLE
    
    # Test install failure if not verified
    assert us.install_update() is False
    assert us.state == UpdateState.UPDATE_AVAILABLE
    assert "Not ready to install" in us._error_msg
