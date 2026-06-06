import sys
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QStatusBar, QMessageBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QIcon  # CAMBIO: Importar QIcon

from core.config_loader import ConfigLoader, ConfigError
from core.database import Database
from core.logger import AppLogger


class MainWindow(QMainWindow):
    """Ventana principal de la aplicacion Sala Plena."""

    def __init__(self, config_path: str = "config/config.yaml"):
        super().__init__()

        self.config = ConfigLoader(config_path)

        AppLogger.setup(
            log_path=self.config.log_path,
            level=self.config.log_level,
            max_mb=self.config.get('logging', 'max_file_size_mb', 10),
            backups=self.config.get('logging', 'max_backup_files', 5),
            console=True
        )
        self.logger = AppLogger.get()
        self.logger.info("Aplicacion iniciada")

        self.db = Database(self.config.db_path)
        self.logger.info(f"Base de datos inicializada: {self.config.db_path}")

        self.setWindowTitle(self.config.get('ui', 'window_title', 'Sala Plena - TED Potosi'))
        self.setMinimumSize(1200, 800)

        # CAMBIO: Aplicar icono a la ventana
        self._cargar_icono()

        self._init_ui()
        self._init_status_bar()

    def _cargar_icono(self):
        """Carga el icono de la aplicacion desde assets/ o desde el ejecutable."""
        posibles_rutas = []

        # 1. Desarrollo: src/gui/main_window.py -> ../../assets/icon.ico
        dev_path = Path(__file__).parent.parent.parent / "assets" / "icon.ico"
        posibles_rutas.append(dev_path)

        # 2. PyInstaller: carpeta temporal _MEIPASS
        if hasattr(sys, '_MEIPASS'):
            posibles_rutas.append(Path(sys._MEIPASS) / "assets" / "icon.ico")

        # 3. Ejecutable: mismo directorio que el .exe
        exe_path = Path(sys.executable).parent / "assets" / "icon.ico"
        posibles_rutas.append(exe_path)

        icono_cargado = False
        for ruta in posibles_rutas:
            if ruta.exists():
                icono = QIcon(str(ruta))
                # Aplicar a la ventana
                self.setWindowIcon(icono)
                # Aplicar a la aplicacion (taskbar)
                app = QApplication.instance()
                if app:
                    app.setWindowIcon(icono)
                self.logger.info(f"Icono cargado: {ruta}")
                icono_cargado = True
                break

        if not icono_cargado:
            self.logger.warning("No se encontro icono en assets/icon.ico")

    def _init_ui(self):
        # ... resto del codigo sin cambios ...
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 10, 15, 10)

        # Encabezado institucional reducido - solo titulo principal
        header = QLabel("SISTEMA DE SINCRONIZACION CON NUBE PRIVADA SALA PLENA")
        header.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("color: #1a5276; padding: 5px;")
        layout.addWidget(header)

        # Pestañas
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: 2px solid #1a5276; border-radius: 5px; }
            QTabBar::tab {
                background: #d4e6f1;
                padding: 12px 25px;
                margin: 2px;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
                font-weight: bold;
            }
            QTabBar::tab:selected { background: #1a5276; color: white; }
        """)

        from gui.session_form import SessionForm
        from gui.dashboard import DashboardPanel
        from gui.notification_panel import NotificationPanel

        self.session_form = SessionForm(self.config, self.db, self.logger)
        self.tabs.addTab(self.session_form, "Nueva Sesion")

        self.dashboard = DashboardPanel(self.config, self.db, self.logger)
        self.tabs.addTab(self.dashboard, "Dashboard")

        self.notifications = NotificationPanel(self.config, self.db, self.logger)
        self.tabs.addTab(self.notifications, "Notificaciones")

        layout.addWidget(self.tabs)

        # Boton ayuda
        help_layout = QHBoxLayout()
        help_layout.addStretch()

        btn_help = QPushButton("Manual de Usuario")
        btn_help.setStyleSheet("""
            QPushButton {
                background-color: #5dade2;
                color: white;
                padding: 6px 16px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #3498db; }
        """)
        btn_help.clicked.connect(self._show_help)
        help_layout.addWidget(btn_help)

        layout.addLayout(help_layout)

    def _init_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Sistema operativo - Listo")

        # Indicador de conexion Nextcloud
        self.lbl_nc_status = QLabel("Nextcloud: Verificando...")
        self.lbl_nc_status.setStyleSheet("padding: 2px 8px; border-radius: 3px; color: #5d6d7e;")
        self.status_bar.addPermanentWidget(self.lbl_nc_status)

        version_label = QLabel("v1.0.0")
        self.status_bar.addPermanentWidget(version_label)

        # Verificar conexion al iniciar (en segundo plano)
        self._verificar_conexion_nextcloud()

    def _verificar_conexion_nextcloud(self):
        """Verifica la conexion con Nextcloud al inicio de la aplicacion."""
        from core.nextcloud_client import NextcloudClient, NextcloudError

        url = self.config.nextcloud_url
        username = self.config.nextcloud_username
        password = self.config.nextcloud_password
        user_id = self.config.nextcloud_user_id

        # Validar configuracion
        if not url or not username or not password:
            self.lbl_nc_status.setText("Nextcloud: No configurado")
            self.lbl_nc_status.setStyleSheet(
                "padding: 2px 8px; border-radius: 3px; background-color: #f5b7b1; color: #c0392b; font-weight: bold;"
            )
            self.status_bar.showMessage(
                "ADVERTENCIA: Configure Nextcloud en config.yaml (url, username, password, user_id)", 10000
            )
            return

        if not user_id:
            self.lbl_nc_status.setText("Nextcloud: Falta user_id")
            self.lbl_nc_status.setStyleSheet(
                "padding: 2px 8px; border-radius: 3px; background-color: #f9e79f; color: #7d6608; font-weight: bold;"
            )
            self.status_bar.showMessage(
                "ADVERTENCIA: Agregue user_id en config.yaml (sacar de Configuraciones > WebDAV en Nextcloud)", 10000
            )
            return

        try:
            nc = NextcloudClient(
                url, username, password, user_id,
                self.config.get('nextcloud', 'verify_ssl', True)
            )

            ok, msg = nc.test_connection()

            if ok:
                if "cuota no disponible" in msg.lower():
                    # Conectado pero sin datos de cuota (amarillo)
                    self.lbl_nc_status.setText("Nextcloud: Conectado (sin cuota)")
                    self.lbl_nc_status.setStyleSheet(
                        "padding: 2px 8px; border-radius: 3px; background-color: #f9e79f; color: #7d6608; font-weight: bold;"
                    )
                else:
                    # Conectado con cuota (verde)
                    self.lbl_nc_status.setText("Nextcloud: Conectado")
                    self.lbl_nc_status.setStyleSheet(
                        "padding: 2px 8px; border-radius: 3px; background-color: #abebc6; color: #1e8449; font-weight: bold;"
                    )
                self.status_bar.showMessage(msg, 5000)
            else:
                self.lbl_nc_status.setText("Nextcloud: Error")
                self.lbl_nc_status.setStyleSheet(
                    "padding: 2px 8px; border-radius: 3px; background-color: #f5b7b1; color: #c0392b; font-weight: bold;"
                )
                self.status_bar.showMessage(f"Error: {msg}", 15000)
                self.logger.error(f"Error conexion Nextcloud: {msg}")

        except Exception as e:
            self.lbl_nc_status.setText("Nextcloud: Error")
            self.lbl_nc_status.setStyleSheet(
                "padding: 2px 8px; border-radius: 3px; background-color: #f5b7b1; color: #c0392b; font-weight: bold;"
            )
            self.status_bar.showMessage(f"Error inesperado: {e}", 10000)
            self.logger.error(f"Error inesperado verificando Nextcloud: {e}")

    def _show_help(self):
        QMessageBox.information(
            self,
            "Manual de Usuario",
            "Sala Plena App - TED Potosi\n\n"
            "FLUJO BASICO:\n"
            "1. Nueva Sesion: Seleccione fecha, titulo y PDFs\n"
            "2. Haga clic en ENVIAR\n"
            "3. Siga las instrucciones de notificacion\n\n"
            "DASHBOARD:\n"
            "- Monitoree sesiones activas y espacio en Nextcloud\n"
            "- Ejecute rotacion manual si es necesario\n\n"
            "NOTIFICACIONES:\n"
            "- WhatsApp Web: mensaje se copia al portapapeles\n"
            "- Use 'Volver a Copiar' si pierde el portapapeles\n\n"
            "CONFIGURACION:\n"
            "Todos los parametros en config/config.yaml\n\n"
            "(c) 2026 Dante Ibañez Martinez - TED Potosi"
        )

    def closeEvent(self, event):
        self.logger.info("Aplicacion cerrada por el usuario")
        event.accept()