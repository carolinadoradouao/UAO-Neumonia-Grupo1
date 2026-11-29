"""Detección y marcado de las regiones relevantes de un Grad-CAM.

El mapa de calor es continuo; la interfaz necesita regiones concretas para
explicar dónde se fijó el modelo y para encerrarlas en un círculo. Este módulo
hace esa conversión con operaciones geométricas: umbral, agrupación de píxeles
conectados y filtrado por área. No conoce Flask ni Tkinter, así que ambas vistas
pueden compartirlo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageDraw

SIZE = (512, 512)
DEFAULT_THRESHOLD = 0.6
PEAK_RATIO = 0.75
MIN_AREA_FRACTION = 0.004
DEFAULT_MAX_REGIONS = 3
MARGIN = 0.18
RED = (198, 40, 40)
HALO = (255, 255, 255)


@dataclass(frozen=True)
class Region:
    """Región de atención normalizada sobre la radiografía.

    Attributes:
        cx: Centro horizontal en el rango ``[0, 1]``.
        cy: Centro vertical en el rango ``[0, 1]``.
        rx: Radio horizontal en el rango ``[0, 1]``.
        ry: Radio vertical en el rango ``[0, 1]``.
        score: Atención media del mapa de calor dentro de la región.
    """

    cx: float
    cy: float
    rx: float
    ry: float
    score: float

    @property
    def area(self) -> float:
        """Área aproximada de la elipse, como fracción de la imagen."""
        return math.pi * self.rx * self.ry


def find_regions(
    heatmap,
    threshold: float = DEFAULT_THRESHOLD,
    max_regions: int = DEFAULT_MAX_REGIONS,
) -> tuple[Region, ...]:
    """Extrae las regiones con mayor atención de un mapa de calor.

    Args:
        heatmap: Mapa 2D con valores en ``[0, 1]`` (se recorta y redimensiona).
        threshold: Umbral mínimo absoluto para considerar atención.
        max_regions: Número máximo de regiones devueltas.

    Returns:
        Regiones ordenadas de mayor a menor atención. Tupla vacía si el mapa no
        tiene señal suficiente.

    Raises:
        ValueError: Si el mapa no es 2D o está vacío.
    """
    heat = _normalize_heatmap(heatmap)
    peak = float(heat.max())
    if peak <= 0.0 or max_regions <= 0:
        return ()

    limit = max(float(threshold), peak * PEAK_RATIO)
    mask = np.uint8(heat >= limit) * 255
    kernel = np.ones((15, 15), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.dilate(mask, kernel, iterations=1)

    total = float(SIZE[0] * SIZE[1])
    minimum = MIN_AREA_FRACTION * total
    count, labels, stats, _centroids = cv2.connectedComponentsWithStats(mask)

    candidates: list[Region] = []
    for index in range(1, count):
        area = float(stats[index, cv2.CC_STAT_AREA])
        if area < minimum:
            continue

        left = int(stats[index, cv2.CC_STAT_LEFT])
        top = int(stats[index, cv2.CC_STAT_TOP])
        width = int(stats[index, cv2.CC_STAT_WIDTH])
        height = int(stats[index, cv2.CC_STAT_HEIGHT])

        component = labels == index
        score = float(heat[component].mean())

        rx = _radius(width, SIZE[0])
        ry = _radius(height, SIZE[1])
        cx = _center(left + width / 2, SIZE[0], rx)
        cy = _center(top + height / 2, SIZE[1], ry)
        candidates.append(Region(cx=cx, cy=cy, rx=rx, ry=ry, score=score))

    candidates.sort(key=lambda region: region.score, reverse=True)
    return tuple(candidates[:max_regions])


def annotate_regions(
    image,
    regions: tuple[Region, ...],
    color: tuple[int, int, int] = RED,
) -> np.ndarray:
    """Dibuja un círculo rojo alrededor de cada región sobre la radiografía.

    Se añade un halo claro para que el trazo se distinga tanto sobre zonas
    oscuras como sobre zonas claras de la imagen.

    Args:
        image: Radiografía en escala de grises, RGB o RGBA.
        regions: Regiones normalizadas que se quieren señalar.
        color: Color RGB del trazo principal.

    Returns:
        Imagen RGB de ``512x512`` con los círculos dibujados.
    """
    rgb = _to_rgb(image)
    canvas = Image.fromarray(cv2.resize(rgb, SIZE)).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    stroke = max(3, SIZE[0] // 128)

    for region in regions:
        box = (
            (region.cx - region.rx) * SIZE[0],
            (region.cy - region.ry) * SIZE[1],
            (region.cx + region.rx) * SIZE[0],
            (region.cy + region.ry) * SIZE[1],
        )
        draw.ellipse(box, outline=HALO, width=stroke + 3)
        draw.ellipse(box, outline=color, width=stroke)

    return np.asarray(canvas)


def _normalize_heatmap(heatmap) -> np.ndarray:
    """Valida, recorta y redimensiona el mapa de calor."""
    heat = np.asarray(heatmap, dtype=np.float32)
    if heat.ndim == 3 and heat.shape[2] == 1:
        heat = heat[..., 0]
    if heat.ndim != 2:
        raise ValueError(f"El mapa de calor debe ser 2D, no {heat.ndim} dimensiones.")
    if heat.size == 0:
        raise ValueError("El mapa de calor está vacío.")

    heat = np.nan_to_num(heat, nan=0.0, posinf=1.0, neginf=0.0)
    heat = np.clip(heat, 0.0, 1.0)
    return cv2.resize(heat, SIZE, interpolation=cv2.INTER_LINEAR)


def _radius(size: float, total: int) -> float:
    """Convierte un ancho o alto en píxeles a radio normalizado con margen."""
    radius = (size / total) / 2 * (1 + MARGIN)
    return float(min(0.5, max(0.03, radius)))


def _center(position: float, total: int, radius: float) -> float:
    """Normaliza el centro y lo mantiene dentro de la imagen."""
    center = position / total
    return float(min(max(center, radius), 1 - radius))


def _to_rgb(image) -> np.ndarray:
    """Normaliza la imagen a un arreglo RGB uint8."""
    array = np.asarray(image).astype(np.uint8)
    if array.ndim == 2:
        return cv2.cvtColor(array, cv2.COLOR_GRAY2RGB)
    if array.ndim != 3:
        raise ValueError(f"La imagen debe tener 2 o 3 dimensiones, no {array.ndim}.")

    channels = array.shape[2]
    if channels == 4:
        return cv2.cvtColor(array, cv2.COLOR_RGBA2RGB)
    if channels == 3:
        return array
    raise ValueError(
        f"La imagen tiene una cantidad de canales no soportada: {channels}"
    )
