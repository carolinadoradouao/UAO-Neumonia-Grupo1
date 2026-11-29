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
