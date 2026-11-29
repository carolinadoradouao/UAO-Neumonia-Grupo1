"""Pruebas del historial local en CSV."""

from __future__ import annotations

import csv

from web.history import FIELDS, guardar_estudio


def _leer(path):
    with path.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def test_guardar_estudio_crea_cabecera_y_fila(make_study, tmp_path):
    # Arrange
    destino = tmp_path / "sub" / "historial.csv"

    # Act
    ruta = guardar_estudio(make_study(), destino)

    # Assert
    assert ruta == destino
    filas = _leer(ruta)
    assert len(filas) == 1
    assert tuple(filas[0]) == FIELDS
    assert filas[0]["cedula"] == "123456"
    assert filas[0]["diagnostico"] == "normal"
    assert filas[0]["probabilidad"] == "87.50"
    assert filas[0]["fecha"] == "2026-11-25 10:30:00"


def test_guardar_estudio_agrega_sin_repetir_cabecera(make_study, tmp_path):
    # Arrange
    destino = tmp_path / "historial.csv"
    guardar_estudio(make_study(cedula="111"), destino)

    # Act
    guardar_estudio(make_study(cedula="222"), destino)

    # Assert
    filas = _leer(destino)
    assert [fila["cedula"] for fila in filas] == ["111", "222"]


def test_guardar_estudio_escapa_separadores(make_study, tmp_path):
    # Arrange
    destino = tmp_path / "historial.csv"
    study = make_study(nombre='Pérez, Ana "la" grande')

    # Act
    guardar_estudio(study, destino)

    # Assert
    filas = _leer(destino)
    assert filas[0]["nombre"] == 'Pérez, Ana "la" grande'
