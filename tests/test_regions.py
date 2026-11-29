"""Pruebas de detección y marcado de regiones del mapa de calor."""

from __future__ import annotations

import numpy as np
import pytest

from src.regions import Region, annotate_regions, find_regions


def _blob(cx: int, cy: int, sigma: float = 26.0, size: int = 512) -> np.ndarray:
    """Genera un mapa de calor gaussiano centrado en ``(cx, cy)``."""
    y, x = np.mgrid[0:size, 0:size]
    heat = np.exp(-(((x - cx) ** 2 + (y - cy) ** 2) / (2 * sigma**2)))
    return heat.astype(np.float32)


def test_find_regions_localiza_el_pico():
    # Arrange
    heat = _blob(140, 260)

    # Act
    regions = find_regions(heat)

    # Assert
    assert len(regions) == 1
    assert regions[0].cx == pytest.approx(140 / 512, abs=0.08)
    assert regions[0].cy == pytest.approx(260 / 512, abs=0.08)
    assert regions[0].score > 0.5


def test_find_regions_ordena_por_atencion():
    # Arrange
    heat = np.maximum(_blob(120, 120, sigma=22), _blob(400, 400, sigma=30))

    # Act
    regions = find_regions(heat)

    # Assert
    assert len(regions) == 2
    assert regions[0].score >= regions[1].score


def test_find_regions_respeta_el_maximo():
    # Arrange
    heat = np.zeros((512, 512), dtype=np.float32)
    for cx, cy in ((80, 80), (256, 80), (432, 80), (80, 432)):
        heat = np.maximum(heat, _blob(cx, cy, sigma=18))

    # Act
    regions = find_regions(heat, max_regions=2)

    # Assert
    assert len(regions) == 2


def test_find_regions_ignora_mapa_sin_senal():
    # Act / Assert
    assert find_regions(np.zeros((512, 512), dtype=np.float32)) == ()
    assert find_regions(np.full((512, 512), 0.2, dtype=np.float32)) == ()


def test_find_regions_rechaza_forma_invalida():
    # Act / Assert
    with pytest.raises(ValueError, match="2D"):
        find_regions(np.zeros((8, 8, 3), dtype=np.float32))


def test_find_regions_rechaza_mapa_vacio():
    # Act / Assert
    with pytest.raises(ValueError, match="vacío"):
        find_regions(np.zeros((0, 0), dtype=np.float32))


def test_annotate_regions_dibuja_trazos_rojos():
    # Arrange
    base = np.zeros((512, 512), dtype=np.uint8)
    region = Region(cx=0.5, cy=0.5, rx=0.2, ry=0.2, score=0.9)

    # Act
    marcada = annotate_regions(base, (region,))

    # Assert
    rojo = marcada[:, :, 0].astype(int)
    verde = marcada[:, :, 1].astype(int)
    assert marcada.shape == (512, 512, 3)
    assert (rojo > 150).any()
    assert ((rojo > 150) & (verde < 100)).any()


def test_annotate_regions_sin_regiones_conserva_la_imagen():
    # Arrange
    base = np.full((512, 512), 40, dtype=np.uint8)

    # Act
    marcada = annotate_regions(base, ())

    # Assert
    assert marcada.shape == (512, 512, 3)
    assert np.array_equal(marcada[:, :, 0], marcada[:, :, 1])


def test_region_area_es_una_fraccion():
    # Arrange
    region = Region(cx=0.5, cy=0.5, rx=0.1, ry=0.1, score=0.8)

    # Act / Assert
    assert region.area == pytest.approx(np.pi * 0.01)
