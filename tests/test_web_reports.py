"""Pruebas de informes PDF, exportaciones y correo clínico."""

from __future__ import annotations

import io
from dataclasses import replace
from typing import ClassVar

import pytest
from openpyxl import load_workbook
from PIL import Image

from web import clinical, exports, medical_reports
from web.clinical_email import build_message, enviar_informe
from web.email_service import EmailConfig, EmailNotConfigured


def _png(color: str) -> bytes:
    """Genera un PNG válido para los informes."""
    buffer = io.BytesIO()
    Image.new("RGB", (80, 80), color).save(buffer, format="PNG")
    return buffer.getvalue()


def _config(**overrides) -> EmailConfig:
    """Configuración SMTP de pruebas."""
    data = {
        "host": "smtp.test",
        "port": 587,
        "user": "bot@test",
        "password": "secreto",
        "sender": "bot@test",
        "use_tls": True,
        "use_ssl": False,
        "timeout": 5,
    }
    data.update(overrides)
    return EmailConfig(**data)


def _analisis(app, make_study, **overrides):
    """Persiste un estudio con imágenes válidas y devuelve el análisis."""
    data = {
        "label": "bacteriana",
        "probability": 91.25,
        "correo_medico": "medico@example.com",
        "original_png": _png("white"),
        "heatmap_png": _png("red"),
        "annotated_png": _png("black"),
    }
    data.update(overrides)

    with app.app_context():
        analysis_id = clinical.save_analysis(make_study(**data), "tester")
        return clinical.get_analysis(analysis_id)


def _rutas(app, analisis) -> dict:
    """Resuelve las rutas de las tres evidencias."""
    with app.app_context():
        return {
            "original": clinical.evidence_path(analisis, "original"),
            "heatmap": clinical.evidence_path(analisis, "heatmap"),
            "anotada": clinical.evidence_path(analisis, "anotada"),
        }


def test_generar_reporte_clinico_crea_pdf_con_imagenes(app, make_study, tmp_path):
    # Arrange
    analisis = _analisis(app, make_study)
    rutas = _rutas(app, analisis)

    # Act
    archivo = medical_reports.generar_reporte_clinico(
        analisis,
        rutas,
        tmp_path / "informes",
        generado_por="tester",
    )

    # Assert
    assert archivo.is_file()
    assert archivo.read_bytes().startswith(b"%PDF")
    assert "informe_clinico" in archivo.name


def test_generar_reporte_clinico_tolera_imagenes_ausentes(app, make_study, tmp_path):
    # Arrange
    analisis = _analisis(app, make_study)

    # Act
    archivo = medical_reports.generar_reporte_clinico(
        analisis,
        {"original": None, "heatmap": None, "anotada": None},
        tmp_path / "informes",
    )

    # Assert
    assert archivo.is_file()


@pytest.mark.parametrize("label", ["normal", "bacteriana", "viral"])
def test_conclusion_clinica_cubre_todas_las_clases(app, make_study, label):
    # Arrange
    analisis = _analisis(app, make_study, label=label)

    # Act
    conclusion = medical_reports.conclusion_clinica(analisis)

    # Assert
    assert "modelo" in conclusion.lower()
    assert "neumonía" in conclusion.lower()
    assert len(conclusion) > 100


def test_conclusion_clinica_gradua_por_probabilidad(app, make_study):
    # Arrange
    base = _analisis(app, make_study)
    alta = replace(base, probabilidad=95.0)
    media = replace(base, probabilidad=60.0)
    baja = replace(base, probabilidad=35.0)

    # Act
    textos = [medical_reports.conclusion_clinica(item) for item in (alta, media, baja)]

    # Assert
    assert "alta confianza" in textos[0]
    assert "no concluyentes" in textos[1]
    assert "señal débil" in textos[2]


def test_generar_reporte_estadistico_crea_pdf(app, make_study, tmp_path):
    # Arrange
    _analisis(app, make_study)
    with app.app_context():
        datos = clinical.statistics()

    # Act
    archivo = medical_reports.generar_reporte_estadistico(
        datos,
        tmp_path / "informes",
        generado_por="tester",
    )

    # Assert
    assert archivo.is_file()
    assert archivo.name.startswith("reporte_estadistico")
    assert archivo.read_bytes().startswith(b"%PDF")


def test_exportar_csv_escribe_encabezado_y_filas(app, make_study, tmp_path):
    # Arrange
    _analisis(app, make_study, correo_medico="")
    with app.app_context():
        filas = clinical.all_analyses()

    # Act
    archivo = exports.exportar_csv(filas, tmp_path / "historial.csv")

    # Assert
    contenido = archivo.read_text(encoding="utf-8-sig")
    lineas = contenido.splitlines()
    assert lineas[0].startswith("Fecha,Documento,Nombre")
    assert "bacteriana" in lineas[1]
    assert "Ana Pérez" in lineas[1]


