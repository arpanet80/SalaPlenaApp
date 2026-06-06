import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QDateEdit,
    QPushButton, QListWidget, QListWidgetItem, QMessageBox, QFileDialog,
    QGroupBox, QProgressBar, QTextEdit, QFrame
)
from PyQt6.QtCore import Qt, QDate, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QDragEnterEvent, QDropEvent

from core.config_loader import ConfigLoader
from core.database import Database
from core.logger import AppLogger
from core.nextcloud_client import NextcloudClient, NextcloudError
from core.backup_manager import BackupManager
from core.email_sender import EmailSender
from core.whatsapp_helper import WhatsAppHelper
from utils.crypto_utils import generar_password_numerico_bolivia, generar_nombre_carpeta
from utils.validators import validar_carpeta_no_vacia, calcular_tamanio_pdfs, validar_espacio_suficiente


class WorkerThread(QThread):
    """Hilo de trabajo para ejecutar el flujo sin bloquear la GUI."""

    progress = pyqtSignal(int, str)
    finished_ok = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, config, db, logger, fecha, titulo, archivos, carpeta_local):
        super().__init__()
        self.config = config
        self.db = db
        self.logger = logger
        self.fecha = fecha
        self.titulo = titulo
        self.archivos = archivos
        self.carpeta_local = carpeta_local
        self.nombre_carpeta = generar_nombre_carpeta(fecha, titulo)

    def run(self):
        try:
            resultado = {}

            # FASE 2: Validaciones
            self.progress.emit(10, "FASE 2: Validando carpeta y espacio...")

            valido, msg = validar_carpeta_no_vacia(self.carpeta_local)
            if not valido:
                self.error.emit(f"Validacion fallida: {msg}")
                return

            nc = NextcloudClient(
                self.config.nextcloud_url,
                self.config.nextcloud_username,
                self.config.nextcloud_password,
                self.config.nextcloud_user_id,
                self.config.get('nextcloud', 'verify_ssl', True)
            )
            total, used, free = nc.get_user_quota()
            tamano_requerido, _ = calcular_tamanio_pdfs(self.carpeta_local)

            valido, msg = validar_espacio_suficiente(free, tamano_requerido)
            if not valido:
                self.error.emit(f"Espacio insuficiente: {msg}")
                return

            self.progress.emit(20, "Validaciones OK. Procediendo...")

            # FASE 3: Respaldo institucional
            self.progress.emit(30, "FASE 3: Respaldo institucional...")
            backup = BackupManager(
                self.config.backup_path,
                self.config.get('backup', 'verify_checksum', True)
            )
            backup_ok, backup_msg = backup.respaldar_sesion(self.carpeta_local, self.nombre_carpeta)
            resultado['backup_ok'] = backup_ok
            resultado['backup_msg'] = backup_msg
            self.progress.emit(35, f"Respaldo: {backup_msg}")

            # FASE 4: Publicacion en Nextcloud
            self.progress.emit(40, "FASE 4: Publicando en Nextcloud...")

            base_path = self.config.get('nextcloud', 'base_path', 'SalaPlena')
            ruta_remota = f"{base_path}/{self.nombre_carpeta}"

            nc.create_folder(ruta_remota)

            archivos_subidos = 0
            documentos_info = []
            for path in self.archivos:
                nombre = os.path.basename(path)
                ruta_local = os.path.join(self.carpeta_local, nombre)
                ruta_nc = f"{ruta_remota}/{nombre}"

                nc.upload_file(ruta_local, ruta_nc)
                archivos_subidos += 1

                tamano = os.path.getsize(ruta_local)
                documentos_info.append({
                    'nombre': nombre,
                    'tamano': tamano,
                    'ruta_local': ruta_local,
                    'ruta_remota': ruta_nc
                })

                self.progress.emit(
                    40 + int(20 * archivos_subidos / len(self.archivos)),
                    f"Subiendo {nombre}..."
                )

            # CAMBIO: Generar contraseña numérica tipo teléfono boliviano (591XXXXXXXX)
            # WhatsApp la detecta como número de teléfono clickeable/copiable
            password = generar_password_numerico_bolivia(digitos=8)

            fecha_sesion = datetime.strptime(self.fecha, '%Y-%m-%d')
            fecha_expiracion = fecha_sesion + timedelta(
                days=self.config.get('sharing', 'link_expiry_days', 10)
            )

            url_share, token = nc.create_share(
                ruta_remota, password,
                expiry_days=self.config.get('sharing', 'link_expiry_days', 10)
            )

            resultado['url'] = url_share
            resultado['password'] = password
            resultado['expiracion'] = fecha_expiracion.strftime('%Y-%m-%d')

            existe_previa = self.db.existe_sesion_fecha_titulo(self.fecha, self.titulo)
            resultado['version_reemplazada'] = existe_previa

            sesion_id = self.db.insertar_sesion(
                carpeta=self.nombre_carpeta,
                titulo=self.titulo,
                fecha_sesion=self.fecha,
                url=url_share,
                password=password,
                fecha_expiracion=fecha_expiracion.strftime('%Y-%m-%d'),
                respaldo_ok=backup_ok,
                version_reemplazada=existe_previa
            )
            resultado['sesion_id'] = sesion_id

            for doc in documentos_info:
                self.db.insertar_documento(
                    sesion_id=sesion_id,
                    nombre_archivo=doc['nombre'],
                    tamano_bytes=doc['tamano'],
                    ruta_local=doc['ruta_local'],
                    ruta_remota=doc['ruta_remota']
                )

            self.progress.emit(65, f"Publicado. URL: {url_share}")

            # FASE 5: Notificaciones
            self.progress.emit(70, "FASE 5: Enviando notificaciones...")

            # Inicializar estado de correo por defecto
            email_ok = False
            email_msg = "No enviado"

            email_config = self.config.get_section('email')
            if email_config.get('enabled', True):
                sender = EmailSender(
                    host=email_config.get('smtp_host', ''),
                    port=email_config.get('smtp_port', 587),
                    username=email_config.get('smtp_user', ''),
                    password=email_config.get('smtp_password', ''),
                    use_tls=email_config.get('use_tls', True),
                    from_name=email_config.get('from_name', '')
                )
                nombres_docs = [os.path.basename(p) for p in self.archivos]
                email_ok, email_msg = sender.enviar_notificacion_sesion(
                    destinatarios=email_config.get('recipients', []),
                    titulo=self.titulo,
                    fecha=self.fecha,
                    url=url_share,
                    password=password,
                    documentos=nombres_docs
                )
                resultado['email_ok'] = email_ok
                resultado['email_msg'] = email_msg
                self.progress.emit(80, f"Correo: {email_msg}")
            else:
                email_msg = "Correo deshabilitado en configuracion"

            # CAMBIO: Registrar estado de correo en la base de datos
            self.db.actualizar_estado_email(sesion_id, email_ok, email_msg)

            wa_config = self.config.get_section('whatsapp')
            if wa_config.get('enabled', True):
                wa = WhatsAppHelper(
                    web_url=wa_config.get('web_url', 'https://web.whatsapp.com'),
                    template=wa_config.get('message_template', '')
                )
                wa_result = wa.preparar_notificacion(self.titulo, self.fecha, url_share, password)
                resultado['whatsapp'] = wa_result
                self.progress.emit(90, "WhatsApp: mensaje copiado al portapapeles")

            self.progress.emit(100, "PROCESO COMPLETADO")
            self.finished_ok.emit(resultado)

        except Exception as e:
            self.logger.error(f"Error en WorkerThread: {e}")
            self.error.emit(str(e))


