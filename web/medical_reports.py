"""Reportes PDF profesionales del historial clínico.

Dos documentos comparten el mismo lenguaje visual:

* ``generar_reporte_clinico`` — informe individual con datos del paciente,
  resultado, imágenes, conclusión automática y aviso legal.
* ``generar_reporte_estadistico`` — resumen ejecutivo con indicadores y
  gráficas de barras incrustadas.

Todo el texto del paciente se escapa antes de llegar a ReportLab.
"""

from __future__ import annotations

import io
import re
from datetime import datetime
from html import escape
from pathlib import Path

from PIL import Image
from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as ReportImage,
)
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from web.clinical import Analysis

TEAL = colors.HexColor("#0f766e")
INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#52606d")
LIGHT = colors.HexColor("#f0f4f3")
AMBER = colors.HexColor("#fef3c7")
AMBER_TEXT = colors.HexColor("#b45309")
RED = colors.HexColor("#b42318")

DISCLAIMER = (
    "AVISO LEGAL: este informe es una ayuda diagnóstica generada por un "
    "modelo académico de inteligencia artificial. No constituye un diagnóstico "
    "médico definitivo ni reemplaza la valoración, el criterio y la conducta de "
    "un profesional de la salud. Toda decisión clínica debe ser tomada por "
    "personal médico calificado a partir del cuadro clínico completo."
)

_SAFE_FILENAME = re.compile(r"[^0-9A-Za-z_-]+")


def _safe_name(value: str) -> str:
    """Convierte un texto en un fragmento seguro para el nombre del archivo."""
    limpio = _SAFE_FILENAME.sub("", value or "")[:32]
    return limpio or "estudio"


def _styles() -> dict:
    """Devuelve los estilos usados por los dos informes."""
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle(
            "TituloInforme",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            textColor=INK,
            alignment=0,
            spaceAfter=4,
        ),
        "subtitulo": ParagraphStyle(
            "SubtituloInforme",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=MUTED,
        ),
        "seccion": ParagraphStyle(
            "SeccionInforme",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=TEAL,
            spaceBefore=10,
            spaceAfter=6,
        ),
        "cuerpo": ParagraphStyle(
            "CuerpoInforme",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=INK,
        ),
        "pequeno": ParagraphStyle(
            "PequenoInforme",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10.5,
            textColor=MUTED,
        ),
        "leyenda": ParagraphStyle(
            "LeyendaInforme",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=MUTED,
            alignment=1,
        ),
        "kpi": ParagraphStyle(
            "KpiInforme",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=TEAL,
            alignment=1,
        ),
        "kpi_etiqueta": ParagraphStyle(
            "KpiEtiqueta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=MUTED,
            alignment=1,
        ),
        "kpi_positivo": ParagraphStyle(
            "KpiPositivo",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=RED,
            alignment=1,
        ),
        "kpi_negativo": ParagraphStyle(
            "KpiNegativo",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=TEAL,
            alignment=1,
        ),
        "kpi_ambar": ParagraphStyle(
            "KpiAmbar",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=AMBER_TEXT,
            alignment=1,
        ),
        "positivo": ParagraphStyle(
            "PositivoInforme",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10.5,
            textColor=RED,
            alignment=1,
        ),
        "negativo": ParagraphStyle(
            "NegativoInforme",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10.5,
            textColor=TEAL,
            alignment=1,
        ),
        "aviso": ParagraphStyle(
            "AvisoLegal",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=7.8,
            leading=10.5,
            textColor=INK,
        ),
    }


def _paragraph(text: str, style) -> Paragraph:
    """Crea un párrafo escapando el contenido del usuario."""
    seguro = escape(str(text)).replace("\n", "<br/>")
    return Paragraph(seguro, style)


def _logo() -> Drawing:
    """Dibuja el logo vectorial del sistema (círculo con cruz médica)."""
    dibujo = Drawing(46, 46)
    dibujo.add(Circle(23, 23, 21, fillColor=TEAL, strokeColor=None))
    dibujo.add(Line(23, 13, 23, 33, strokeColor=colors.white, strokeWidth=2.6))
    dibujo.add(Line(13, 23, 33, 23, strokeColor=colors.white, strokeWidth=2.6))
    dibujo.add(Circle(23, 23, 2.2, fillColor=colors.white, strokeColor=None))
    return dibujo


