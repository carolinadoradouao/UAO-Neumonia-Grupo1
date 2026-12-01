"""Rutas HTTP de la interfaz web.

Las rutas solo traducen peticiones a llamadas de servicio, eligen la plantilla y
gestionan los mensajes para el usuario. La validación de negocio vive en
``web.forms`` y ``web.service``; el historial clínico pasa por
``web.clinical`` y los documentos por ``web.medical_reports``.
"""

from __future__ import annotations

import io
import sqlite3
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from web import audit, clinical, exports, history, medical_reports, render, service
from web.auth import operator_name
from web.clinical_email import enviar_informe
from web.diagnostico import build_diagnosis
from web.email_service import EmailError, send_report_email
from web.forms import StudyForm
from web.pdf_service import generar_pdf
from web.store import Study, StudyStore

bp = Blueprint("web", __name__)

EVIDENCE_TYPES = frozenset({"original", "heatmap", "anotada"})
EXPORT_FORMATS = frozenset({"csv", "xlsx", "pdf"})


def _store() -> StudyStore:
    """Devuelve el almacén de estudios de la aplicación actual."""
    return current_app.extensions["studies"]


def _get_study(token: str) -> Study:
    """Recupera un estudio o aborta con 404 si no existe."""
    study = _store().get(token)
    if study is None:
        abort(404, description="El estudio no existe o caducó.")
    return study


def _get_analysis(analysis_id: int) -> clinical.Analysis:
    """Recupera un análisis clínico o aborta con 404."""
    analisis = clinical.get_analysis(analysis_id)
    if analisis is None:
        abort(404, description="El análisis no existe en el historial clínico.")
    return analisis


def _reports_dir() -> Path:
    """Directorio donde se escriben los PDF y exportaciones."""
    return Path(current_app.config["REPORTS_DIR"])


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


def _valid_date(value: str | None) -> str:
    """Acepta solo fechas ISO ``YYYY-MM-DD``."""
    texto = (value or "").strip()
    if not texto:
        return ""
    try:
        datetime.strptime(texto, "%Y-%m-%d")
    except ValueError:
        return ""
    return texto


def _history_filters() -> dict:
    """Lee y valida los filtros del historial desde la URL."""
    resultado = (request.args.get("resultado") or "todos").strip()
    orden = (request.args.get("orden") or clinical.DEFAULT_ORDER).strip()
    return {
        "q": (request.args.get("q") or "").strip()[:120],
        "cedula": (request.args.get("cedula") or "").strip()[:20],
        "desde": _valid_date(request.args.get("desde")),
        "hasta": _valid_date(request.args.get("hasta")),
        "resultado": resultado if resultado in clinical.RESULT_FILTERS else "todos",
        "orden": orden if orden in clinical.ORDER_OPTIONS else clinical.DEFAULT_ORDER,
    }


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


@bp.get("/dashboard")
def dashboard():
    """Tablero ejecutivo con indicadores y series temporales."""
    datos = clinical.statistics()
    series = {
        "total": datos["total"],
        "positivos": datos["positivos"],
        "negativos": datos["negativos"],
        "por_dia": datos["por_dia"],
        "por_mes": datos["por_mes"],
        "por_clase": datos["por_clase"],
        "por_sexo": datos["por_sexo"],
        "por_edad": datos["por_edad"],
        "confianza_positivos": datos["confianza_positivos"],
    }
    return render_template(
        "dashboard.html",
        datos=datos,
        series=series,
        cuenta=operator_name(),
    )


@bp.get("/historial")
def historial():
    """Historial clínico con búsqueda, filtros y paginación."""
    filtros = _history_filters()
    pagina = clinical.list_analyses(
        page=request.args.get("page", 1, type=int),
        per_page=current_app.config["PAGE_SIZE"],
        **filtros,
    )
    return render_template(
        "historial.html",
        pagina=pagina,
        filtros=filtros,
        total=clinical.statistics()["total"],
    )


@bp.get("/historial/<int:analysis_id>")
def historial_detalle(analysis_id: int):
    """Ficha completa de un análisis guardado."""
    analisis = _get_analysis(analysis_id)
    return render_template(
        "historial_detalle.html",
        analisis=analisis,
        diagnostico=analisis.diagnostico,
        conclusion=medical_reports.conclusion_clinica(analisis),
        rutas={
            "original": clinical.evidence_path(analisis, "original"),
            "heatmap": clinical.evidence_path(analisis, "heatmap"),
            "anotada": clinical.evidence_path(analisis, "anotada"),
        },
    )


