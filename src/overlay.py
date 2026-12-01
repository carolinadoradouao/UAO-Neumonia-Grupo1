"""Composición visual del mapa de calor Grad-CAM sobre la radiografía.

Este módulo concentra la superposición del heatmap para que la interfaz web
produzca siempre el mismo resultado sin depender de herramientas de escritorio.
Reproduce los parámetros originales de la vista Tkinter retirada: mapa de color
JET, mezcla 60 % imagen / 40 % calor y salida de 512x512 píxeles.
"""

from __future__ import annotations

import cv2
import numpy as np

OUTPUT_SIZE = (512, 512)
BASE_WEIGHT = 0.6
HEATMAP_WEIGHT = 0.4


def _as_rgb_image(base: np.ndarray) -> np.ndarray:
    """Normaliza la imagen base a un arreglo RGB de tres canales.

    Args:
        base: Imagen en escala de grises, RGB o RGBA.

    Returns:
        Arreglo uint8 con tres canales.

    Raises:
        ValueError: Si la imagen no tiene 2 o 3 dimensiones, o si el número de
            canales no es 3 ni 4.
    """
    array = np.asarray(base).astype(np.uint8)

    if array.ndim == 2:
        return cv2.cvtColor(array, cv2.COLOR_GRAY2RGB)

    if array.ndim != 3:
        raise ValueError(
            f"La imagen base debe tener 2 o 3 dimensiones, no {array.ndim}."
        )

    channels = array.shape[2]
    if channels == 4:
        return cv2.cvtColor(array, cv2.COLOR_RGBA2RGB)
    if channels == 3:
        return array
    raise ValueError(
        f"La imagen base tiene una cantidad de canales no soportada: {channels}"
    )


def compose_gradcam(base: np.ndarray, heatmap: np.ndarray) -> np.ndarray:
    """Superpone un mapa de calor Grad-CAM sobre la imagen original.

    Args:
        base: Imagen original como arreglo en escala de grises, RGB o RGBA.
        heatmap: Mapa de calor 2D con valores en el rango [0.0, 1.0].

    Returns:
        Imagen RGB uint8 de 512x512 lista para mostrarse o codificarse como PNG.

    Raises:
        ValueError: Si la imagen base o el mapa de calor tienen una forma no
            soportada.
    """
    rgb = _as_rgb_image(base)

    heat = np.asarray(heatmap, dtype=np.float32)
    if heat.ndim == 3 and heat.shape[2] == 1:
        heat = heat[..., 0]
    if heat.ndim != 2:
        raise ValueError(f"El mapa de calor debe ser 2D, no {heat.ndim} dimensiones.")

    heat = np.nan_to_num(heat, nan=0.0, posinf=1.0, neginf=0.0)
    heat = np.clip(heat, 0.0, 1.0)
    heat = cv2.resize(heat, OUTPUT_SIZE)

    base_rgb = cv2.resize(rgb, OUTPUT_SIZE)
    heat_uint8 = np.uint8(heat * 255.0)
    colored = cv2.applyColorMap(heat_uint8, cv2.COLORMAP_JET)
    colored = cv2.cvtColor(colored, cv2.COLOR_BGR2RGB)
    return cv2.addWeighted(base_rgb, BASE_WEIGHT, colored, HEATMAP_WEIGHT, 0)
