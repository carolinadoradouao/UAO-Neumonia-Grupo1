"""Pruebas del envío de informes por correo."""

from __future__ import annotations

from typing import ClassVar

import pytest

from web.email_service import (
    EmailConfig,
    EmailNotConfigured,
    build_message,
    load_email_config,
    send_report_email,
    validate_recipient,
)


def _config(**overrides):
    data = {
        "host": "smtp.test",
        "port": 587,
        "user": "bot@test",
        "password": "secreto",
        "sender": "bot@test",
        "use_tls": True,
        "use_ssl": False,
        "timeout": 5,
    }
    data.update(overrides)
    return EmailConfig(**data)


def test_load_email_config_lee_variables():
    # Act
    config = load_email_config(
        {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "465",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "token",
            "SMTP_USE_SSL": "true",
            "SMTP_USE_TLS": "false",
        }
    )

    # Assert
    assert config.host == "smtp.example.com"
    assert config.port == 465
    assert config.sender == "user@example.com"
    assert config.use_ssl is True
    assert config.use_tls is False
    assert config.configured is True


def test_load_email_config_sin_host_no_esta_configurada():
    # Act
    config = load_email_config({})

    # Assert
    assert config.configured is False


@pytest.mark.parametrize(
    "address",
    ["", "sin-arroba", "a@b", "a b@c.com", "a@b.com\nBcc: evil@x.com"],
)
def test_validate_recipient_rechaza_invalidos(address):
    # Act
    with pytest.raises(ValueError):
        validate_recipient(address)

    # Assert
    assert True


def test_validate_recipient_acepta_direccion():
    # Act
    result = validate_recipient("Ana <ana@example.com>")

    # Assert
    assert result == "ana@example.com"


def test_send_report_email_usa_tls_y_adjunta(make_study, tmp_path, monkeypatch):
    # Arrange
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    _FakeSMTP.instancias.clear()
    monkeypatch.setattr("web.email_service.smtplib.SMTP", _FakeSMTP)

    # Act
    send_report_email(_config(), "ana@example.com", make_study(), pdf)

    # Assert
    assert _FakeSMTP.instancias[-1].starttls_llamado is True
    assert _FakeSMTP.instancias[-1].login_llamado == ("bot@test", "secreto")
    mensaje = _FakeSMTP.instancias[-1].mensaje
    assert mensaje["To"] == "ana@example.com"
    adjuntos = list(mensaje.iter_attachments())
    assert adjuntos and adjuntos[0].get_filename() == "informe.pdf"


def test_send_report_email_sin_configuracion(make_study, tmp_path):
    # Arrange
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    # Act
    with pytest.raises(EmailNotConfigured):
        send_report_email(EmailConfig(), "ana@example.com", make_study(), pdf)

    # Assert
    assert pdf.exists()


def test_send_report_email_exige_password_si_hay_usuario(make_study, tmp_path):
    # Arrange
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    # Act
    with pytest.raises(EmailNotConfigured):
        send_report_email(_config(password=""), "ana@example.com", make_study(), pdf)

    # Assert
    assert pdf.exists()


def test_build_message_incluye_disclaimer(make_study, tmp_path):
    # Arrange
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    # Act
    message = build_message(_config(), "ana@example.com", make_study(), pdf)

    # Assert
    cuerpo = message.get_body(preferencelist=("plain",)).get_content()
    assert "no reemplaza la valoración" in cuerpo
    assert "87.50 %" in cuerpo


class _FakeSMTP:
    """Doble de prueba de ``smtplib.SMTP``."""

    instancias: ClassVar[list] = []

    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.starttls_llamado = False
        self.login_llamado = None
        self.mensaje = None
        _FakeSMTP.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def starttls(self):
        self.starttls_llamado = True

    def login(self, user, password):
        self.login_llamado = (user, password)

    def send_message(self, message):
        self.mensaje = message
