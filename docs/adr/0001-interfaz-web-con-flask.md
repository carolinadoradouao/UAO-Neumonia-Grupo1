# ADR 0001 — Interfaz web con Flask, en coexistencia con Tkinter

| Campo | Valor |
|---|---|
| **Estado** | Aceptado (decisión de coexistencia reemplazada el 2026-11-30) |
| **Fecha** | 2026-11-24 |
| **Decisores** | Equipo UAO Neumonía Grupo 1 |
| **Documento de origen** | [`../architecture/migracion-interfaz-web.md`](../architecture/migracion-interfaz-web.md) |

## Contexto

La herramienta solo puede usarse desde un escritorio con Tkinter instalado. Se quiere
ofrecer además una interfaz en el navegador sin reescribir el dominio (lectura DICOM,
preprocesado, inferencia y Grad-CAM), que ya está desacoplado en `src/` tras
`src/integrator.py`.

Restricciones vigentes:

- El contenido de `src/` **no se reorganiza**: solo se permite añadir archivos nuevos.
- Los tests actuales congelan la vista de escritorio: `src/ui.py` solo puede importar
  `src.integrator`, y sus atributos (`filedialog`, `showinfo`, `ImageGrab`, `ImageTk`) se
  parchean por nombre.
- `CONSTITUTION.md` declaraba el servicio web fuera de alcance.

## Decisión

1. **Flask** como capa de entrega web, instalado con `uv add flask`.
2. **Coexistencia**: se conserva `detector_neumonia.py` y `src/ui.py` sin cambios; la web
   se añade como segundo punto de entrada (`web_server.py`).
3. **Diseño sin estado**: `GET /` sirve el formulario y `POST /predecir` recibe el archivo,
   predice y responde con HTML. No hay sesiones ni estado por paciente en el servidor.
4. La composición del heatmap se extrae a un **archivo nuevo** `src/overlay.py`, con los
   mismos parámetros que `ui.App._display_heatmap`, para que ambas vistas sean idénticas.
5. La inferencia se serializa con un `threading.Lock` en la capa web, nunca dentro de `src/`.
6. `web_server.py` ancla el directorio de trabajo a la raíz del repositorio, porque
   `load_model.get_model()` resuelve `model/conv_MLP_84.h5` de forma relativa.

## Alternativas consideradas

| Alternativa | Motivo del rechazo |
|---|---|
| FastAPI + uvicorn | Tres dependencias nuevas y modelo async que no aporta: la inferencia bloquea el hilo |
| `http.server` sin framework | Parseo de multipart y manejo de errores a mano; más código propio que mantener |
| Importar `ui.App._display_heatmap` desde la web | Arrastra Tkinter al servidor y acopla la vista web a la de escritorio |
| Sustituir Tkinter de inmediato | Elimina la red de seguridad de 120 tests y la referencia funcional actual |
| Modificar `src/integrator.py` para aceptar `model_path` | Prohibido: `src/` no se modifica; se ancla el CWD en el punto de entrada |

## Consecuencias

- Una sola dependencia nueva (`flask`) y ningún cambio en `src/` existente.
- Durante las fases 1–3 existirán **dos copias** de la composición del heatmap (`ui.py` y
  `overlay.py`). Unificarlas exige modificar `ui.py` y su test de imports: decisión futura.
- La web recalcula la predicción en cada envío (≈4 s), asumible para uso de una radiografía
  a la vez.
- `MODEL_PATH` por variable de entorno queda **diferido**: `integrator.predict` no acepta
  ruta y no se puede tocar. Se mitiga anclando el CWD y validando el archivo al arrancar.
- Mantener dos interfaces implica mantener dos conjuntos de pruebas; la suite web es
  headless, así que la CI no necesita cambios.
- El retiro de Tkinter queda como fase separada y explícita, no como efecto de esta
  decisión.

## Actualización 2026-11-30

La coexistencia terminó: se retiraron `detector_neumonia.py`, `src/ui.py` y las pruebas de
la vista de escritorio. La web es ahora la única interfaz y `make web` el único comando de
arranque. Las decisiones de este ADR sobre Flask, el estado por token y la composición del
heatmap siguen vigentes.
