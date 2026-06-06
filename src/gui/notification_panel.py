import os
from datetime import datetime
from typing import Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QTextEdit,
    QPushButton, QGroupBox, QMessageBox, QFrame, QScrollArea, QListWidget, QListWidgetItem
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from core.config_loader import ConfigLoader
from core.database import Database
from core.logger import AppLogger
from core.whatsapp_helper import WhatsAppHelper


class NotificationPanel(QWidget):
    """Panel de notificaciones con WhatsApp Web y correo."""

    def __init__(self, config: ConfigLoader, db: Database, logger):
        super().__init__()
        self.config = config
        self.db = db
        self.logger = logger
        self.whatsapp_helper = WhatsAppHelper(
            web_url=config.get('whatsapp', 'web_url', 'https://web.whatsapp.com'),
            template=config.get('whatsapp', 'message_template', '')
        )

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(10, 5, 10, 5)

        # === ULTIMA SESION PUBLICADA ===
        group_ultima = QGroupBox('ULTIMA SESION PUBLICADA')
        group_ultima.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_ultima.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 5px; padding-top: 5px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        ultima_layout = QVBoxLayout(group_ultima)

        # CAMBIO: Label mas compacto para la info de sesion
        self.lbl_ultima_info = QLabel('No hay sesiones publicadas recientemente.')
        self.lbl_ultima_info.setStyleSheet('padding: 5px; color: #5d6d7e; font-size: 11px;')
        self.lbl_ultima_info.setWordWrap(True)
        ultima_layout.addWidget(self.lbl_ultima_info)

        # Lista de documentos de la sesion
        ultima_layout.addWidget(QLabel('Documentos subidos:'))
        self.lista_documentos = QListWidget()
        self.lista_documentos.setMinimumHeight(60)
        self.lista_documentos.setStyleSheet(
            'QListWidget { border: 1px solid #bdc3c7; border-radius: 5px; padding: 5px; }'
        )
        ultima_layout.addWidget(self.lista_documentos)

        layout.addWidget(group_ultima)

        # === WHATSAPP WEB ===
        group_wa = QGroupBox('WHATSAPP WEB')
        group_wa.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_wa.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 5px; padding-top: 5px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        wa_layout = QVBoxLayout(group_wa)

        # Vista previa del mensaje
        wa_layout.addWidget(QLabel('Vista previa del mensaje:'))
        self.txt_preview = QTextEdit()
        self.txt_preview.setReadOnly(True)
        self.txt_preview.setMinimumHeight(80)
        self.txt_preview.setStyleSheet(
            'QTextEdit { background-color: #f8f9fa; border: 1px solid #bdc3c7; '
            'font-family: Segoe UI, sans-serif; font-size: 11px; padding: 10px; }'
        )
        wa_layout.addWidget(self.txt_preview)

        # Instrucciones
        instrucciones = QLabel(
            'INSTRUCCIONES:' + chr(10) +
            '1. El mensaje se ha copiado al portapapeles automaticamente' + chr(10) +
            '2. WhatsApp Web se abrira en su navegador' + chr(10) +
            '3. Pegue el mensaje (Ctrl+V) en el grupo de Sala Plena' + chr(10) +
            '4. Presione Enter para enviar'
        )
        instrucciones.setStyleSheet(
            'background-color: #eaf2f8; padding: 8px; '
            'border-radius: 5px; color: #1a5276; font-size: 10px;'
        )
        wa_layout.addWidget(instrucciones)

        # Botones COMPACTOS
        btn_layout = QHBoxLayout()

        self.btn_abrir_wa = QPushButton('Abrir WA Web')
        self.btn_abrir_wa.setStyleSheet(self._btn_style('#25d366'))
        self.btn_abrir_wa.clicked.connect(self._abrir_whatsapp)
        btn_layout.addWidget(self.btn_abrir_wa)

        self.btn_copiar = QPushButton('Volver a Copiar')
        self.btn_copiar.setStyleSheet(self._btn_style('#d4ac0d'))
        self.btn_copiar.clicked.connect(self._volver_a_copiar)
        self.btn_copiar.setEnabled(False)
        btn_layout.addWidget(self.btn_copiar)

        self.btn_confirmar = QPushButton('Confirmar')
        self.btn_confirmar.setStyleSheet(self._btn_style('#1e8449'))
        self.btn_confirmar.clicked.connect(self._confirmar_envio)
        self.btn_confirmar.setEnabled(False)
        btn_layout.addWidget(self.btn_confirmar)

        btn_layout.addStretch()
        wa_layout.addLayout(btn_layout)

        layout.addWidget(group_wa)

        # === ESTADO DE CORREO INSTITUCIONAL ===
        group_correo = QGroupBox('ESTADO DE CORREO INSTITUCIONAL')
        group_correo.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_correo.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 5px; padding-top: 5px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        correo_layout = QVBoxLayout(group_correo)

        # CAMBIO: Label para estado real del correo (no WhatsApp)
        self.lbl_correo_estado = QLabel('Estado: No hay envios recientes')
        self.lbl_correo_estado.setStyleSheet('padding: 5px; color: #5d6d7e;')
        correo_layout.addWidget(self.lbl_correo_estado)

        email_config = self.config.get_section('email')
        destinatarios = email_config.get('recipients', [])
        self.lbl_destinatarios = QLabel(f'Destinatarios: {len(destinatarios)} configurados')
        self.lbl_destinatarios.setStyleSheet('color: #5d6d7e; font-size: 10px;')
        correo_layout.addWidget(self.lbl_destinatarios)

        layout.addWidget(group_correo)

        # Boton actualizar
        btn_refresh = QPushButton('Actualizar Datos')
        btn_refresh.setStyleSheet(self._btn_style('#2874a6'))
        btn_refresh.clicked.connect(self._cargar_ultima_sesion)
        layout.addWidget(btn_refresh)

        layout.addStretch()

        self._cargar_ultima_sesion()

    def _btn_style(self, color: str) -> str:
        return (
            'QPushButton { background-color: ' + color + '; color: white; '
            'padding: 6px 12px; border-radius: 5px; font-weight: bold; '
            'font-size: 11px; } '
            'QPushButton:hover { background-color: ' + color + 'dd; } '
            'QPushButton:disabled { background-color: #95a5a6; }'
        )

    def _cargar_ultima_sesion(self):
        """Carga la ultima sesion publicada para mostrar datos."""
        sesiones = self.db.obtener_sesiones_activas()

        if not sesiones:
            self.lbl_ultima_info.setText('No hay sesiones activas en el sistema.')
            self.txt_preview.setPlainText('No hay datos de sesion para mostrar.')
            self.lista_documentos.clear()
            self.btn_copiar.setEnabled(False)
            self.btn_confirmar.setEnabled(False)
            # CAMBIO: Resetear estado de correo cuando no hay sesiones
            self.lbl_correo_estado.setText('Estado: No hay envios recientes')
            self.lbl_correo_estado.setStyleSheet('padding: 5px; color: #5d6d7e;')
            return

        ultima = sesiones[0]

        # CAMBIO: Informacion compacta en 2 lineas principales + detalles pequenos
        info = (
            f'<b>{ultima["titulo"]}</b> &nbsp;&nbsp;|&nbsp;&nbsp; '
            f'<b>Fecha:</b> {ultima["fecha_sesion"]} &nbsp;&nbsp;|&nbsp;&nbsp; '
            f'<b>Carpeta:</b> {ultima["carpeta"]}<br>'
            f'<b>URL:</b> <a href="{ultima["url_nextcloud"]}">{ultima["url_nextcloud"]}</a> &nbsp;&nbsp;&nbsp;&nbsp;'
            f'<b>Contrasena:</b> <span style="background-color:#fcf3cf;padding:2px 6px;'
            f'border-radius:4px;font-family:monospace;font-weight:bold;">{ultima["password"]}</span><br>'
            f'<span style="color:#5d6d7e;font-size:10px;">'
            f'<b>Expira:</b> {ultima["fecha_expiracion"]} &nbsp;|&nbsp; '
            f'<b>Respaldo:</b> {"SI" if ultima["respaldo_ok"] else "NO"} &nbsp;|&nbsp; '
            f'<b>Publicado:</b> {ultima["fecha_publicacion"]}'
            f'</span>'
        )
        self.lbl_ultima_info.setText(info)
        self.lbl_ultima_info.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_ultima_info.setOpenExternalLinks(True)

        self.lista_documentos.clear()
        documentos = self.db.obtener_documentos_sesion(ultima['id'])
        if documentos:
            for doc in documentos:
                tamano_mb = doc['tamano_bytes'] / (1024 * 1024) if doc['tamano_bytes'] else 0
                item_text = doc['nombre_archivo'] + ' (' + f'{tamano_mb:.1f}' + ' MB) - ' + doc['fecha_subida']
                self.lista_documentos.addItem(QListWidgetItem(item_text))
        else:
            self.lista_documentos.addItem(QListWidgetItem('No hay documentos registrados'))

        mensaje = self.whatsapp_helper.generar_mensaje(
            titulo=ultima['titulo'],
            fecha=ultima['fecha_sesion'],
            url=ultima['url_nextcloud'],
            password=ultima['password']
        )
        self.txt_preview.setPlainText(mensaje)

        self.ultima_sesion = ultima
        self.btn_copiar.setEnabled(True)
        self.btn_confirmar.setEnabled(True)

        # CAMBIO: Mostrar estado REAL del envio de correo desde la base de datos
        if ultima.get('email_enviado'):
            estado_texto = 'Estado: Enviado correctamente'
            if ultima.get('email_mensaje'):
                estado_texto += f' — {ultima["email_mensaje"]}'
            self.lbl_correo_estado.setText(estado_texto)
            self.lbl_correo_estado.setStyleSheet('padding: 5px; color: #1e8449; font-weight: bold;')
        else:
            if ultima.get('email_mensaje'):
                self.lbl_correo_estado.setText(f'Estado: Fallo — {ultima["email_mensaje"]}')
                self.lbl_correo_estado.setStyleSheet('padding: 5px; color: #c0392b; font-weight: bold;')
            else:
                self.lbl_correo_estado.setText('Estado: Pendiente / No enviado')
                self.lbl_correo_estado.setStyleSheet('padding: 5px; color: #7d6608; font-weight: bold;')

    def _abrir_whatsapp(self):
        """Abre WhatsApp Web y copia el mensaje."""
        if not hasattr(self, 'ultima_sesion'):
            QMessageBox.warning(self, 'Advertencia', 'No hay sesion cargada.')
            return

        mensaje = self.whatsapp_helper.generar_mensaje(
            self.ultima_sesion['titulo'],
            self.ultima_sesion['fecha_sesion'],
            self.ultima_sesion['url_nextcloud'],
            self.ultima_sesion['password']
        )

        if self.whatsapp_helper.copiar_al_portapapeles(mensaje):
            self.whatsapp_helper.abrir_whatsapp_web()
            QMessageBox.information(
                self, 'WhatsApp Web',
                'Mensaje copiado al portapapeles.' + chr(10) +
                'WhatsApp Web se ha abierto en su navegador.' + chr(10) +
                'Pegue el mensaje (Ctrl+V) y presione Enter.'
            )
            self.logger.info('WhatsApp Web abierto y mensaje copiado')
        else:
            QMessageBox.critical(self, 'Error', 'No se pudo copiar al portapapeles.')

    def _volver_a_copiar(self):
        """Regenera y copia el mensaje nuevamente."""
        if not hasattr(self, 'ultima_sesion'):
            return

        exitoso = self.whatsapp_helper.volver_a_copiar(
            self.ultima_sesion['titulo'],
            self.ultima_sesion['fecha_sesion'],
            self.ultima_sesion['url_nextcloud'],
            self.ultima_sesion['password']
        )

        if exitoso:
            QMessageBox.information(self, 'Copiado', 'Mensaje copiado nuevamente al portapapeles.')
            self.logger.info('Mensaje de WhatsApp recopiado al portapapeles')
        else:
            QMessageBox.critical(self, 'Error', 'No se pudo copiar al portapapeles.')

    def _confirmar_envio(self):
        """La Secretaria confirma que envio el mensaje manualmente."""
        reply = QMessageBox.question(
            self, 'Confirmar Envio',
            'Confirma que ha enviado el mensaje de WhatsApp en el grupo de Sala Plena?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.logger.info('Envio de WhatsApp confirmado por la Secretaria')
            QMessageBox.information(self, 'Confirmado', 'Envio registrado. Gracias.')
            # CAMBIO: Ya no se actualiza lbl_correo_estado aqui (era un bug, mostraba WhatsApp en seccion de correo)
            