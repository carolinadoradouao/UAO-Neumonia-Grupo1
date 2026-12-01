"""Envío del informe PDF por correo electrónico mediante SMTP.

La configuración se toma de variables de entorno para no versionar credenciales.
Si el servidor SMTP no está configurado, la aplicación lo informa en la interfaz
en lugar de fallar de forma silenciosa.
"""

from __future__ import annotations

import os
import smtplib
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from pathlib import Path
from typing import TYPE_CHECKING

from web.diagnostico import build_diagnosis

if TYPE_CHECKING:
    from web.store import Study

DEFAULT_SMTP_PORT = 587
DEFAULT_SMTP_TIMEOUT = 15.0
DISCLAIMER = (
    "Este informe es una herramienta académica de apoyo diagnóstico y no "
    "reemplaza la valoración de un profesional de la salud."
)
NOT_CONFIGURED_MESSAGE = (
    "El envío por correo no está configurado. Define SMTP_HOST, SMTP_USER, "
    "SMTP_PASSWORD y SMTP_FROM en el archivo .env o en el entorno."
)


class EmailError(RuntimeError):
    """Error base del módulo de correo."""


class EmailNotConfigured(EmailError):
    """El servidor SMTP no tiene la configuración mínima."""


class EmailDeliveryError(EmailError):
    """El servidor SMTP rechazó o no pudo entregar el mensaje."""


@dataclass(frozen=True)
class EmailConfig:
    """Parámetros de conexión SMTP.

    Attributes:
        host: Servidor SMTP. Vacío significa "correo no configurado".
        port: Puerto SMTP.
        user: Usuario de autenticación (opcional).
        password: Contraseña o token de aplicación (opcional).
        sender: Dirección remitente visible.
        use_tls: Inicia STARTTLS antes de autenticar.
        use_ssl: Usa una conexión SMTP sobre SSL desde el inicio.
        timeout: Segundos de espera para las operaciones de red.
    """

    host: str = ""
    port: int = DEFAULT_SMTP_PORT
    user: str = ""
    password: str = ""
    sender: str = ""
    use_tls: bool = True
    use_ssl: bool = False
    timeout: float = DEFAULT_SMTP_TIMEOUT

    @property
    def configured(self) -> bool:
        """Indica si hay servidor y remitente para intentar un envío."""
        return bool(self.host.strip() and self.sender.strip())


def _read_bool(value: str | None, default: bool) -> bool:
    """Interpreta un booleano de entorno."""
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


def load_email_config(environ=None) -> EmailConfig:
    """Construye la configuración SMTP desde el entorno.

    Variables reconocidas: ``SMTP_HOST``, ``SMTP_PORT``, ``SMTP_USER``,
    ``SMTP_PASSWORD``, ``SMTP_FROM``, ``SMTP_USE_TLS``, ``SMTP_USE_SSL`` y
    ``SMTP_TIMEOUT``.

    Args:
        environ: Mapa de variables de entorno. Si se omite, se usa
            ``os.environ``.

    Returns:
        Configuración SMTP lista para usarse.

    Raises:
        ValueError: Si el puerto o el tiempo de espera no son numéricos.
    """
    env = os.environ if environ is None else environ

    host = (env.get("SMTP_HOST") or "").strip()
    user = (env.get("SMTP_USER") or "").strip()
    sender = (env.get("SMTP_FROM") or user).strip()

    try:
        port = int(env.get("SMTP_PORT") or DEFAULT_SMTP_PORT)
    except ValueError as error:
        raise ValueError("SMTP_PORT debe ser un número entero.") from error

    try:
        timeout = float(env.get("SMTP_TIMEOUT") or DEFAULT_SMTP_TIMEOUT)
    except ValueError as error:
        raise ValueError("SMTP_TIMEOUT debe ser un número.") from error

    return EmailConfig(
        host=host,
        port=port,
        user=user,
        password=env.get("SMTP_PASSWORD") or "",
        sender=sender,
        use_tls=_read_bool(env.get("SMTP_USE_TLS"), True),
        use_ssl=_read_bool(env.get("SMTP_USE_SSL"), False),
        timeout=timeout,
    )


