import os
from datetime import datetime
from typing import Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QGroupBox, QProgressBar, QPushButton, QHeaderView, QMessageBox, QDialog,
    QDialogButtonBox, QListWidget, QListWidgetItem
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

from core.config_loader import ConfigLoader
from core.database import Database
from core.logger import AppLogger
from core.nextcloud_client import NextcloudClient, NextcloudError


class DashboardPanel(QWidget):
    """Panel de administracion con estadisticas y estado del sistema."""

    def __init__(self, config: ConfigLoader, db: Database, logger):
        super().__init__()
        self.config = config
        self.db = db
        self.logger = logger

        self._init_ui()
        # CAMBIO: No cargar datos ni iniciar timer aqui
        # La carga se hace desde main.py tras mostrar la ventana

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._cargar_datos)

    def iniciar_actualizacion_automatica(self, intervalo_ms: int = 30000):
        """Inicia el timer de actualizacion periodica."""
        self.timer.start(intervalo_ms)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(15, 10, 15, 10)

        # === ESTADISTICAS RAPIDAS ===
        stats_layout = QHBoxLayout()

        self.stat_total = self._crear_stat_card('SESIONES TOTALES', '0', '#1a5276')
        self.stat_activas = self._crear_stat_card('SESIONES ACTIVAS', '0', '#1e8449')
        self.stat_archivadas = self._crear_stat_card('ARCHIVADAS', '0', '#7d3c98')
        self.stat_respaldo = self._crear_stat_card('CON RESPALDO', '0', '#2874a6')

        stats_layout.addWidget(self.stat_total)
        stats_layout.addWidget(self.stat_activas)
        stats_layout.addWidget(self.stat_archivadas)
        stats_layout.addWidget(self.stat_respaldo)

        layout.addLayout(stats_layout)

        # === ESPACIO EN NEXTCLOUD ===
        group_espacio = QGroupBox('ESPACIO EN NEXTCLOUD')
        group_espacio.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_espacio.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 10px; padding-top: 10px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        espacio_layout = QVBoxLayout(group_espacio)

        self.bar_espacio = QProgressBar()
        self.bar_espacio.setRange(0, 100)
        self.bar_espacio.setValue(0)
        self.bar_espacio.setFormat('%p% usado')
        self.bar_espacio.setStyleSheet(
            'QProgressBar { border: 2px solid #1a5276; border-radius: 5px; '
            'text-align: center; height: 30px; font-weight: bold; } '
            'QProgressBar::chunk { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, '
            'stop:0 #5dade2, stop:1 #1a5276); border-radius: 3px; }'
        )
        espacio_layout.addWidget(self.bar_espacio)

        self.lbl_espacio_detalle = QLabel('Consultando espacio...')
        self.lbl_espacio_detalle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        espacio_layout.addWidget(self.lbl_espacio_detalle)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_refresh = QPushButton('Actualizar')
        btn_refresh.setStyleSheet(self._btn_style('#2874a6'))
        btn_refresh.clicked.connect(self._cargar_datos)
        btn_layout.addWidget(btn_refresh)

        btn_rotar = QPushButton('Ejecutar Rotacion Ahora')
        btn_rotar.setStyleSheet(self._btn_style('#d4ac0d'))
        btn_rotar.clicked.connect(self._ejecutar_rotacion_manual)
        btn_layout.addWidget(btn_rotar)
        btn_layout.addStretch()

        espacio_layout.addLayout(btn_layout)
        layout.addWidget(group_espacio)

        # === TABLA DE SESIONES ACTIVAS (AMPLIADA) ===
        group_tabla = QGroupBox('SESIONES ACTIVAS')
        group_tabla.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        group_tabla.setStyleSheet(
            'QGroupBox { color: #1a5276; border: 2px solid #1a5276; '
            'border-radius: 8px; margin-top: 10px; padding-top: 10px; } '
            'QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }'
        )

        tabla_layout = QVBoxLayout(group_tabla)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(7)
        self.tabla.setHorizontalHeaderLabels([
            'ID', 'Carpeta', 'Titulo', 'Fecha Sesion', 'Expiracion', 'Docs', 'Respaldo'
        ])
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla.setStyleSheet(
            'QTableWidget { border: 1px solid #bdc3c7; border-radius: 5px; gridline-color: #d5dbdb; } '
            'QHeaderView::section { background-color: #1a5276; color: white; '
            'padding: 8px; font-weight: bold; }'
        )
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.cellDoubleClicked.connect(self._ver_documentos_sesion)
        tabla_layout.addWidget(self.tabla)

        layout.addWidget(group_tabla)

        # === ALERTAS ===
        self.lbl_alertas = QLabel('')
        self.lbl_alertas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_alertas.setStyleSheet('padding: 10px; border-radius: 5px;')
        layout.addWidget(self.lbl_alertas)

    def _crear_stat_card(self, titulo: str, valor: str, color: str) -> QGroupBox:
        card = QGroupBox()
        card.setStyleSheet(
            f'QGroupBox {{ background-color: {color}22; border: 2px solid {color}; '
            f'border-radius: 10px; padding: 15px; }}'
        )
        layout = QVBoxLayout(card)

        lbl_titulo = QLabel(titulo)
        lbl_titulo.setFont(QFont('Segoe UI', 9))
        lbl_titulo.setStyleSheet(f'color: {color}; font-weight: bold;')
        lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_titulo)

        lbl_valor = QLabel(valor)
        lbl_valor.setFont(QFont('Segoe UI', 24, QFont.Weight.Bold))
        lbl_valor.setStyleSheet(f'color: {color};')
        lbl_valor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_valor)

        card.valor_label = lbl_valor
        return card

    def _btn_style(self, color: str) -> str:
        return (
            'QPushButton { background-color: ' + color + '; color: white; '
            'padding: 8px 20px; border-radius: 5px; font-weight: bold; } '
            'QPushButton:hover { background-color: ' + color + 'dd; }'
        )

    def _cargar_datos(self):
        """Carga estadisticas desde la base de datos y Nextcloud."""
        try:
            stats = self.db.obtener_estadisticas()
            self.stat_total.valor_label.setText(str(stats['total_sesiones']))
            self.stat_activas.valor_label.setText(str(stats['activas']))
            self.stat_archivadas.valor_label.setText(str(stats['archivadas']))
            self.stat_respaldo.valor_label.setText(str(stats['con_respaldo']))

            self._consultar_espacio_nextcloud()

            sesiones = self.db.obtener_sesiones_activas()
            self.tabla.setRowCount(len(sesiones))

            for i, sesion in enumerate(sesiones):
                self.tabla.setItem(i, 0, QTableWidgetItem(str(sesion['id'])))
                self.tabla.setItem(i, 1, QTableWidgetItem(sesion['carpeta']))
                self.tabla.setItem(i, 2, QTableWidgetItem(sesion['titulo']))
                self.tabla.setItem(i, 3, QTableWidgetItem(sesion['fecha_sesion']))
                self.tabla.setItem(i, 4, QTableWidgetItem(sesion['fecha_expiracion'] or 'N/A'))

                documentos = self.db.obtener_documentos_sesion(sesion['id'])
                docs_text = str(len(documentos)) if documentos else '0'
                item_docs = QTableWidgetItem(docs_text)
                item_docs.setToolTip('Doble clic para ver documentos')
                self.tabla.setItem(i, 5, item_docs)

                respaldo = 'SI' if sesion['respaldo_ok'] else 'NO'
                item_respaldo = QTableWidgetItem(respaldo)
                if sesion['respaldo_ok']:
                    item_respaldo.setBackground(Qt.GlobalColor.green)
                    item_respaldo.setForeground(Qt.GlobalColor.white)
                else:
                    item_respaldo.setBackground(Qt.GlobalColor.red)
                    item_respaldo.setForeground(Qt.GlobalColor.white)
                self.tabla.setItem(i, 6, item_respaldo)

        except Exception as e:
            self.logger.error(f"Error cargando datos del dashboard: {e}")

    def _ver_documentos_sesion(self, row, column):
        """Muestra dialogo con los documentos de la sesion al hacer doble clic."""
        sesion_id_item = self.tabla.item(row, 0)
        if not sesion_id_item:
            return

        sesion_id = int(sesion_id_item.text())
        documentos = self.db.obtener_documentos_sesion(sesion_id)

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Documentos de la Sesion #{sesion_id}")
        dialog.setMinimumSize(500, 300)

        dlg_layout = QVBoxLayout(dialog)

        lista = QListWidget()
        if documentos:
            for doc in documentos:
                tamano_mb = doc['tamano_bytes'] / (1024 * 1024) if doc['tamano_bytes'] else 0
                item_text = f"{doc['nombre_archivo']} ({tamano_mb:.1f} MB)"
                item = QListWidgetItem(item_text)
                item.setToolTip(f"Subido: {doc['fecha_subida']}\nLocal: {doc['ruta_local']}\nRemoto: {doc['ruta_remota']}")
                lista.addItem(item)
        else:
            lista.addItem(QListWidgetItem('No hay documentos registrados para esta sesion'))

        dlg_layout.addWidget(lista)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        btn_box.accepted.connect(dialog.accept)
        dlg_layout.addWidget(btn_box)

        dialog.exec()

    def _consultar_espacio_nextcloud(self):
        """Consulta el espacio en Nextcloud con manejo robusto de errores."""
        url = self.config.nextcloud_url
        username = self.config.nextcloud_username
        password = self.config.nextcloud_password
        user_id = self.config.nextcloud_user_id

        if not url or not username or not password:
            self.bar_espacio.setValue(0)
            self.lbl_espacio_detalle.setText(
                'Nextcloud no configurado. Verifique config.yaml (nextcloud.url, username, password)'
            )
            self.lbl_espacio_detalle.setStyleSheet('color: #c0392b;')
            return

        if not user_id:
            self.lbl_espacio_detalle.setText('Nextcloud: Falta user_id. Verifique config.yaml')
            self.lbl_espacio_detalle.setStyleSheet('color: #c0392b;')
            return

        try:
            nc = NextcloudClient(
                url,
                username,
                password,
                user_id,
                self.config.get('nextcloud', 'verify_ssl', True)
            )
            total, used, free = nc.get_user_quota()

            if total == 0 and used == 0 and free == 0:
                self.bar_espacio.setValue(0)
                self.lbl_espacio_detalle.setText(
                    'No se pudo obtener informacion de cuota. '
                    'Esto puede ocurrir si el servidor no reporta cuotas o '
                    'si la autenticacion WebDAV no esta disponible. '
                    'La aplicacion continuara funcionando.'
                )
                self.lbl_espacio_detalle.setStyleSheet('color: #7d6608;')
                return

            porcentaje_usado = (used / total) * 100
            self.bar_espacio.setValue(int(porcentaje_usado))

            usado_gb = used / (1024**3)
            total_gb = total / (1024**3)
            free_gb = free / (1024**3)

            self.lbl_espacio_detalle.setText(
                f'Usado: {usado_gb:.1f} GB / Total: {total_gb:.1f} GB | '
                f'Libre: {free_gb:.1f} GB ({100-porcentaje_usado:.1f}%)'
            )
            self.lbl_espacio_detalle.setStyleSheet('color: #1a5276;')

            umbral = self.config.get('rotation', 'free_space_threshold_percent', 20)
            if (100 - porcentaje_usado) < umbral:
                self.lbl_alertas.setText(
                    f'ALERTA: Espacio libre bajo ({100-porcentaje_usado:.1f}%). '
                    f'Considere ejecutar rotacion.'
                )
                self.lbl_alertas.setStyleSheet(
                    'background-color: #f9e79f; color: #7d6608; padding: 10px; border-radius: 5px;'
                )
            else:
                self.lbl_alertas.setText('')
                self.lbl_alertas.setStyleSheet('')

        except NextcloudError as e:
            self.bar_espacio.setValue(0)
            self.lbl_espacio_detalle.setText(f'Error de Nextcloud: {e}')
            self.lbl_espacio_detalle.setStyleSheet('color: #c0392b;')
            self.logger.error(f"Dashboard NextcloudError: {e}")

        except Exception as e:
            self.bar_espacio.setValue(0)
            self.lbl_espacio_detalle.setText(f'Error inesperado: {e}')
            self.lbl_espacio_detalle.setStyleSheet('color: #c0392b;')
            self.logger.error(f"Dashboard error cuota: {e}")

    def _ejecutar_rotacion_manual(self):
        """Ejecuta rotacion de espacio manualmente."""
        from core.rotation_manager import RotationManager
        from core.nextcloud_client import NextcloudClient

        reply = QMessageBox.question(
            self, 'Confirmar Rotacion',
            'Esto archivara las sesiones mas antiguas a Nextcloud.\n'
            'Desea continuar?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                nc = NextcloudClient(
                    self.config.nextcloud_url,
                    self.config.nextcloud_username,
                    self.config.nextcloud_password,
                    self.config.nextcloud_user_id,
                    self.config.get('nextcloud', 'verify_ssl', True)
                )
                rotacion = RotationManager(self.config, self.db, nc)
                ok, msg = rotacion.ejecutar_rotacion()

                if ok:
                    QMessageBox.information(self, 'Rotacion', msg)
                else:
                    QMessageBox.warning(self, 'Rotacion', msg)

                self._cargar_datos()

            except Exception as e:
                QMessageBox.critical(self, 'Error', f'Error en rotacion: {e}')
                self.logger.error(f"Error rotacion manual: {e}")