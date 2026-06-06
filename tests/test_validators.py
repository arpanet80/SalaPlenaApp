import pytest
import tempfile
import os
from pathlib import Path

from utils.validators import validar_carpeta_no_vacia, calcular_tamanio_pdfs, validar_espacio_suficiente

class TestValidators:
    def test_carpeta_no_existe(self):
        valido, msg = validar_carpeta_no_vacia("/ruta/que/no/existe")
        assert valido is False
        assert "no existe" in msg.lower()

    def test_carpeta_vacia(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            valido, msg = validar_carpeta_no_vacia(tmpdir)
            assert valido is False
            assert "no contiene" in msg.lower()

    def test_carpeta_con_pdfs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "doc1.pdf").write_text("test")
            valido, msg = validar_carpeta_no_vacia(tmpdir)
            assert valido is True
            assert "1 PDF" in msg

    def test_calcular_tamanio(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "doc1.pdf").write_text("A" * 100)
            Path(tmpdir, "doc2.pdf").write_text("B" * 200)
            total, nombres = calcular_tamanio_pdfs(tmpdir)
            assert total == 300
            assert len(nombres) == 2

    def test_espacio_suficiente(self):
        valido, msg = validar_espacio_suficiente(1000, 500)
        assert valido is True
        assert "suficiente" in msg.lower()

    def test_espacio_insuficiente(self):
        valido, msg = validar_espacio_suficiente(100, 500)
        assert valido is False
        assert "insuficiente" in msg.lower()
