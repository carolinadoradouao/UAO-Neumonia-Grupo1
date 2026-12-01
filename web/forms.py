"""Validación de los datos del paciente enviados por el formulario web."""

from __future__ import annotations

import re
from dataclasses import dataclass

SEXOS = frozenset({"Masculino", "Femenino", "Otro"})
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TELEFONO_PATTERN = re.compile(r"^[0-9+()\-\s]{0,25}$")
CEDULA_PATTERN = re.compile(r"^[0-9]{1,15}$")

MAX_NOMBRE = 120
MAX_CORREO = 254
MAX_MEDICO = 120
MAX_OBSERVACIONES = 1000


def _texto(data, key: str) -> str:
    """Devuelve un campo de texto recortado."""
    return (data.get(key) or "").strip()


def _linea(data, key: str) -> str:
    """Normaliza un campo de una sola línea (sin saltos ni espacios dobles)."""
    return " ".join(_texto(data, key).split())


@dataclass(frozen=True)
class StudyForm:
    """Datos del paciente ya validados.

    Attributes:
        cedula: Documento numérico de 1 a 15 dígitos.
        nombre: Nombre completo, obligatorio.
        edad: Edad entre 0 y 120 años.
        sexo: Uno de ``SEXOS``.
        correo: Correo válido o cadena vacía.
        telefono: Teléfono con caracteres permitidos o cadena vacía.
        medico: Médico tratante o cadena vacía.
        correo_medico: Correo del médico tratante o cadena vacía.
        observaciones: Observaciones clínicas o cadena vacía.
    """

    cedula: str
    nombre: str
    edad: int
    sexo: str
    correo: str
    telefono: str
    medico: str
    observaciones: str
    correo_medico: str = ""

    @classmethod
    def from_request(cls, request) -> StudyForm:
        """Valida el formulario de una petición Flask."""
        return cls.from_mapping(request.form)

    @classmethod
    def from_mapping(cls, data) -> StudyForm:
        """Valida un mapeo de campos y devuelve el formulario tipado.

        Args:
            data: Mapeo con los campos del formulario.

        Returns:
            El formulario validado.

        Raises:
            ValueError: Si algún campo no cumple las reglas.
        """
        cedula = _texto(data, "cedula")
        if not CEDULA_PATTERN.fullmatch(cedula):
            raise ValueError("El documento debe contener solo dígitos (máximo 15).")

        nombre = _linea(data, "nombre_paciente")
        if not nombre:
            raise ValueError("El nombre del paciente es obligatorio.")
        if len(nombre) > MAX_NOMBRE:
            raise ValueError(f"El nombre no puede superar {MAX_NOMBRE} caracteres.")

        edad_texto = _texto(data, "edad")
        try:
            edad = int(edad_texto)
        except ValueError as error:
            raise ValueError("La edad debe ser un número entero.") from error
        if not 0 <= edad <= 120:
            raise ValueError("La edad debe estar entre 0 y 120 años.")

        sexo = _linea(data, "sexo")
        if sexo not in SEXOS:
            raise ValueError("Selecciona un sexo válido.")

        correo = _linea(data, "correo")
        if correo:
            if len(correo) > MAX_CORREO:
                raise ValueError("El correo es demasiado largo.")
            if "\r" in correo or "\n" in correo:
                raise ValueError("El correo contiene caracteres no permitidos.")
            if not EMAIL_PATTERN.fullmatch(correo):
                raise ValueError(f"El correo no es válido: {correo}")

        telefono = _linea(data, "telefono")
        if telefono and not TELEFONO_PATTERN.fullmatch(telefono):
            raise ValueError("El teléfono solo admite dígitos, espacios, +, -, ( y ).")

        medico = _linea(data, "medico")
        if len(medico) > MAX_MEDICO:
            raise ValueError(f"El médico no puede superar {MAX_MEDICO} caracteres.")

        correo_medico = _linea(data, "correo_medico")
        if correo_medico:
            if len(correo_medico) > MAX_CORREO:
                raise ValueError("El correo del médico es demasiado largo.")
            if "\r" in correo_medico or "\n" in correo_medico:
                raise ValueError(
                    "El correo del médico contiene caracteres no permitidos."
                )
            if not EMAIL_PATTERN.fullmatch(correo_medico):
                raise ValueError(f"El correo del médico no es válido: {correo_medico}")

        observaciones = _texto(data, "observaciones")
        if len(observaciones) > MAX_OBSERVACIONES:
            raise ValueError(
                f"Las observaciones no pueden superar {MAX_OBSERVACIONES} caracteres."
            )

        return cls(
            cedula=cedula,
            nombre=nombre,
            edad=edad,
            sexo=sexo,
            correo=correo,
            telefono=telefono,
            medico=medico,
            observaciones=observaciones,
            correo_medico=correo_medico,
        )

    def to_dict(self) -> dict:
        """Devuelve los campos como diccionario plano."""
        return {
            "cedula": self.cedula,
            "nombre": self.nombre,
            "edad": self.edad,
            "sexo": self.sexo,
            "correo": self.correo,
            "telefono": self.telefono,
            "medico": self.medico,
            "observaciones": self.observaciones,
            "correo_medico": self.correo_medico,
        }
