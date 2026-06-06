import os
import shutil
import hashlib
from pathlib import Path
from typing import Tuple, List

class BackupManager:
    """Gestiona el respaldo de sesiones al recurso compartido institucional."""

    def __init__(self, network_path: str, verify_checksum: bool = True, timeout: int = 300):
        self.network_path = network_path
        self.verify_checksum = verify_checksum
        self.timeout = timeout

    def _calcular_checksum(self, filepath: str) -> str:
        """Calcula MD5 de un archivo."""
        hash_md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def _copiar_con_progreso(self, src: str, dst: str) -> bool:
        """Copia archivo mostrando progreso (placeholder para futura barra)."""
        try:
            shutil.copy2(src, dst)
            return True
        except Exception as e:
            raise RuntimeError(f"Error copiando {src}: {e}")

    def respaldar_sesion(self, carpeta_local: str, nombre_carpeta: str) -> Tuple[bool, str]:
        """Respalda una carpeta de sesion al recurso de red.

        Args:
            carpeta_local: Ruta local de la carpeta de sesion
            nombre_carpeta: Nombre de la carpeta destino

        Returns:
            (exitoso, mensaje)
        """
        if not self.network_path:
            return False, "Ruta de respaldo no configurada"

        # Verificar acceso al recurso
        if not os.path.exists(self.network_path):
            return False, f"No se puede acceder a {self.network_path}. Verifique conexion de red."

        destino = os.path.join(self.network_path, nombre_carpeta)

        try:
            # Crear carpeta destino si no existe
            os.makedirs(destino, exist_ok=True)

            # Copiar archivos
            archivos = list(Path(carpeta_local).glob("*.pdf"))
            for archivo in archivos:
                src = str(archivo)
                dst = os.path.join(destino, archivo.name)
                self._copiar_con_progreso(src, dst)

            # Verificacion opcional
            if self.verify_checksum:
                errores = []
                for archivo in archivos:
                    src_hash = self._calcular_checksum(str(archivo))
                    dst_hash = self._calcular_checksum(os.path.join(destino, archivo.name))
                    if src_hash != dst_hash:
                        errores.append(archivo.name)

                if errores:
                    return False, f"Checksum fallido en: {', '.join(errores)}"

            return True, f"Respaldo exitoso. {len(archivos)} archivo(s) en {destino}"

        except PermissionError:
            return False, f"Permiso denegado al escribir en {self.network_path}"
        except Exception as e:
            return False, f"Error inesperado: {e}"

    def verificar_respaldo(self, nombre_carpeta: str) -> Tuple[bool, str]:
        """Verifica que una sesion exista en el respaldo."""
        if not self.network_path:
            return False, "Ruta de respaldo no configurada"

        destino = os.path.join(self.network_path, nombre_carpeta)
        if not os.path.exists(destino):
            return False, f"Carpeta no encontrada en respaldo: {nombre_carpeta}"

        pdfs = list(Path(destino).glob("*.pdf"))
        if len(pdfs) == 0:
            return False, "Carpeta de respaldo vacia"

        return True, f"Respaldo verificado. {len(pdfs)} PDF(s) encontrados."
