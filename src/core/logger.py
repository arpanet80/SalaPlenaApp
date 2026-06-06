import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime

class AppLogger:
    """Configura el sistema de logging con rotacion de archivos."""

    _logger = None

    @classmethod
    def setup(cls, log_path: str, level: str = "INFO", max_mb: int = 10, backups: int = 5, console: bool = True):
        """Configura el logger global."""
        if cls._logger is not None:
            return cls._logger

        Path(log_path).mkdir(parents=True, exist_ok=True)
        log_file = os.path.join(log_path, f"salaplena_{datetime.now().strftime('%Y%m')}.log")

        logger = logging.getLogger("SalaPlena")
        logger.setLevel(getattr(logging, level.upper(), logging.INFO))

        formatter = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # Handler de archivo rotativo
        file_handler = RotatingFileHandler(
            log_file, maxBytes=max_mb * 1024 * 1024, backupCount=backups, encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Handler de consola (opcional)
        if console:
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        cls._logger = logger
        return logger

    @classmethod
    def get(cls):
        """Retorna el logger configurado."""
        if cls._logger is None:
            raise RuntimeError("Logger no inicializado. Llame a AppLogger.setup() primero.")
        return cls._logger
