"""Diagnóstico de la configuración SMTP del envío de informes.

Uso::

    uv run python -m web.email_check
    uv run python -m web.email_check --destino paciente@example.com

Sin ``--destino`` solo describe la configuración (servidor, puerto, seguridad y
remitente) y nunca muestra la contraseña. Con ``--destino`` envía un correo de
prueba para confirmar que las credenciales funcionan.
"""

from __future__ import annotations

import argparse
import sys
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from web.config import load_env_file
from web.email_service import (
    EmailConfig,
    EmailError,
    load_email_config,
    send_message,
    validate_recipient,
)


def _mask_user(user: str) -> str:
    """Oculta la mayor parte de una dirección para mostrarla con seguridad."""
    local, separador, dominio = user.partition("@")
    if not separador:
        return "***"
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}{'*' * max(len(local) - len(visible), 1)}@{dominio}"


def is_ready(config: EmailConfig) -> bool:
    """Indica si hay datos suficientes para intentar un envío."""
    return config.configured and (not config.user or bool(config.password))


def describe(config: EmailConfig) -> list[str]:
    """Devuelve un resumen legible de la configuración, sin secretos."""
    if config.use_ssl:
        seguridad = "SSL"
    elif config.use_tls:
        seguridad = "STARTTLS"
    else:
        seguridad = "sin cifrar (no recomendado)"

    if config.password:
        contrasena = f"definida ({len(config.password)} caracteres)"
    else:
        contrasena = "sin definir"

    if not config.configured:
        estado = "INCOMPLETO (faltan servidor o remitente)"
    elif not is_ready(config):
        estado = "INCOMPLETO (falta SMTP_PASSWORD)"
    else:
        estado = "listo para enviar"

    return [
        f"Servidor:   {config.host or '(sin definir)'}",
        f"Puerto:     {config.port}",
        f"Seguridad:  {seguridad}",
        f"Usuario:    {_mask_user(config.user) if config.user else '(sin definir)'}",
        f"Remitente:  {config.sender or '(sin definir)'}",
        f"Contraseña: {contrasena}",
        f"Estado:     {estado}",
    ]


def _test_message(config: EmailConfig, destino: str) -> EmailMessage:
    """Construye un mensaje mínimo para verificar la entrega."""
    mensaje = EmailMessage()
    mensaje["Subject"] = "Prueba de configuración SMTP — UAO Neumonía"
    mensaje["From"] = formataddr(("UAO Neumonía Grupo 1", config.sender))
    mensaje["To"] = destino
    mensaje.set_content(
        "Este es un correo de prueba de la interfaz UAO Neumonía.\n\n"
        "Si lo recibes, el envío de informes está configurado correctamente.\n"
    )
    return mensaje


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el diagnóstico y devuelve el código de salida."""
    parser = argparse.ArgumentParser(
        description="Verifica la configuración SMTP del envío de informes."
    )
    parser.add_argument(
        "--destino",
        help="Correo que recibirá el mensaje de prueba (omítelo para solo revisar).",
    )
    parser.add_argument(
        "--env",
        type=Path,
        default=None,
        help="Ruta alternativa del archivo .env (por defecto, el de la raíz).",
    )
    args = parser.parse_args(argv)

    cargadas = load_env_file(args.env)
    config = load_email_config()

    print("Configuración SMTP detectada:\n")
    for linea in describe(config):
        print(f"  {linea}")
    if cargadas:
        print(f"\n  Variables leídas de .env: {', '.join(sorted(cargadas))}")

    if not args.destino:
        print("\nAñade --destino <correo> para enviar un mensaje de prueba.")
        return 0 if is_ready(config) else 1

    try:
        destino = validate_recipient(args.destino)
        send_message(config, _test_message(config, destino))
    except (EmailError, ValueError) as error:
        print(f"\nError: {error}", file=sys.stderr)
        return 1

    print(f"\nCorreo de prueba enviado a {destino}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
