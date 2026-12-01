"""Pruebas de autenticación y control de acceso al historial clínico."""

from __future__ import annotations

import re

import pytest

from web import audit, auth
from web.email_service import EmailConfig


def _app(tmp_path):
    """Aplicación con el inicio de sesión activo."""
    from web import create_app

    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "clave-de-pruebas",
            "REPORTS_DIR": tmp_path / "reportes",
            "HISTORIAL_PATH": tmp_path / "historial.csv",
            "DATABASE_PATH": tmp_path / "clinica.db",
            "EVIDENCE_DIR": tmp_path / "evidencias",
            "STUDY_TTL_SECONDS": 3600,
            "MAX_STUDIES": 8,
            "REPORT_RETENTION_DAYS": 0,
            "LOGIN_DISABLED": False,
            "ADMIN_USER": "admin",
            "ADMIN_PASSWORD": "clave-segura",
            "ADMIN_NAME": "Administrador de pruebas",
            "PAGE_SIZE": 10,
            "EMAIL_CONFIG": EmailConfig(),
        }
    )


def _token(html: str) -> str:
    """Extrae el token CSRF del HTML."""
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html, re.DOTALL)
    assert match is not None
    return match.group(1)


def test_hash_password_ida_y_vuelta():
    # Act
    registro = auth.hash_password("secreto-largo")
    correcta = auth.verify_password(registro, "secreto-largo")
    incorrecta = auth.verify_password(registro, "otra-clave")

    # Assert
    assert registro.startswith("pbkdf2_sha256$")
    assert correcta is True
    assert incorrecta is False


def test_verify_password_rechaza_registro_corrupto():
    # Act
    resultado = auth.verify_password("texto-invalido", "secreto")

    # Assert
    assert resultado is False


def test_login_redirige_al_formulario_si_no_hay_sesion(tmp_path):
    # Arrange
    client = _app(tmp_path).test_client()

    # Act
    response = client.get("/historial")

    # Assert
    assert response.status_code == 302
    assert "/ingresar" in response.headers["Location"]


def test_login_correcto_abre_la_sesion(tmp_path):
    # Arrange
    app = _app(tmp_path)
    client = app.test_client()
    pagina = client.get("/ingresar").get_data(as_text=True)

    # Act
    response = client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-segura",
        },
    )

    # Assert
    assert response.status_code == 303
    with client.session_transaction() as session:
        assert session["usuario"] == "admin"
        assert session["debe_cambiar"] is False

    with app.app_context():
        eventos = [fila["accion"] for fila in audit.listar(20)]
    assert "acceso" in eventos


def test_login_incorrecto_no_abre_la_sesion(tmp_path):
    # Arrange
    client = _app(tmp_path).test_client()
    pagina = client.get("/ingresar").get_data(as_text=True)

    # Act
    response = client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-equivocada",
        },
    )

    # Assert
    assert response.status_code == 200
    assert "Usuario o contraseña incorrectos" in response.get_data(as_text=True)
    with client.session_transaction() as session:
        assert "usuario" not in session


def test_login_rechaza_next_externo(tmp_path):
    # Arrange
    client = _app(tmp_path).test_client()
    pagina = client.get("/ingresar?next=//evil.example.com").get_data(as_text=True)

    # Act
    response = client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-segura",
            "next": "//evil.example.com",
        },
    )

    # Assert
    assert response.status_code == 303
    assert "evil.example.com" not in response.headers["Location"]


def test_cerrar_sesion_limpia_la_cuenta(tmp_path):
    # Arrange
    client = _app(tmp_path).test_client()
    pagina = client.get("/ingresar").get_data(as_text=True)
    client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-segura",
        },
    )
    token = _token(client.get("/dashboard").get_data(as_text=True))

    # Act
    response = client.post("/salir", data={"csrf_token": token})

    # Assert
    assert response.status_code == 303
    with client.session_transaction() as session:
        assert "usuario" not in session


def test_cambiar_contrasena_valida_actual_y_actualiza(tmp_path):
    # Arrange
    client = _app(tmp_path).test_client()
    pagina = client.get("/ingresar").get_data(as_text=True)
    client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-segura",
        },
    )
    token = _token(client.get("/cuenta/contrasena").get_data(as_text=True))

    # Act
    response = client.post(
        "/cuenta/contrasena",
        data={
            "csrf_token": token,
            "actual": "clave-segura",
            "nueva": "nueva-clave-larga",
            "repetida": "nueva-clave-larga",
        },
    )

    # Assert
    assert response.status_code == 303
    client.post("/salir", data={"csrf_token": token})
    pagina = client.get("/ingresar").get_data(as_text=True)
    acceso = client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "nueva-clave-larga",
        },
    )
    assert acceso.status_code == 303


def test_cambiar_contrasena_rechaza_actual_incorrecta(tmp_path):
    # Arrange
    client = _app(tmp_path).test_client()
    pagina = client.get("/ingresar").get_data(as_text=True)
    client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-segura",
        },
    )
    token = _token(client.get("/cuenta/contrasena").get_data(as_text=True))

    # Act
    response = client.post(
        "/cuenta/contrasena",
        data={
            "csrf_token": token,
            "actual": "equivocada",
            "nueva": "nueva-clave-larga",
            "repetida": "nueva-clave-larga",
        },
        follow_redirects=True,
    )

    # Assert
    assert response.status_code == 200
    assert "contraseña actual no coincide" in response.get_data(as_text=True)


@pytest.mark.parametrize(
    ("nueva", "repetida", "mensaje"),
    [
        ("corta", "corta", "al menos 8 caracteres"),
        ("clave-larga", "otra-clave", "no coincide"),
    ],
)
def test_cambiar_contrasena_valida_longitud_y_confirmacion(
    tmp_path, nueva, repetida, mensaje
):
    # Arrange
    client = _app(tmp_path).test_client()
    pagina = client.get("/ingresar").get_data(as_text=True)
    client.post(
        "/ingresar",
        data={
            "csrf_token": _token(pagina),
            "usuario": "admin",
            "password": "clave-segura",
        },
    )
    token = _token(client.get("/cuenta/contrasena").get_data(as_text=True))

    # Act
    response = client.post(
        "/cuenta/contrasena",
        data={
            "csrf_token": token,
            "actual": "clave-segura",
            "nueva": nueva,
            "repetida": repetida,
        },
        follow_redirects=True,
    )

    # Assert
    assert mensaje in response.get_data(as_text=True)
