import sys
import os
from pathlib import Path

# ============================================
# RESOLVER RUTA BASE: siempre al lado del ejecutable/script
# ============================================

if getattr(sys, 'frozen', False):
    # PyInstaller: carpeta del .exe
    BASE_DIR = Path(sys.executable).parent
else:
    # Desarrollo: src/main.py -> ../../ (carpeta del proyecto)
    BASE_DIR = Path(__file__).parent.parent.parent

# Agregar src al path para imports
sys.path.insert(0, str(BASE_DIR / "src"))

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QIcon

from gui.login_dialog import LoginDialog
from gui.main_window import MainWindow
from core.config_loader import ConfigLoader, ConfigError
from core.logger import AppLogger
from core.nextcloud_client import NextcloudClient, NextcloudError


def set_app_id():
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TEDPotosi.SalaPlenaApp.v1")
    except Exception:
        pass


def main():
    set_app_id()

    app = QApplication(sys.argv)
    app.setApplicationName("SalaPlenaApp")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("TEDPotosi")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyle("Fusion")

    # Icono al lado del ejecutable
    icono_path = str(BASE_DIR / "assets" / "icon.ico")
    if Path(icono_path).exists():
        app.setWindowIcon(QIcon(icono_path))

    # Config al lado del ejecutable
    config_path = str(BASE_DIR / "config" / "config.yaml")

    try:
        config = ConfigLoader(config_path)
    except ConfigError as e:
        QMessageBox.critical(
            None,
            "Error de Configuracion",
            f"No se pudo cargar la configuracion:\n\n{e}\n\n"
            f"Ruta buscada: {config_path}\n"
            f"Base dir: {BASE_DIR}\n\n"
            f"Verifique que config.yaml exista en la carpeta de la aplicacion."
        )
        sys.exit(1)

    # Logger
    AppLogger.setup(
        log_path=str(BASE_DIR / "logs"),
        level=config.log_level,
        max_mb=config.get('logging', 'max_file_size_mb', 10),
        backups=config.get('logging', 'max_backup_files', 5),
        console=True
    )
    logger = AppLogger.get()

    # Verificar Nextcloud
    logger.info("Verificando conexion con Nextcloud...")
    url = config.nextcloud_url
    username = config.nextcloud_username
    password = config.nextcloud_password
    user_id = config.nextcloud_user_id

    if not all([url, username, password, user_id]):
        logger.error("Nextcloud no configurado")
        QMessageBox.critical(None, "Error", "Nextcloud no configurado en config.yaml")
        sys.exit(1)

    try:
        nc = NextcloudClient(url, username, password, user_id,
            config.get('nextcloud', 'verify_ssl', True))
        ok, msg = nc.test_connection()
        if not ok:
            raise Exception(msg)
        logger.info(f"Nextcloud OK: {msg}")
    except Exception as e:
        logger.error(f"Nextcloud fallo: {e}")
        QMessageBox.critical(None, "Error de Conexion", f"Nextcloud: {e}")
        sys.exit(1)

    # Login
    login = LoginDialog(icon_path=icono_path if Path(icono_path).exists() else "")
    if login.exec() != LoginDialog.DialogCode.Accepted or not login.autenticado:
        sys.exit(0)

    logger.info("Autenticacion exitosa.")

    # Ventana
    window = MainWindow(config_path)
    window.showMaximized()

    QTimer.singleShot(100, window.dashboard._cargar_datos)
    QTimer.singleShot(1000, window.dashboard.iniciar_actualizacion_automatica)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()