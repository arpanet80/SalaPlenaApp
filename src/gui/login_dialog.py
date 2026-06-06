import sys
from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QIcon


class LoginDialog(QDialog):
    """Dialogo de autenticacion previo al inicio de la aplicacion."""

    USUARIO_VALIDO = "admin"
    CONTRASENA_VALIDA = "Admin2026"

    def __init__(self, parent=None, icon_path: str = None):
        super().__init__(parent)

        self.setWindowTitle("Sala Plena - Autenticacion")
        # Tamaño exacto, no redimensionable
        self.setFixedSize(480, 420)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.CustomizeWindowHint |
            Qt.WindowType.WindowTitleHint |
            Qt.WindowType.WindowCloseButtonHint
        )

        if icon_path and Path(icon_path).exists():
            self.setWindowIcon(QIcon(icon_path))

        self._intentos = 0
        self._max_intentos = 3
        self.autenticado = False

        self._init_ui()

    def _init_ui(self):
        # Layout principal con margenes controlados
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        layout.setContentsMargins(40, 25, 40, 20)

        # === TITULO (1 linea, altura fija) ===
        titulo = QLabel("SISTEMA SALA PLENA")
        titulo.setFixedHeight(40)
        titulo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo.setStyleSheet("color: #1a5276;")
        layout.addWidget(titulo)

        # === SUBTITULO (altura fija) ===
        subtitulo = QLabel("Tribunal Electoral Departamental de Potosi")
        subtitulo.setFixedHeight(22)
        subtitulo.setFont(QFont("Segoe UI", 10))
        subtitulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitulo.setStyleSheet("color: #5d6d7e;")
        layout.addWidget(subtitulo)

        # === SEPARADOR (altura fija) ===
        linea = QFrame()
        linea.setFixedHeight(2)
        linea.setFrameShape(QFrame.Shape.HLine)
        linea.setStyleSheet("background-color: #bdc3c7; border: none;")
        layout.addWidget(linea)

        # Espacio fijo
        layout.addSpacing(25)

        # === CAMPO USUARIO ===
        lbl_usuario = QLabel("Usuario")
        lbl_usuario.setFixedHeight(20)
        lbl_usuario.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        lbl_usuario.setStyleSheet("color: #2c3e50;")
        layout.addWidget(lbl_usuario)

        self.txt_usuario = QLineEdit()
        self.txt_usuario.setFixedHeight(38)
        self.txt_usuario.setFont(QFont("Segoe UI", 11))
        self.txt_usuario.setPlaceholderText("")
        self.txt_usuario.setStyleSheet(
            "QLineEdit { "
            "  padding: 8px 12px; "
            "  border: 2px solid #bdc3c7; "
            "  border-radius: 6px; "
            "  font-size: 12px; "
            "  background-color: white; "
            "} "
            "QLineEdit:focus { border: 2px solid #1a5276; }"
        )
        layout.addWidget(self.txt_usuario)

        layout.addSpacing(15)

        # === CAMPO CONTRASENA ===
        lbl_contrasena = QLabel("Contrasena")
        lbl_contrasena.setFixedHeight(20)
        lbl_contrasena.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        lbl_contrasena.setStyleSheet("color: #2c3e50;")
        layout.addWidget(lbl_contrasena)

        self.txt_contrasena = QLineEdit()
        self.txt_contrasena.setFixedHeight(38)
        self.txt_contrasena.setFont(QFont("Segoe UI", 11))
        self.txt_contrasena.setPlaceholderText("Ingrese su contrasena")
        self.txt_contrasena.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_contrasena.setStyleSheet(
            "QLineEdit { "
            "  padding: 8px 12px; "
            "  border: 2px solid #bdc3c7; "
            "  border-radius: 6px; "
            "  font-size: 12px; "
            "  background-color: white; "
            "} "
            "QLineEdit:focus { border: 2px solid #1a5276; } "
            "QLineEdit[error='true'] { "
            "  border: 2px solid #c0392b; "
            "  background-color: #fdedec; "
            "}"
        )
        self.txt_contrasena.returnPressed.connect(self._iniciar_sesion)
        layout.addWidget(self.txt_contrasena)

        layout.addSpacing(20)

        # === BOTON INGRESAR ===
        self.btn_ingresar = QPushButton("INGRESAR")
        self.btn_ingresar.setFixedHeight(45)
        self.btn_ingresar.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        self.btn_ingresar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ingresar.setStyleSheet(
            "QPushButton { "
            "  background-color: #1a5276; "
            "  color: white; "
            "  border-radius: 6px; "
            "  font-weight: bold; "
            "  font-size: 12px; "
            "} "
            "QPushButton:hover { background-color: #2874a6; } "
            "QPushButton:pressed { background-color: #154360; }"
        )
        self.btn_ingresar.clicked.connect(self._iniciar_sesion)
        layout.addWidget(self.btn_ingresar)

        # === MENSAJE ERROR (altura fija, invisible inicialmente) ===
        self.lbl_intentos = QLabel("")
        self.lbl_intentos.setFixedHeight(35)
        self.lbl_intentos.setFont(QFont("Segoe UI", 9))
        self.lbl_intentos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_intentos.setStyleSheet("color: #c0392b; padding: 5px;")
        self.lbl_intentos.setWordWrap(True)
        layout.addWidget(self.lbl_intentos)

        # === VERSION (al fondo, empujado por stretch) ===
        layout.addStretch()

        version = QLabel("v1.0.0")
        version.setFixedHeight(18)
        version.setFont(QFont("Segoe UI", 9))
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet("color: #95a5a6;")
        layout.addWidget(version)

        # Foco inicial
        self.txt_usuario.setFocus()

    def _iniciar_sesion(self):
        """Valida credenciales y cierra el dialogo si son correctas."""
        usuario = self.txt_usuario.text().strip()
        contrasena = self.txt_contrasena.text()

        if not usuario or not contrasena:
            self._mostrar_error("Ingrese usuario y contrasena.")
            return

        if usuario == self.USUARIO_VALIDO and contrasena == self.CONTRASENA_VALIDA:
            self.autenticado = True
            self.accept()
        else:
            self._intentos += 1
            restantes = self._max_intentos - self._intentos

            if self._intentos >= self._max_intentos:
                QMessageBox.critical(
                    self,
                    "Acceso Denegado",
                    f"Ha excedido los {self._max_intentos} intentos permitidos.\n"
                    "La aplicacion se cerrara."
                )
                self.reject()
            else:
                self._mostrar_error(
                    f"Credenciales incorrectas. Intentos restantes: {restantes}"
                )
                self.txt_contrasena.clear()
                self.txt_contrasena.setFocus()

    def _mostrar_error(self, mensaje: str):
        """Muestra mensaje de error y resalta campo de contrasena."""
        self.lbl_intentos.setText(mensaje)
        self.txt_contrasena.setStyleSheet(
            "QLineEdit { "
            "  padding: 8px 12px; "
            "  border: 2px solid #c0392b; "
            "  border-radius: 6px; "
            "  font-size: 12px; "
            "  background-color: #fdedec; "
            "} "
            "QLineEdit:focus { border: 2px solid #c0392b; }"
        )

    def closeEvent(self, event):
        """Si cierra el dialogo sin autenticar, rechazar."""
        if not self.autenticado:
            self.reject()
        event.accept()