def _cabecera(titulo: str, folio: str, estilos: dict) -> Table:
    """Compone la cabecera con logo, título y folio."""
    texto = [
        _paragraph(titulo, estilos["titulo"]),
        _paragraph(folio, estilos["subtitulo"]),
    ]
    tabla = Table(
        [[_logo(), texto]],
        colWidths=[1.6 * cm, 15.4 * cm],
    )
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 1.2, TEAL),
            ]
        )
    )
    return tabla


def _imagen(ruta: Path, ancho_max: float, alto_max: float):
    """Escala una imagen respetando su proporción, o devuelve ``None``."""
    if not ruta or not Path(ruta).is_file():
        return None
    with Image.open(ruta) as imagen:
        ancho, alto = imagen.size
    if not ancho or not alto:
        return None
    escala = min(ancho_max / ancho, alto_max / alto)
    return ReportImage(
        str(ruta),
        width=ancho * escala,
        height=alto * escala,
    )


def conclusion_clinica(analisis: Analysis) -> str:
    """Redacta la conclusión médica a partir de la predicción.

    Args:
        analisis: Análisis persistido.

    Returns:
        Párrafo conclusionario en español.
    """
    probabilidad = analisis.probabilidad
    if not analisis.positivo:
        return (
            "El modelo no identifica patrones radiológicos compatibles con "
            f"neumonía (confianza del {probabilidad:.2f} % en la clase "
            "«sin signos de neumonía»). Una radiografía normal no descarta una "
            "infección incipiente: si los síntomas persisten, se recomienda "
            "repetir la valoración clínica y correlacionar con el cuadro del "
            "paciente."
        )
    if probabilidad >= 80:
        return (
            "Los hallazgos son compatibles con neumonía y el modelo los "
            f"detecta con alta confianza ({probabilidad:.2f} %). Se sugiere "
            "correlación clínica inmediata, valoración médica presencial y "
            "estudios complementarios según criterio del profesional tratante."
        )
    if probabilidad >= 50:
        return (
            "El modelo identifica hallazgos sugestivos de neumonía, aunque no "
            f"concluyentes ({probabilidad:.2f} % de confianza). Se recomienda "
            "evaluación médica para confirmar o descartar el hallazgo y "
            "vigilancia de la evolución clínica."
        )
    return (
        "El modelo reporta una señal débil de neumonía "
        f"({probabilidad:.2f} % de confianza). El resultado debe interpretarse "
        "con cautela y siempre junto al examen físico, los síntomas y los "
        "antecedentes del paciente."
    )


