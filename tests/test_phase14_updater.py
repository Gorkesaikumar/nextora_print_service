import pytest
import os
import time
from pathlib import Path

from app.updater.version_manager import VersionManager
from app.updater.package_verifier import PackageVerifier
from app.updater.rollback_manager import RollbackManager
from app.updater.download_manager import DownloadManager


def test_version_manager_comparison():
    vm = VersionManager("1.0.0")
    assert vm.current_version == "1.0.0"
    
    # Test normalization
    assert vm._normalize("v1.0.1") == "1.0.1"
    assert vm._normalize(" V2.0 ") == "2.0"
    
    # Test update availability
    assert vm.is_update_available("1.0.1") is True
    assert vm.is_update_available("2.0.0") is True
    assert vm.is_update_available("1.0.0") is False
    assert vm.is_update_available("0.9.9") is False
    
    # Handle missing minor/patch
    assert vm.is_update_available("1.1") is True


def test_package_verifier(tmp_path):
    pv = PackageVerifier()
    
    test_file = tmp_path / "update.zip"
    test_file.write_bytes(b"test_content_123")
    
    # sha256 of 'test_content_123'
    import hashlib
    h = hashlib.sha256(b"test_content_123").hexdigest()
    
    assert pv.verify_checksum(test_file, h) is True
    assert pv.verify_checksum(test_file, "wrong_hash") is False
    assert pv.verify_checksum(tmp_path / "nonexistent.zip", h) is False
    
    # Signature testing (stub)
    assert pv.verify_signature(test_file, "valid_base64_sig") is True
    assert pv.verify_signature(test_file, "") is False
    assert pv.verify_signature(test_file, "INVALID") is False


def test_rollback_manager_create_and_restore(tmp_path):
    # Setup mock data dir
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    
    db_file = data_dir / "nextora.db"
    config_file = data_dir / "config.json"
    db_file.write_text("fake db content")
    config_file.write_text("fake config content")
    
    rm = RollbackManager(data_dir)
    assert rm.create_backup() is True
    
    # Verify backup exists
    assert (rm.backup_dir / "nextora.db").exists()
    assert (rm.backup_dir / "config.json").exists()
    
    # Modify original
    db_file.write_text("MODIFIED")
    
    # Restore
    assert rm.restore_backup() is True
    assert db_file.read_text() == "fake db content"


def test_download_manager_stub(tmp_path, monkeypatch):
    dm = DownloadManager(tmp_path)
    
    # Mock urllib.request.urlopen to simulate a local file download
    import urllib.request
    from io import BytesIO
    
    class MockResponse:
        def __init__(self, data, status):
            self.data = data
            self.status = status
            self.headers = {"Content-Length": str(len(data))}
            self.stream = BytesIO(data)
            
        def read(self, size=-1):
            return self.stream.read(size)
            
        def __enter__(self):
            return self
            
        def __exit__(self, *args):
            pass

    def mock_urlopen(req, timeout=None):
        return MockResponse(b"downloaded_bytes", 200)

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)
    
    res = dm.download_file("http://fake.url/file.zip", "test_out.zip")
    assert res is not None
    assert res.exists()
    assert res.read_bytes() == b"downloaded_bytes"
