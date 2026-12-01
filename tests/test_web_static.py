"""Pruebas de los recursos estáticos que dibujan las gráficas."""

from __future__ import annotations

from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parents[1] / "web" / "static"


def test_dashboard_js_entrega_las_opciones_a_chart():
    """El objeto de configuración debe llamarse igual que la constante.

    Un ``options`` sin definir lanzaba ``ReferenceError`` y dejaba en blanco
    los tres lienzos del dashboard y los dos del centro de reportes.
    """
    codigo = (STATIC_DIR / "dashboard.js").read_text(encoding="utf-8")

    assert "const opciones =" in codigo
    assert "options: opciones" in codigo


def test_dashboard_js_distingue_positivos_y_negativos_por_color():
    """Las series deben nombrarse y colorearse de forma inequívoca."""
    codigo = (STATIC_DIR / "dashboard.js").read_text(encoding="utf-8")

    assert "Positivos (enfermos)" in codigo
    assert "Negativos (sanos)" in codigo
    assert "#b42318" in codigo
    assert "#0f766e" in codigo
    assert "stacked: true" in codigo