class SessionForm(QWidget):
    """Formulario principal para crear y enviar una nueva sesion de Sala Plena."""

    def __init__(self, config: ConfigLoader, db: Database, logger):
        super().__init__()
        self.config = config
        self.db = db
        self.logger = logger

        self.archivos_seleccionados: list[str] = []
        self.carpeta_sesion: str = ''
        self.worker: Optional[WorkerThread] = None

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(15, 10, 15, 10)

        # === GRUPO 1: DATOS DE LA SESION ===
        group_datos = QGroupBox('DATOS DE LA SESION')
        group_datos.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_datos.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 10px; padding-top: 10px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        datos_layout = QVBoxLayout(group_datos)

        fecha_layout = QHBoxLayout()
        fecha_layout.addWidget(QLabel('Fecha de la reunion:'))
        self.date_picker = QDateEdit()
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDate(QDate.currentDate())
        self.date_picker.setDisplayFormat('yyyy-MM-dd')
        self.date_picker.setMinimumWidth(150)
        fecha_layout.addWidget(self.date_picker)
        fecha_layout.addStretch()
        datos_layout.addLayout(fecha_layout)

        titulo_layout = QHBoxLayout()
        titulo_layout.addWidget(QLabel('Titulo de la reunion:'))
        self.txt_titulo = QLineEdit()
        self.txt_titulo.setPlaceholderText(self.config.get('ui', 'default_session_title', 'Sala Plena Ordinaria'))
        self.txt_titulo.setText(self.config.get('ui', 'default_session_title', 'Sala Plena Ordinaria'))
        titulo_layout.addWidget(self.txt_titulo)
        titulo_layout.addStretch()
        datos_layout.addLayout(titulo_layout)

        layout.addWidget(group_datos)

        # === GRUPO 2: ARCHIVOS PDF ===
        group_archivos = QGroupBox('DOCUMENTOS PDF')
        group_archivos.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_archivos.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 10px; padding-top: 10px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        archivos_layout = QVBoxLayout(group_archivos)

        # Botones de seleccion
        btn_layout = QHBoxLayout()
        btn_seleccionar = QPushButton('Seleccionar PDFs')
        btn_seleccionar.setStyleSheet(self._btn_style('#2874a6'))
        btn_seleccionar.clicked.connect(self._seleccionar_archivos)
        btn_layout.addWidget(btn_seleccionar)

        btn_limpiar = QPushButton('Limpiar lista')
        btn_limpiar.setStyleSheet(self._btn_style('#c0392b'))
        btn_limpiar.clicked.connect(self._limpiar_archivos)
        btn_layout.addWidget(btn_limpiar)
        btn_layout.addStretch()
        archivos_layout.addLayout(btn_layout)

        # Lista de archivos AMPLIADA
        self.lista_archivos = QListWidget()
        self.lista_archivos.setMinimumHeight(250)
        self.lista_archivos.setStyleSheet(
            'QListWidget { border: 1px solid #bdc3c7; border-radius: 5px; padding: 5px; }'
        )
        self.lista_archivos.setAcceptDrops(True)
        self.lista_archivos.dragEnterEvent = self._drag_enter_event
        self.lista_archivos.dropEvent = self._drop_event
        archivos_layout.addWidget(self.lista_archivos)

        layout.addWidget(group_archivos)

        # === GRUPO 3: ACCIONES ===
        acciones_layout = QHBoxLayout()

        self.btn_enviar = QPushButton('ENVIAR')
        self.btn_enviar.setFont(QFont('Segoe UI', 12, QFont.Weight.Bold))
        self.btn_enviar.setStyleSheet(self._btn_style_enviar())
        self.btn_enviar.setEnabled(False)
        self.btn_enviar.clicked.connect(self._iniciar_envio)
        acciones_layout.addWidget(self.btn_enviar)

        acciones_layout.addStretch()
        layout.addLayout(acciones_layout)

        # === GRUPO 4: PROGRESO Y LOG ===
        group_progreso = QGroupBox('PROGRESO')
        group_progreso.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_progreso.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 10px; padding-top: 10px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        progreso_layout = QVBoxLayout(group_progreso)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet(
            'QProgressBar { border: 2px solid #1a5276; border-radius: 5px; '
            'text-align: center; height: 25px; } '
            'QProgressBar::chunk { background-color: #5dade2; border-radius: 3px; }'
        )
        progreso_layout.addWidget(self.progress_bar)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumHeight(100)
        self.txt_log.setStyleSheet(
            'QTextEdit { background-color: #f8f9fa; border: 1px solid #bdc3c7; '
            'font-family: Consolas; font-size: 10px; }'
        )
        progreso_layout.addWidget(self.txt_log)

        layout.addWidget(group_progreso)

    def _btn_style(self, color: str) -> str:
        return (
            'QPushButton { background-color: ' + color + '; color: white; '
            'padding: 8px 16px; border-radius: 5px; font-weight: bold; } '
            'QPushButton:hover { background-color: ' + color + 'dd; }'
        )

    def _btn_style_enviar(self) -> str:
        return (
            'QPushButton { background-color: #1e8449; color: white; '
            'padding: 12px 40px; border-radius: 8px; font-weight: bold; } '
            'QPushButton:hover { background-color: #27ae60; } '
            'QPushButton:disabled { background-color: #95a5a6; }'
        )

    def _drag_enter_event(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def _drop_event(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith('.pdf'):
                self._agregar_archivo(path)
            else:
                self._log(f"Archivo ignorado (no es PDF): {os.path.basename(path)}")

    def _seleccionar_archivos(self):
        archivos, _ = QFileDialog.getOpenFileNames(
            self, 'Seleccionar documentos PDF', '', 'Archivos PDF (*.pdf)'
        )
        for path in archivos:
            self._agregar_archivo(path)

    def _agregar_archivo(self, path: str):
        if path not in self.archivos_seleccionados:
            self.archivos_seleccionados.append(path)
            item = QListWidgetItem(
                f'{os.path.basename(path)} ({self._format_size(os.path.getsize(path))})'
            )
            self.lista_archivos.addItem(item)
            self._actualizar_estado_boton()
            self._log(f"Archivo agregado: {os.path.basename(path)}")

    def _limpiar_archivos(self):
        self.archivos_seleccionados.clear()
        self.lista_archivos.clear()
        self._actualizar_estado_boton()
        self._log("Lista de archivos limpiada")

    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f'{size:.1f} {unit}'
            size /= 1024.0
        return f'{size:.1f} TB'

    def _actualizar_estado_boton(self):
        tiene_archivos = len(self.archivos_seleccionados) > 0
        tiene_titulo = bool(self.txt_titulo.text().strip())
        self.btn_enviar.setEnabled(tiene_archivos and tiene_titulo)

    def _log(self, mensaje: str):
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.txt_log.append(f"[{timestamp}] {mensaje}")
        self.logger.info(mensaje)

    def _limpiar_formulario(self):
        """Limpia el formulario para permitir un nuevo envio."""
        self.archivos_seleccionados.clear()
        self.lista_archivos.clear()
        self.txt_log.clear()
        self.progress_bar.setValue(0)
        self.carpeta_sesion = ''
        self.date_picker.setDate(QDate.currentDate())
        default_title = self.config.get('ui', 'default_session_title', 'Sala Plena Ordinaria')
        self.txt_titulo.setText(default_title)
        self._actualizar_estado_boton()
        self.worker = None

    def _iniciar_envio(self):
        fecha = self.date_picker.date().toString('yyyy-MM-dd')
        titulo = self.txt_titulo.text().strip()

        self._log("=== FASE 1: Preparando documentos ===")
        nombre_carpeta = generar_nombre_carpeta(fecha, titulo)
        base_sync = self.config.nextcloud_sync_folder

        if not base_sync:
            QMessageBox.critical(self, 'Error',
                'No esta configurada la carpeta de sincronizacion de Nextcloud en config.yaml')
            return

        self.carpeta_sesion = os.path.join(base_sync, nombre_carpeta)

        try:
            os.makedirs(self.carpeta_sesion, exist_ok=True)
        except PermissionError:
            QMessageBox.critical(self, 'Error',
                f'Permiso denegado al crear carpeta de respaldo:\n{self.carpeta_sesion}')
            return
        except Exception as e:
            QMessageBox.critical(self, 'Error',
                f'Error al crear carpeta de respaldo: {e}')
            return

        try:
            for path in self.archivos_seleccionados:
                shutil.copy2(path, self.carpeta_sesion)
                self._log(f"Copiado: {os.path.basename(path)}")
        except Exception as e:
            QMessageBox.critical(self, 'Error', f'Error al copiar archivos a carpeta local: {e}')
            return

        self.btn_enviar.setEnabled(False)
        self.progress_bar.setValue(0)

        self.worker = WorkerThread(
            self.config, self.db, self.logger,
            fecha, titulo, self.archivos_seleccionados, self.carpeta_sesion
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _on_progress(self, porcentaje: int, mensaje: str):
        self.progress_bar.setValue(porcentaje)
        self._log(mensaje)

    def _on_finished(self, resultado: dict):
        self.progress_bar.setValue(100)
        self.btn_enviar.setEnabled(True)

        msg = QMessageBox(self)
        msg.setWindowTitle('Proceso Completado')
        msg.setIcon(QMessageBox.Icon.Information)

        detalle = (
            '<b>Sesion publicada exitosamente</b><br><br>' +
            f'<b>Enlace:</b> <a href="{resultado.get("url", "")}">{resultado.get("url", "")}</a><br>' +
            f'<b>Contrasena:</b> {resultado.get("password", "")}<br>' +
            f'<b>Expiracion:</b> {resultado.get("expiracion", "")}<br><br>'
        )

        if resultado.get('version_reemplazada'):
            detalle += '<i>Nota: Se reemplazo una sesion previa con la misma fecha/titulo.</i><br><br>'

        if resultado.get('backup_ok'):
            detalle += 'Respaldo: OK<br>'
        else:
            detalle += f'Respaldo: {resultado.get("backup_msg", "No realizado")}<br>'

        if resultado.get('email_ok'):
            detalle += 'Correo: Enviado<br>'
        else:
            detalle += f'Correo: {resultado.get("email_msg", "No enviado")}<br>'

        wa = resultado.get('whatsapp', {})
        if wa.get('portapapeles_ok'):
            detalle += 'WhatsApp: Mensaje copiado al portapapeles. Abra WhatsApp Web y pegue (Ctrl+V).<<br>'

        msg.setText(detalle)
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.exec()

        self._log("=== PROCESO COMPLETADO ===")
        # CAMBIO: Limpiar formulario tras cerrar el dialogo de exito
        self._limpiar_formulario()

    def _on_error(self, mensaje: str):
        self.progress_bar.setValue(0)
        self.btn_enviar.setEnabled(True)
        QMessageBox.critical(self, 'Error', f'El proceso fallo:\n\n{mensaje}')
        self._log(f"ERROR: {mensaje}")