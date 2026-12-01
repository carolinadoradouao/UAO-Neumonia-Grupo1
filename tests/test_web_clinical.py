"""Pruebas del historial clínico persistido en SQLite."""

from __future__ import annotations

from datetime import datetime

import pytest

from web import clinical, db


def _guardar(app, make_study, **overrides):
    """Persiste un estudio y devuelve su identificador."""
    with app.app_context():
        return clinical.save_analysis(make_study(**overrides), "tester")


def test_save_analysis_persiste_datos_e_imagenes(app, make_study):
    # Act
    analysis_id = _guardar(
        app,
        make_study,
        correo_medico="medico@example.com",
        label="bacteriana",
        probability=91.25,
    )

    # Assert
    with app.app_context():
        analisis = clinical.get_analysis(analysis_id)
        assert analisis is not None
        assert analisis.nombre == "Ana Pérez"
        assert analisis.correo_medico == "medico@example.com"
        assert analisis.resultado == "bacteriana"
        assert analisis.positivo is True
        assert analisis.condicion == "Neumonía bacteriana"
        assert analisis.usuario == "tester"
        assert analisis.ruta_original
        assert analisis.ruta_heatmap

        base = app.config["EVIDENCE_DIR"]
        assert (base / analisis.ruta_original).is_file()
        assert (base / analisis.ruta_heatmap).is_file()


def test_save_analysis_sin_correo_medico_es_opcional(app, make_study):
    # Act
    analysis_id = _guardar(app, make_study)

    # Assert
    with app.app_context():
        assert clinical.get_analysis(analysis_id).correo_medico == ""


def test_list_analyses_filtra_por_nombre_documento_y_resultado(app, make_study):
    # Arrange
    _guardar(
        app,
        make_study,
        nombre="Ana Pérez",
        cedula="1001",
        label="normal",
        created_at=datetime(2026, 11, 20, 9, 0),
    )
    _guardar(
        app,
        make_study,
        nombre="Luis Gómez",
        cedula="1002",
        label="bacteriana",
        created_at=datetime(2026, 11, 21, 9, 0),
    )

    # Act
    with app.app_context():
        por_nombre = clinical.list_analyses(q="Luis")
        por_documento = clinical.list_analyses(cedula="1001")
        positivos = clinical.list_analyses(resultado="positivos")
        negativos = clinical.list_analyses(resultado="negativos")

    # Assert
    assert por_nombre.total == 1
    assert por_nombre.items[0].nombre == "Luis Gómez"
    assert por_documento.total == 1
    assert por_documento.items[0].cedula == "1001"
    assert positivos.total == 1
    assert positivos.items[0].positivo is True
    assert negativos.total == 1
    assert negativos.items[0].positivo is False


def test_list_analyses_filtra_por_rango_de_fechas(app, make_study):
    # Arrange
    _guardar(app, make_study, created_at=datetime(2026, 10, 1, 8, 0))
    _guardar(app, make_study, created_at=datetime(2026, 11, 15, 8, 0))

    # Act
    with app.app_context():
        pagina = clinical.list_analyses(desde="2026-11-01", hasta="2026-11-30")

    # Assert
    assert pagina.total == 1
    assert pagina.items[0].fecha.month == 11


def test_list_analyses_ordena_y_pagina(app, make_study):
    # Arrange
    for indice in range(3):
        _guardar(
            app,
            make_study,
            nombre=f"Paciente {indice}",
            cedula=f"200{indice}",
            created_at=datetime(2026, 11, 10 + indice, 8, 0),
        )

    # Act
    with app.app_context():
        recientes = clinical.list_analyses(per_page=2, orden="fecha_desc")
        segunda = clinical.list_analyses(per_page=2, page=2, orden="fecha_desc")
        alfabetico = clinical.list_analyses(orden="nombre_asc")

    # Assert
    assert recientes.total == 3
    assert recientes.pages == 2
    assert recientes.items[0].nombre == "Paciente 2"
    assert recientes.has_next is True
    assert segunda.items[0].nombre == "Paciente 0"
    assert [item.nombre for item in alfabetico.items] == [
        "Paciente 0",
        "Paciente 1",
        "Paciente 2",
    ]


def test_list_analyses_ignora_orden_desconocido(app, make_study):
    # Arrange
    _guardar(app, make_study)

    # Act
    with app.app_context():
        pagina = clinical.list_analyses(orden="; DROP TABLE analisis;")

    # Assert
    assert pagina.total == 1


def test_escaped_like_busca_comodines_literales(app, make_study):
    # Arrange
    _guardar(app, make_study, nombre="100% natural", cedula="3001")
    _guardar(app, make_study, nombre="Otro paciente", cedula="3002")

    # Act
    with app.app_context():
        pagina = clinical.list_analyses(q="100%")

    # Assert
    assert pagina.total == 1
    assert pagina.items[0].nombre == "100% natural"