def test_exportar_csv_sin_filas_solo_encabezado(tmp_path):
    # Act
    archivo = exports.exportar_csv([], tmp_path / "vacio.csv")

    # Assert
    assert len(archivo.read_text(encoding="utf-8-sig").splitlines()) == 1


def test_exportar_neutraliza_formulas_de_hoja_de_calculo(app, make_study, tmp_path):
    # Arrange
    _analisis(app, make_study, nombre="=SUM(A1:A2)", observaciones="+HYPERLINK()")
    with app.app_context():
        filas = clinical.all_analyses()
        resumen = clinical.summary_for(filas)

    # Act
    csv_path = exports.exportar_csv(filas, tmp_path / "formulas.csv")
    xlsx_path = exports.exportar_excel(filas, resumen, tmp_path / "formulas.xlsx")

    # Assert
    assert "'=SUM(A1:A2)" in csv_path.read_text(encoding="utf-8-sig")
    libro = load_workbook(xlsx_path)
    assert libro["Pacientes"]["C2"].value == "'=SUM(A1:A2)"
    assert libro["Pacientes"]["K2"].value == "'+HYPERLINK()"


def test_exportar_excel_incluye_pacientes_resumen_y_grafica(app, make_study, tmp_path):
    # Arrange
    _analisis(app, make_study)
    with app.app_context():
        filas = clinical.all_analyses()
        resumen = clinical.summary_for(filas)

    # Act
    archivo = exports.exportar_excel(filas, resumen, tmp_path / "historial.xlsx")

    # Assert
    libro = load_workbook(archivo)
    assert libro.sheetnames == ["Pacientes", "Resumen"]
    assert libro["Pacientes"]["A1"].value == "Fecha"
    assert libro["Pacientes"]["C2"].value == "Ana Pérez"
    assert libro["Resumen"]["A1"].value == "Reporte estadístico de neumonía"
    assert libro["Resumen"]["B4"].value == 1
    assert libro["Resumen"]["B5"].value == 0
    assert libro["Resumen"]["B6"].value == "100.00 %"
    assert libro["Resumen"]["B9"].value == "Positivos"
    assert libro["Resumen"]["C9"].value == "Negativos"
    assert libro["Resumen"]["D9"].value == "Total"
    assert len(libro["Resumen"]._charts) == 1


def test_build_message_incluye_copia_al_medico(app, make_study, tmp_path):
    # Arrange
    analisis = _analisis(app, make_study)
    adjuntos = [ruta for ruta in _rutas(app, analisis).values() if ruta]
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    # Act
    mensaje = build_message(
        _config(), analisis, [pdf, *adjuntos], copia="medico@example.com"
    )

    # Assert
    assert mensaje["To"] == "ana@example.com"
    assert mensaje["Cc"] == "medico@example.com"
    assert mensaje["Subject"].startswith("Informe radiológico IA")
    nombres = [adjunto.get_filename() for adjunto in mensaje.iter_attachments()]
    assert "informe.pdf" in nombres
    assert "original.png" in nombres


def test_enviar_informe_usa_smtp_y_copia_al_medico(
    app, make_study, tmp_path, monkeypatch
):
    # Arrange
    analisis = _analisis(app, make_study)
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    _FakeSMTP.instancias.clear()
    monkeypatch.setattr("web.clinical_email.smtplib.SMTP", _FakeSMTP)

    # Act
    destinatarios = enviar_informe(_config(), analisis, [pdf])

    # Assert
    assert "ana@example.com" in destinatarios
    assert "medico@example.com" in destinatarios
    enviado = _FakeSMTP.instancias[-1]
    assert enviado.starttls_llamado is True
    assert enviado.destinatarios == ["ana@example.com", "medico@example.com"]


def test_enviar_informe_sin_configuracion(app, make_study, tmp_path):
    # Arrange
    analisis = _analisis(app, make_study)

    # Act
    with pytest.raises(EmailNotConfigured):
        enviar_informe(EmailConfig(), analisis, [tmp_path / "informe.pdf"])


def test_enviar_informe_rechaza_correo_invalido(app, make_study, tmp_path):
    # Arrange
    analisis = _analisis(app, make_study, correo="sin-arroba")

    # Act
    with pytest.raises(ValueError):
        enviar_informe(_config(), analisis, [tmp_path / "informe.pdf"])


class _FakeSMTP:
    """Doble de prueba de ``smtplib.SMTP``."""

    instancias: ClassVar[list] = []

    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.starttls_llamado = False
        self.login_llamado = None
        self.destinatarios = None
        self.mensaje = None
        _FakeSMTP.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def starttls(self):
        self.starttls_llamado = True

    def login(self, user, password):
        self.login_llamado = (user, password)

    def send_message(self, message, to_addrs=None):
        self.mensaje = message
        self.destinatarios = list(to_addrs or [])
