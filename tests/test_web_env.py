"""Pruebas de la carga de ``.env`` y del diagnóstico SMTP."""

from __future__ import annotations

from web.config import load_env_file
from web.email_check import describe, is_ready
from web.email_service import EmailConfig


def test_carga_variables_y_omite_comentarios(tmp_path):
    # Arrange
    archivo = tmp_path / ".env"
    archivo.write_text(
        "# comentario\nSMTP_HOST=smtp.example.com\nSMTP_PORT=587\n\n",
        encoding="utf-8",
    )
    entorno = {}

    # Act
    cargadas = load_env_file(archivo, entorno)

    # Assert
    assert entorno["SMTP_HOST"] == "smtp.example.com"
    assert entorno["SMTP_PORT"] == "587"
    assert cargadas == {"SMTP_HOST": "smtp.example.com", "SMTP_PORT": "587"}


def test_respeta_el_entorno_existente(tmp_path):
    # Arrange
    archivo = tmp_path / ".env"
    archivo.write_text("SMTP_HOST=archivo.example.com\n", encoding="utf-8")
    entorno = {"SMTP_HOST": "shell.example.com"}

    # Act
    cargadas = load_env_file(archivo, entorno)

    # Assert
    assert entorno["SMTP_HOST"] == "shell.example.com"
    assert cargadas == {}


def test_acepta_export_comillas_y_almohadilla_en_el_valor(tmp_path):
    # Arrange
    archivo = tmp_path / ".env"
    archivo.write_text(
        "export SMTP_PASSWORD=\"a#b=c\"\nSMTP_FROM='bot@example.com'\n",
        encoding="utf-8",
    )
    entorno = {}

    # Act
    load_env_file(archivo, entorno)

    # Assert
    assert entorno["SMTP_PASSWORD"] == "a#b=c"
    assert entorno["SMTP_FROM"] == "bot@example.com"


def test_acepta_valores_vacios_y_bom(tmp_path):
    # Arrange
    archivo = tmp_path / ".env"
    archivo.write_bytes("\ufeffSMTP_USER=\n".encode("utf-8"))
    entorno = {}

    # Act
    load_env_file(archivo, entorno)

    # Assert
    assert entorno["SMTP_USER"] == ""


def test_archivo_inexistente_no_falla(tmp_path):
    # Act
    cargadas = load_env_file(tmp_path / "no-existe.env", {})

    # Assert
    assert cargadas == {}


def test_describe_oculta_credenciales():
    # Arrange
    config = EmailConfig(
        host="smtp.example.com",
        user="persona@example.com",
        password="secreto-largo",
        sender="bot@example.com",
    )

    # Act
    texto = "\n".join(describe(config))

    # Assert
    assert "secreto-largo" not in texto
    assert "persona@example.com" not in texto
    assert "listo para enviar" in texto


def test_describe_marca_configuracion_incompleta():
    # Act
    texto = "\n".join(describe(EmailConfig()))

    # Assert
    assert "INCOMPLETO" in texto


def test_describe_detecta_password_faltante():
    # Arrange
    config = EmailConfig(
        host="smtp.example.com",
        user="persona@example.com",
        sender="bot@example.com",
    )

    # Act
    texto = "\n".join(describe(config))

    # Assert
    assert "falta SMTP_PASSWORD" in texto
    assert is_ready(config) is False


def test_is_ready_con_usuario_y_password():
    # Arrange
    config = EmailConfig(
        host="smtp.example.com",
        user="persona@example.com",
        password="secreto",
        sender="bot@example.com",
    )

    # Act
    listo = is_ready(config)

    # Assert
    assert listo is True