def generar_reporte_clinico(
    analisis: Analysis,
    rutas: dict[str, Path | None],
    destino: Path,
    generado_por: str = "",
    now: datetime | None = None,
) -> Path:
    """Genera el informe clínico individual en PDF.

    Args:
        analisis: Análisis con los datos del paciente y del resultado.
        rutas: Rutas de las imágenes (``original``, ``heatmap``, ``anotada``).
        destino: Directorio donde se escribe el PDF.
        generado_por: Cuenta que solicita el informe.
        now: Fecha del documento (útil en pruebas).

    Returns:
        Ruta del PDF generado.
    """
    carpeta = Path(destino)
    carpeta.mkdir(parents=True, exist_ok=True)
    fecha = now or datetime.now()
    archivo = carpeta / (
        f"informe_clinico_{_safe_name(analisis.cedula)}_"
        f"{analisis.id}_{fecha:%Y%m%d_%H%M%S}.pdf"
    )

    estilos = _styles()
    diagnostico = analisis.diagnostico
    contenido = [
        _cabecera(
            "Informe clínico de radiología asistida por IA",
            f"Folio #{analisis.id:06d} · Generado el {fecha:%d/%m/%Y %H:%M}",
            estilos,
        ),
        Spacer(1, 12),
        _paragraph("DATOS DEL PACIENTE", estilos["seccion"]),
        _tabla_paciente(analisis, estilos),
        Spacer(1, 6),
        _paragraph("RESULTADO DEL ANÁLISIS", estilos["seccion"]),
        _tabla_resultado(analisis, diagnostico, estilos),
        Spacer(1, 8),
        _paragraph("ESTUDIO DE IMAGEN", estilos["seccion"]),
        _tabla_imagenes(rutas, estilos),
    ]

    contenido.extend(
        [
            Spacer(1, 8),
            _paragraph("INTERPRETACIÓN", estilos["seccion"]),
            _paragraph(diagnostico.summary, estilos["cuerpo"]),
        ]
    )
    contenido.extend(
        _paragraph(f"• {hallazgo}", estilos["cuerpo"])
        for hallazgo in diagnostico.findings
    )

    contenido.extend(
        [
            Spacer(1, 8),
            _paragraph("CONCLUSIÓN MÉDICA", estilos["seccion"]),
            _paragraph(conclusion_clinica(analisis), estilos["cuerpo"]),
            Spacer(1, 6),
            _paragraph("Recomendaciones", estilos["cuerpo"]),
        ]
    )
    contenido.extend(
        _paragraph(f"• {recomendacion}", estilos["cuerpo"])
        for recomendacion in diagnostico.recommendations
    )

    contenido.extend(
        [
            Spacer(1, 10),
            _aviso_legal(estilos),
        ]
    )

    documento = SimpleDocTemplate(
        str(archivo),
        pagesize=letter,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.8 * cm,
        title=f"Informe clínico {analisis.nombre}",
        author="UAO Neumonía Grupo 1",
    )
    documento.build(
        contenido,
        onFirstPage=lambda lienzo, doc: _pie(lienzo, doc, generado_por, fecha),
        onLaterPages=lambda lienzo, doc: _pie(lienzo, doc, generado_por, fecha),
    )
    return archivo


def _tabla_paciente(analisis: Analysis, estilos: dict) -> Table:
    """Tabla de dos columnas con la ficha del paciente."""
    filas = [
        ["Nombre", analisis.nombre, "Documento", analisis.cedula],
        ["Edad", f"{analisis.edad} años", "Género", analisis.sexo],
        [
            "Fecha del análisis",
            analisis.fecha_texto,
            "Teléfono",
            analisis.telefono or "—",
        ],
        ["Correo", analisis.correo or "—", "Médico", analisis.medico or "—"],
        ["Observaciones", analisis.observaciones or "Sin observaciones", "", ""],
    ]
    datos = [
        [_paragraph(celda, estilos["pequeno"]) if celda else "" for celda in fila]
        for fila in filas
    ]
    tabla = Table(datos, colWidths=[2.6 * cm, 6.6 * cm, 2.8 * cm, 5 * cm])
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                ("BACKGROUND", (2, 0), (2, -2), LIGHT),
                ("SPAN", (1, 4), (3, 4)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9e2ec")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return tabla


def _tabla_resultado(analisis: Analysis, diagnostico, estilos: dict) -> Table:
    """Tabla con la clase, probabilidad y nivel de riesgo."""
    color = RED if analisis.positivo else TEAL
    filas = [
        [
            _paragraph("Resultado obtenido", estilos["pequeno"]),
            _paragraph(analisis.condicion, estilos["cuerpo"]),
            _paragraph("Probabilidad", estilos["pequeno"]),
            _paragraph(f"{analisis.probabilidad:.2f} %", estilos["cuerpo"]),
        ],
        [
            _paragraph("Confianza", estilos["pequeno"]),
            _paragraph(diagnostico.confidence, estilos["cuerpo"]),
            _paragraph("Nivel de riesgo", estilos["pequeno"]),
            _paragraph(diagnostico.risk_label, estilos["cuerpo"]),
        ],
    ]
    tabla = Table(filas, colWidths=[3.2 * cm, 6.2 * cm, 3 * cm, 4.6 * cm])
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT),
                ("TEXTCOLOR", (1, 0), (1, 0), color),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9e2ec")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tabla


