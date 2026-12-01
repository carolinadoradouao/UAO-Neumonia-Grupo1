---
name: professional-medical-reports
description: Guía para construir y mantener informes médicos profesionales en este proyecto (PDF con ReportLab, Excel con openpyxl, CSV, correo SMTP, dashboard y centro de reportes). Úsala al añadir o modificar informes clínicos, exportaciones, indicadores, avisos legales, diseño de documentos o envío de resultados a pacientes y médicos.
---

# Professional Medical Reports

Los informes de este proyecto circulan fuera del equipo: los lee un paciente, un
médico o un auditor académico. El estándar no es "que se vea bonito", sino que el
documento sea **inequívoco, trazable y seguro**. Esta guía fija ese estándar.

## Principios irrenunciables

1. **El aviso legal nunca se omite.** Todo PDF individual incluye
   `DISCLAIMER` de `web/medical_reports.py`: herramienta académica, no
   dispositivo médico, no sustituye al profesional. También aparece en el
   correo.
2. **Todo dato del paciente se escapa.** En ReportLab usa
   `_paragraph()` (que aplica `html.escape`), nunca `Paragraph(texto_crudo)`.
   En Jinja2 deja el autoescape activo. En CSV/Excel evita fórmulas: una celda
   que empieza por `=`, `+`, `-` o `@` puede ejecutarse al abrirla.
3. **La conclusión es automática pero prudente.** `conclusion_clinica()` gradúa
   el lenguaje según la probabilidad (alta, sugerente, señal débil) y siempre
   recomienda correlación clínica. No prometas diagnósticos.
4. **Trazabilidad.** Cada informe indica folio, fecha de generación, cuenta
   responsable y página. Las descargas y envíos dejan fila en `auditoria`.
5. **Consistencia visual.** Paleta y estilos viven en `_styles()`; no crees
   estilos ad hoc en cada función. Reutiliza `_cabecera`, `_aviso_legal` y
   `_pie`.

## Arquitectura de los informes

| Necesidad | Módulo | Punto de entrada |
|-----------|--------|------------------|
| Informe individual | `web/medical_reports.py` | `generar_reporte_clinico(analisis, rutas, destino, generado_por)` |
| Reporte ejecutivo | `web/medical_reports.py` | `generar_reporte_estadistico(datos, destino, generado_por)` |
| CSV / Excel | `web/exports.py` | `exportar_csv(filas, destino)` / `exportar_excel(filas, datos, destino)` |
| Correo con adjuntos | `web/clinical_email.py` | `enviar_informe(config, analisis, adjuntos)` |
| Datos y series | `web/clinical.py` | `statistics()`, `summary_for(filas)`, `all_analyses(...)` |

El flujo de una exportación es siempre el mismo:
`filtros HTTP → clinical.all_analyses → resumen → generador → send_file`.
No escribas SQL en las rutas ni construyas rutas de archivo con datos del
usuario.

## Reglas de diseño del PDF

- Tamaño carta, márgenes de 2 cm, una sola columna.
- Cabecera con logo vectorial (`_logo()`), título y folio.
- Secciones en este orden: datos del paciente, resultado, estudio de imagen,
  interpretación, conclusión, recomendaciones, aviso legal.
- Imágenes lado a lado con leyenda; si falta una, escribe "Imagen no
  disponible" en lugar de romper el documento.
- Pie con línea, responsable y `Página N`.
- El texto debe caber: usa `Paragraph` con estilos, no `drawString` para
  párrafos largos.

## Datos y cálculos

- Positivo = `resultado != "normal"`; no dupliques esa regla, usa
  `Analysis.positivo`.
- Porcentajes: `round(valor, 2)` en pantalla y PDF; muestra `0.00 %` cuando no
  hay datos, nunca `NaN`.
- Series diarias: 14 días; mensuales: 12 meses; rellena con ceros.
- Los filtros de exportación deben ser los mismos que los del historial
  (`q`, `cedula`, `desde`, `hasta`, `resultado`, `orden`).

## Seguridad y privacidad

- Los documentos se escriben en `instance/reportes/` (ignorado por Git).
- Nunca incluyas rutas absolutas del disco en un PDF o en una respuesta HTTP.
- Valida los correos con `validate_recipient` antes de tocar cabeceras SMTP.
- Adjunta solo archivos existentes y con nombre controlado por el sistema.
- Si un informe contiene datos de salud, recuérdalo junto a los botones de
  descarga.

## Al modificar esta funcionalidad

1. Actualiza el módulo de dominio antes que la plantilla.
2. Añade o ajusta pruebas en `tests/test_web_reports.py` y
   `tests/test_web_admin_routes.py`.
3. Ejecuta `uv run pytest`, `uv run ruff check .` y
   `uv run ruff format --check .`.
4. Abre `/dashboard` y `/reportes` en el navegador y confirma que los lienzos
   tienen contenido: las pruebas HTTP no detectan errores de JavaScript y una
   variable mal nombrada deja las gráficas en blanco.
5. Si cambia el contrato público, actualiza `CONSTITUTION.md` y el ADR
   correspondiente en el mismo commit.
