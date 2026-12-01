# Gráficas clínicas

> Estándar de lectura visual para los casos positivos y negativos del examen de
> neumonía. La guía operativa para agentes vive en
> `.opencode/skills/professional-medical-charts/`; este documento resume las
> decisiones que afectan al producto y queda versionado con el código.

## Qué se mide

- **Positivo:** `resultado <> 'normal'` (neumonía bacteriana o viral).
- **Negativo:** `resultado = 'normal'` (sin signos de neumonía).
- **Tasa de positividad:** positivos divididos por el total del periodo.
- **Confianza:** probabilidad que el modelo asigna a la clase predicha. No es
  la probabilidad clínica de que el paciente tenga neumonía.

Los análisis se agregan por día, mes, clase, edad, sexo y banda de confianza.
Las gráficas nunca muestran nombres, cédulas ni imágenes.

## Inventario

| Gráfica | Tipo | Lectura |
|---------|------|---------|
| Evolución diaria (14 días) | Barras apiladas + línea | Carga diaria y proporción de positivos. |
| Evolución mensual (12 meses) | Barras apiladas + línea | Tendencia y estacionalidad. |
| Composición de resultados | Dona con total al centro | Sanos, bacteriana y viral. |
| Confianza en positivos | Barras horizontales | Hallazgos rotundos frente a dudosos. |
| Casos por edad | Barras horizontales apiladas | Perfil demográfico por rango. |
| Casos por sexo | Barras horizontales apiladas | Perfil según el sexo registrado. |

## Convención visual

| Elemento | Color |
|----------|-------|
| Casos positivos / bacteriana | Rojo `#b42318` |
| Casos negativos | Verde `#0f766e` |
| Neumonía viral | Ámbar `#b45309` |
| Texto y tasa | Tinta `#1f2933` |
| Clase desconocida | Gris `#52606d` |

- Las barras son apiladas: la altura total es el número de análisis y el
  segmento rojo, la proporción de neumonía. No se comparan totales contra
  subconjuntos en barras paralelas.
- La tasa de positividad va en el eje derecho, como línea discontinua, para no
  duplicar barras.
- Rojo y verde siempre acompañados de leyenda, etiqueta o tooltip.
- Con cero datos se muestra un estado vacío explicativo.

## Contrato de datos

`web.clinical.statistics()` entrega `por_dia`, `por_mes`, `por_clase`,
`por_sexo`, `por_edad` y `confianza_positivos`. Las series de perfil incluyen
todas sus categorías aunque el conteo sea cero, para que el eje y los colores no
cambien entre visitas.

`web/routes.py` copia las series al JSON `#datos-series`; `web/static/dashboard.js`
solo dibuja. El PDF ejecutivo (`web/medical_reports.py`) y el Excel
(`web/exports.py`) mantienen la misma convención rojo/verde.

## Verificación

```bash
make check
```

Además, revisar `/dashboard` y `/reportes` con datos y sin datos, y comprobar
que el PDF ejecutivo conserva la lectura apilada.

## Decisiones relacionadas

- ADR 0003 — historial clínico, dashboard y reportes.
- `CONSTITUTION.md` §9 — decisión del 2026-12-01 sobre la skill de gráficas.
