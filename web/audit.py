"""Registro de auditoría de acciones sensibles.

Cada inicio de sesión, borrado, exportación o envío de correo deja una fila en
la tabla ``auditoria``. La escritura nunca interrumpe la petición: si la base
falla, el error se registra en el log de Flask y la acción continúa.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from flask import current_app, has_app_context, has_request_context, request

from web import db


def registrar(
    accion: str,
    detalle: str = "",
    usuario: str | None = None,
    ip: str | None = None,
) -> None:
    """Añade un evento a la traza de auditoría.

    Args:
        accion: Identificador corto (``acceso``, ``borrado``, ``exportacion``).
        detalle: Texto libre con contexto.
        usuario: Cuenta responsable. Si se omite, se toma de la sesión.
        ip: Dirección de origen. Si se omite, se toma de la petición.
    """
    if not has_app_context():
        return

    if usuario is None:
        from web.auth import operator_name

        usuario = operator_name()
    if ip is None:
        ip = request.remote_addr if has_request_context() else ""

    try:
        connection = db.get_db()
        connection.execute(
            """
            INSERT INTO auditoria (fecha, usuario, accion, detalle, ip)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(timespec="seconds"),
                usuario,
                accion,
                detalle[:500],
                (ip or "")[:60],
            ),
        )
        connection.commit()
    except sqlite3.Error:
        current_app.logger.exception("No se pudo escribir la auditoría")


def listar(limite: int = 100) -> list[dict]:
    """Devuelve los eventos más recientes, del más nuevo al más antiguo."""
    filas = (
        db.get_db()
        .execute(
            """
        SELECT fecha, usuario, accion, detalle, ip
        FROM auditoria
        ORDER BY id DESC
        LIMIT ?
        """,
            (max(1, int(limite)),),
        )
        .fetchall()
    )
    return [dict(fila) for fila in filas]
