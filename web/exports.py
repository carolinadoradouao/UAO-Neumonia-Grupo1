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
        ("Pacientes analizados", datos["total"]),
        ("Casos positivos", datos["positivos"]),
        ("Casos negativos", datos["negativos"]),
        ("Porcentaje de neumonía", f"{datos['porcentaje']:.2f} %"),
    )
    for indice, (etiqueta, valor) in enumerate(filas, start=3):
        resumen.cell(row=indice, column=1, value=etiqueta)
        resumen.cell(row=indice, column=2, value=valor)

    inicio = 9
    resumen.cell(row=inicio, column=1, value="Mes")
    resumen.cell(row=inicio, column=2, value="Análisis")
    resumen.cell(row=inicio, column=3, value="Positivos")
    for celda in resumen[inicio][:3]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=TEAL)

    for indice, item in enumerate(datos["por_mes"], start=inicio + 1):
        resumen.cell(row=indice, column=1, value=item["mes"])
        resumen.cell(row=indice, column=2, value=item["total"])
        resumen.cell(row=indice, column=3, value=item["positivos"])

    fin = inicio + len(datos["por_mes"])
    if datos["total"]:
        grafica = BarChart()
        grafica.type = "col"
        grafica.style = 10
        grafica.title = "Análisis por mes"
        grafica.y_axis.title = "Cantidad"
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
        grafica.height = 8
        grafica.width = 18
        resumen.add_chart(grafica, "E9")

    resumen.column_dimensions["A"].width = 28
    resumen.column_dimensions["B"].width = 16
    resumen.column_dimensions["C"].width = 16

    libro.save(destino)
    return destino
