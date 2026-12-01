# Catálogo de gráficas clínicas

Especificación de aceptación de cada panel. Si una gráfica nueva no encaja en
este catálogo, primero se justifica en el `CONSTITUTION.md`.

## 1. Evolución diaria — `grafica-dia`

- **Pregunta:** ¿cómo se mueven los últimos 14 días y qué proporción de los
  análisis es positiva?
- **Tipo:** barras apiladas (`stack: "casos"`) + línea de tasa en `y1`.
- **Series:**
  - Positivos: rojo `#b42318`.
  - Negativos: verde `#0f766e`.
  - Tasa: línea oscura discontinua, puntos blancos.
- **Ejes:** izquierdo “Análisis” (enteros desde cero); derecho “Tasa de
  positividad” (`0–100 %`, sin retícula).
- **Tooltip:** valor por serie, total del día y tasa. Ejemplo:
  `Total: 3 análisis · 66,7 % positivos`.
- **Aceptación:**
  - 14 etiquetas `dd/mm`, sin rotación.
  - Si un día no tiene análisis, aparece en cero (la serie viene rellenada).
  - La altura de la barra coincide con `total`, no con `positivos`.

## 2. Evolución mensual — `grafica-mes`

- Misma especificación que la diaria, con 12 etiquetas `ene 26`.
- **Pregunta:** ¿la carga mensual crece y la proporción de neumonía se mueve
  con ella?
- **Aceptación:** los últimos 12 meses siempre están presentes, incluso en cero.

## 3. Composición de resultados — `grafica-clases`

- **Pregunta:** ¿cuántos sanos, bacterianos y virales hay?
- **Tipo:** dona (`cutout: "66%"`).
- **Colores:** normal `#0f766e`, bacteriana `#b42318`, viral `#b45309`;
  cualquier clase nueva cae en `#52606d`.
- **Centro:** total de estudios en negrita y la palabra `CASOS`.
- **Tooltip:** `Neumonía viral: 3 (50,0 %)`.
- **Aceptación:**
  - No se muestran porciones de valor cero.
  - El total del centro coincide con la suma de las porciones y con
    `datos.total`.
  - La leyenda usa nombres legibles, no claves internas.

## 4. Confianza en positivos — `grafica-confianza`

- **Pregunta:** ¿los casos positivos son hallazgos rotundos o dudosos?
- **Tipo:** barras horizontales de una sola serie.
- **Bandas:** `< 60 %`, `60-79 %`, `80-89 %`, `90 % o más`.
- **Colores:** degradado de rojo claro a rojo clínico.
- **Tooltip:** casos y porcentaje sobre el total de positivos.
- **Aceptación:**
  - Solo se alimenta de `confianza_positivos`, que ya filtra
    `resultado <> 'normal'`.
  - Si `datos.positivos == 0`, la plantilla muestra `.grafica-vacia`; no se
    dibuja la gráfica.
  - La nota aclara que la confianza no es probabilidad clínica de enfermedad.

## 5. Perfil por edad — `grafica-edad`

- **Pregunta:** ¿en qué rangos de edad se concentran los casos?
- **Tipo:** barras horizontales apiladas, positivos y negativos.
- **Bandas:** `0-17 años`, `18-39 años`, `40-59 años`, `60 años o más`.
- **Tooltip:** conteo por serie, total del grupo y tasa.
- **Aceptación:**
  - Las cuatro bandas aparecen siempre, aunque estén en cero.
  - La nota recuerda que la muestra es local y no permite inferencias
    poblacionales.

## 6. Perfil por sexo — `grafica-sexo`

- **Pregunta:** ¿cómo se distribuyen los casos según el sexo registrado?
- **Tipo:** barras horizontales apiladas.
- **Categorías:** `Femenino`, `Masculino`, `Otro` y cualquier valor inesperado
  al final.
- **Aceptación:** se respeta el orden estable de `SEX_LABELS`; no se reordena
  por magnitud para no cambiar la lectura entre visitas.

## 7. PDF ejecutivo

- **Tipo:** barras apiladas de ReportLab (`grafica.stacked = True`).
- **Series:** negativos en verde como base, positivos en rojo encima.
- **Leyenda:** “Negativos (sanos)” y “Positivos (enfermos)”.
- **Aceptación:** la suma visual de cada barra coincide con el total del
  periodo y los colores coinciden con la web.

## Checklist de revisión visual

- [ ] ¿Se entiende en menos de cinco segundos qué es rojo y qué es verde?
- [ ] ¿El total de la muestra es visible sin sumar?
- [ ] ¿El tooltip explica el valor y su contexto?
- [ ] ¿La gráfica sigue siendo legible en blanco y negro?
- [ ] ¿Con cero datos se explica la ausencia en lugar de mostrar un lienzo?
- [ ] ¿La nota evita afirmar causalidad o diagnóstico?
- [ ] ¿La versión web y el PDF cuentan la misma historia?
