"""Endurecimiento básico de la interfaz web local.

Incluye protección CSRF para formularios y cabeceras de seguridad. La
aplicación escucha solo en ``127.0.0.1``, pero un navegador puede ser inducido a
enviar peticiones a ``localhost`` desde otro sitio, por lo que el token CSRF
sigue siendo necesario.
"""

from __future__ import annotations

import hmac
import secrets

from flask import abort, request, session

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FIELD = "csrf_token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def csrf_token() -> str:
    """Devuelve el token CSRF de la sesión, creándolo si no existe."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def _token_enviado() -> str:
    """Extrae el token del formulario o de la cabecera."""
    return request.form.get(CSRF_FIELD) or request.headers.get("X-CSRF-Token") or ""


def init_app(app) -> None:
    """Registra el contexto de plantillas y las comprobaciones globales."""

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def _proteger_csrf():
        if request.method in SAFE_METHODS:
            return None

        esperado = session.get(CSRF_SESSION_KEY) or ""
        enviado = _token_enviado()
        if not esperado or not hmac.compare_digest(esperado, enviado):
            abort(400, description="Token CSRF inválido o ausente.")
        return None

    @app.after_request
    def _cabeceras_de_seguridad(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; "
            "font-src 'self'; script-src 'self'; object-src 'none'; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'self'",
        )
        if request.endpoint != "static":
            response.headers.setdefault("Cache-Control", "no-store")
        return response