@bp.get("/historial/<int:analysis_id>/resumen")
def historial_resumen(analysis_id: int):
    """Datos del análisis para el modal de vista previa."""
    analisis = _get_analysis(analysis_id)
    return jsonify(
        {
            "id": analisis.id,
            "nombre": analisis.nombre,
            "cedula": analisis.cedula,
            "edad": analisis.edad,
            "sexo": analisis.sexo,
            "fecha": analisis.fecha_texto,
            "condicion": analisis.condicion,
            "probabilidad": round(analisis.probabilidad, 2),
            "positivo": analisis.positivo,
            "usuario": analisis.usuario,
            "observaciones": analisis.observaciones,
            "conclusion": medical_reports.conclusion_clinica(analisis),
            "original": _evidence_url(analisis, "original"),
            "heatmap": _evidence_url(analisis, "heatmap"),
            "detalle": url_for("web.historial_detalle", analysis_id=analisis.id),
        }
    )


def _evidence_url(analisis: clinical.Analysis, tipo: str) -> str | None:
    """URL de una evidencia si el archivo existe."""
    if clinical.evidence_path(analisis, tipo) is None:
        return None
    return url_for("web.evidencia", analysis_id=analisis.id, tipo=tipo)


@bp.get("/evidencias/<int:analysis_id>/<tipo>")
def evidencia(analysis_id: int, tipo: str):
    """Sirve una imagen del historial sin exponer rutas del disco."""
    if tipo not in EVIDENCE_TYPES:
        abort(404)
    analisis = _get_analysis(analysis_id)
    ruta = clinical.evidence_path(analisis, tipo)
    if ruta is None:
        abort(404, description="La imagen no está disponible.")
    return send_file(ruta, mimetype="image/png", conditional=True)


@bp.post("/historial/<int:analysis_id>/borrar")
def borrar_historial(analysis_id: int):
    """Elimina un registro del historial clínico."""
    analisis = clinical.get_analysis(analysis_id)
    if analisis is not None and clinical.delete_analysis(analysis_id):
        audit.registrar(
            "borrado",
            f"Análisis {analysis_id} · documento {analisis.cedula}",
        )
        flash("Registro eliminado del historial clínico.", "exito")
    else:
        flash("No se pudo eliminar el registro.", "error")
    return redirect(url_for("web.historial"), code=303)


@bp.get("/historial/<int:analysis_id>/pdf")
def descargar_informe(analysis_id: int):
    """Genera y descarga el informe clínico profesional."""
    analisis = _get_analysis(analysis_id)
    archivo = medical_reports.generar_reporte_clinico(
        analisis,
        {
            "original": clinical.evidence_path(analisis, "original"),
            "heatmap": clinical.evidence_path(analisis, "heatmap"),
            "anotada": clinical.evidence_path(analisis, "anotada"),
        },
        _reports_dir(),
        generado_por=operator_name(),
    )
    audit.registrar("descarga_informe", f"Análisis {analysis_id}")
    return send_file(
        archivo,
        as_attachment=True,
        download_name=archivo.name,
        mimetype="application/pdf",
    )


@bp.post("/historial/<int:analysis_id>/correo")
def enviar_informe_clinico(analysis_id: int):
    """Envía el informe al paciente con copia al médico."""
    analisis = _get_analysis(analysis_id)
    config = current_app.extensions["email_config"]

    if not analisis.correo:
        flash(
            "El paciente no tiene un correo registrado. No se puede enviar el informe.",
            "error",
        )
        return redirect(
            url_for("web.historial_detalle", analysis_id=analysis_id),
            code=303,
        )

    adjuntos = _attachments(analisis, analysis_id)
    try:
        destinatarios = enviar_informe(config, analisis, adjuntos)
    except EmailError as error:
        flash(str(error), "error")
    except ValueError as error:
        flash(str(error), "error")
    else:
        clinical.mark_sent(analysis_id)
        audit.registrar("envio_correo", f"Análisis {analysis_id} · {destinatarios}")
        flash(f"Informe enviado a {destinatarios}.", "exito")

    return redirect(
        url_for("web.historial_detalle", analysis_id=analysis_id),
        code=303,
    )


