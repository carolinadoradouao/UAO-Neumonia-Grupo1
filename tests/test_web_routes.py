"""Pruebas de integración HTTP de la interfaz web."""

from __future__ import annotations

import csv
import io

import numpy as np

from web.email_service import EmailConfig, EmailDeliveryError


def _crear_estudio(client, form_data, upload):
    """Envía el formulario y devuelve el token del estudio creado."""
    response = client.post(
        "/predecir",
        data={**form_data(), "imagen": upload},
        content_type="multipart/form-data",
    )
    assert response.status_code == 303
    return response.headers["Location"].rsplit("/", 1)[-1]


def test_index_incluye_token_csrf(client):
    # Act
    response = client.get("/")

    # Assert
    assert response.status_code == 200
    assert 'name="csrf_token"' in response.get_data(as_text=True)


def test_post_sin_csrf_es_rechazado(client, upload):
    # Act
    response = client.post(
        "/predecir",
        data={"imagen": upload},
        content_type="multipart/form-data",
    )

    # Assert
    assert response.status_code == 400
    assert "CSRF" in response.get_data(as_text=True)


def test_vista_previa_devuelve_png(client, csrf, fake_prediction):
    # Arrange
    upload = (io.BytesIO(b"datos"), "radiografia.dcm")

    # Act
    response = client.post(
        "/vista-previa",
        data={"imagen": upload},
        headers={"X-CSRF-Token": csrf},
        content_type="multipart/form-data",
    )

    # Assert
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert len(response.get_data()) > 0


def test_vista_previa_rechaza_formato_no_soportado(client, csrf):
    # Arrange
    upload = (io.BytesIO(b"datos"), "radiografia.txt")

    # Act
    response = client.post(
        "/vista-previa",
        data={"imagen": upload},
        headers={"X-CSRF-Token": csrf},
        content_type="multipart/form-data",
    )

    # Assert
    assert response.status_code == 415


def test_predecir_sin_archivo_devuelve_400(client, form_data):
    # Act
    response = client.post("/predecir", data=form_data())

    # Assert
    assert response.status_code == 400
    assert "Selecciona una radiografía" in response.get_data(as_text=True)


def test_predecir_rechaza_extension_no_soportada(client, form_data):
    # Arrange
    upload = (io.BytesIO(b"datos"), "radiografia.txt")

    # Act
    response = client.post(
        "/predecir",
        data={**form_data(), "imagen": upload},
        content_type="multipart/form-data",
    )

    # Assert
    assert response.status_code == 400
    assert "Formato no soportado" in response.get_data(as_text=True)


def test_predecir_crea_estudio_y_redirige(client, form_data, upload, fake_prediction):
    # Act
    response = client.post(
        "/predecir",
        data={**form_data(), "imagen": upload},
        content_type="multipart/form-data",
    )

    # Assert
    assert response.status_code == 303
    assert response.headers["Location"].startswith("/estudio/")


def test_resultado_muestra_datos_y_escapa_html(
    client, form_data, upload, fake_prediction
):
    # Arrange
    nombre = "<script>alert(1)</script>"
    response = client.post(
        "/predecir",
        data={
            **form_data(nombre_paciente=nombre),
            "imagen": upload,
        },
        content_type="multipart/form-data",
    )
    token = response.headers["Location"].rsplit("/", 1)[-1]

    # Act
    response = client.get(f"/estudio/{token}")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script>alert(1)</script>" not in html
    assert "87.50" in html


def test_estudio_inexistente_devuelve_404(client):
    # Act
    response = client.get("/estudio/token-inexistente")

    # Assert
    assert response.status_code == 404
    assert "no existe o caducó" in response.get_data(as_text=True)


def test_descargar_pdf_genera_archivo(client, form_data, upload, fake_prediction):
    # Arrange
    token = _crear_estudio(client, form_data, upload)

    # Act
    response = client.get(f"/estudio/{token}/pdf")

    # Assert
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
    assert "attachment" in response.headers["Content-Disposition"]


def test_enviar_correo_usa_el_correo_del_paciente(
    client, form_data, upload, fake_prediction, monkeypatch
):
    # Arrange
    token = _crear_estudio(client, form_data, upload)
    enviados = []

    def _fake_send(config, recipient, study, attachment):
        enviados.append((recipient, study.cedula, attachment.name))

    monkeypatch.setattr("web.routes.send_report_email", _fake_send)

    # Act
    response = client.post(
        f"/estudio/{token}/correo",
        data={"csrf_token": form_data()["csrf_token"]},
        follow_redirects=True,
    )

    # Assert
    assert response.status_code == 200
    assert "Informe enviado a ana@example.com" in response.get_data(as_text=True)
    assert enviados and enviados[0][0] == "ana@example.com"
    assert enviados[0][2].endswith(".pdf")


def test_enviar_correo_sin_destinatario_avisa(
    client, form_data, upload, fake_prediction
):
    # Arrange
    response = client.post(
        "/predecir",
        data={
            **form_data(correo=""),
            "imagen": upload,
        },
        content_type="multipart/form-data",
    )
    token = response.headers["Location"].rsplit("/", 1)[-1]

    # Act
    response = client.post(
        f"/estudio/{token}/correo",
        data={"csrf_token": form_data()["csrf_token"]},
        follow_redirects=True,
    )

    # Assert
    assert "no tiene un correo registrado" in response.get_data(as_text=True)


