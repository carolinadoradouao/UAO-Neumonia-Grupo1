"""Pruebas del almacén de estudios en memoria."""

from __future__ import annotations

from web.store import StudyStore


def test_guardar_y_recuperar_estudio(make_study):
    # Arrange
    store = StudyStore(ttl_seconds=60, max_entries=4)
    study = make_study()

    # Act
    token = store.save(study)

    # Assert
    assert store.get(token) is study


def test_token_desconocido_devuelve_none(make_study):
    # Arrange
    store = StudyStore()

    # Act / Assert
    assert store.get("no-existe") is None


def test_estudio_caduca(make_study, monkeypatch):
    # Arrange
    momentos = iter([0.0, 0.0, 4000.0])
    monkeypatch.setattr("web.store.time.monotonic", lambda: next(momentos))
    store = StudyStore(ttl_seconds=3600)
    token = store.save(make_study())

    # Act
    result = store.get(token)

    # Assert
    assert result is None


def test_almacen_acotado_descarta_el_mas_antiguo(make_study):
    # Arrange
    store = StudyStore(ttl_seconds=3600, max_entries=2)
    primero = store.save(make_study(cedula="111"))
    segundo = store.save(make_study(cedula="222"))

    # Act
    tercero = store.save(make_study(cedula="333"))

    # Assert
    assert store.get(primero) is None
    assert store.get(segundo) is not None
    assert store.get(tercero) is not None
