"""Rutas HTTP de la interfaz web.

Las rutas solo traducen peticiones a llamadas de servicio, eligen la plantilla y
gestionan los mensajes para el usuario. La validación de negocio vive en
``web.forms`` y ``web.service``.
"""

from __future__ import annotations

import io

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from web import history, render, service
from web.diagnostico import build_diagnosis
from web.email_service import EmailError, send_report_email
from web.forms import StudyForm
from web.pdf_service import generar_pdf
from web.store import Study, StudyStore

bp = Blueprint("web", __name__)


def _store() -> StudyStore:
    """Devuelve el almacén de estudios de la aplicación actual."""
    return current_app.extensions["studies"]


def _get_study(token: str) -> Study:
    """Recupera un estudio o aborta con 404 si no existe."""
    study = _store().get(token)
    if study is None:
        abort(404, description="El estudio no existe o caducó.")
    return study


def _render_study(study: Study, token: str):
    """Renderiza el resultado de un estudio."""
    return render_template(
        "resultado.html",
        study=study,
        token=token,
        diagnosis=build_diagnosis(study.label, study.probability, study.regions),
        original=render.png_to_data_uri(study.original_png),
        heatmap=render.png_to_data_uri(study.heatmap_png),
        annotated=(
            render.png_to_data_uri(study.annotated_png) if study.annotated_png else None
        ),
    )


@bp.get("/")
def index():
    """Muestra el formulario principal."""
    return render_template("index.html", error=None, cedula="")


@bp.get("/preguntas-frecuentes")
def faq():
    """Muestra las preguntas frecuentes sobre la neumonía."""
    return render_template("faq.html")


@bp.get("/desarrolladores")
def desarrolladores():
    """Presenta al equipo que desarrolló la herramienta."""
    return render_template("desarrolladores.html")


@bp.get("/historial")
def historial():
    """Muestra el historial de estudios guardados."""
    registros = history.leer_historial(current_app.config["HISTORIAL_PATH"])
    return render_template("historial.html", registros=registros)


@bp.post("/historial/<int:indice>/borrar")
def borrar_historial(indice: int):
    """Elimina un registro del historial local."""
    if history.borrar_estudio(current_app.config["HISTORIAL_PATH"], indice):
        flash("Registro eliminado del historial.", "exito")
    else:
        flash("No se pudo eliminar el registro.", "error")

    return redirect(url_for("web.historial"), code=303)


@bp.post("/vista-previa")
def vista_previa():
    """Devuelve una vista previa PNG de la radiografía subida.

    Se usa desde el navegador para previsualizar archivos DICOM, que el
    cliente no puede decodificar por sí mismo.
    """
    upload = request.files.get("imagen")
    if upload is None or not upload.filename:
        return "", 400

    try:
        imagen = service.load_preview_image(upload)
    except ValueError:
        return "", 415

    return send_file(
        io.BytesIO(render.to_png_bytes(imagen)),
        mimetype="image/png",
    )


@bp.post("/predecir")
def predecir():
    """Valida el formulario, predice y redirige al resultado."""
    cedula = (request.form.get("cedula") or "").strip()

    try:
        form = StudyForm.from_request(request)
        upload = request.files.get("imagen")
        if upload is None or not upload.filename:
            raise ValueError("Selecciona una radiografía antes de predecir.")

        prediction = service.predict_upload(upload)
    except ValueError as error:
        return _error(str(error), 400, cedula)
    except FileNotFoundError as error:
        return _error(str(error), 500, cedula)

    study = Study(
        **form.to_dict(),
        label=prediction.label,
        probability=prediction.probability,
        original_png=render.to_png_bytes(prediction.original),
        heatmap_png=render.to_png_bytes(prediction.heatmap),
        regions=prediction.regions,
        annotated_png=(
            render.to_png_bytes(prediction.annotated)
            if prediction.annotated is not None
            else b""
        ),
    )
    token = _store().save(study)
    return redirect(url_for("web.estudio", token=token), code=303)


@bp.get("/estudio/<token>")
def estudio(token: str):
    """Muestra el resultado guardado de un estudio."""
    return _render_study(_get_study(token), token)


@bp.get("/estudio/<token>/pdf")
def descargar_pdf(token: str):
    """Genera y descarga el informe PDF del estudio."""
    study = _get_study(token)
    archivo = generar_pdf(study, current_app.config["REPORTS_DIR"])
    return send_file(
        archivo,
        as_attachment=True,
        download_name=archivo.name,
        mimetype="application/pdf",
    )


@bp.post("/estudio/<token>/correo")
def enviar_correo(token: str):
    """Envía el informe del estudio al correo registrado."""
    study = _get_study(token)
    config = current_app.extensions["email_config"]

    if not study.correo:
        flash(
            "El paciente no tiene un correo registrado. Añádelo en un nuevo "
            "estudio para poder enviar el informe.",
            "error",
        )
        return redirect(url_for("web.estudio", token=token), code=303)

    try:
        archivo = generar_pdf(study, current_app.config["REPORTS_DIR"])
        send_report_email(config, study.correo, study, archivo)
    except EmailError as error:
        flash(str(error), "error")
    except ValueError as error:
        flash(str(error), "error")
    else:
        flash(
            f"Informe enviado a {study.correo}.",
            "exito",
        )

    return redirect(url_for("web.estudio", token=token), code=303)


@bp.post("/estudio/<token>/guardar")
def guardar_estudio(token: str):
    """Añade el estudio al historial CSV local."""
    study = _get_study(token)
    try:
        ruta = history.guardar_estudio(study, current_app.config["HISTORIAL_PATH"])
    except OSError as error:
        flash(f"No se pudo guardar el estudio: {error}", "error")
    else:
        flash(f"Estudio guardado en {ruta.name}.", "exito")

    return redirect(url_for("web.estudio", token=token), code=303)


def _error(message: str, status: int, cedula: str = ""):
    """Vuelve al formulario con un mensaje de error."""
    return (
        render_template("index.html", error=message, cedula=cedula),
        status,
    )