def validate_recipient(address: str) -> str:
    """Valida una dirección de correo y descarta inyección de cabeceras.

    Args:
        address: Dirección escrita por el usuario.

    Returns:
        La dirección normalizada (sin nombre visible).

    Raises:
        ValueError: Si la dirección está vacía, contiene saltos de línea o no
            tiene forma de correo.
    """
    candidate = (address or "").strip()
    if not candidate:
        raise ValueError("El paciente no tiene un correo registrado.")
    if "\r" in candidate or "\n" in candidate:
        raise ValueError("El correo contiene caracteres no permitidos.")

    _, parsed = parseaddr(candidate)
    if (
        not parsed
        or "@" not in parsed
        or parsed.startswith("@")
        or parsed.endswith("@")
        or " " in parsed
    ):
        raise ValueError(f"El correo no es válido: {candidate}")

    domain = parsed.rsplit("@", 1)[-1]
    if "." not in domain:
        raise ValueError(f"El correo no es válido: {candidate}")
    return parsed


def build_message(
    config: EmailConfig,
    recipient: str,
    study: Study,
    attachment: Path,
) -> EmailMessage:
    """Construye el mensaje con el informe adjunto.

    Args:
        config: Configuración SMTP (se usa el remitente).
        recipient: Dirección de destino ya validada.
        study: Estudio con los datos del paciente y del resultado.
        attachment: Ruta del PDF generado.

    Returns:
        Mensaje listo para entregarse por SMTP.
    """
    message = EmailMessage()
    message["Subject"] = f"Informe radiológico IA — {study.nombre} ({study.cedula})"
    message["From"] = formataddr(("UAO Neumonía Grupo 1", config.sender))
    message["To"] = recipient

    diagnostico = build_diagnosis(study.label, study.probability, study.regions)
    message.set_content(
        "\n".join(
            [
                f"Hola {study.nombre},",
                "",
                "Adjuntamos el informe generado por la herramienta académica de "
                "detección de neumonía.",
                "",
                f"Paciente: {study.nombre}",
                f"Documento: {study.cedula}",
                f"Diagnóstico del modelo: {diagnostico.condition}",
                f"Probabilidad: {study.probability:.2f} %",
                f"Confianza: {diagnostico.confidence}",
                f"Nivel de riesgo: {diagnostico.risk_label}",
                f"Fecha del análisis: {study.created_at:%d/%m/%Y %H:%M}",
                "",
                f"Resumen: {diagnostico.summary}",
                "",
                DISCLAIMER,
                "",
                "UAO Neumonía Grupo 1",
            ]
        )
    )

    message.add_attachment(
        attachment.read_bytes(),
        maintype="application",
        subtype="pdf",
        filename=attachment.name,
    )
    return message


def send_message(config: EmailConfig, message: EmailMessage) -> None:
    """Entrega por SMTP un mensaje ya construido.

    Args:
        config: Configuración SMTP.
        message: Mensaje con remitente, destinatarios y adjuntos.

    Raises:
        EmailNotConfigured: Si falta ``SMTP_HOST`` o el remitente.
        EmailDeliveryError: Si el servidor rechaza la conexión o el mensaje.
    """
    if not config.configured:
        raise EmailNotConfigured(NOT_CONFIGURED_MESSAGE)
    if config.user and not config.password:
        raise EmailNotConfigured(
            "El usuario SMTP está definido pero falta SMTP_PASSWORD."
        )

    try:
        if config.use_ssl:
            client = smtplib.SMTP_SSL(config.host, config.port, timeout=config.timeout)
        else:
            client = smtplib.SMTP(config.host, config.port, timeout=config.timeout)

        with client:
            if config.use_tls and not config.use_ssl:
                client.starttls()
            if config.user:
                client.login(config.user, config.password)
            client.send_message(message)
    except (smtplib.SMTPException, OSError) as error:
        raise EmailDeliveryError(f"No se pudo enviar el correo: {error}") from error


def send_report_email(
    config: EmailConfig,
    recipient: str,
    study: Study,
    attachment: Path,
) -> None:
    """Envía el informe PDF por correo.

    Args:
        config: Configuración SMTP.
        recipient: Dirección de destino.
        study: Estudio analizado.
        attachment: PDF que se adjunta.

    Raises:
        EmailNotConfigured: Si falta ``SMTP_HOST`` o el remitente.
        EmailDeliveryError: Si el servidor rechaza la conexión o el mensaje.
        ValueError: Si el destinatario no es válido.
    """
    if not config.configured:
        raise EmailNotConfigured(NOT_CONFIGURED_MESSAGE)

    destination = validate_recipient(recipient)
    message = build_message(config, destination, study, attachment)
    send_message(config, message)


def ahora() -> datetime:
    """Devuelve la fecha actual (aislada para pruebas)."""
    return datetime.now()