def _tabla_imagenes(rutas: dict[str, Path | None], estilos: dict) -> Table:
    """Coloca radiografía original y mapa de calor lado a lado."""
    original = _imagen(rutas.get("original"), 7.2 * cm, 8.4 * cm)
    heatmap = _imagen(rutas.get("heatmap"), 7.2 * cm, 8.4 * cm)
    celdas = []
    leyendas = []
    for titulo, imagen in (
        ("Radiografía original", original),
        ("Mapa de calor Grad-CAM", heatmap),
    ):
        celdas.append(imagen or _paragraph("Imagen no disponible", estilos["pequeno"]))
        leyendas.append(_paragraph(titulo, estilos["leyenda"]))

    tabla = Table([celdas, leyendas], colWidths=[8.5 * cm, 8.5 * cm])
    tabla.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, 0), 0.4, colors.HexColor("#d9e2ec")),
                ("INNERGRID", (0, 0), (-1, 0), 0.4, colors.HexColor("#d9e2ec")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
            ]
        )
    )
    return KeepTogether([tabla])


def _aviso_legal(estilos: dict) -> Table:
    """Caja destacada con el aviso legal obligatorio."""
    tabla = Table(
        [[_paragraph(DISCLAIMER, estilos["aviso"])]],
        colWidths=[17 * cm],
    )
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), AMBER),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#d97706")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tabla


def _pie(lienzo, documento, usuario: str, fecha: datetime) -> None:
    """Dibuja el pie de página con folio, fecha y responsable."""
    lienzo.saveState()
    lienzo.setStrokeColor(colors.HexColor("#d9e2ec"))
    lienzo.setLineWidth(0.5)
    lienzo.line(2 * cm, 1.5 * cm, letter[0] - 2 * cm, 1.5 * cm)
    lienzo.setFont("Helvetica", 7.5)
    lienzo.setFillColor(MUTED)
    lienzo.drawString(
        2 * cm,
        1.05 * cm,
        "UAO Neumonía Grupo 1 · Documento académico de apoyo diagnóstico",
    )
    responsable = f" · Responsable: {usuario}" if usuario else ""
    lienzo.drawRightString(
        letter[0] - 2 * cm,
        1.05 * cm,
        f"{fecha:%d/%m/%Y %H:%M}{responsable} · Página {documento.page}",
    )
    lienzo.restoreState()


def generar_reporte_estadistico(
    datos: dict,
    destino: Path,
    generado_por: str = "",
    now: datetime | None = None,
) -> Path:
    """Genera el reporte ejecutivo con indicadores y gráficas.

    Args:
        datos: Resultado de ``web.clinical.statistics``.
        destino: Directorio de salida.
        generado_por: Cuenta que solicita el reporte.
        now: Fecha del documento (útil en pruebas).

    Returns:
        Ruta del PDF generado.
    """
    carpeta = Path(destino)
    carpeta.mkdir(parents=True, exist_ok=True)
    fecha = now or datetime.now()
    archivo = carpeta / f"reporte_estadistico_{fecha:%Y%m%d_%H%M%S}.pdf"

    estilos = _styles()
    contenido = [
        _cabecera(
            "Reporte estadístico de neumonía",
            f"Generado el {fecha:%d/%m/%Y %H:%M} · UAO Neumonía Grupo 1",
            estilos,
        ),
        Spacer(1, 12),
        _paragraph("INDICADORES GENERALES", estilos["seccion"]),
        _tabla_kpis(datos, estilos),
        _paragraph(
            "Rojo: casos positivos (enfermos). "
            "Verde: casos negativos (personas sanas).",
            estilos["leyenda"],
        ),
        Spacer(1, 10),
        _paragraph("CASOS POSITIVOS Y NEGATIVOS POR MES", estilos["seccion"]),
        _grafica_mensual(datos["por_mes"]),
        Spacer(1, 6),
        _paragraph(
            "CASOS POSITIVOS Y NEGATIVOS POR DÍA (ÚLTIMOS 14 DÍAS)",
            estilos["seccion"],
        ),
        _grafica_diaria(datos["por_dia"]),
        PageBreak(),
        _paragraph("DETALLE MENSUAL", estilos["seccion"]),
        _tabla_meses(datos["por_mes"], estilos),
        Spacer(1, 10),
        _puntos_clave(datos, estilos),
        Spacer(1, 10),
        _aviso_legal(estilos),
    ]

    documento = SimpleDocTemplate(
        str(archivo),
        pagesize=letter,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.8 * cm,
        title="Reporte estadístico de neumonía",
        author="UAO Neumonía Grupo 1",
    )
    documento.build(
        contenido,
        onFirstPage=lambda lienzo, doc: _pie(lienzo, doc, generado_por, fecha),
        onLaterPages=lambda lienzo, doc: _pie(lienzo, doc, generado_por, fecha),
    )
    return archivo


