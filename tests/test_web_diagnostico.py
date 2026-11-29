"""Pruebas de la lectura clínica detallada."""

from __future__ import annotations

import pytest

from src.regions import Region
from web.diagnostico import (
    build_diagnosis,
    condition_name,
    confidence_name,
    describe_location,
    risk_for,
)


def _region(cx: float, cy: float, rx: float = 0.1, ry: float = 0.1) -> Region:
    return Region(cx=cx, cy=cy, rx=rx, ry=ry, score=0.9)


def test_estudio_normal_no_marca_riesgo_ni_regiones():
    # Act
    diagnosis = build_diagnosis("normal", 92.0)

    # Assert
    assert diagnosis.risk == "bajo"
    assert diagnosis.risk_label == "Riesgo bajo"
    assert diagnosis.condition == "Sin signos de neumonía"
    assert diagnosis.regions == ()
    assert "no identifica" in diagnosis.summary
    assert any("No se resaltan regiones" in item for item in diagnosis.findings)


def test_bacteriana_con_alta_confianza_es_riesgo_alto():
    # Act
    diagnosis = build_diagnosis("bacteriana", 91.0, (_region(0.3, 0.5),))

    # Assert
    assert diagnosis.risk == "alto"
    assert diagnosis.condition == "Neumonía bacteriana"
    assert diagnosis.confidence == "alta"
    assert diagnosis.regions[0].location == "campo pulmonar derecho, zona media"
    assert diagnosis.regions[0].attention == pytest.approx(90.0)
    assert "bacteriana" in diagnosis.summary.lower()


def test_viral_con_confianza_media_es_riesgo_moderado():
    # Act
    diagnosis = build_diagnosis("viral", 62.0)

    # Assert
    assert diagnosis.risk == "moderado"
    assert diagnosis.confidence == "media"
    assert "región dominante" in diagnosis.summary


def test_bacteriana_con_confianza_baja_sigue_siendo_sospechosa():
    # Act
    diagnosis = build_diagnosis("bacteriana", 40.0)

    # Assert
    assert diagnosis.risk == "moderado"
    assert diagnosis.confidence == "baja"
    assert "cautela" in diagnosis.summary


def test_region_del_lado_izquierdo_del_paciente():
    # Act
    diagnosis = build_diagnosis("viral", 80.0, (_region(0.8, 0.2),))

    # Assert
    assert diagnosis.regions[0].location == ("campo pulmonar izquierdo, zona superior")


def test_region_central_y_zona_inferior():
    # Act
    diagnosis = build_diagnosis("viral", 80.0, (_region(0.5, 0.85),))

    # Assert
    assert diagnosis.regions[0].location == "región central, zona inferior"


def test_extension_segun_area():
    # Arrange
    amplia = _region(0.5, 0.5, rx=0.25, ry=0.25)

    # Act
    diagnosis = build_diagnosis("viral", 80.0, (amplia,))

    # Assert
    assert diagnosis.regions[0].extent == "extensión amplia"


def test_recomendaciones_y_alarmas_siempre_presentes():
    # Act
    diagnosis = build_diagnosis("normal", 95.0)

    # Assert
    assert len(diagnosis.recommendations) >= 3
    assert len(diagnosis.alarms) >= 4
    assert "dispositivo médico" in diagnosis.limitations


@pytest.mark.parametrize(
    ("label", "probability", "expected"),
    [
        ("normal", 99.0, "bajo"),
        ("bacteriana", 80.0, "alto"),
        ("bacteriana", 79.9, "moderado"),
        ("viral", 35.0, "moderado"),
    ],
)
def test_riesgo_combina_clase_y_probabilidad(label, probability, expected):
    # Act / Assert
    assert risk_for(label, probability) == expected


def test_nombres_y_confianza():
    # Act / Assert
    assert condition_name("viral") == "Neumonía viral"
    assert condition_name("otra") == "Otra"
    assert confidence_name(90.0) == "alta"
    assert confidence_name(70.0) == "media"
    assert confidence_name(30.0) == "baja"


def test_ubicacion_fuera_de_rango_se_normaliza():
    # Act / Assert
    assert describe_location(_region(0.0, 0.0)).endswith("zona superior")
    assert describe_location(_region(1.0, 1.0)).startswith("campo pulmonar izquierdo")
