import pytest
import os
import tempfile
from pathlib import Path

from core.config_loader import ConfigLoader, ConfigError

class TestConfigLoader:
    def test_load_valid_config(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write("""
nextcloud:
  url: "https://test.com"
  username: "test"
  password: "pass"
backup:
  enabled: true
  network_path: "\\\\test\\share"
sharing:
  password_length: 12
  link_expiry_days: 10
email:
  enabled: true
  smtp_host: "mail.test.com"
  smtp_port: 587
  smtp_user: "test@test.com"
  smtp_password: ""
  use_tls: true
  recipients:
    - "a@test.com"
whatsapp:
  enabled: true
  web_url: "https://web.whatsapp.com"
rotation:
  enabled: true
  free_space_threshold_percent: 20
  sessions_to_remove: 5
database:
  path: "data/test.db"
ui:
  default_session_title: "Test"
paths:
  nextcloud_sync_folder: "C:\\Test"
logging:
  level: "DEBUG"
""")
            temp_path = f.name

        try:
            loader = ConfigLoader(temp_path)
            assert loader.nextcloud_url == "https://test.com"
            assert loader.nextcloud_username == "test"
            assert loader.backup_path == "\\\\test\\share"
        finally:
            os.unlink(temp_path)

    def test_missing_file(self):
        with pytest.raises(ConfigError):
            ConfigLoader("no_existe.yaml")

    def test_missing_section(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write("nextcloud:\n  url: test")
            temp_path = f.name

        try:
            with pytest.raises(ConfigError):
                ConfigLoader(temp_path)
        finally:
            os.unlink(temp_path)