def test_enviar_correo_sin_configuracion_avisa(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    app.extensions["email_config"] = EmailConfig()
    token = _crear_estudio(client, form_data, upload)

    # Act
    response = client.post(
        f"/estudio/{token}/correo",
        data={"csrf_token": form_data()["csrf_token"]},
        follow_redirects=True,
    )

    # Assert
    assert "no está configurado" in response.get_data(as_text=True)


def test_enviar_correo_con_error_smtp_avisa(
    client, form_data, upload, fake_prediction, monkeypatch
):
    # Arrange
    token = _crear_estudio(client, form_data, upload)

    def _falla(*_args, **_kwargs):
        raise EmailDeliveryError("sin conexión")

    monkeypatch.setattr("web.routes.send_report_email", _falla)

    # Act
    response = client.post(
        f"/estudio/{token}/correo",
        data={"csrf_token": form_data()["csrf_token"]},
        follow_redirects=True,
    )

    # Assert
    assert "sin conexión" in response.get_data(as_text=True)


def test_guardar_estudio_escribe_csv(client, app, form_data, upload, fake_prediction):
    # Arrange
    token = _crear_estudio(client, form_data, upload)

    # Act
    response = client.post(
        f"/estudio/{token}/guardar",
        data={"csrf_token": form_data()["csrf_token"]},
        follow_redirects=True,
    )

    # Assert
    assert "Copia CSV guardada" in response.get_data(as_text=True)
    with app.config["HISTORIAL_PATH"].open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows[0][0] == "fecha"
    assert rows[1][1] == "123456"
    assert rows[1][8] == "normal"


def test_predecir_registra_el_analisis_en_el_historial(
    client, app, form_data, upload, fake_prediction
):
    # Act
    _crear_estudio(client, form_data, upload)

    # Assert
    from web import clinical

    with app.app_context():
        pagina = clinical.list_analyses()
        assert pagina.total == 1
        assert pagina.items[0].cedula == "123456"
        assert pagina.items[0].usuario == "operador-local"


def test_historial_vacio_muestra_mensaje(client):
    # Act
    response = client.get("/historial")

    # Assert
    assert response.status_code == 200
    assert "Aún no hay estudios guardados" in response.get_data(as_text=True)


def test_historial_muestra_registros_y_boton_borrar(
    client, app, form_data, upload, fake_prediction
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    from web import clinical

    with app.app_context():
        analysis_id = clinical.list_analyses().items[0].id

    # Act
    response = client.get("/historial")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "123456" in html
    assert f"historial/{analysis_id}/borrar" in html


def test_borrar_historial_elimina_y_redirige(
    client, app, form_data, upload, fake_prediction, csrf
):
    # Arrange
    _crear_estudio(client, form_data, upload)
    from web import clinical

    with app.app_context():
        analysis_id = clinical.list_analyses().items[0].id

    # Act
    response = client.post(
        f"/historial/{analysis_id}/borrar",
        data={"csrf_token": csrf},
    )

    # Assert
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/historial")
    with app.app_context():
        assert clinical.list_analyses().total == 0


def test_borrar_historial_inexistente_no_rompe(client, csrf):
    # Act
    response = client.post(
        "/historial/999/borrar",
        data={"csrf_token": csrf},
        follow_redirects=True,
    )

    # Assert
    assert response.status_code == 200
    assert "No se pudo eliminar el registro" in response.get_data(as_text=True)


def test_cabeceras_de_seguridad(client):
    # Act
    response = client.get("/")

    # Assert
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    csp = response.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "font-src 'self'" in csp


def test_fuentes_locales_se_sirven_como_woff2(client):
    # Act
    response = client.get("/static/fonts/newsreader-latin.woff2")

    # Assert
    assert response.status_code == 200
    assert response.mimetype == "font/woff2"
    assert len(response.get_data()) > 0


def test_archivo_demasiado_grande_devuelve_413(client, app, form_data):
    # Arrange
    token = form_data()["csrf_token"]
    app.config["MAX_CONTENT_LENGTH"] = 10

    # Act
    response = client.post(
        "/predecir",
        data={
            **form_data(),
            "csrf_token": token,
            "imagen": (io.BytesIO(b"x" * 100), "radiografia.png"),
        },
        content_type="multipart/form-data",
    )

    # Assert
    assert response.status_code == 413
    assert "supera el límite" in response.get_data(as_text=True)


def test_preguntas_frecuentes_explica_la_neumonia(client):
    # Act
    response = client.get("/preguntas-frecuentes")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Preguntas frecuentes sobre la neumonía" in html
    assert "¿Qué es la neumonía?" in html
    assert "¿Cuándo hay que buscar atención urgente?" in html
    assert "no reemplaza una consulta médica" in html


def test_desarrolladores_presenta_al_equipo(client):
    # Act
    response = client.get("/desarrolladores")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Jorge Cifuentes" in html
    assert "Carolina Dorado" in html
    assert "Roberto Baez" in html


def test_resultado_incluye_lectura_detallada(
    client, form_data, upload, fake_prediction
):
    # Arrange
    token = _crear_estudio(client, form_data, upload)

    # Act
    response = client.get(f"/estudio/{token}")

    # Assert
    html = response.get_data(as_text=True)
    assert "Lectura detallada" in html
    assert "Sin signos de neumonía" in html
    assert "Hallazgos" in html
    assert "Signos de alarma" in html


def test_resultado_marca_regiones_en_rojo(
    client, form_data, upload, fake_prediction, monkeypatch
):
    # Arrange
    from web import service

    heat = np.zeros((512, 512), dtype=np.float32)
    heat[180:320, 100:240] = 1.0
    monkeypatch.setattr(
        service.integrator,
        "predict",
        lambda _array: ("bacteriana", 91.0, heat),
    )
    token = _crear_estudio(client, form_data, upload)

    # Act
    response = client.get(f"/estudio/{token}")

    # Assert
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Regiones señaladas" in html
    assert "campo pulmonar derecho" in html
    assert "Círculos rojos" in html
    assert "Neumonía bacteriana" in html
