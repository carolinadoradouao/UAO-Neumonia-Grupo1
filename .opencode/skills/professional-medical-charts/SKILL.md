---
name: professional-medical-charts
description: >
  Estandariza y construye las gráficas clínicas de UAO Neumonía (dashboard,
  centro de reportes y PDF ejecutivo) para comparar casos positivos y negativos
  con un lenguaje visual profesional, accesible y clínicamente honesto. Úsala
  cuando haya que añadir, revisar o corregir una gráfica, elegir su tipo,
  definir colores y leyendas, interpretar la confianza del modelo o alinear la
  web con los reportes exportados.
---

# Gráficas clínicas profesionales — UAO Neumonía

Esta guía convierte los resultados del modelo en gráficas que un equipo clínico
puede leer sin ambigüedad. No es una galería de estilos: fija qué se mide, cómo
se nombra, qué color tiene y qué conclusión **no** se puede extraer.

## Cuándo aplicarla

- Añadir o cambiar una gráfica del dashboard (`/dashboard`) o del centro de
  reportes (`/reportes`).
- Ajustar las gráficas del PDF ejecutivo (`web/medical_reports.py`).
- Revisar que positivos y negativos se comparen de forma justa.
- Documentar una decisión visual que afecte a varios canales.

## Semántica que no se negocia

| Concepto | Definición en este proyecto |
|----------|-----------------------------|
| **Caso positivo** | `resultado <> 'normal'`: neumonía bacteriana o viral. |
| **Caso negativo** | `resultado = 'normal'`: sin signos de neumonía. |
| **Probabilidad** | Confianza del modelo en la clase predicha, en porcentaje. **No** es la probabilidad clínica de que el paciente tenga neumonía. |
| **Total** | Número de análisis del periodo, no de pacientes únicos. |
| **Tasa de positividad** | `positivos / total × 100` del mismo periodo. |

La tasa solo se dibuja cuando el periodo tiene análisis. Un día o mes sin
estudios deja un hueco en la línea: **ausencia de datos no es 0 % de
positividad**.

Reglas derivadas:

1. Nunca rotular la probabilidad como “probabilidad de enfermedad” ni
   “riesgo”. Para riesgo clínico existe `web/diagnostico.py` y depende de la
   clase y del umbral, no solo del número.
2. Toda gráfica debe poder responder “¿cuántos casos?” y “¿qué proporción?”.
   Si el porcentaje no se ve en el eje, debe aparecer en el tooltip o en la
   nota.
3. Si no hay datos, se muestra un estado vacío explicativo. No se dibuja un
   lienzo en blanco ni un eje sin series.

## Paleta y tokens

La fuente de verdad visual es `web/static/admin.css`. En JavaScript se repiten
los mismos valores porque Chart.js no lee variables CSS de forma fiable.

| Token | Hex | Uso |
|-------|-----|-----|
| `--clinica-rojo` | `#b42318` | Casos positivos, neumonía bacteriana. |
| `--clinica-teal` | `#0f766e` | Casos negativos, sin neumonía. |
| `--clinica-ambar` | `#b45309` | Neumonía viral y avisos. |
| `--clinica-tinta` | `#1f2933` | Texto, línea de tasa, tooltips. |
| `--clinica-borde` | `#dfe5e1` | Bordes y retícula. |
| `#52606d` | — | Texto secundario y clases desconocidas. |

- Rojo y verde **nunca van solos**: siempre hay leyenda, etiqueta o tooltip.
  Es la única forma de que la gráfica siga siendo legible con daltonismo.
- El rojo se reserva para lo positivo/patológico. No usar rojo para “total” ni
  para énfasis decorativo.
- Fondo blanco, retícula gris muy tenue (`rgba(31, 41, 51, 0.08)`) y sin
  sombras. La densidad visual la da el dato, no el adorno.

## Catálogo de gráficas

| `id` | Tipo | Pregunta que responde | Series |
|------|------|-----------------------|--------|
| `grafica-dia` | Barras apiladas + línea | ¿Cómo evolucionan los últimos 14 días y qué proporción es positiva? | Positivos, negativos, tasa. |
| `grafica-mes` | Barras apiladas + línea | ¿Cuál es la tendencia de los últimos 12 meses? | Positivos, negativos, tasa. |
| `grafica-clases` | Dona con total al centro | ¿Cómo se reparten sanos, bacteriana y viral? | Conteo por clase. |
| `grafica-confianza` | Barras horizontales | ¿Qué tan rotundos son los casos positivos? | Positivos por banda de confianza. |
| `grafica-edad` | Barras horizontales apiladas | ¿Qué perfil de edad tienen positivos y negativos? | Positivos y negativos por rango. |
| `grafica-sexo` | Barras horizontales apiladas | ¿Cómo se distribuyen por sexo registrado? | Positivos y negativos por sexo. |

### Por qué estas y no otras

- **Apiladas, no agrupadas:** la altura total es la carga asistencial y el
  segmento rojo la proporción de neumonía. Dos barras separadas obligan a sumar
  mentalmente.
- **Tasa como línea:** añade la proporción sin duplicar barras. Va en eje
  derecho (`y1`), discontinuo y oscuro para no competir con las series.
- **Dona con centro:** el total evita que el lector tenga que sumar porciones.
- **Confianza solo en positivos:** mezclar la confianza de un “normal” con la
  de una neumonía confunde la lectura clínica.
- **Perfil horizontal:** las etiquetas (“60 años o más”, “Femenino”) se leen
  mejor en horizontal y no se rotan.

