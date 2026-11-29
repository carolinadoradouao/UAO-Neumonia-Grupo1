"""Serialización de imágenes para la interfaz web.

Convierte arreglos de NumPy o imágenes de Pillow a PNG y a ``data:`` URI, de
forma que las plantillas puedan incrustar las imágenes sin escribir archivos ni
servir contenido desde disco.
"""

from __future__ import annotations

import base64
import io

import numpy as np
from PIL import Image

PNG_MIME = "image/png"


def to_pil(image) -> Image.Image:
    """Convierte un arreglo o una imagen en una instancia de Pillow.

    Args:
        image: Arreglo de NumPy o ``PIL.Image`` ya construida.

    Returns:
        Imagen de Pillow lista para codificarse.
    """
    if isinstance(image, Image.Image):
        return image
    return Image.fromarray(np.asarray(image))


def to_png_bytes(image) -> bytes:
    """Codifica una imagen como PNG en memoria.

    Args:
        image: Arreglo de NumPy o ``PIL.Image``.

    Returns:
        Bytes del PNG codificado.
    """
    buffer = io.BytesIO()
    to_pil(image).save(buffer, format="PNG")
    return buffer.getvalue()


def to_data_uri(image) -> str:
    """Codifica una imagen como URI de datos embebible en HTML.

    Args:
        image: Arreglo de NumPy o ``PIL.Image``.

    Returns:
        Cadena ``data:image/png;base64,...``.
    """
    return png_to_data_uri(to_png_bytes(image))


def png_to_data_uri(png_bytes: bytes) -> str:
    """Convierte bytes PNG ya codificados en un URI de datos.

    Args:
        png_bytes: Contenido binario de un PNG.

    Returns:
        Cadena ``data:image/png;base64,...``.
    """
    encoded = base64.b64encode(png_bytes).decode("ascii")
    return f"data:{PNG_MIME};base64,{encoded}"
