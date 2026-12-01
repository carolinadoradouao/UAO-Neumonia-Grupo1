"""Exportación del historial clínico a CSV y Excel.

Ambos formatos comparten las mismas columnas y el mismo orden. El CSV usa
``utf-8-sig`` para que Excel abra bien las tildes; el libro de Excel incluye una
hoja de resumen con indicadores y una gráfica nativa de openpyxl.
"""

from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from web.clinical import Analysis

COLUMNS = (
    "Fecha",
    "Documento",
    "Nombre",
    "Edad",
    "Género",
    "Correo",
    "Teléfono",
    "Médico",
    "Resultado",
    "Probabilidad (%)",
    "Observaciones",
    "Usuario",
)

TEAL = "0F766E"
RED = "B42318"
AMBER = "B45309"
RED_LIGHT = "FDECEA"
TEAL_LIGHT = "E6F4F1"
AMBER_LIGHT = "FEF3C7"
LIGHT = "F0F4F3"

#: Prefijos que una hoja de cálculo puede interpretar como fórmula.
FORMULA_PREFIXES = ("=", "+", "-", "@")


def _safe_cell(value):
    """Neutraliza texto que Excel podría ejecutar como fórmula.

    Args:
        value: Valor de una celda.

    Returns:
        El mismo valor, con un apóstrofo ante los prefijos peligrosos.
    """
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return f"'{value}"
    return value


def _row(analisis: Analysis) -> list:
    """Convierte un análisis en la fila exportable."""
    return [
        _safe_cell(value)
        for value in (
            analisis.fecha.strftime("%Y-%m-%d %H:%M:%S"),
            analisis.cedula,
            analisis.nombre,
            analisis.edad,
            analisis.sexo,
            analisis.correo,
            analisis.telefono,
            analisis.medico,
            analisis.condicion,
            round(analisis.probabilidad, 2),
            analisis.observaciones,
            analisis.usuario,
        )
    ]


def exportar_csv(analisis: list[Analysis], destino: Path) -> Path:
    """Escribe el historial filtrado en un CSV.

    Args:
        analisis: Filas a exportar.
        destino: Ruta del archivo CSV.

    Returns:
        La ruta escrita.
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(COLUMNS)
        for item in analisis:
            escritor.writerow(_row(item))
    return destino


def exportar_excel(analisis: list[Analysis], datos: dict, destino: Path) -> Path:
    """Escribe el historial y un resumen ejecutivo en un libro de Excel.

    Args:
        analisis: Filas a exportar.
        datos: Resultado de ``web.clinical.statistics``.
        destino: Ruta del archivo ``.xlsx``.

    Returns:
        La ruta escrita.
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Pacientes"

    hoja.append(list(COLUMNS))
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=TEAL)
        celda.alignment = Alignment(horizontal="center", vertical="center")

    for item in analisis:
        hoja.append(_row(item))

    anchos = [20, 16, 28, 8, 12, 28, 16, 22, 26, 16, 40, 16]
    for indice, ancho in enumerate(anchos, start=1):
        hoja.column_dimensions[get_column_letter(indice)].width = ancho
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions

    resumen = libro.create_sheet("Resumen")
    resumen["A1"] = "Reporte estadístico de neumonía"
    resumen["A1"].font = Font(bold=True, size=14, color=TEAL)
    resumen["A2"] = "Indicador"
    resumen["B2"] = "Valor"
    for celda in (resumen["A2"], resumen["B2"]):
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=TEAL)

    filas = (
        ("Pacientes analizados", datos["total"], TEAL, None),
        ("Casos positivos (enfermos)", datos["positivos"], RED, RED_LIGHT),
        ("Casos negativos (sanos)", datos["negativos"], TEAL, TEAL_LIGHT),
        ("Porcentaje de neumonía", f"{datos['porcentaje']:.2f} %", AMBER, AMBER_LIGHT),
    )
    for indice, (etiqueta, valor, color, fondo) in enumerate(filas, start=3):
        etiqueta_celda = resumen.cell(row=indice, column=1, value=etiqueta)
        valor_celda = resumen.cell(row=indice, column=2, value=valor)
        etiqueta_celda.font = Font(bold=indice in (4, 5), color=color)
        valor_celda.font = Font(bold=True, color=color)
        if fondo:
            etiqueta_celda.fill = PatternFill("solid", fgColor=fondo)
            valor_celda.fill = PatternFill("solid", fgColor=fondo)

    resumen["A7"] = (
        "Rojo: casos positivos (enfermos). Verde: casos negativos (personas sanas)."
    )
    resumen["A7"].font = Font(italic=True, size=9, color="52606D")

    inicio = 9
    encabezados = ("Mes", "Positivos", "Negativos", "Total")
    for columna, texto in enumerate(encabezados, start=1):
        celda = resumen.cell(row=inicio, column=columna, value=texto)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=TEAL)
    resumen.cell(row=inicio, column=2).fill = PatternFill("solid", fgColor=RED)
    resumen.cell(row=inicio, column=3).fill = PatternFill("solid", fgColor=TEAL)

    for indice, item in enumerate(datos["por_mes"], start=inicio + 1):
        negativos = item["total"] - item["positivos"]
        resumen.cell(row=indice, column=1, value=item["mes"])
        positivos_celda = resumen.cell(row=indice, column=2, value=item["positivos"])
        negativos_celda = resumen.cell(row=indice, column=3, value=negativos)
        resumen.cell(row=indice, column=4, value=item["total"])
        positivos_celda.font = Font(bold=True, color=RED)
        negativos_celda.font = Font(bold=True, color=TEAL)

    fin = inicio + len(datos["por_mes"])
    if datos["total"]:
        grafica = BarChart()
        grafica.type = "col"
        grafica.grouping = "stacked"
        grafica.overlap = 100
        grafica.style = 10
        grafica.title = "Casos positivos y negativos por mes"
        grafica.y_axis.title = "Pacientes"
        grafica.x_axis.title = "Mes"
        datos_grafica = Reference(
            resumen,
            min_col=2,
            max_col=3,
            min_row=inicio,
            max_row=fin,
        )
        categorias = Reference(
            resumen,
            min_col=1,
            min_row=inicio + 1,
            max_row=fin,
        )
        grafica.add_data(datos_grafica, titles_from_data=True)
        grafica.set_categories(categorias)
        grafica.series[0].graphicalProperties = GraphicalProperties(solidFill=RED)
        grafica.series[1].graphicalProperties = GraphicalProperties(solidFill=TEAL)
        grafica.legend.position = "b"
        grafica.height = 8
        grafica.width = 18
        resumen.add_chart(grafica, "E9")

    resumen.column_dimensions["A"].width = 28
    resumen.column_dimensions["B"].width = 16
    resumen.column_dimensions["C"].width = 16
    resumen.column_dimensions["D"].width = 14

    libro.save(destino)
    return destino
