import sqlite3
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

class Database:
    """Maneja la base de datos SQLite local para logs, sesiones y documentos."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_dir()
        self._init_db()

    def _ensure_dir(self):
        """Asegura que el directorio de la BD exista."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def _init_db(self):
        """Inicializa el esquema de la base de datos."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS sesiones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    carpeta TEXT NOT NULL,
                    titulo TEXT NOT NULL,
                    fecha_sesion DATE NOT NULL,
                    fecha_publicacion DATETIME DEFAULT CURRENT_TIMESTAMP,
                    url_nextcloud TEXT,
                    password TEXT,
                    fecha_expiracion DATE,
                    estado TEXT DEFAULT 'activo',
                    respaldo_ok BOOLEAN DEFAULT 0,
                    version_reemplazada BOOLEAN DEFAULT 0,
                    notas TEXT
                );

                CREATE TABLE IF NOT EXISTS documentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sesion_id INTEGER NOT NULL,
                    nombre_archivo TEXT NOT NULL,
                    tamano_bytes INTEGER,
                    fecha_subida DATETIME DEFAULT CURRENT_TIMESTAMP,
                    ruta_local TEXT,
                    ruta_remota TEXT,
                    FOREIGN KEY (sesion_id) REFERENCES sesiones(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS lecturas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sesion_id INTEGER,
                    vocal_email TEXT,
                    documento TEXT,
                    fecha_lectura DATETIME,
                    ip_acceso TEXT,
                    FOREIGN KEY (sesion_id) REFERENCES sesiones(id)
                );

                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    nivel TEXT,
                    modulo TEXT,
                    mensaje TEXT
                );

                CREATE TABLE IF NOT EXISTS rotaciones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fecha_ejecucion DATETIME DEFAULT CURRENT_TIMESTAMP,
                    sesiones_archivadas INTEGER,
                    espacio_liberado_mb REAL,
                    espacio_restante_percent REAL,
                    detalle TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_sesiones_fecha ON sesiones(fecha_sesion);
                CREATE INDEX IF NOT EXISTS idx_sesiones_estado ON sesiones(estado);
                CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp);
                CREATE INDEX IF NOT EXISTS idx_documentos_sesion ON documentos(sesion_id);
            """)

            # CAMBIO: Migracion - agregar columnas de estado de correo si no existen
            try:
                conn.execute("ALTER TABLE sesiones ADD COLUMN email_enviado BOOLEAN DEFAULT 0")
            except sqlite3.OperationalError:
                pass
            try:
                conn.execute("ALTER TABLE sesiones ADD COLUMN email_mensaje TEXT")
            except sqlite3.OperationalError:
                pass

            conn.commit()

    def insertar_sesion(self, carpeta: str, titulo: str, fecha_sesion: str,
                        url: str, password: str, fecha_expiracion: str,
                        respaldo_ok: bool = False, version_reemplazada: bool = False) -> int:
        """Inserta una nueva sesion y retorna su ID."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """INSERT INTO sesiones (carpeta, titulo, fecha_sesion, url_nextcloud,
                    password, fecha_expiracion, respaldo_ok, version_reemplazada)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (carpeta, titulo, fecha_sesion, url, password, fecha_expiracion,
                 int(respaldo_ok), int(version_reemplazada))
            )
            conn.commit()
            return cursor.lastrowid

    def insertar_documento(self, sesion_id: int, nombre_archivo: str,
                         tamano_bytes: int = 0, ruta_local: str = "",
                         ruta_remota: str = "") -> int:
        """Registra un documento subido en una sesion."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """INSERT INTO documentos (sesion_id, nombre_archivo, tamano_bytes,
                    ruta_local, ruta_remota)
                    VALUES (?, ?, ?, ?, ?)""",
                (sesion_id, nombre_archivo, tamano_bytes, ruta_local, ruta_remota)
            )
            conn.commit()
            return cursor.lastrowid

    def obtener_documentos_sesion(self, sesion_id: int) -> List[Dict[str, Any]]:
        """Retorna todos los documentos de una sesion ordenados por fecha de subida."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """SELECT * FROM documentos
                   WHERE sesion_id = ?
                   ORDER BY fecha_subida ASC""",
                (sesion_id,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def obtener_sesiones_activas(self) -> List[Dict[str, Any]]:
        """Retorna todas las sesiones con estado 'activo'."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM sesiones WHERE estado = 'activo' ORDER BY fecha_sesion DESC"
            )
            return [dict(row) for row in cursor.fetchall()]

    def obtener_sesiones_antiguas(self, limite: int = 5) -> List[Dict[str, Any]]:
        """Retorna las sesiones activas mas antiguas."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM sesiones WHERE estado = 'activo' ORDER BY fecha_sesion ASC LIMIT ?",
                (limite,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def actualizar_estado_sesion(self, sesion_id: int, estado: str):
        """Actualiza el estado de una sesion."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE sesiones SET estado = ? WHERE id = ?",
                (estado, sesion_id)
            )
            conn.commit()

    # CAMBIO: Nuevo metodo para registrar estado de envio de correo
    def actualizar_estado_email(self, sesion_id: int, email_enviado: bool, email_mensaje: str = ""):
        """Actualiza el estado de envio de correo de una sesion."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE sesiones SET email_enviado = ?, email_mensaje = ? WHERE id = ?",
                (int(email_enviado), email_mensaje, sesion_id)
            )
            conn.commit()

    def existe_sesion_fecha_titulo(self, fecha: str, titulo: str) -> bool:
        """Verifica si ya existe una sesion con la misma fecha y titulo."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT COUNT(*) FROM sesiones WHERE fecha_sesion = ? AND titulo = ?",
                (fecha, titulo)
            )
            return cursor.fetchone()[0] > 0

    def insertar_log(self, nivel: str, modulo: str, mensaje: str):
        """Inserta un registro de log."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO logs (nivel, modulo, mensaje) VALUES (?, ?, ?)",
                (nivel, modulo, mensaje)
            )
            conn.commit()

    def insertar_rotacion(self, sesiones: int, espacio_mb: float, porcentaje: float, detalle: str):
        """Registra una rotacion de espacio."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO rotaciones (sesiones_archivadas, espacio_liberado_mb,
                    espacio_restante_percent, detalle) VALUES (?, ?, ?, ?)""",
                (sesiones, espacio_mb, porcentaje, detalle)
            )
            conn.commit()

    def obtener_estadisticas(self) -> Dict[str, Any]:
        """Retorna estadisticas del sistema."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """SELECT
                    COUNT(*) as total_sesiones,
                    SUM(CASE WHEN estado = 'activo' THEN 1 ELSE 0 END) as activas,
                    SUM(CASE WHEN estado = 'archivada' THEN 1 ELSE 0 END) as archivadas,
                    SUM(CASE WHEN respaldo_ok = 1 THEN 1 ELSE 0 END) as con_respaldo
                    FROM sesiones"""
            )
            row = cursor.fetchone()
            return {
                'total_sesiones': row[0],
                'activas': row[1],
                'archivadas': row[2],
                'con_respaldo': row[3]
            }