## Contrato de datos

`web.clinical.statistics()` entrega, además de los KPIs y series temporales:

```json
{
  "total": 6,
  "positivos": 3,
  "negativos": 3,
  "porcentaje": 50.0,
  "por_clase": { "normal": 3, "bacteriana": 0, "viral": 3 },
  "por_dia": [{ "fecha": "2026-12-01", "total": 2, "positivos": 1 }],
  "por_mes": [{ "mes": "2026-12", "total": 6, "positivos": 3 }],
  "por_sexo": [{ "sexo": "Femenino", "total": 1, "positivos": 0 }],
  "por_edad": [{ "grupo": "18-39 años", "total": 4, "positivos": 2 }],
  "confianza_positivos": [{ "banda": "90 % o más", "total": 3 }]
}
```

- Las series de sexo, edad y confianza **siempre** incluyen todas sus
  categorías, aunque el conteo sea cero. Así el eje y los colores no cambian
  entre visitas.
- `por_clase` puede traer clases nuevas; el frontend debe caer en un color
  neutro y en el nombre crudo antes que fallar.
- `routes.py` copia estas series al JSON embebido `#datos-series`. La plantilla
  solo pinta; `dashboard.js` no consulta la base.

## Reglas de implementación

1. **Sin JavaScript inline.** El CSP del proyecto lo bloquea. Todo va en
   `web/static/dashboard.js`, y Chart.js se sirve desde
   `web/static/vendor/chart.umd.min.js`.
2. **Una sola fuente de dibujo.** `dashboard.js` detecta qué `canvas` existen y
   pinta solo esos. Dashboard y reportes comparten el archivo.
3. **Formato local.** Números con `Intl.NumberFormat("es-CO")`; porcentajes con
   coma decimal (`50,0 %`); fechas `dd/mm` y meses `ene 26`.
4. **Accesibilidad.** Cada `canvas` lleva `role="img"` y un `aria-label` que
   describe las series. La leyenda usa `usePointStyle` para no depender del
   color del texto.
5. **Movimiento reducido.** Si `prefers-reduced-motion: reduce`, se desactivan
   las animaciones de Chart.js.
6. **Tooltips útiles.** Etiqueta de serie, valor absoluto, total del periodo y
   tasa o porcentaje de participación. Nunca solo el número suelto.
7. **Estado vacío.** Si `total == 0`, la plantilla muestra `.vacio-clinico`; si
   no hay positivos, el panel de confianza muestra `.grafica-vacia`.
8. **Paridad con PDF.** El PDF ejecutivo usa las mismas categorías y la misma
   convención rojo/verde, con barras apiladas. Si cambia una, cambia la otra.
9. **Privacidad.** Las gráficas muestran agregados. Nunca nombres, cédulas ni
   imágenes en el eje o el tooltip.
10. **Honestidad estadística.** Con muestras pequeñas, la nota debe recordar
    que no se pueden sacar conclusiones poblacionales.

## Procedimiento para añadir una gráfica

1. Define la pregunta clínica y comprueba que el dato existe en la tabla
   `analisis`. Si no existe, primero amplía `statistics()` con una serie estable.
2. Añade la serie al backend (`web/clinical.py`) y pruébala con valores cero,
   un positivo y varios positivos.
3. Expón la serie en `web/routes.py` dentro del JSON de `series`.
4. Añade el panel en `dashboard.html` o `reportes.html` con título, etiqueta,
   `canvas`, `aria-label` y nota interpretativa.
5. Pinta en `dashboard.js` reutilizando `datosCasos`, `leyenda` y los helpers de
   porcentaje. No dupliques paletas.
6. Ajusta `admin.css` solo si hace falta un contenedor nuevo; los tokens y las
   tarjetas ya existen.
7. Actualiza el PDF si la gráfica también debe aparecer en el reporte
   ejecutivo.
8. Ejecuta `make check` y revisa `/dashboard` y `/reportes` con y sin datos.

## Pruebas mínimas

- `tests/test_web_clinical.py`: las series nuevas contienen todas las
  categorías y los conteos correctos.
- `tests/test_web_admin_routes.py`: el HTML incluye los `canvas` y el JSON
  embebido tiene las claves esperadas.
- `tests/test_web_static.py`: `dashboard.js` mantiene el objeto `opciones`
  enlazado a Chart.js.
- `tests/test_web_reports.py`: el PDF ejecutivo se genera con la nueva
  gráfica apilada.

## Anti-patrones

- Barras de “total” y “positivos” una al lado de otra: se lee como dos
  poblaciones distintas y oculta que los positivos son un subconjunto.
- Dona sin total: obliga a sumar porciones para saber el tamaño de la muestra.
- Eje de porcentaje y eje de conteo con el mismo color: el lector no sabe qué
  serie pertenece a qué eje.
- Gráfica de probabilidad que sugiere diagnóstico: la probabilidad es
  confianza del modelo, no riesgo clínico.
- Colores nuevos por gráfica: rompe la comparación entre paneles.
- Mostrar una gráfica vacía “para que no se vea roto”: es peor que explicar que
  aún no hay datos.

## Referencias del proyecto

- Datos: `web/clinical.py` (`statistics`).
- Rutas: `web/routes.py` (`/dashboard`, `/reportes`).
- Dibujo: `web/static/dashboard.js`.
- Estilos: `web/static/admin.css`.
- PDF: `web/medical_reports.py` (`_bar_chart`).
- Catálogo detallado: `references/chart-catalog.md`.
