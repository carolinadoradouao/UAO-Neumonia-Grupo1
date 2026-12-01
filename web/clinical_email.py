"""Envío del informe clínico al paciente con copia al médico.

Reutiliza la configuración SMTP de ``web.email_service`` y añade los adjuntos
del estudio (PDF e imágenes). Las direcciones se validan antes de construir el
mensaje para impedir inyección de cabeceras.
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from web.clinical import Analysis
from web.email_service import (
    DISCLAIMER,
    EmailConfig,
    EmailDeliveryError,
    EmailNotConfigured,
    validate_recipient,
)
from web.medical_reports import conclusion_clinica


def build_message(
    config: EmailConfig,
    analisis: Analysis,
    adjuntos: list[Path],
    copia: str = "",
) -> EmailMessage:
    """Construye el mensaje con PDF e imágenes adjuntas.

    Args:
        config: Configuración SMTP.
        analisis: Análisis enviado.
        adjuntos: Archivos existentes que se adjuntan.
        copia: Correo del médico, ya validado. Vacío si no hay copia.

    Returns:
        Mensaje listo para entregarse por SMTP.
    """
    mensaje = EmailMessage()
    nombre = " ".join((analisis.nombre or "").split())
    mensaje["Subject"] = f"Informe radiológico IA — {nombre} ({analisis.cedula})"
    mensaje["From"] = formataddr(("UAO Neumonía Grupo 1", config.sender))
    mensaje["To"] = validate_recipient(analisis.correo)
    if copia:
        mensaje["Cc"] = copia

    mensaje.set_content(
        "\n".join(
            [
                f"Hola {analisis.nombre},",
                "",
                "Adjuntamos el informe generado por la herramienta académica de "
                "detección de neumonía, junto con la radiografía y el mapa de "
                "calor del análisis.",
                "",
                f"Paciente: {analisis.nombre}",
                f"Documento: {analisis.cedula}",
                f"Fecha del análisis: {analisis.fecha_texto}",
                f"Diagnóstico del modelo: {analisis.condicion}",
                f"Probabilidad: {analisis.probabilidad:.2f} %",
                f"Responsable: {analisis.usuario}",
                "",
                f"Conclusión: {conclusion_clinica(analisis)}",
                "",
                DISCLAIMER,
                "",
                "UAO Neumonía Grupo 1",
            ]
        )
    )

    for archivo in adjuntos:
        ruta = Path(archivo)
        if not ruta.is_file():
            continue
        tipo = "application" if ruta.suffix.lower() == ".pdf" else "image"
        subtipo = "pdf" if tipo == "application" else "png"
        mensaje.add_attachment(
            ruta.read_bytes(),
            maintype=tipo,
            subtype=subtipo,
            filename=ruta.name,
        )
    return mensaje


def enviar_informe(
    config: EmailConfig,
    analisis: Analysis,
    adjuntos: list[Path],
) -> str:
    """Envía el informe al paciente y, si existe, copia al médico.

    Args:
        config: Configuración SMTP.
        analisis: Análisis a enviar.
        adjuntos: PDF e imágenes que se adjuntan.

    Returns:
        Texto con los destinatarios usados, para mostrar al usuario.

    Raises:
        EmailNotConfigured: Si falta configuración SMTP.
        EmailDeliveryError: Si el servidor rechaza la conexión o el mensaje.
        ValueError: Si el correo del paciente o del médico no es válido.
    """
    if not config.configured:
        raise EmailNotConfigured(
            "El envío por correo no está configurado. Define SMTP_HOST, "
            "SMTP_USER, SMTP_PASSWORD y SMTP_FROM."
        )

    paciente = validate_recipient(analisis.correo)
    medico = ""
    if analisis.correo_medico:
        medico = validate_recipient(analisis.correo_medico)

    mensaje = build_message(config, analisis, adjuntos, copia=medico)

    try:
        if config.use_ssl:
            cliente = smtplib.SMTP_SSL(config.host, config.port, timeout=config.timeout)
        else:
            cliente = smtplib.SMTP(config.host, config.port, timeout=config.timeout)

        with cliente:
            if config.use_tls and not config.use_ssl:
                cliente.starttls()
            if config.user:
                cliente.login(config.user, config.password)
            destinatarios = [paciente, *([medico] if medico else [])]
            cliente.send_message(mensaje, to_addrs=destinatarios)
    except (smtplib.SMTPException, OSError) as error:
        raise EmailDeliveryError(f"No se pudo enviar el correo: {error}") from error

    if medico:
        return f"{paciente} (copia a {medico})"
    return paciente