def _tabla_kpis(datos: dict, estilos: dict) -> Table:
    """Cuatro tarjetas de indicadores en una tabla."""
    celdas = []
    etiquetas = []
    for etiqueta, valor, estilo in (
        ("Pacientes analizados", f"{datos['total']}", "kpi"),
        ("Casos positivos (enfermos)", f"{datos['positivos']}", "kpi_positivo"),
        ("Casos negativos (sanos)", f"{datos['negativos']}", "kpi_negativo"),
        ("Neumonía detectada", f"{datos['porcentaje']:.2f} %", "kpi_ambar"),
    ):
        celdas.append(_paragraph(valor, estilos[estilo]))
        etiquetas.append(_paragraph(etiqueta, estilos["kpi_etiqueta"]))

    tabla = Table([celdas, etiquetas], colWidths=[4.25 * cm] * 4)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("BOX", (0, 0), (0, -1), 0.4, colors.HexColor("#d9e2ec")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9e2ec")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
            ]
        )
    )
    return tabla


def _bar_chart(etiquetas: list[str], positivos: list[int], negativos: list[int]):
    """Construye una gráfica de barras apiladas de positivos y negativos.

    La altura total de cada barra es el número de análisis del periodo; el
    segmento rojo son los casos positivos y el verde los negativos. Así se lee
    de un vistazo la carga asistencial y la proporción de neumonía.

    ReportLab no ofrece barras apiladas en ``VerticalBarChart``, así que las
    barras se dibujan a mano para conservar la misma lectura que la web.
    """
    ancho, alto = 460, 190
    x0, y0 = 46, 46
    ancho_grafica, alto_grafica = 388, 118
    dibujo = Drawing(ancho, alto)

    totales = [
        positivo + negativo
        for positivo, negativo in zip(positivos, negativos, strict=True)
    ]
    maximo = max([1, *totales])
    paso = next(
        (
            candidato
            for candidato in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)
            if candidato >= maximo / 4
        ),
        maximo,
    )
    eje_max = (maximo + paso - 1) // paso * paso

    for valor in range(0, eje_max + 1, paso):
        y = y0 + (valor / eje_max) * alto_grafica
        dibujo.add(
            Line(
                x0,
                y,
                x0 + ancho_grafica,
                y,
                strokeColor=colors.HexColor("#dfe5e1"),
                strokeWidth=0.4,
            )
        )
        dibujo.add(
            String(
                x0 - 6,
                y - 2,
                str(valor),
                fontName="Helvetica",
                fontSize=6.5,
                textAnchor="end",
                fillColor=MUTED,
            )
        )
    dibujo.add(
        Line(
            x0,
            y0,
            x0,
            y0 + alto_grafica,
            strokeColor=MUTED,
            strokeWidth=0.6,
        )
    )

    espacio = ancho_grafica / len(etiquetas) if etiquetas else ancho_grafica
    barra = min(espacio * 0.62, 22)
    for indice, etiqueta in enumerate(etiquetas):
        positivos_fila = positivos[indice]
        negativos_fila = negativos[indice]
        x = x0 + espacio * indice + (espacio - barra) / 2
        altura_negativos = (negativos_fila / eje_max) * alto_grafica
        altura_positivos = (positivos_fila / eje_max) * alto_grafica
        if altura_negativos:
            dibujo.add(
                Rect(
                    x,
                    y0,
                    barra,
                    altura_negativos,
                    fillColor=TEAL,
                    strokeColor=colors.white,
                    strokeWidth=0.4,
                )
            )
        if altura_positivos:
            dibujo.add(
                Rect(
                    x,
                    y0 + altura_negativos,
                    barra,
                    altura_positivos,
                    fillColor=RED,
                    strokeColor=colors.white,
                    strokeWidth=0.4,
                )
            )
        dibujo.add(
            String(
                x + barra / 2,
                y0 - 10,
                etiqueta,
                fontName="Helvetica",
                fontSize=6.5,
                textAnchor="middle",
                fillColor=INK,
            )
        )

    dibujo.add(Rect(46, 12, 8, 8, fillColor=RED, strokeColor=None))
    dibujo.add(
        String(
            58,
            14,
            "Positivos (enfermos)",
            fontName="Helvetica",
            fontSize=7.5,
            fillColor=INK,
        )
    )
    dibujo.add(Rect(190, 12, 8, 8, fillColor=TEAL, strokeColor=None))
    dibujo.add(
        String(
            202,
            14,
            "Negativos (sanos)",
            fontName="Helvetica",
            fontSize=7.5,
            fillColor=INK,
        )
    )
    return dibujo


