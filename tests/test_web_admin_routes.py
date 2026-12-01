"""Pruebas HTTP del dashboard, historial clínico, reportes y auditoría."""

from __future__ import annotations

import json

from web import clinical


def _crear_estudio(client, form_data, upload, **overrides):
    """Envía el formulario y devuelve el token del estudio creado."""
    response = client.post(
        "/predecir",
        data={**form_data(**overrides), "imagen": upload},
        content_type="multipart/form-data",
    )
    assert response.status_code == 303
    return response.headers["Location"].rsplit("/", 1)[-1]


def _analysis_id(app):
    """Identificador del último análisis guardado."""
    with app.app_context():
        return clinical.list_analyses().items[0].id


def test_dashboard_muestra_indicadores_y_series(
    client, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)

    # Act
    response = client.get("/dashboard")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Dashboard ejecutivo" in html
    assert "Pacientes analizados" in html
    assert 'id="grafica-dia"' in html
    assert 'id="grafica-clases"' in html
    assert 'id="grafica-mes"' in html
    assert 'id="grafica-edad"' in html
    assert 'id="grafica-sexo"' in html
    assert 'id="datos-series"' in html
    assert "Casos positivos: personas enfermas" in html
    assert "Casos negativos: personas sanas" in html
    assert "kpi-verde" in html
    assert "kpi-ambar" in html
    datos = json.loads(html.split('id="datos-series">', 1)[1].split("</script>", 1)[0])
    assert len(datos["por_dia"]) == 14
    assert len(datos["por_mes"]) == 12
    assert datos["por_edad"][0]["grupo"] == "0-17 años"
    assert datos["por_sexo"][0]["sexo"] == "Femenino"
    assert len(datos["confianza_positivos"]) == 4


def test_dashboard_vacio_responde_200(client):
    # Act
    response = client.get("/dashboard")

    # Assert
    assert response.status_code == 200
    assert "Aún no hay estudios guardados" in response.get_data(as_text=True)


def test_historial_filtra_por_resultado_y_muestra_paginacion(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)

    # Act
    positivos = client.get("/historial?resultado=positivos")
    negativos = client.get("/historial?resultado=negativos")

    # Assert
    assert "Sin coincidencias" in positivos.get_data(as_text=True)
    assert "Ana Pérez" in negativos.get_data(as_text=True)
    assert "Página 1 de 1" in negativos.get_data(as_text=True)


def test_historial_ignora_fechas_invalidas(client):
    # Act
    response = client.get("/historial?desde=2026-13-40&hasta=hola")

    # Assert
    assert response.status_code == 200