def _attachments(analisis: clinical.Analysis, analysis_id: int) -> list[Path]:
    """PDF recién generado más las imágenes disponibles."""
    pdf = medical_reports.generar_reporte_clinico(
        analisis,
        {
            "original": clinical.evidence_path(analisis, "original"),
            "heatmap": clinical.evidence_path(analisis, "heatmap"),
            "anotada": clinical.evidence_path(analisis, "anotada"),
        },
        _reports_dir(),
        generado_por=operator_name(),
    )
    adjuntos = [pdf]
    for tipo in ("original", "heatmap"):
        ruta = clinical.evidence_path(analisis, tipo)
        if ruta is not None:
            adjuntos.append(ruta)
    return adjuntos


@bp.get("/reportes")
def reportes():
    """Centro de reportes estadísticos y exportaciones."""
    datos = clinical.statistics()
    return render_template(
        "reportes.html",
        datos=datos,
        series={
            "total": datos["total"],
            "positivos": datos["positivos"],
            "negativos": datos["negativos"],
            "por_dia": datos["por_dia"],
            "por_mes": datos["por_mes"],
            "por_clase": datos["por_clase"],
            "confianza_positivos": datos["confianza_positivos"],
        },
        eventos=audit.listar(limite=8),
    )


@bp.get("/reportes/exportar/<formato>")
def exportar_reporte(formato: str):
    """Exporta el historial filtrado a CSV, Excel o PDF."""
    if formato not in EXPORT_FORMATS:
        abort(404)

    filtros = _history_filters()
    filas = clinical.all_analyses(**filtros)
    resumen = clinical.summary_for(filas)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    carpeta = _reports_dir()

    if formato == "csv":
        archivo = exports.exportar_csv(filas, carpeta / f"historial_{sello}.csv")
        tipo = "text/csv"
    elif formato == "xlsx":
        archivo = exports.exportar_excel(
            filas,
            resumen,
            carpeta / f"historial_{sello}.xlsx",
        )
        tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        archivo = medical_reports.generar_reporte_estadistico(
            resumen,
            carpeta,
            generado_por=operator_name(),
        )
        tipo = "application/pdf"

    audit.registrar(
        "exportacion",
        f"{formato.upper()} · {len(filas)} registros",
    )
    return send_file(
        archivo,
        as_attachment=True,
        download_name=archivo.name,
        mimetype=tipo,
    )


@bp.get("/auditoria")
def auditoria():
    """Traza de las últimas acciones sensibles."""
    return render_template(
        "auditoria.html",
        eventos=audit.listar(limite=200),
    )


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

    study = replace(study, analysis_id=_registrar_analisis(study))
    token = _store().save(study)
    return redirect(url_for("web.estudio", token=token), code=303)


def _registrar_analisis(study: Study) -> int:
    """Guarda el análisis en el historial clínico sin interrumpir la predicción."""
    try:
        return clinical.save_analysis(study, operator_name())
    except (OSError, sqlite3.Error):
        current_app.logger.exception("No se pudo guardar el análisis clínico")
        flash(
            "El resultado está disponible, pero no se pudo guardar en el "
            "historial clínico.",
            "error",
        )
        return 0


@bp.get("/estudio/<token>")
def estudio(token: str):
    """Muestra el resultado guardado de un estudio."""
    return _render_study(_get_study(token), token)


@bp.get("/estudio/<token>/pdf")
def descargar_pdf(token: str):
    """Genera y descarga el informe PDF del estudio."""
    study = _get_study(token)
    archivo = generar_pdf(study, _reports_dir())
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
        archivo = generar_pdf(study, _reports_dir())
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
    """Guarda una copia CSV del estudio (compatibilidad).

    El historial clínico principal se llena automáticamente al predecir; esta
    ruta conserva la exportación ligera en ``historial.csv``.
    """
    study = _get_study(token)
    try:
        ruta = history.guardar_estudio(study, current_app.config["HISTORIAL_PATH"])
    except OSError as error:
        flash(f"No se pudo guardar el estudio: {error}", "error")
    else:
        flash(f"Copia CSV guardada en {ruta.name}.", "exito")

    return redirect(url_for("web.estudio", token=token), code=303)


def _error(message: str, status: int, cedula: str = ""):
    """Vuelve al formulario con un mensaje de error."""
    return (
        render_template("index.html", error=message, cedula=cedula),
        status,
    )
