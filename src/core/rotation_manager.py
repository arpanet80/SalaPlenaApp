import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple
from pathlib import Path

from core.config_loader import ConfigLoader
from core.database import Database
from core.nextcloud_client import NextcloudClient, NextcloudError
from core.logger import AppLogger

class RotationManager:
    """Gestiona la rotacion automatica de espacio en Nextcloud."""

    def __init__(self, config: ConfigLoader, db: Database, nc_client: NextcloudClient):
        self.config = config
        self.db = db
        self.nc_client = nc_client
        self.logger = AppLogger.get()

    def verificar_necesidad_rotacion(self) -> Tuple[bool, float, str]:
        """Verifica si es necesario rotar espacio.

        Returns:
            (necesita_rotacion, porcentaje_libre, mensaje)
        """
        try:
            total, used, free = self.nc_client.get_user_quota()

            if total == 0:
                return False, 0, "No se pudo obtener cuota total"

            porcentaje_libre = (free / total) * 100
            umbral = self.config.get('rotation', 'free_space_threshold_percent', 20)

            if porcentaje_libre < umbral:
                return True, porcentaje_libre, (
                    f"Espacio libre: {porcentaje_libre:.1f}% "
                    f"(umbral: {umbral}%). Se requiere rotacion."
                )

            return False, porcentaje_libre, (
                f"Espacio libre: {porcentaje_libre:.1f}%. No requiere rotacion."
            )

        except NextcloudError as e:
            self.logger.error(f"Error consultando cuota: {e}")
            return False, 0, f"Error: {e}"

    def ejecutar_rotacion(self) -> Tuple[bool, str]:
        """Ejecuta la rotacion de espacio completa.

        Returns:
            (exitoso, mensaje_resumen)
        """
        necesita, porcentaje, msg = self.verificar_necesidad_rotacion()

        if not necesita:
            return True, msg

        self.logger.info(f"Iniciando rotacion. {msg}")

        # Obtener sesiones candidatas
        cantidad = self.config.get('rotation', 'sessions_to_remove', 5)
        min_age = self.config.get('rotation', 'min_age_days', 15)

        sesiones = self.db.obtener_sesiones_antiguas(cantidad * 2)  # Obtener mas por si algunas son muy recientes

        # Filtrar por edad minima
        fecha_limite = datetime.now() - timedelta(days=min_age)
        candidatas = [
            s for s in sesiones 
            if datetime.strptime(s['fecha_sesion'], '%Y-%m-%d') < fecha_limite
        ][:cantidad]

        if not candidatas:
            return True, "No hay sesiones candidatas para rotacion (todas son muy recientes)"

        eliminadas = 0
        espacio_liberado = 0
        detalles = []

        for sesion in candidatas:
            nombre_carpeta = sesion['carpeta']

            # Verificar respaldo si esta configurado
            if self.config.get('rotation', 'verify_backup_before_delete', True):
                backup_path = self.config.backup_path
                if backup_path:
                    ruta_backup = os.path.join(backup_path, nombre_carpeta)
                    if not os.path.exists(ruta_backup):
                        self.logger.warning(
                            f"No se elimina {nombre_carpeta}: no existe en respaldo"
                        )
                        continue

            # Eliminar de Nextcloud
            try:
                # Construir ruta en Nextcloud
                base_path = self.config.get('nextcloud', 'base_path', 'SalaPlena')
                ruta_nc = f"{base_path}/{nombre_carpeta}"

                # Intentar eliminar (si falla, no es critico)
                try:
                    self.nc_client.delete_file(ruta_nc)
                except NextcloudError:
                    self.logger.warning(f"No se pudo eliminar {ruta_nc} de Nextcloud (puede no existir)")

                # Actualizar estado en BD
                self.db.actualizar_estado_sesion(sesion['id'], 'archivada')

                eliminadas += 1
                detalles.append(nombre_carpeta)
                self.logger.info(f"Sesion archivada: {nombre_carpeta}")

            except Exception as e:
                self.logger.error(f"Error archivando {nombre_carpeta}: {e}")

        # Registrar rotacion
        self.db.insertar_rotacion(
            sesiones=eliminadas,
            espacio_mb=espacio_liberado,
            porcentaje=porcentaje,
            detalle=", ".join(detalles)
        )

        mensaje = (
            f"Rotacion completada. {eliminadas} sesion(es) archivadas. "
            f"Espacio libre anterior: {porcentaje:.1f}%."
        )
        self.logger.info(mensaje)

        return True, mensaje