def test_historial_detalle_muestra_ficha_completa(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    analysis_id = _analysis_id(app)

    # Act
    response = client.get(f"/historial/{analysis_id}")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Ana Pérez" in html
    assert "Interpretación del modelo" in html
    assert "Conclusión médica" in html
    assert f"/historial/{analysis_id}/pdf" in html


def test_historial_detalle_inexistente_devuelve_404(client):
    # Act
    response = client.get("/historial/9999")

    # Assert
    assert response.status_code == 404


def test_resumen_json_incluye_datos_y_urls(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    analysis_id = _analysis_id(app)

    # Act
    response = client.get(f"/historial/{analysis_id}/resumen")

    # Assert
    datos = response.get_json()
    assert response.status_code == 200
    assert datos["nombre"] == "Ana Pérez"
    assert datos["cedula"] == "123456"
    assert datos["positivo"] is False
    assert datos["original"].startswith(f"/evidencias/{analysis_id}/")
    assert datos["detalle"] == f"/historial/{analysis_id}"


def test_evidencia_sirve_png_y_rechaza_tipo_desconocido(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    analysis_id = _analysis_id(app)

    # Act
    valida = client.get(f"/evidencias/{analysis_id}/original")
    invalida = client.get(f"/evidencias/{analysis_id}/secreto")

    # Assert
    assert valida.status_code == 200
    assert valida.mimetype == "image/png"
    assert invalida.status_code == 404


def test_evidencia_de_analisis_inexistente_devuelve_404(client):
    # Act
    response = client.get("/evidencias/9999/original")

    # Assert
    assert response.status_code == 404


def test_descargar_informe_pdf_del_historial(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    analysis_id = _analysis_id(app)

    # Act
    response = client.get(f"/historial/{analysis_id}/pdf")

    # Assert
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.get_data().startswith(b"%PDF")
    assert "attachment" in response.headers["Content-Disposition"]


def test_enviar_informe_registra_envio(
    client, app, form_data, upload, fake_prediction, csrf, monkeypatch
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    analysis_id = _analysis_id(app)
    llamadas = []

    def _falso(config, analisis, adjuntos):
        llamadas.append((analisis.id, len(adjuntos)))
        return "ana@example.com (copia a medico@example.com)"

    monkeypatch.setattr("web.routes.enviar_informe", _falso)

    # Act
    response = client.post(
        f"/historial/{analysis_id}/correo",
        data={"csrf_token": csrf},
        follow_redirects=True,
    )

    # Assert
    assert response.status_code == 200
    assert "Informe enviado" in response.get_data(as_text=True)
    assert llamadas and llamadas[0][0] == analysis_id
    with app.app_context():
        assert clinical.get_analysis(analysis_id).enviado_en


def test_enviar_informe_sin_correo_avisa(
    client, app, form_data, upload, fake_prediction, csrf
):
    # Arrange
    _crear_estudio(client, form_data, upload, correo="")
    analysis_id = _analysis_id(app)

    # Act
    response = client.post(
        f"/historial/{analysis_id}/correo",
        data={"csrf_token": csrf},
        follow_redirects=True,
    )

    # Assert
    assert "no tiene un correo registrado" in response.get_data(as_text=True)


def test_reportes_muestra_indicadores_y_auditoria(client):
    # Act
    response = client.get("/reportes")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Reportes estadísticos" in html
    assert "Auditoría reciente" in html
    assert "Tasa de neumonía" in html
    assert "Aún no hay datos para graficar" in html
    assert 'id="datos-series"' in html
    assert "Casos positivos: personas enfermas" in html
    assert "Casos negativos: personas sanas" in html
    assert "valor-positivo" in html
    assert "valor-negativo" in html
    assert "kpi-verde" in html


def test_reportes_muestra_graficas_con_datos(
    client, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)

    # Act
    response = client.get("/reportes")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'id="grafica-mes"' in html
    assert 'id="grafica-dia"' in html
    assert 'id="grafica-clases"' in html
    assert 'id="grafica-confianza"' in html
    assert "Barras apiladas" in html
    assert "valor-positivo" in html
    assert "valor-negativo" in html
    datos = json.loads(html.split('id="datos-series">', 1)[1].split("</script>", 1)[0])
    assert datos["total"] == 1
    assert len(datos["por_mes"]) == 12
    assert len(datos["confianza_positivos"]) == 4


def test_exportar_csv_devuelve_archivo(client, form_data, upload, fake_prediction):
    # Arrange
    _crear_estudio(client, form_data, upload)

    # Act
    response = client.get("/reportes/exportar/csv")

    # Assert
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert "Ana Pérez" in response.get_data(as_text=True)


def test_exportar_excel_devuelve_archivo(client, form_data, upload, fake_prediction):
    # Arrange
    _crear_estudio(client, form_data, upload)

    # Act
    response = client.get("/reportes/exportar/xlsx")

    # Assert
    assert response.status_code == 200
    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response.get_data().startswith(b"PK")


def test_exportar_pdf_devuelve_archivo(client, form_data, upload, fake_prediction):
    # Arrange
    _crear_estudio(client, form_data, upload)

    # Act
    response = client.get("/reportes/exportar/pdf")

    # Assert
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.get_data().startswith(b"%PDF")


def test_exportar_formato_desconocido_devuelve_404(client):
    # Act
    response = client.get("/reportes/exportar/xml")

    # Assert
    assert response.status_code == 404


def test_auditoria_lista_eventos(client, form_data, upload, fake_prediction):
    # Arrange
    _crear_estudio(client, form_data, upload)
    client.get("/reportes/exportar/csv")

    # Act
    response = client.get("/auditoria")

    # Assert
    assert response.status_code == 200
    assert "exportacion" in response.get_data(as_text=True)
