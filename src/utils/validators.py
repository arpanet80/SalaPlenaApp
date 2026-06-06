import os
from pathlib import Path
from typing import Tuple, List

def validar_carpeta_no_vacia(carpeta: str) -> Tuple[bool, str]:
    """Valida que la carpeta exista y contenga al menos un PDF.

    Returns:
        (valido, mensaje_error)
    """
    ruta = Path(carpeta)
    if not ruta.exists():
        return False, f"La carpeta no existe: {carpeta}"

    if not ruta.is_dir():
        return False, f"La ruta no es una carpeta: {carpeta}"

    pdfs = list(ruta.glob("*.pdf"))
    if len(pdfs) == 0:
        return False, "La carpeta no contiene archivos PDF."

    return True, f"Carpeta valida. {len(pdfs)} PDF(s) encontrado(s)."

def calcular_tamanio_pdfs(carpeta: str) -> Tuple[int, List[str]]:
    """Calcula el tamano total en bytes de los PDFs en una carpeta.

    Returns:
        (total_bytes, lista_nombres)
    """
    ruta = Path(carpeta)
    pdfs = list(ruta.glob("*.pdf"))
    total = sum(p.stat().st_size for p in pdfs)
    nombres = [p.name for p in pdfs]
    return total, nombres

def validar_espacio_suficiente(espacio_libre: int, espacio_requerido: int) -> Tuple[bool, str]:
    """Valida que haya espacio suficiente en Nextcloud.

    Args:
        espacio_libre: Bytes disponibles en Nextcloud (quota.free)
        espacio_requerido: Bytes requeridos

    Returns:
        (valido, mensaje)
    """
    if espacio_libre <= 0:
        return False, "No se pudo obtener la cuota de Nextcloud o no hay espacio disponible."

    if espacio_requerido > espacio_libre:
        libre_mb = espacio_libre / (1024 * 1024)
        req_mb = espacio_requerido / (1024 * 1024)
        return False, (
            f"Espacio insuficiente en Nextcloud.\n"
            f"Disponible: {libre_mb:.1f} MB\n"
            f"Requerido: {req_mb:.1f} MB"
        )

    libre_mb = espacio_libre / (1024 * 1024)
    return True, f"Espacio suficiente. Disponible: {libre_mb:.1f} MB"
