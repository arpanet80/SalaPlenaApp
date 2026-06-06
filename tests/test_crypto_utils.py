import pytest
from utils.crypto_utils import generar_password, generar_nombre_carpeta

class TestCryptoUtils:
    def test_generar_password_default(self):
        pwd = generar_password()
        assert len(pwd) == 12
        assert any(c.isupper() for c in pwd)
        assert any(c.islower() for c in pwd)
        assert any(c.isdigit() for c in pwd)

    def test_generar_password_custom_length(self):
        pwd = generar_password(20)
        assert len(pwd) == 20

    def test_generar_password_con_simbolos(self):
        pwd = generar_password(12, usar_simbolos=True)
        simbolos = "!@#$%^&*-_+="
        assert any(c in simbolos for c in pwd)

    def test_generar_nombre_carpeta(self):
        nombre = generar_nombre_carpeta("2026-06-15", "Sala Plena Ordinaria")
        assert nombre == "2026-06-15_Sala_Plena_Ordinaria"

    def test_generar_nombre_carpeta_limpia_caracteres(self):
        nombre = generar_nombre_carpeta("2026-06-15", "Sala Plena #1 (Extra)")
        assert "#" not in nombre
        assert "(" not in nombre
        assert ")" not in nombre
