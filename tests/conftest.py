"""Fixtures compartidas por las pruebas de la interfaz web."""

from __future__ import annotations

import io
import re
from datetime import datetime

import numpy as np
import pytest
from PIL import Image


@pytest.fixture
def app(tmp_path):
    """Aplicación Flask aislada con directorios temporales."""
    from web import create_app
    from web.email_service import EmailConfig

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
            "LOGIN_DISABLED": True,
            "ADMIN_USER": "admin",
            "ADMIN_PASSWORD": "clave-de-pruebas",
            "ADMIN_NAME": "Administrador de pruebas",
            "PAGE_SIZE": 10,
            "EMAIL_CONFIG": EmailConfig(
                host="smtp.test",
                port=587,
                user="bot@test",
                password="secreto",
                sender="bot@test",
                use_tls=True,
                use_ssl=False,
                timeout=5,
            ),
        }
    )


@pytest.fixture
def client(app):
    """Cliente HTTP de pruebas."""
    return app.test_client()


@pytest.fixture
def csrf(client):
    """Token CSRF obtenido del formulario principal."""
    html = client.get("/").get_data(as_text=True)
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html, re.DOTALL)
    assert match is not None, "El formulario no incluye el token CSRF"
    return match.group(1)


@pytest.fixture
def form_data(csrf):
    """Fábrica de formularios válidos con el token CSRF incluido."""

    def _make(**overrides):
        data = {
            "csrf_token": csrf,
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

    return _make


@pytest.fixture
def fake_prediction(monkeypatch):
    """Evita cargar TensorFlow y el modelo real durante las pruebas."""
    from web import service

    def _load_image(_path):
        array = np.zeros((64, 64), dtype=np.uint8)
        return array, Image.fromarray(array)

    def _predict(_array):
        heatmap = np.zeros((512, 512), dtype=np.float32)
        return "normal", 87.5, heatmap

    monkeypatch.setattr(service.integrator, "load_image", _load_image)
    monkeypatch.setattr(service.integrator, "predict", _predict)


@pytest.fixture
def upload():
    """Archivo subido ficticio con extensión válida."""
    return (io.BytesIO(b"contenido-de-prueba"), "radiografia.png")


@pytest.fixture
def make_study():
    """Fábrica de estudios para pruebas de PDF, correo e historial."""
    from web.store import Study

    def _make(**overrides):
        data = {
            "cedula": "123456",
            "nombre": "Ana Pérez",
            "edad": 40,
            "sexo": "Femenino",
            "correo": "ana@example.com",
            "telefono": "3001234567",
            "medico": "Dra. Ruiz",
            "observaciones": "Sin hallazgos previos.",
            "label": "normal",
            "probability": 87.5,
            "original_png": b"\x89PNG-original",
            "heatmap_png": b"\x89PNG-heatmap",
            "created_at": datetime(2026, 11, 25, 10, 30, 0),
        }
        data.update(overrides)
        return Study(**data)

    return _make
