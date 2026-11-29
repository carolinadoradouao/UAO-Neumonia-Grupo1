"""Pruebas de validación del formulario web."""

from __future__ import annotations

import pytest

from web.forms import StudyForm


def _datos(**overrides):
    data = {
        "cedula": "123456",
        "nombre_paciente": "Ana Pérez",
        "edad": "40",
        "sexo": "Femenino",
        "correo": "ana@example.com",
        "telefono": "3001234567",
        "medico": "Dra. Ruiz",
        "observaciones": "Sin hallazgos previos.",
    }
    data.update(overrides)
    return data


def test_formulario_valido():
    # Act
    form = StudyForm.from_mapping(_datos())

    # Assert
    assert form.cedula == "123456"
    assert form.edad == 40
    assert form.to_dict()["nombre"] == "Ana Pérez"


def test_campos_opcionales_vacios():
    # Act
    form = StudyForm.from_mapping(
        _datos(correo="", telefono="", medico="", observaciones="")
    )

    # Assert
    assert form.correo == ""
    assert form.telefono == ""


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("cedula", "12A45", "solo dígitos"),
        ("cedula", "", "solo dígitos"),
        ("nombre_paciente", "", "obligatorio"),
        ("edad", "abc", "número entero"),
        ("edad", "130", "entre 0 y 120"),
        ("sexo", "Desconocido", "sexo válido"),
        ("correo", "no-es-correo", "no es válido"),
        ("telefono", "abc", "teléfono"),
    ],
)
def test_formulario_rechaza_campos_invalidos(campo, valor, mensaje):
    # Act
    with pytest.raises(ValueError, match=mensaje):
        StudyForm.from_mapping(_datos(**{campo: valor}))

    # Assert
    assert True


def test_formulario_rechaza_observaciones_largas():
    # Act
    with pytest.raises(ValueError, match="observaciones"):
        StudyForm.from_mapping(_datos(observaciones="x" * 1001))

    # Assert
    assert True
