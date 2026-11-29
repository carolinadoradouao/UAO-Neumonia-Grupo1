"""Generación del informe PDF de un estudio.

El PDF se escribe fuera del repositorio (``instance/reportes`` por defecto) y
todos los datos del paciente se escapan antes de pasarlos a ReportLab, que
interpreta un subconjunto de HTML en ``Paragraph``.
"""

from __future__ import annotations

import io
import re
import time
from datetime import datetime
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    Image as ReportImage,
)
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from web.diagnostico import build_diagnosis

if TYPE_CHECKING:
    from web.store import Study

DISCLAIMER = (
    "Este informe es una herramienta académica de apoyo diagnóstico y no "
    "reemplaza la valoración de un profesional de la salud."
)

_SAFE_FILENAME = re.compile(r"[^0-9A-Za-z_-]+")


def _safe_name(cedula: str) -> str:
    """Convierte la cédula en un fragmento de nombre de archivo seguro."""
    cleaned = _SAFE_FILENAME.sub("", cedula or "")[:32]
    return cleaned or "estudio"


def _paragraph(text: str, style) -> Paragraph:
    """Crea un párrafo escapando el contenido del usuario."""
    safe = escape(str(text)).replace("\n", "<br/>")
    return Paragraph(safe, style)


def conclusion(probability: float) -> str:
    """Devuelve la conclusión textual según la probabilidad."""
    if probability >= 80:
        return "La IA detectó hallazgos compatibles con neumonía con alta confianza."
    if probability >= 50:
        return "La IA encontró hallazgos sospechosos que requieren evaluación médica."
    return "No se encontraron hallazgos compatibles con neumonía."


def generar_pdf(
    study: Study,
    reports_dir: Path | None = None,
    now: datetime | None = None,
) -> Path:
    """Genera el PDF del estudio y devuelve su ruta.

    Args:
        study: Estudio con los datos del paciente y del resultado.
        reports_dir: Directorio de salida. Si se omite, se usa
            ``instance/reportes``.
        now: Fecha usada en el informe (útil en pruebas).

    Returns:
        Ruta absoluta del PDF generado.
    """
    if reports_dir is None:
        from web.config import DEFAULT_REPORTS_DIR

        reports_dir = DEFAULT_REPORTS_DIR

    destino = Path(reports_dir)
    destino.mkdir(parents=True, exist_ok=True)

    fecha = now or datetime.now()
    timestamp = fecha.strftime("%Y%m%d_%H%M%S")
    archivo = destino / f"reporte_{_safe_name(study.cedula)}_{timestamp}.pdf"

    diagnostico = build_diagnosis(study.label, study.probability, study.regions)

    estilos = getSampleStyleSheet()
    contenido = [
        Paragraph("INFORME DE ANÁLISIS RADIOLÓGICO IA", estilos["Title"]),
        Spacer(1, 20),
        _paragraph(
            f"Fecha: {fecha:%d/%m/%Y %H:%M:%S}",
            estilos["Normal"],
        ),
        Spacer(1, 10),
        Paragraph("DATOS DEL PACIENTE", estilos["Heading2"]),
        _paragraph(f"Documento: {study.cedula}", estilos["Normal"]),
        _paragraph(f"Nombre: {study.nombre}", estilos["Normal"]),
        _paragraph(f"Edad: {study.edad}", estilos["Normal"]),
        _paragraph(f"Sexo: {study.sexo}", estilos["Normal"]),
        _paragraph(f"Correo: {study.correo or 'No registrado'}", estilos["Normal"]),
        _paragraph(
            f"Teléfono: {study.telefono or 'No registrado'}",
            estilos["Normal"],
        ),
        _paragraph(
            f"Médico tratante: {study.medico or 'No registrado'}",
            estilos["Normal"],
        ),
        _paragraph(
            f"Observaciones: {study.observaciones or 'Sin observaciones'}",
            estilos["Normal"],
        ),
        Spacer(1, 20),
        Paragraph("RESULTADO DEL ANÁLISIS", estilos["Heading2"]),
        _paragraph(f"Diagnóstico IA: {diagnostico.condition}", estilos["Normal"]),
        _paragraph(
            f"Probabilidad: {study.probability:.2f} %",
            estilos["Normal"],
        ),
        _paragraph(f"Confianza: {diagnostico.confidence}", estilos["Normal"]),
        _paragraph(f"Nivel de riesgo: {diagnostico.risk_label}", estilos["Normal"]),
    ]

    if study.annotated_png:
        contenido.extend(
            [
                Spacer(1, 10),
                Paragraph(
                    "RADIOGRAFÍA CON REGIONES SEÑALADAS",
                    estilos["Heading2"],
                ),
                Spacer(1, 6),
                ReportImage(
                    io.BytesIO(study.annotated_png),
                    width=320,
                    height=320,
                ),
            ]
        )

    contenido.extend(
        [
            Spacer(1, 20),
            Paragraph("LECTURA DETALLADA", estilos["Heading2"]),
            _paragraph(diagnostico.summary, estilos["Normal"]),
            Spacer(1, 10),
            Paragraph("Hallazgos", estilos["Heading3"]),
        ]
    )
    contenido.extend(
        _paragraph(f"• {hallazgo}", estilos["Normal"])
        for hallazgo in diagnostico.findings
    )

    if diagnostico.regions:
        contenido.extend(
            [
                Spacer(1, 10),
                Paragraph("Regiones señaladas", estilos["Heading3"]),
            ]
        )
        contenido.extend(
            _paragraph(
                f"• Región {region.number}: {region.location}, "
                f"{region.extent}, atención {region.attention:.0f} %",
                estilos["Normal"],
            )
            for region in diagnostico.regions
        )

    contenido.extend(
        [
            Spacer(1, 10),
            Paragraph("Recomendaciones", estilos["Heading3"]),
        ]
    )
    contenido.extend(
        _paragraph(f"• {recomendacion}", estilos["Normal"])
        for recomendacion in diagnostico.recommendations
    )

    contenido.extend(
        [
            Spacer(1, 10),
            Paragraph("Signos de alarma", estilos["Heading3"]),
        ]
    )
    contenido.extend(
        _paragraph(f"• {alarma}", estilos["Normal"]) for alarma in diagnostico.alarms
    )

    contenido.extend(
        [
            Spacer(1, 12),
            _paragraph(diagnostico.limitations, estilos["Italic"]),
            Spacer(1, 25),
            _paragraph(DISCLAIMER, estilos["Italic"]),
        ]
    )

    documento = SimpleDocTemplate(str(archivo), pagesize=letter)
    documento.build(contenido)
    return archivo


def limpiar_reportes(
    reports_dir: Path,
    dias: int,
    now: float | None = None,
) -> int:
    """Elimina los PDF generados más antiguos que ``dias``.

    Args:
        reports_dir: Directorio donde se generan los informes.
        dias: Antigüedad máxima en días. ``0`` desactiva la limpieza.
        now: Marca de tiempo actual (útil en pruebas).

    Returns:
        Número de archivos eliminados.
    """
    if dias <= 0:
        return 0

    directorio = Path(reports_dir)
    if not directorio.is_dir():
        return 0

    limite = (now if now is not None else time.time()) - dias * 86_400
    eliminados = 0
    for archivo in directorio.glob("reporte_*.pdf"):
        try:
            if archivo.stat().st_mtime < limite:
                archivo.unlink()
                eliminados += 1
        except OSError:
            continue
    return eliminados
