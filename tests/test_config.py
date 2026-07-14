"""Unit tests for Configuration loading and models."""

import json
import os
import tempfile
from app.config import ConfigurationLoader, ServiceConfiguration


def test_default_config_loading():
    """Verify loading config when file does not exist yields valid default structure."""
    config = ConfigurationLoader.load("non_existent_config.json")
    assert isinstance(config, ServiceConfiguration)
    assert config.app.service_name == "Nextora Print Service"
    assert config.app.service_port == 8989
    assert config.app.localhost_only is True
    assert config.logging.level == "INFO"


def test_custom_config_file_loading():
    """Verify custom values in config.json are correctly parsed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = os.path.join(tmpdir, "custom_config.json")
        data = {
            "app": {
                "service_name": "Nextora Print Service Custom",
                "service_port": 9090,
                "host": "127.0.0.1",
                "localhost_only": True,
                "start_with_windows": False,
            },
            "logging": {
                "level": "DEBUG",
                "log_dir": "custom_logs",
            },
        }
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

        config = ConfigurationLoader.load(cfg_path)
        assert config.app.service_name == "Nextora Print Service Custom"
        assert config.app.service_port == 9090
        assert config.logging.level == "DEBUG"
