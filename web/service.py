"""Orquestación de la predicción para la interfaz web.

Esta capa traduce una subida HTTP en una predicción mostrable: guarda el archivo
en un directorio temporal, delega la lectura y la inferencia en
``src.integrator`` y compone el heatmap con ``src.overlay``. No contiene lógica
de dominio propia ni importa TensorFlow.

La inferencia se serializa con un ``threading.Lock`` porque
``src.load_model.get_model`` mantiene un singleton de proceso: dos peticiones
simultáneas podrían cargar el modelo de 112 MB dos veces.
"""

from __future__ import annotations

import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from src import integrator
from src.overlay import compose_gradcam
from src.regions import Region, annotate_regions, find_regions

ALLOWED_SUFFIXES = frozenset({".dcm", ".jpeg", ".jpg", ".png"})

_INFERENCE_LOCK = threading.Lock()


@dataclass(frozen=True)
class Prediction:
    """Resultado listo para mostrarse en la plantilla.

    Attributes:
        label: Clase predicha (``bacteriana``, ``normal`` o ``viral``).
        probability: Probabilidad de la clase predicha, en porcentaje.
        original: Radiografía original como imagen de Pillow.
        heatmap: Composición del mapa de calor Grad-CAM sobre la radiografía.
        regions: Regiones de atención detectadas (vacías si la clase es normal).
        annotated: Radiografía con las regiones encerradas en círculos rojos.
    """

    label: str
    probability: float
    original: Image.Image
    heatmap: Image.Image
    regions: tuple[Region, ...] = ()
    annotated: Image.Image | None = None


def validate_suffix(filename: str) -> str:
    """Valida la extensión de un archivo subido.

    Args:
        filename: Nombre original del archivo enviado por el navegador.

    Returns:
        La extensión normalizada, en minúsculas y con punto.

    Raises:
        ValueError: Si el nombre está vacío o la extensión no está soportada.
    """
    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        allowed = ", ".join(sorted(ALLOWED_SUFFIXES))
        raise ValueError(f"Formato no soportado. Usa uno de: {allowed}.")
    return suffix


def predict_array(array) -> Prediction:
    """Predice y compone el heatmap a partir de una imagen en memoria.

    Args:
        array: Imagen uint8 en el formato devuelto por ``integrator.load_image``.

    Returns:
        La predicción con ambas imágenes listas para mostrarse.
    """
    with _INFERENCE_LOCK:
        label, probability, heatmap = integrator.predict(array)

    original = _to_pil(array)
    regions = find_regions(heatmap) if label != "normal" else ()
    annotated = Image.fromarray(annotate_regions(array, regions)) if regions else None

    return Prediction(
        label=label,
        probability=float(probability),
        original=original,
        heatmap=Image.fromarray(compose_gradcam(array, heatmap)),
        regions=regions,
        annotated=annotated,
    )


def predict_upload(upload) -> Prediction:
    """Procesa un archivo subido por el navegador.

    El archivo se escribe en un directorio temporal que se elimina al salir,
    antes de ejecutar la inferencia.

    Args:
        upload: Objeto con ``filename`` y ``save`` (``FileStorage`` de Werkzeug).

    Returns:
        La predicción con ambas imágenes listas para mostrarse.

    Raises:
        ValueError: Si el nombre no tiene una extensión soportada, si el archivo
            está vacío o si no puede decodificarse.
    """
    suffix = validate_suffix(upload.filename)

    with tempfile.TemporaryDirectory(prefix="uao_neumonia_") as tmpdir:
        path = Path(tmpdir) / f"estudio{suffix}"
        upload.save(path)

        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError("El archivo está vacío.")

        array, _ = integrator.load_image(str(path))

    return predict_array(array)


def load_preview_image(upload) -> Image.Image:
    """Carga una radiografía subida como imagen Pillow para la vista previa.

    Reutiliza la lectura de ``integrator`` (DICOM o imagen convencional) sin
    ejecutar la inferencia, de modo que el navegador pueda previsualizar
    también los archivos DICOM, que no decodifica de forma nativa.

    Args:
        upload: Objeto con ``filename`` y ``save`` (``FileStorage`` de Werkzeug).

    Returns:
        Imagen de Pillow lista para codificarse como PNG.

    Raises:
        ValueError: Si la extensión no está soportada o el archivo está vacío.
    """
    suffix = validate_suffix(upload.filename)

    with tempfile.TemporaryDirectory(prefix="uao_neumonia_") as tmpdir:
        path = Path(tmpdir) / f"vista{suffix}"
        upload.save(path)

        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError("El archivo está vacío.")

        array, _ = integrator.load_image(str(path))

    return _to_pil(array)


def _to_pil(array) -> Image.Image:
    """Convierte el arreglo leído en una imagen de Pillow mostrable."""
    if isinstance(array, Image.Image):
        return array
    return Image.fromarray(array)
