"""Pruebas del servicio de predicción web."""

from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

from web import service


def test_validate_suffix_acepta_formatos_soportados():
    # Act / Assert
    assert service.validate_suffix("estudio.DCM") == ".dcm"
    assert service.validate_suffix("radiografia.jpeg") == ".jpeg"
    assert service.validate_suffix("foto.png") == ".png"


def test_validate_suffix_rechaza_no_soportados():
    # Act
    with pytest.raises(ValueError, match="Formato no soportado"):
        service.validate_suffix("informe.pdf")

    # Assert
    assert {".dcm", ".jpeg", ".jpg", ".png"} == service.ALLOWED_SUFFIXES


def test_validate_suffix_rechaza_nombre_vacio():
    # Act
    with pytest.raises(ValueError, match="Formato no soportado"):
        service.validate_suffix("")

    # Assert
    assert True


def test_predict_upload_rechaza_archivo_vacio():
    # Arrange
    upload = FileStorage(
        stream=io.BytesIO(b""),
        filename="vacia.png",
        content_type="image/png",
    )

    # Act
    with pytest.raises(ValueError, match="vacío"):
        service.predict_upload(upload)

    # Assert
    assert upload.filename == "vacia.png"


def test_predict_array_compone_original_y_heatmap(monkeypatch):
    # Arrange
    array = np.zeros((64, 64), dtype=np.uint8)

    def _predict(_array):
        return "viral", 73.25, np.zeros((512, 512), dtype=np.float32)

    monkeypatch.setattr(service.integrator, "predict", _predict)

    # Act
    result = service.predict_array(array)

    # Assert
    assert result.label == "viral"
    assert result.probability == pytest.approx(73.25)
    assert isinstance(result.original, Image.Image)
    assert result.original.size == (64, 64)
    assert result.heatmap.size == (512, 512)


def test_predict_upload_guarda_y_delega(monkeypatch):  # Arrange
    upload = FileStorage(
        stream=io.BytesIO(b"contenido"),
        filename="radiografia.png",
        content_type="image/png",
    )
    llamadas = []

    def _load(path):
        llamadas.append(path)
        array = np.zeros((32, 32), dtype=np.uint8)
        return array, Image.fromarray(array)

    def _predict(_array):
        return "normal", 90.0, np.zeros((512, 512), dtype=np.float32)

    monkeypatch.setattr(service.integrator, "load_image", _load)
    monkeypatch.setattr(service.integrator, "predict", _predict)

    # Act
    result = service.predict_upload(upload)

    # Assert
    assert result.label == "normal"
    assert len(llamadas) == 1
    assert llamadas[0].endswith("estudio.png")


def test_predict_array_detecta_regiones_y_anota(monkeypatch):
    # Arrange
    array = np.zeros((64, 64), dtype=np.uint8)
    heat = np.zeros((512, 512), dtype=np.float32)
    heat[180:320, 100:240] = 1.0

    def _predict(_array):
        return "bacteriana", 88.0, heat

    monkeypatch.setattr(service.integrator, "predict", _predict)

    # Act
    result = service.predict_array(array)

    # Assert
    assert result.regions
    assert result.annotated is not None
    assert result.annotated.size == (512, 512)


def test_predict_array_normal_no_marca_regiones(monkeypatch):
    # Arrange
    array = np.zeros((64, 64), dtype=np.uint8)
    heat = np.zeros((512, 512), dtype=np.float32)
    heat[180:320, 100:240] = 1.0

    def _predict(_array):
        return "normal", 92.0, heat

    monkeypatch.setattr(service.integrator, "predict", _predict)

    # Act
    result = service.predict_array(array)

    # Assert
    assert result.regions == ()
    assert result.annotated is None