def test_evidence_path_rechaza_rutas_fuera_del_directorio(app, make_study):
    # Arrange
    analysis_id = _guardar(app, make_study)

    # Act
    with app.app_context():
        connection = db.get_db()
        connection.execute(
            "UPDATE analisis SET ruta_original = ? WHERE id = ?",
            ("../../clinica.db", analysis_id),
        )
        connection.commit()
        analisis = clinical.get_analysis(analysis_id)
        ruta = clinical.evidence_path(analisis, "original")

    # Assert
    assert ruta is None


def test_evidence_path_devuelve_archivo_existente(app, make_study):
    # Arrange
    analysis_id = _guardar(app, make_study)

    # Act
    with app.app_context():
        analisis = clinical.get_analysis(analysis_id)
        ruta = clinical.evidence_path(analisis, "heatmap")

    # Assert
    assert ruta is not None
    assert ruta.is_file()


def test_delete_analysis_borra_registro_y_carpeta(app, make_study):
    # Arrange
    analysis_id = _guardar(app, make_study)

    # Act
    with app.app_context():
        analisis = clinical.get_analysis(analysis_id)
        carpeta = (app.config["EVIDENCE_DIR"] / analisis.ruta_original).parent
        eliminado = clinical.delete_analysis(analysis_id)

        # Assert
        assert eliminado is True
        assert clinical.get_analysis(analysis_id) is None
        assert not carpeta.exists()


def test_delete_analysis_inexistente_devuelve_false(app):
    # Act
    with app.app_context():
        eliminado = clinical.delete_analysis(9999)

    # Assert
    assert eliminado is False


def test_mark_sent_registra_la_fecha(app, make_study):
    # Arrange
    analysis_id = _guardar(app, make_study)

    # Act
    with app.app_context():
        clinical.mark_sent(analysis_id)
        analisis = clinical.get_analysis(analysis_id)

    # Assert
    assert analisis.enviado_en


def test_statistics_calcula_totales_y_series(app, make_study):
    # Arrange
    ahora = datetime.now().replace(microsecond=0)
    _guardar(app, make_study, label="normal", created_at=ahora)
    _guardar(app, make_study, label="normal", created_at=ahora)
    _guardar(app, make_study, label="viral", created_at=ahora)

    # Act
    with app.app_context():
        datos = clinical.statistics()

    # Assert
    assert datos["total"] == 3
    assert datos["positivos"] == 1
    assert datos["negativos"] == 2
    assert datos["porcentaje"] == pytest.approx(33.33, abs=0.01)
    assert datos["por_clase"] == {"normal": 2, "viral": 1}
    assert len(datos["por_dia"]) == 14
    assert len(datos["por_mes"]) == 12
    assert datos["por_dia"][-1]["total"] == 3
    assert datos["por_mes"][-1]["positivos"] == 1
    assert len(datos["ultimos"]) == 3


def test_statistics_incluye_perfiles_y_confianza(app, make_study):
    # Arrange
    ahora = datetime.now().replace(microsecond=0)
    _guardar(
        app,
        make_study,
        label="normal",
        edad=70,
        sexo="Femenino",
        probability=99.0,
        created_at=ahora,
    )
    _guardar(
        app,
        make_study,
        label="viral",
        edad=25,
        sexo="Masculino",
        probability=92.0,
        created_at=ahora,
    )
    _guardar(
        app,
        make_study,
        label="bacteriana",
        edad=35,
        sexo="Masculino",
        probability=55.0,
        created_at=ahora,
    )

    # Act
    with app.app_context():
        datos = clinical.statistics()

    # Assert
    por_edad = {fila["grupo"]: fila for fila in datos["por_edad"]}
    assert por_edad["0-17 años"]["total"] == 0
    assert por_edad["18-39 años"] == {
        "grupo": "18-39 años",
        "total": 2,
        "positivos": 2,
    }
    assert por_edad["60 años o más"] == {
        "grupo": "60 años o más",
        "total": 1,
        "positivos": 0,
    }

    por_sexo = {fila["sexo"]: fila for fila in datos["por_sexo"]}
    assert por_sexo["Femenino"]["positivos"] == 0
    assert por_sexo["Masculino"]["positivos"] == 2
    assert por_sexo["Otro"]["total"] == 0

    confianza = {fila["banda"]: fila["total"] for fila in datos["confianza_positivos"]}
    assert confianza["< 60 %"] == 1
    assert confianza["60-79 %"] == 0
    assert confianza["80-89 %"] == 0
    assert confianza["90 % o más"] == 1


def test_summary_for_resume_filas_filtradas(app, make_study):
    # Arrange
    ahora = datetime.now().replace(microsecond=0)
    _guardar(app, make_study, label="normal", created_at=ahora)
    _guardar(app, make_study, label="bacteriana", created_at=ahora)

    # Act
    with app.app_context():
        filas = clinical.all_analyses()
        resumen = clinical.summary_for(filas)

    # Assert
    assert resumen["total"] == 2
    assert resumen["positivos"] == 1
    assert resumen["negativos"] == 1
    assert resumen["porcentaje"] == 50.0
    assert resumen["por_mes"][-1]["total"] == 2
