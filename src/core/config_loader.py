import os
import yaml
from pathlib import Path
from typing import Any, Dict, Optional


class ConfigError(Exception):
    """Error en carga o validacion de configuracion."""
    pass


class ConfigLoader:
    """Carga y valida la configuracion desde config.yaml."""

    _instance = None
    _config: Dict[str, Any] = {}

    def __new__(cls, config_path: Optional[str] = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config_path: Optional[str] = None):
        if not self._config and config_path:
            self.load(config_path)

    def load(self, config_path: str) -> Dict[str, Any]:
        """Carga el archivo YAML de configuracion."""
        path = Path(config_path)
        if not path.exists():
            raise ConfigError(f"Archivo de configuracion no encontrado: {config_path}")

        try:
            with open(path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigError(f"Error al parsear config.yaml: {e}")

        self._validate()
        return self._config

    def _validate(self):
        """Valida que existan las secciones criticas."""
        required_sections = ['nextcloud', 'backup', 'sharing', 'email', 'whatsapp', 'rotation', 'database', 'ui', 'paths', 'logging']
        for section in required_sections:
            if section not in self._config:
                raise ConfigError(f"Seccion requerida faltante en config.yaml: '{section}'")

        if not self._config['email'].get('recipients'):
            raise ConfigError("Debe configurar al menos un recipient en email.recipients")

    def get(self, section: str, key: str, default: Any = None) -> Any:
        """Obtiene un valor de configuracion de forma segura."""
        section_data = self._config.get(section)
        if section_data is None or not isinstance(section_data, dict):
            return default
        return section_data.get(key, default)

    def get_section(self, section: str) -> Dict[str, Any]:
        """Obtiene una seccion completa de forma segura."""
        section_data = self._config.get(section)
        if section_data is None or not isinstance(section_data, dict):
            return {}
        return section_data

    @property
    def config(self) -> Dict[str, Any]:
        """Retorna toda la configuracion cargada."""
        return self._config

    @property
    def nextcloud_url(self) -> str:
        return self.get('nextcloud', 'url', '').rstrip('/')

    @property
    def nextcloud_username(self) -> str:
        return self.get('nextcloud', 'username', '')

    @property
    def nextcloud_password(self) -> str:
        return self.get('nextcloud', 'password', '')

    @property
    def nextcloud_user_id(self) -> str:
        """ID interno de Nextcloud para WebDAV (puede ser diferente al username)."""
        return self.get('nextcloud', 'user_id', '') or self.nextcloud_username

    @property
    def backup_path(self) -> str:
        return self.get('backup', 'network_path', '')

    @property
    def db_path(self) -> str:
        path = self.get('database', 'path', 'data/salaplena.db')
        if not os.path.isabs(path):
            # En produccion: relativo a la carpeta del ejecutable
            base = self._get_base_dir()
            path = str(base / path)
        return path

    @property
    def nextcloud_sync_folder(self) -> str:
        return self.get('paths', 'nextcloud_sync_folder', '')

    @property
    def log_level(self) -> str:
        return self.get('logging', 'level', 'INFO')

    @property
    def log_path(self) -> str:
        path = self.get('paths', 'logs', 'logs')
        if not os.path.isabs(path):
            base = self._get_base_dir()
            path = str(base / path)
        return path

    def _get_base_dir(self) -> Path:
        """Retorna la carpeta base de la aplicacion."""
        import sys
        if hasattr(sys, '_MEIPASS'):
            return Path(sys.executable).parent
        return Path(__file__).parent.parent.parent