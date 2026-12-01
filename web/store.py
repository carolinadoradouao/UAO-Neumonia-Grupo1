"""Almacén en memoria de estudios recientes.

Sustituye el diccionario global que mezclaba estudios entre peticiones. Cada
análisis recibe un token opaco y solo puede consultarse con ese token. Las
entradas caducan y el número de estudios simultáneos está acotado, de modo que
la memoria no crece sin control.
"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.regions import Region


@dataclass(frozen=True)
class Study:
    """Datos de un análisis listo para mostrarse, descargarse o enviarse.

    Attributes:
        cedula: Documento del paciente (solo dígitos).
        nombre: Nombre completo.
        edad: Edad en años.
        sexo: Sexo registrado.
        correo: Correo de destino (puede estar vacío).
        telefono: Teléfono de contacto (puede estar vacío).
        medico: Médico tratante (puede estar vacío).
        observaciones: Observaciones clínicas (pueden estar vacías).
        label: Clase predicha por el modelo.
        probability: Probabilidad de la clase predicha, en porcentaje.
        original_png: Radiografía original codificada como PNG.
        heatmap_png: Composición Grad-CAM codificada como PNG.
        created_at: Momento en que se guardó el estudio.
        regions: Regiones de atención detectadas en el mapa de calor.
        annotated_png: Radiografía con círculos rojos, si hay regiones.
        correo_medico: Correo del médico tratante (opcional, para la copia).
        analysis_id: Identificador en el historial clínico, si se guardó.
    """

    cedula: str
    nombre: str
    edad: int
    sexo: str
    correo: str
    telefono: str
    medico: str
    observaciones: str
    label: str
    probability: float
    original_png: bytes
    heatmap_png: bytes
    created_at: datetime = field(default_factory=datetime.now)
    regions: tuple[Region, ...] = ()
    annotated_png: bytes = b""
    correo_medico: str = ""
    analysis_id: int = 0


class StudyStore:
    """Almacén acotado y con caducidad para los estudios recientes."""

    def __init__(self, ttl_seconds: int = 3600, max_entries: int = 8) -> None:
        """Inicializa el almacén.

        Args:
            ttl_seconds: Segundos que un estudio permanece disponible.
            max_entries: Número máximo de estudios conservados.
        """
        self._ttl = max(1, int(ttl_seconds))
        self._max_entries = max(1, int(max_entries))
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[float, Study]] = {}

    def save(self, study: Study) -> str:
        """Guarda un estudio y devuelve su token de acceso."""
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._purge_locked()
            while len(self._entries) >= self._max_entries:
                oldest = next(iter(self._entries))
                del self._entries[oldest]
            self._entries[token] = (time.monotonic(), study)
        return token

    def get(self, token: str) -> Study | None:
        """Devuelve el estudio asociado al token, o ``None`` si no existe."""
        with self._lock:
            self._purge_locked()
            entry = self._entries.get(token)
            if entry is None:
                return None
            return entry[1]

    def _purge_locked(self) -> None:
        """Elimina las entradas caducadas. Debe llamarse con el lock tomado."""
        now = time.monotonic()
        expired = [
            token
            for token, (saved_at, _study) in self._entries.items()
            if now - saved_at > self._ttl
        ]
        for token in expired:
            del self._entries[token]
