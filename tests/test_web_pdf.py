"""Pruebas de generación y retención de informes PDF."""

from __future__ import annotations

import os
import time

import numpy as np
import pytest

from web.pdf_service import conclusion, generar_pdf, limpiar_reportes


def test_generar_pdf_crea_archivo(make_study, tmp_path):
    # Act
    archivo = generar_pdf(make_study(), tmp_path)

    # Assert
    assert archivo.is_file()
    assert archivo.read_bytes().startswith(b"%PDF")
    assert archivo.parent == tmp_path


def test_generar_pdf_sanea_la_cedula(make_study, tmp_path):
    # Arrange
    study = make_study(cedula="../../evil")

    # Act
    archivo = generar_pdf(study, tmp_path)

    # Assert
    assert archivo.parent == tmp_path
    assert ".." not in archivo.name
    assert archivo.name.startswith("reporte_evil_")


def test_generar_pdf_escapa_html_del_paciente(make_study, tmp_path):
    # Arrange
    study = make_study(nombre="<b>Ana</b>", observaciones="<script>x</script>")

    # Act
    archivo = generar_pdf(study, tmp_path)

    # Assert
    assert archivo.is_file()


def test_generar_pdf_incluye_regiones_y_lectura_detallada(make_study, tmp_path):
    # Arrange
    from src.regions import Region
    from web.render import to_png_bytes

    annotated = to_png_bytes(np.zeros((512, 512, 3), dtype=np.uint8))
    study = make_study(
        label="bacteriana",
        probability=91.0,
        regions=(Region(cx=0.3, cy=0.5, rx=0.12, ry=0.12, score=0.9),),
        annotated_png=annotated,
    )

    # Act
    archivo = generar_pdf(study, tmp_path)

    # Assert
    assert archivo.is_file()
    assert archivo.read_bytes().startswith(b"%PDF")
    assert archivo.stat().st_size > 2_000


@pytest.mark.parametrize(
    ("probabilidad", "esperado"),
    [
        (95.0, "alta"),
        (80.0, "alta"),
        (65.0, "evaluación"),
        (50.0, "evaluación"),
        (20.0, "No se encontraron"),
    ],
)
def test_conclusion_por_probabilidad(probabilidad, esperado):
    # Act
    texto = conclusion(probabilidad)

    # Assert
    assert esperado in texto


def test_limpiar_reportes_elimina_antiguos(tmp_path):
    # Arrange
    viejo = tmp_path / "reporte_viejo.pdf"
    nuevo = tmp_path / "reporte_nuevo.pdf"
    viejo.write_bytes(b"%PDF")
    nuevo.write_bytes(b"%PDF")
    hace_mucho = time.time() - 30 * 86_400
    os.utime(viejo, (hace_mucho, hace_mucho))

    # Act
    eliminados = limpiar_reportes(tmp_path, dias=7)

    # Assert
    assert eliminados == 1
    assert not viejo.exists()
    assert nuevo.exists()


def test_limpiar_reportes_desactivado(tmp_path):
    # Arrange
    archivo = tmp_path / "reporte_viejo.pdf"
    archivo.write_bytes(b"%PDF")

    # Act
    eliminados = limpiar_reportes(tmp_path, dias=0)

    # Assert
    assert eliminados == 0
    assert archivo.exists()
