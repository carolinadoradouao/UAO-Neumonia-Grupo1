"""Interfaz web local para la detección rápida de neumonía.

Expone una *application factory* que sirve un formulario de carga, devuelve el
resultado de la predicción con el mapa de calor Grad-CAM, registra el análisis
en el historial clínico, genera informes PDF, los envía por correo y ofrece un
tablero ejecutivo. La lógica de dominio permanece en ``src/``: esta capa solo la
consume.
"""

from __future__ import annotations

import mimetypes

from flask import Flask, render_template

from web import auth, db
from web.config import load_config
from web.email_service import load_email_config
from web.pdf_service import limpiar_reportes
from web.routes import bp
from web.security import init_app as init_security
from web.store import StudyStore


def create_app(config=None) -> Flask:
    """Construye y configura la aplicación Flask.

    Args:
        config: Diccionario opcional que sobreescribe la configuración derivada
            del entorno (útil en pruebas). Acepta además ``EMAIL_CONFIG`` para
            inyectar una configuración SMTP.

    Returns:
        Aplicación Flask con los blueprints y el historial clínico listos.
    """
    app = Flask(__name__)
    mimetypes.add_type("font/woff2", ".woff2")
    app.config.update(load_config())
    if config is not None:
        app.config.update(config)

    init_security(app)
    db.init_app(app)
    db.init_database(app)
    auth.init_app(app)

    app.extensions["studies"] = StudyStore(
        ttl_seconds=app.config["STUDY_TTL_SECONDS"],
        max_entries=app.config["MAX_STUDIES"],
    )
    email_config = None if config is None else config.get("EMAIL_CONFIG")
    app.extensions["email_config"] = email_config or load_email_config()

    app.register_blueprint(auth.bp)
    app.register_blueprint(bp)
    _preparar_directorios(app)
    _registrar_errores(app)
    return app


def _preparar_directorios(app: Flask) -> None:
    """Crea los directorios de artefactos y aplica la retención configurada."""
    app.config["REPORTS_DIR"].mkdir(parents=True, exist_ok=True)
    app.config["HISTORIAL_PATH"].parent.mkdir(parents=True, exist_ok=True)
    app.config["EVIDENCE_DIR"].mkdir(parents=True, exist_ok=True)
    limpiar_reportes(
        app.config["REPORTS_DIR"],
        app.config["REPORT_RETENTION_DAYS"],
    )


def _registrar_errores(app: Flask) -> None:
    """Registra páginas de error amables para el usuario."""

    @app.errorhandler(400)
    def _bad_request(error):
        mensaje = getattr(error, "description", "Petición inválida.")
        return render_template("error.html", mensaje=mensaje), 400

    @app.errorhandler(401)
    def _unauthorized(error):
        mensaje = getattr(error, "description", "Inicia sesión para continuar.")
        return render_template("error.html", mensaje=mensaje), 401

    @app.errorhandler(404)
    def _not_found(error):
        mensaje = getattr(
            error,
            "description",
            "La página o el estudio solicitado no existe.",
        )
        return render_template("error.html", mensaje=mensaje), 404

    @app.errorhandler(413)
    def _payload_too_large(_error):
        message = f"El archivo supera el límite de {app.config['MAX_UPLOAD_MB']} MB."
        return render_template("index.html", error=message, cedula=""), 413

    @app.errorhandler(500)
    def _internal_error(_error):
        return (
            render_template(
                "error.html",
                mensaje="Ocurrió un error interno. Revisa la consola del "
                "servidor para más detalles.",
            ),
            500,
        )
