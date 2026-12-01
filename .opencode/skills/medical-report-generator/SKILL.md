---
name: medical-report-generator
description: Procedimiento operativo para generar un informe clínico individual (PDF) de un análisis guardado, con datos del paciente, resultado, probabilidad, interpretación, radiografía original, mapa de calor Grad-CAM, conclusión automática y aviso legal. Úsala cuando haya que crear, descargar o enviar el informe de un paciente concreto.
---

# Medical Report Generator

Convierte un registro de `analisis` en un PDF listo para entregar. El objetivo es
que el documento se pueda imprimir sin retoques: datos completos, imágenes
legibles, conclusión comprensible y aviso legal visible.

## Entradas necesarias

- `Analysis` obtenido con `web.clinical.get_analysis(id)`.
- Rutas de evidencia resueltas con `web.clinical.evidence_path(analisis, tipo)`
  para `original`, `heatmap` y `anotada`. Nunca construyas la ruta a mano.
- Directorio de salida (`REPORTS_DIR`, por defecto `instance/reportes`).
- Cuenta que firma: `web.auth.operator_name()`.

Si el análisis no existe, devuelve 404; si faltan imágenes, el informe se genera
igual con el texto "Imagen no disponible".

## Generación

```python
from web import clinical, medical_reports

analisis = clinical.get_analysis(analysis_id)  # 404 si es None
rutas = {
    "original": clinical.evidence_path(analisis, "original"),
    "heatmap": clinical.evidence_path(analisis, "heatmap"),
    "anotada": clinical.evidence_path(analisis, "anotada"),
}
pdf = medical_reports.generar_reporte_clinico(
    analisis,
    rutas,
    current_app.config["REPORTS_DIR"],
    generado_por=operator_name(),
)
```

El nombre del archivo lo decide el sistema
(`informe_clinico_<cedula-saneada>_<id>_<fecha>.pdf`); no aceptes un nombre
propuesto por el usuario.

## Contenido obligatorio, en este orden

1. Cabecera: logo, título, folio `#000000` y fecha de generación.
2. Datos del paciente: nombre, documento, edad, género, fecha del análisis,
   teléfono, correo, médico y observaciones.
3. Resultado: clase legible, probabilidad con dos decimales, confianza y nivel
   de riesgo (`build_diagnosis`).
4. Estudio de imagen: radiografía original y mapa de calor lado a lado.
5. Interpretación: resumen y hallazgos del modelo.
6. Conclusión médica automática (`conclusion_clinica`) y recomendaciones.
7. Aviso legal destacado.
8. Pie: responsable, fecha, página y carácter académico.

## Conclusión automática

- Sin neumonía: tranquiliza sin descartar infección incipiente.
- Positivo con probabilidad ≥ 80 %: alta confianza, correlación inmediata.
- Positivo entre 50 % y 80 %: sugestivo, no concluyente, evaluación médica.
- Positivo por debajo de 50 %: señal débil, interpretar con cautela.

No cambies estos umbrales sin actualizar `tests/test_web_reports.py` y el ADR.

## Entrega

- **Descarga:** `send_file(..., as_attachment=True, mimetype="application/pdf")`.
- **Correo:** `web.clinical_email.enviar_informe(config, analisis, adjuntos)`
  envía al paciente y pone en copia a `correo_medico` si existe. Adjunta el PDF
  y las imágenes. Registra `clinical.mark_sent(id)` y `audit.registrar`.
- **Auditoría:** deja constancia de cada descarga y envío.

## Verificación mínima

- `pdf.is_file()` y el contenido empieza por `%PDF`.
- El PDF abre en un lector y las dos imágenes se ven.
- El aviso legal aparece en la última página.
- El texto no desborda: prueba con observaciones largas.
- `uv run pytest tests/test_web_reports.py -q` en verde.

## Errores frecuentes

| Síntoma | Causa probable | Corrección |
|---------|----------------|------------|
| `LayoutError` | Párrafo o imagen más ancho que la caja | Usa `_paragraph` y `_imagen` con límites |
| Imagen en blanco | Ruta relativa no resuelta contra `EVIDENCE_DIR` | Usa `evidence_path` |
| Texto con `<` o `&` roto | Se pasó texto crudo a ReportLab | Escapa con `_paragraph` |
| PDF sin imágenes | `ruta_*` vacía en la base | Verifica la carpeta de evidencias |
| Correo rechazado | Dirección con salto de línea | Valida con `validate_recipient` |
