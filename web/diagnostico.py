"""Lectura clínica detallada de un estudio.

Traduce la salida del modelo (clase, probabilidad y regiones de atención) a un
texto estructurado que la web y el PDF comparten: resumen, hallazgos,
recomendaciones, signos de alarma y limitaciones. El texto es orientativo y
siempre recuerda que la herramienta no sustituye al profesional de la salud.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.regions import Region

CONDITIONS = {
    "bacteriana": "Neumonía bacteriana",
    "viral": "Neumonía viral",
    "normal": "Sin signos de neumonía",
}

RISK_LABELS = {
    "alto": "Riesgo alto",
    "moderado": "Riesgo moderado",
    "bajo": "Riesgo bajo",
}

LIMITATIONS = (
    "Herramienta académica entrenada con un conjunto limitado de imágenes. No "
    "es un dispositivo médico, no emite un diagnóstico definitivo y puede "
    "fallar en neumonías incipientes, derrames o radiografías de baja calidad."
)

ALARMS = (
    "Dificultad para respirar o sensación de ahogo en reposo.",
    "Fiebre alta persistente o deterioro rápido del estado general.",
    "Dolor torácico intenso, confusión o labios azulados.",
    "En niños pequeños, adultos mayores o embarazadas, consultar sin esperar.",
)


@dataclass(frozen=True)
class RegionFinding:
    """Región señalada, lista para mostrarse en la interfaz.

    Attributes:
        number: Orden de la región (1 es la de mayor atención).
        location: Descripción anatómica en español.
        attention: Atención media del mapa de calor, en porcentaje.
        extent: Descripción cualitativa del tamaño.
    """

    number: int
    location: str
    attention: float
    extent: str


@dataclass(frozen=True)
class Diagnosis:
    """Lectura detallada y apta para plantillas.

    Attributes:
        risk: ``alto``, ``moderado`` o ``bajo``.
        risk_label: Etiqueta visible del riesgo.
        condition: Nombre legible de la clase detectada.
        confidence: ``alta``, ``media`` o ``baja``.
        summary: Párrafo que resume la interpretación.
        findings: Hallazgos del modelo, uno por elemento.
        regions: Regiones señaladas con círculos rojos.
        recommendations: Pasos sugeridos según el riesgo.
        alarms: Signos de alarma que justifican atención urgente.
        limitations: Advertencia sobre el alcance de la herramienta.
    """

    risk: str
    risk_label: str
    condition: str
    confidence: str
    summary: str
    findings: tuple[str, ...]
    regions: tuple[RegionFinding, ...]
    recommendations: tuple[str, ...]
    alarms: tuple[str, ...]
    limitations: str


def build_diagnosis(
    label: str,
    probability: float,
    regions: tuple[Region, ...] = (),
) -> Diagnosis:
    """Construye la lectura detallada a partir de la salida del modelo.

    Args:
        label: Clase predicha (``bacteriana``, ``viral`` o ``normal``).
        probability: Probabilidad de la clase predicha, en porcentaje.
        regions: Regiones de atención detectadas en el Grad-CAM.

    Returns:
        La lectura detallada lista para la plantilla y el PDF.
    """
    probability = float(probability)
    risk = risk_for(label, probability)
    condition = condition_name(label)
    confidence = confidence_name(probability)
    findings = _findings(label, probability, confidence, regions)
    region_findings = tuple(
        RegionFinding(
            number=index,
            location=describe_location(region),
            attention=float(region.score) * 100,
            extent=describe_extent(region),
        )
        for index, region in enumerate(regions, start=1)
    )

    return Diagnosis(
        risk=risk,
        risk_label=RISK_LABELS[risk],
        condition=condition,
        confidence=confidence,
        summary=_summary(label, probability, condition, confidence, regions),
        findings=findings,
        regions=region_findings,
        recommendations=_recommendations(risk),
        alarms=ALARMS,
        limitations=LIMITATIONS,
    )


def risk_for(label: str, probability: float) -> str:
    """Clasifica el riesgo combinando la clase y la confianza del modelo.

    Una clase normal nunca se marca como riesgo. Si el modelo detecta
    neumonía, la probabilidad alta eleva el riesgo; una probabilidad menor
    mantiene la sospecha y exige correlación clínica.
    """
    if label == "normal":
        return "bajo"
    if float(probability) >= 80:
        return "alto"
    return "moderado"


def condition_name(label: str) -> str:
    """Devuelve el nombre legible de la clase detectada."""
    return CONDITIONS.get(label, label.capitalize() or "Resultado no disponible")


def confidence_name(probability: float) -> str:
    """Traduce la probabilidad a una confianza cualitativa."""
    if probability >= 85:
        return "alta"
    if probability >= 60:
        return "media"
    return "baja"


def describe_location(region: Region) -> str:
    """Describe la posición de la región con convención radiológica.

    El lado derecho del paciente aparece a la izquierda de la imagen.
    """
    if region.cx < 0.42:
        side = "campo pulmonar derecho"
    elif region.cx > 0.58:
        side = "campo pulmonar izquierdo"
    else:
        side = "región central"

    if region.cy < 0.34:
        band = "zona superior"
    elif region.cy < 0.67:
        band = "zona media"
    else:
        band = "zona inferior"
    return f"{side}, {band}"


def describe_extent(region: Region) -> str:
    """Clasifica el tamaño de la región en focal, media o amplia."""
    if region.area >= 0.10:
        return "extensión amplia"
    if region.area >= 0.04:
        return "extensión media"
    return "extensión focal"


def _summary(
    label: str,
    probability: float,
    condition: str,
    confidence: str,
    regions: tuple[Region, ...],
) -> str:
    """Redacta el párrafo de resumen según la clase y la confianza."""
    if label == "normal":
        return (
            "El modelo no identifica patrones radiológicos compatibles con "
            f"neumonía. La confianza en esta clase es {confidence} "
            f"({probability:.2f} %). Una radiografía sin hallazgos no descarta "
            "una infección incipiente: si los síntomas persisten, conviene "
            "repetir la valoración clínica."
        )

    total = len(regions)
    if total == 0:
        focus = (
            "El mapa de calor no mostró una región dominante; la predicción se "
            "apoya en patrones distribuidos por la imagen."
        )
    elif total == 1:
        focus = "El mapa de calor concentra la atención en una región del pulmón."
    else:
        focus = (
            f"El mapa de calor concentra la atención en {total} regiones del pulmón."
        )

    if confidence == "alta":
        reading = "El patrón es compatible con un proceso infeccioso activo."
    elif confidence == "media":
        reading = "El patrón es sugestivo, aunque no concluyente."
    else:
        reading = "El patrón es débil y debe interpretarse con cautela."

    return (
        f"El modelo clasifica la radiografía como {condition.lower()} con "
        f"confianza {confidence} ({probability:.2f} %). {focus} {reading} "
        "Se recomienda correlacionarlo con los síntomas y la exploración física."
    )


def _findings(
    label: str,
    probability: float,
    confidence: str,
    regions: tuple[Region, ...],
) -> tuple[str, ...]:
    """Construye la lista de hallazgos objetivos del análisis."""
    findings = [
        f"Clase detectada: {condition_name(label)} "
        f"({probability:.2f} % de confianza del modelo).",
        f"Confianza del modelo: {confidence}.",
    ]

    if label == "normal":
        findings.append("No se resaltan regiones sospechosas en la radiografía.")
    elif regions:
        findings.append(
            f"Regiones con mayor atención: {len(regions)}. Se detallan abajo."
        )
    else:
        findings.append(
            "El mapa de calor no mostró una región dominante; la atención está "
            "repartida por la imagen."
        )

    findings.append(
        "La lectura se basa solo en la imagen: no considera síntomas, "
        "laboratorio ni antecedentes del paciente."
    )
    return tuple(findings)


def _recommendations(risk: str) -> tuple[str, ...]:
    """Devuelve recomendaciones proporcionales al riesgo."""
    if risk == "alto":
        return (
            "Valoración médica presencial y correlación con los síntomas.",
            "Considerar laboratorio y estudios complementarios según criterio clínico.",
            "No iniciar, cambiar ni suspender antibióticos sin indicación médica.",
            "Control radiológico si el cuadro no mejora en 48 a 72 horas.",
        )
    if risk == "moderado":
        return (
            "Evaluación médica para confirmar o descartar el hallazgo.",
            "Vigilar fiebre, tos, disnea y saturación de oxígeno.",
            "Repetir la radiografía o ampliar estudios si los síntomas avanzan.",
            "No iniciar antibióticos por cuenta propia.",
        )
    return (
        "Mantener seguimiento clínico si los síntomas continúan.",
        "Consultar si aparecen fiebre alta, disnea o dolor torácico.",
        "Repetir la valoración si hay cambios en el cuadro respiratorio.",
    )