def _grafica_mensual(serie: list[dict]):
    """Gráfica de los últimos doce meses."""
    return _bar_chart(
        [item["mes"][2:] for item in serie],
        [item["positivos"] for item in serie],
        [item["total"] - item["positivos"] for item in serie],
    )


def _grafica_diaria(serie: list[dict]):
    """Gráfica de los últimos catorce días."""
    return _bar_chart(
        [item["fecha"][5:] for item in serie],
        [item["positivos"] for item in serie],
        [item["total"] - item["positivos"] for item in serie],
    )


def _tabla_meses(serie: list[dict], estilos: dict) -> Table:
    """Tabla mensual con totales, positivos y porcentaje."""
    filas = [
        [
            _paragraph("Mes", estilos["pequeno"]),
            _paragraph("Análisis", estilos["pequeno"]),
            _paragraph("Positivos", estilos["pequeno"]),
            _paragraph("Negativos", estilos["pequeno"]),
            _paragraph("% neumonía", estilos["pequeno"]),
        ]
    ]
    for item in serie:
        negativos = item["total"] - item["positivos"]
        porcentaje = (item["positivos"] / item["total"] * 100) if item["total"] else 0
        filas.append(
            [
                _paragraph(item["mes"], estilos["pequeno"]),
                _paragraph(str(item["total"]), estilos["pequeno"]),
                _paragraph(str(item["positivos"]), estilos["positivo"]),
                _paragraph(str(negativos), estilos["negativo"]),
                _paragraph(f"{porcentaje:.1f} %", estilos["pequeno"]),
            ]
        )

    tabla = Table(filas, colWidths=[4 * cm, 3.2 * cm, 3.2 * cm, 3.2 * cm, 3.4 * cm])
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9e2ec")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ]
        )
    )
    return tabla


def _puntos_clave(datos: dict, estilos: dict) -> KeepTogether:
    """Lista de conclusiones ejecutivas del reporte."""
    total = datos["total"]
    if total == 0:
        texto = (
            "Todavía no hay análisis registrados. El tablero se completará "
            "automáticamente a medida que se procesen radiografías."
        )
    else:
        texto = (
            f"Se han analizado {total} pacientes: {datos['positivos']} "
            f"presentaron hallazgos compatibles con neumonía "
            f"({datos['porcentaje']:.2f} %) y {datos['negativos']} no "
            "mostraron signos de la enfermedad (personas sanas). Las series "
            "mensuales permiten observar la tendencia y priorizar campañas "
            "de tamizaje."
        )

    return KeepTogether(
        [
            _paragraph("LECTURA EJECUTIVA", estilos["seccion"]),
            _paragraph(texto, estilos["cuerpo"]),
        ]
    )


def pdf_en_memoria(contenido: bytes) -> io.BytesIO:
    """Envuelve bytes de PDF en un flujo listo para ``send_file``."""
    return io.BytesIO(contenido)
