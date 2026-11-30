"""Persistencia local del historial de estudios en formato CSV.

El historial vive fuera de Git (``instance/historial.csv`` por defecto) y la
escritura se serializa para evitar filas corruptas si llegan peticiones
simultáneas.
"""

from __future__ import annotations

import csv
import threading
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from web.store import Study

FIELDS = (
    "fecha",
    "cedula",
    "nombre",
    "edad",
    "sexo",
    "correo",
    "telefono",
    "medico",
    "diagnostico",
    "probabilidad",
)

_LOCK = threading.Lock()


def guardar_estudio(study: Study, historial_path: Path) -> Path:
    """Añade una fila al historial y devuelve la ruta usada.

    Args:
        study: Estudio analizado.
        historial_path: Archivo CSV de destino.

    Returns:
        La ruta del historial actualizado.
    """
    destino = Path(historial_path)
    destino.parent.mkdir(parents=True, exist_ok=True)

    with _LOCK:
        nuevo = not destino.exists() or destino.stat().st_size == 0
        with destino.open("a", newline="", encoding="utf-8") as archivo:
            writer = csv.writer(archivo)
            if nuevo:
                writer.writerow(FIELDS)
            writer.writerow(
                [
                    study.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    study.cedula,
                    study.nombre,
                    study.edad,
                    study.sexo,
                    study.correo,
                    study.telefono,
                    study.medico,
                    study.label,
                    f"{study.probability:.2f}",
                ]
            )
    return destino


def leer_historial(historial_path: Path) -> list[dict]:
    """Lee las filas del historial en orden cronológico.

    Args:
        historial_path: Archivo CSV de origen.

    Returns:
        Lista de diccionarios, uno por estudio. Vacía si el archivo no existe
        o no tiene datos.
    """
    destino = Path(historial_path)
    if not destino.exists():
        return []

    with destino.open(newline="", encoding="utf-8") as archivo:
        return [dict(fila) for fila in csv.DictReader(archivo)]


def borrar_estudio(historial_path: Path, indice: int) -> bool:
    """Elimina el registro en la posición indicada y devuelve si hubo éxito.

    Args:
        historial_path: Archivo CSV de destino.
        indice: Posición (basada en cero) de la fila a eliminar.

    Returns:
        ``True`` si la fila se eliminó; ``False`` si el índice no es válido.
    """
    destino = Path(historial_path)
    filas = leer_historial(destino)

    if not 0 <= indice < len(filas):
        return False

    filas.pop(indice)

    with _LOCK:
        destino.parent.mkdir(parents=True, exist_ok=True)
        with destino.open("w", newline="", encoding="utf-8") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(FIELDS)
            for fila in filas:
                writer.writerow([fila[campo] for campo in FIELDS])

    return True
