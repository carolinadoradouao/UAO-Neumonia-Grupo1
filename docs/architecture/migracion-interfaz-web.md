# Arquitectura — Migración de la interfaz a navegador web

| Campo | Valor |
|---|---|
| **Estado** | Implementada (fases 0–3 y 5) |
| **Fecha** | 2026-11-24 (actualizado 2026-11-30) |
| **Autor** | Arquitectura — sesión OpenCode |
| **Alcance** | Añadir una interfaz web al visor de neumonía; la fase 5 retiró Tkinter |
| **Naturaleza del cambio** | Aditivo primero; la vista de escritorio se retiró después |

> Este documento conserva el análisis y el plan original. El estado real de la
> implementación, incluidas las desviaciones (correo SMTP, almacén por token y
> artefactos en `instance/`), está en §15, en el cierre de §16 y en el
> [ADR 0002](../adr/0002-informes-correo-e-historial.md).

---

## 1. Resumen ejecutivo

La aplicación actual es una app de escritorio Tkinter con un núcleo de dominio ya
desacoplado en `src/`. La interfaz vive en un único módulo (`src/ui.py`) que solo consume
dos funciones de `src/integrator.py`. Eso hace viable añadir una segunda interfaz (web)
**sin reescribir la lógica de inferencia**.

Propuesta conservadora:

1. **No modificar `src/ui.py`, `detector_neumonia.py` ni los tests existentes.** La app de
   escritorio sigue siendo el camino de referencia y debe seguir funcionando igual.
2. Añadir una capa web nueva (`web/`) + un punto de entrada nuevo (`web_server.py`), que
   reutiliza `src/integrator.py` tal cual.
3. Extraer la composición del heatmap (hoy privada dentro de `ui.App`) a un módulo nuevo
   `src/overlay.py` —**archivo nuevo, sin tocar los existentes**— para que web y escritorio
   puedan converger en el futuro.
4. Diseñar la web **sin estado de servidor** (una petición = una predicción), lo que evita
   los riesgos de concurrencia del singleton del modelo.
5. Bloquear el plan con **puertas de calidad** por fase y un *rollback* trivial: borrar
   `web/` y `web_server.py` devuelve el repositorio a su estado actual.

**Antes de escribir una sola línea de la capa web hay que resolver un bloqueo real:**
`make check` y la CI están **rojos hoy** por los activos de `.opencode/skills/` (§4.1).

---

## 2. Estado actual verificado (evidencia)

Medido en el repositorio local el 2026-11-24:

| Elemento | Resultado verificado |
|---|---|
| Python / uv | 3.13.18 / uv 0.13.7 |
| Modelo | `model/conv_MLP_84.h5` — 117.871.872 B (~112 MB), cargado con `compile=False` |
| Suite de pruebas | **120 tests pasan** (`11,3 s`) |
| `ruff check .` | **FALLA** → `.opencode/skills/.../templates/base/pyproject.toml` (Jinja, no es TOML válido) |
| `ruff format --check .` | **FALLA** → mismo archivo |
| Predicción real (imagen sintética 1024×1024) | `normal` 78,31 %, heatmap `(512, 512)`, **3,7 s en caliente** |
| Rama actual | `feat/image-processing` |
| Archivos `.opencode/skills/**` | **staged** (pendientes de commit) |

Estado del modelo: el `.h5` estaba en `src/model/` y se movió a `model/` porque
`load_model.get_model()` resuelve la ruta **relativa al directorio de trabajo**. Es un
defecto de configuración latente, no de código (§7.1).

---

## 3. Inventario de dependencias

### 3.1 Tiempo de ejecución (`[project].dependencies`)

| Dependencia | Versión instalada | Uso real | Riesgo para la web |
|---|---|---|---|
| `numpy` | 2.5.5 | Todo el pipeline | Ninguno |
| `opencv-python` | 5.1.0.95 | Lectura de imágenes, CLAHE, composición del heatmap | Requiere `libgl1`/`libglib2.0-0` en Linux (ya en `Dockerfile`) |
| `pillow` | 13.0.0 | `PIL.Image`, `ImageTk`, `ImageGrab` | `ImageGrab` **es solo escritorio** (ver §7.4) |
| `pydicom` | 3.0.2 | Lectura DICOM | Decodificar DICOM de origen no confiable ⇒ límites de tamaño |
| `pylibjpeg` + `-libjpeg` + `-openjpeg` | 2.1.0 / 2.5.0 / 2.6.0 | Códecs DICOM comprimido | Ninguno |
| `tensorflow` | 2.21.0 (Keras 3.15.1) | Inferencia + Grad-CAM | ~1–2 GB RAM, no thread-safe en carga (§7.2) |
| `pyautogui` | 0.9.54 | **Sin uso en el código** | Peso muerto; candidato a retirar (fuera de alcance) |
| `tkcap` | 0.0.4 | **Sin uso en el código** | Peso muerto; candidato a retirar (fuera de alcance) |
| `img2pdf` | 0.6.3 | **Sin uso en el código** | **Reutilizable** para el PDF web, sin dependencia nueva |

### 3.2 Solo desarrollo (`[dependency-groups].dev`)

`pytest` 9.2.0 · `ruff` 0.17.6 · `pre-commit` 4.7.0

### 3.3 Dependencias del sistema

| Entorno | Requisito | Nota |
|---|---|---|
| Windows (local) | Tkinter del intérprete de uv | Ya funciona |
| Linux / CI | `python3-tk`, `xvfb` | Solo por los tests de Tkinter; la web **no** los necesita |
| Docker | `libgl1`, `libglib2.0-0`, `libsm6`, `libxext6`, `libxrender1`, `tk`, `xvfb` | `tk`/`xvfb` sobrarían en una imagen solo-web |

### 3.4 Dependencia nueva propuesta (una sola)

| Dependencia | Rol | Por qué |
|---|---|---|
| `flask` (trae `jinja2`, `werkzeug`, `click`, `itsdangerous`) | Servidor HTTP + plantillas | Sin servidor ASGI ni esquemas Pydantic; un proceso, un comando, plantillas HTML del lado del servidor |

Justificación frente a alternativas en §6.2. Instalación obligatoria vía `uv add flask`
(regla dura de `CONSTITUTION.md` §3: nunca editar `uv.lock` a mano).

---

## 4. Restricciones duras (lo que NO se puede tocar)

### 4.1 Bloqueo actual de calidad — resolver en Fase 0

`ruff check .` y `ruff format --check .` fallan porque recorren
`.opencode/skills/jan-project-standard/assets/templates/`, que contiene **plantillas Jinja**
(`{{#if PACKAGE}}`) con extensión de archivo de configuración. Consecuencias:

- `make check` falla hoy ⇒ el flujo diario documentado en `AGENTS.md` está roto.
- La CI ejecuta `pre-commit run --all-files` ⇒ fallará en `check-toml`, `check-json`,
  `ruff` y `ruff-format` sobre esos activos.

Es un bloqueo **previo** a cualquier trabajo web: no se puede validar una fase nueva con
una puerta de calidad que ya está roja. Mitigación propuesta (Fase 0, sin borrar nada del
usuario): excluir `.opencode/` de Ruff (`extend-exclude`) y de los hooks de pre-commit, o
bien dejar de versionar los activos del skill (son herramienta personal, no producto).

### 4.2 Reglas del proyecto

- `src/` **no se reorganiza ni reformatea**: se añaden archivos, no se reescriben los
  existentes (`CONSTITUTION.md` §5, `AGENTS.md`).
- `uv` es el único gestor de entornos y dependencias.
- `CONSTITUTION.md` se actualiza **en el mismo commit** que el cambio arquitectónico.
- Convención de commits (Conventional Commits) y CI en verde antes de fusionar.

### 4.3 Contratos congelados por los tests (verificado en `tests/`)

Estos detalles están **assertados**, así que cualquier "mejora" los rompe:

| Test | Congela |
|---|---|
| `test_ui_ast_only_src_import_is_integrator` | `src/ui.py` solo puede importar `src.integrator` del paquete `src` |
| `test_ui_ast_does_not_import_tensorflow/keras/load_model` | La vista no importa TF/Keras |
| `test_ui_*` (múltiples) | Existen y se parchean `src.ui.filedialog`, `showinfo`, `askokcancel`, `ImageGrab`, `ImageTk`, `integrator` |
| `test_predict_calls_generate_gradcam_with_batch_and_model` | `integrator.predict` llama `generate_gradcam(batch, model)` **en ese orden** |
| `test_get_model_*` | Variables de caché `_model`, `_MODEL`, `_model_path` y ruta por defecto `model/conv_MLP_84.h5` |
| `test_ui_save_results_csv_writes_expected_row` | Formato `cedula-clase-prob%` con delimitador `-` |

> Consecuencia de diseño: **la capa web no puede "reutilizar" `ui.App`**. Importar `ui.py`
> arrastraría `tkinter` al servidor (lo que exigiría Tk en la imagen Docker) y violaría la
> separación que los tests protegen. Se reutiliza `integrator`, no la vista.

---

## 5. Mapa de componentes y contratos actuales

```text
                    +--------------------------------------+
   Escritorio ----> |  detector_neumonia.py (entry)        |
                    +------------------+-------------------+
                                       |
                                       v
                    +--------------------------------------+
                    |  src/ui.py  (Vista Tkinter)          |   ← NO SE TOCA
                    |  botones, CSV, PDF (ImageGrab)       |
                    +------------------+-------------------+
                                       |  load_image(path)
                                       |  predict(array)
                                       v
                    +--------------------------------------+
                    |  src/integrator.py  (Orquestador)    |   ← SE REUTILIZA
                    +--+--------+----------+-----------+---+
                       |        |          |           |
                       v        v          v           v
                  read_img  preprocess  load_model   grad_cam
                  (uint8)   (1,512,512,1) (singleton)  (512,512 float32)
```

Contratos vigentes (de `CONSTITUTION.md` §4):

| Función | Entrada | Salida |
|---|---|---|
| `integrator.load_image(path)` | ruta en disco | `(np.ndarray uint8, PIL.Image)` |
| `integrator.predict(array)` | `np.ndarray` | `(etiqueta, probabilidad %, heatmap 2D)` |

Detalle relevante: `predict` devuelve el **heatmap 2D**, no la imagen compuesta. La
composición (JET + `addWeighted` 0.6/0.4 + resize 512) vive hoy en
`ui.App._display_heatmap`. Para la web hace falta esa misma composición ⇒ §6.3.

---

## 6. Arquitectura propuesta

### 6.1 Diagrama de destino

```text
   +-------------------+              +-------------------+
   | Navegador (HTML)  |              | Tkinter (actual)  |   dos vistas, un dominio
   +---------+---------+              +---------+---------+
             | HTTP multipart                   |
             v                                  |
   +-------------------+                        |
   | web/ (Flask)      |                        |
   |  routes + service |                        |
   +---------+---------+                        |
             |                                  |
             +---------------+------------------+
                             v
                 +----------------------------+
                 | src/integrator.py          |  ← sin cambios
                 +-------------+--------------+
                               |
              +----------------+----------------+
              v                v                v
        read_img/preprocess  load_model      grad_cam
                               |
                               v
                 +----------------------------+
                 | src/overlay.py  (NUEVO)    |  composición Grad-CAM sin Tk
                 +----------------------------+
```

Capas de la solución web:

1. **Entrega** (`web/templates`, `web/static`): HTML/CSS/JS sin dependencias externas
   (sin CDN, funciona offline).
2. **Aplicación** (`web/routes.py`): valida la petición, traduce errores a mensajes.
3. **Servicio** (`web/service.py`): archivo temporal → `integrator.load_image` →
   `integrator.predict` → `overlay` → PNG; *lock* de inferencia; limpieza de temporales.
4. **Dominio** (`src/`): intacto + `src/overlay.py` nuevo.

### 6.2 Decisión: Flask (recomendado) frente a FastAPI

| Criterio | Flask | FastAPI |
|---|---|---|
| Dependencias nuevas | 1 paquete (con 4 transitivas) | `fastapi` + `uvicorn` + `python-multipart` |
| Modelo de ejecución | WSGI síncrono, simple | ASGI; la inferencia es bloqueante igual |
| Plantillas | Jinja2 integrado | Requiere `jinja2` aparte |
| Curva para un proyecto académico | Baja | Media (Pydantic, async) |
| Ventaja real aquí | Menos superficie de fallo | Nada: no hay API de alto tráfico ni I/O concurrente |

**Recomendación: Flask**, servidor de desarrollo en `127.0.0.1` (sin exponer a la red).
El "async" no aporta porque TensorFlow bloquea el hilo en cada predicción.

### 6.3 Composición del heatmap: módulo nuevo `src/overlay.py`

- Función pura: `compose_gradcam(base, heatmap) -> np.ndarray` con **exactamente** los
  mismos parámetros que `ui._display_heatmap` (clip 0–1, `COLORMAP_JET`, resize 512×512,
  `addWeighted(0.6, 0.4)`), para que la web y el escritorio se vean idénticos.
- Sin `tkinter`, sin `PIL.ImageTk`: testeable de forma headless.
- **Alternativa rechazada:** importar `ui.App._display_heatmap` desde la web. Aunque hoy no
  usa `self`, obligaría a tener Tk instalado en el servidor y a acoplar la vista web a la
  de escritorio.
- **Deuda asumida y documentada:** durante las fases 1–3 existirán dos copias de la
  composición (la de `ui.py`, intacta, y la de `overlay.py`). Unificarlas exige modificar
  `ui.py` y su test de imports ⇒ decisión explícita del usuario, no un efecto colateral.

### 6.4 Diseño sin estado (clave para la concurrencia)

Flujo de una petición:

```text
GET  /            → formulario (cédula + archivo)
                    vista previa del archivo: JavaScript local (URL.createObjectURL),
                    sin subirlo todavía
POST /predecir    → multipart(file, cedula)
                    1. valida extensión (.dcm/.jpg/.jpeg/.png) y tamaño
                    2. guarda en temporal con nombre aleatorio (UUID)
                    3. integrator.load_image(path)
                    4. integrator.predict(array)         ← bajo lock
                    5. src.overlay.compose_gradcam(...)
                    6. array/PIL → PNG → base64
                    7. borra el temporal en `finally`
                    → HTML con original, heatmap, etiqueta, probabilidad
```

Ventajas: no hay sesión, no hay estado por paciente en memoria, no hay fuga entre
peticiones y el *rollback* es trivial. Coste: cada envío recalcula (≈4 s), lo cual es
aceptable para el uso previsto (una radiografía a la vez).

---

## 7. Riesgos de romper la aplicación actual

Escala: probabilidad × impacto. "Hoy" = riesgo ya existente antes de este plan.

| # | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| 7.1 | Modelo no encontrado: la ruta es **relativa al CWD**; en web el CWD puede no ser la raíz | Media | Alto | `MODEL_PATH` configurable por variable de entorno; el servicio valida al arrancar y falla con mensaje claro; documentar "ejecutar desde la raíz" |
| 7.2 | Carrera al cargar el modelo: `load_model` es singleton de módulo; dos peticiones simultáneas cargan 112 MB dos veces | Media | Alto | `threading.Lock` en `web/service.py` alrededor de `predict` (no en `src/`) + prueba de concurrencia |
| 7.3 | `.gitignore` ignora `*.png`, `*.jpg`, `*.jpeg`, `*.dcm`, `*.h5` ⇒ activos estáticos de la web quedarían **sin versionar** sin aviso | Alta | Medio | Usar `.svg`/`.css`/`.js` y, si hiciera falta un logo binario, añadir negación explícita `!web/static/**` en `.gitignore` (Fase 0) |
| 7.4 | PDF: `ui.create_pdf` usa `PIL.ImageGrab` (captura de pantalla) — **no existe** en un servidor | Alta | Medio | En web no se reutiliza: se genera con `img2pdf` (ya instalado) desde los PNG; PDF web es Fase 3 y opcional |
| 7.5 | `CONSTITUTION.md` §2 declara la web **fuera de alcance** | Alta | Medio | Actualizar §2, §3, §4 y §9 en el mismo commit de la Fase 0/1; sin eso, el repo se contradice |
| 7.6 | CI roja por `.opencode/skills/**` (§4.1) | Alta | Alto | Fase 0 obligatoria antes de tocar código web |
| 7.7 | Romper `src/ui.py` al intentar compartir código | Media | Alto | `ui.py` congelado; `test_ui_ast_only_src_import_is_integrator` es el guardián; nuevo código en archivos nuevos |
| 7.8 | Tests de Tkinter dejan de pasar en CI si se cambia la imagen base o se quita `xvfb` | Baja | Alto | No tocar `ci.yml` en fases 1–3; los tests web son headless y corren en el mismo job |
| 7.9 | Subida de DICOM malicioso/gigante (bomba de descompresión) | Media | Alto | `MAX_CONTENT_LENGTH` (p. ej. 20 MB), allowlist de extensiones, validación de que el `.dcm` decodifica, límite de píxeles |
| 7.10 | Fuga de datos personales: la cédula del paciente viaja y se persiste sin cifrar | Media | Alto | Escuchar solo en `127.0.0.1`, sin autenticación, sin registro de peticiones con datos; aviso explícito en README (no es dispositivo médico) |
| 7.11 | `historial.csv` con delimitador `-` se corrompe si la cédula contiene `-` | Media | Medio | Validar cédula numérica en el formulario web; el defecto del escritorio se documenta, no se "arregla" a ciegas |
| 7.12 | `img2pdf`/`pyautogui`/`tkcap` declarados y sin uso: confunden la superficie de ataque y el mantenimiento | Baja | Bajo | Nota en el inventario; retirada en una tarea aparte, nunca dentro de la migración |
| 7.13 | Dependencia de rutas `templates`/`static` según CWD | Media | Bajo | `Flask(__name__, template_folder=..., static_folder=...)` con rutas absolutas derivadas de `__file__` |
| 7.14 | Docker `CMD` apunta al escritorio; cambiarlo rompe el uso actual del contenedor | Media | Medio | Fase 4 y por adición: `Dockerfile.web` o `CMD` por variable, nunca sustituir en silencio |

---

## 8. Puntos de reutilización (sin tocar `src/` existente)

| Activo existente | Cómo se reutiliza en la web |
|---|---|
| `src/integrator.load_image(path)` | Igual: devuelve array + PIL (la PIL sirve para la vista previa PNG) |
| `src/integrator.predict(array)` | Igual: etiqueta, probabilidad y heatmap 2D |
| `src/integrator.LABELS` | Ya aplicado dentro de `predict` (0 bacteriana, 1 normal, 2 viral) |
| Composición de `ui._display_heatmap` | Reimplementada en `src/overlay.py` con parámetros idénticos (no se importa) |
| `img2pdf` (dependencia ya instalada) | Exportación PDF del reporte web |
| Patrón de tests (`AAA`, `unittest.mock.patch` sobre `integrator.*`) | Base de `tests/test_web_*.py` |
| Helpers `_write_image` / `_write_dicom` de `tests/test_img_pipeline.py` | Se replican como fixtures en `tests/conftest.py` (archivo nuevo) |
| `Makefile`, pre-commit, CI, Dependabot, badges | Sin cambios, salvo el nuevo target `web` |

---

## 9. Archivos a crear / modificar

### 9.1 Crear

| Archivo | Fase | Propósito |
|---|---|---|
| `docs/architecture/migracion-interfaz-web.md` | 0 | Este documento |
| `docs/adr/0001-interfaz-web-con-flask.md` | 0 | ADR: Flask, coexistencia con Tkinter, sin estado |
| `src/overlay.py` | 1 | Composición del heatmap sin Tk (fuente futura única) |
| `tests/test_overlay.py` | 1 | Pruebas headless del compositor |
| `tests/conftest.py` | 2 | Fixtures: PNG y DICOM sintéticos, cliente de pruebas |
| `web/__init__.py` | 2 | `create_app()` (application factory) |
| `web/config.py` | 2 | `MODEL_PATH`, `MAX_UPLOAD_MB`, `HOST`, `PORT`, `HISTORIAL_PATH` |
| `web/routes.py` | 2 | `GET /`, `POST /predecir` |
| `web/service.py` | 2 | Orquestación, lock de inferencia, temporales, validaciones |
| `web/render.py` | 2 | array/PIL → PNG → `data:` URI |
| `web/templates/base.html` | 2 | Esqueleto común |
| `web/templates/index.html` | 2 | Formulario (cédula + archivo) |
| `web/templates/resultado.html` | 2 | Original, heatmap, etiqueta, probabilidad |
| `web/static/estilos.css` | 2 | Estilos (sin binarios, por §7.3) |
| `web/static/vista_previa.js` | 2 | Vista previa local antes de enviar |
| `web_server.py` | 2 | Punto de entrada análogo a `detector_neumonia.py` |
| `tests/test_web_service.py` | 2 | Servicio: valida, compone, limpia temporales, serializa |
| `tests/test_web_routes.py` | 2 | Rutas con `app.test_client()`, sin display |
| `web/report.py` | 3 | PDF con `img2pdf` (opcional) |
| `web/templates/_historial.html` | 3 | Añadir fila al historial (opcional) |
| `tests/test_web_report.py` | 3 | PDF y CSV (opcional) |
| `Dockerfile.web` | 4 | Imagen solo-web (sin Tk/xvfb) |
| `.dockerignore` (revisar) | 4 | Excluir `model/`, `.venv`, cachés del contexto de build |

### 9.2 Modificar

| Archivo | Fase | Cambio |
|---|---|---|
| `pyproject.toml` | 0 | `ruff.extend-exclude = [".opencode"]` (desbloqueo) |
| `.pre-commit-config.yaml` | 0 | `exclude: ^\.opencode/` en los hooks de higiene |
| `.gitignore` | 0 | Negaciones para `web/static/**` si se requieren binarios |
| `CONSTITUTION.md` | 0 | §2 (web deja de estar fuera de alcance), §3 (Flask), §4 (estructura), §9 (historial) |
| `pyproject.toml` | 2 | `uv add flask` (nunca a mano) |
| `uv.lock` | 2 | Regenerado por `uv` |
| `Makefile` | 2 | `web:` → `uv run python web_server.py`; `help` actualizado |
| `README.md` | 2 | Sección "Uso en el navegador" |
| `AGENTS.md` | 2 | Comandos `make web` para agentes |
| `Dockerfile` | 4 | Solo si se unifica; por defecto no se toca |

### 9.3 No modificar (explícito)

`src/ui.py` · `src/integrator.py` · `src/read_img.py` · `src/preprocess_img.py` ·
`src/load_model.py` · `src/grad_cam.py` · `detector_neumonia.py` · todos los tests
actuales · `.github/workflows/ci.yml` (fases 0–3).

---

## 10. Plan de migración en fases

Cada fase es un PR independiente, con su commit convencional y su puerta de salida. Si una
puerta falla, no se avanza: se revierte el PR.

### Fase 0 — Higiene y gobierno (sin código de producto)

- Excluir `.opencode/` de Ruff y de pre-commit (o dejar de versionar los activos del skill).
- `CONSTITUTION.md`: mover la interfaz web de "fuera de alcance" a "dentro del alcance".
- Crear el ADR y este documento.
- Ajustar `.gitignore` si se prevén binarios en `web/static/`.

**Puerta:** `make check` verde (`ruff`, formato y 120 tests) y `pre-commit run --all-files`
verde. **Riesgo mitigado:** 7.6 y 7.5.

### Fase 1 — `src/overlay.py` (dominio, sin UI)

- Módulo nuevo con la composición exacta del heatmap y validación de entradas.
- Pruebas headless: forma, dtype, rango, heatmap 2D vs RGB, casos límite (todo ceros).
- Comparación numérica contra el resultado de `ui._display_heatmap` en un caso de prueba
  (paridad visual escritorio/web).

**Puerta:** los 120 tests siguen verdes + nuevos tests verdes + comparación de paridad.
**Rollback:** borrar el módulo y su test; nada más lo importa.

### Fase 2 — Interfaz web mínima (sin PDF, sin historial)

- `create_app()`, servicio con lock, rutas, plantillas, CSS/JS, `web_server.py`, `make web`.
- `uv add flask`.
- Pruebas headless: cliente de Flask, casos de error (sin archivo, extensión inválida,
  archivo corrupto, modelo ausente), limpieza de temporales, y un test AST que verifique
  que `web/` **no importa `tkinter` ni `tensorflow`** (simétrico al que ya protege `ui.py`).

**Puerta:** escritorio intacto (`make run` + una predicción real) y `make web` sirviendo
`http://127.0.0.1:5000` con una predicción correcta. **Riesgo mitigado:** 7.1, 7.2, 7.7.

### Fase 3 — Persistencia y reporte (opcional, decisión del usuario)

- Historial: mismo formato `cedula-clase-prob%` (compatibilidad con `historial.csv`),
  escritura protegida por lock, cédula validada como numérica.
- PDF con `img2pdf` desde los PNG de la respuesta. Requiere decidir cómo se transportan las
  imágenes al endpoint de reporte (caché en memoria con TTL corto o reutilizar la misma
  petición). **Decisión abierta D3.**

**Puerta:** tests de CSV/PDF verdes; ningún cambio en el flujo del escritorio.

### Fase 4 — Empaquetado y operación

- `Dockerfile.web` sin `tk`/`xvfb`, `EXPOSE`, montaje de `model/`.
- README: modos "escritorio" y "navegador", variables de entorno, advertencia de uso local.
- Revisión de dependencias sin uso (`pyautogui`, `tkcap`) → issue aparte.

**Puerta:** CI verde; `docker build` y arranque documentados.

### Fase 5 — Retiro del escritorio (solo si se autoriza)

- Eliminar `ui.py`, sus tests, `ImageGrab`, `pyautogui`, `tkcap`, `detector_neumonia.py`.
- Actualizar `CONSTITUTION.md` §1, §4, §5 y §10; retirar `xvfb` de CI y `tk` del Dockerfile.
- **No se ejecuta por defecto.** Es un cambio destructivo e irreversible de la experiencia
  actual; requiere confirmación explícita.

---

## 11. Decisiones abiertas (requieren respuesta del usuario)

| ID | Pregunta | Recomendación |
|---|---|---|
| **D1** | ¿Flask o FastAPI? | **Flask** (§6.2) |
| **D2** | ¿Coexistencia (escritorio + web) o sustitución? | **Coexistencia**; retiro solo tras validar la web (§10 Fase 5) |
| **D3** | ¿El reporte PDF y el historial son requisito del MVP web o se difieren? | **Diferir a Fase 3** |
| **D4** | ¿Dónde se persiste el historial web? | Mantener `historial.csv` en la raíz, ruta configurable por `HISTORIAL_PATH` |
| **D5** | ¿Se expone solo en `127.0.0.1` o en la red local (LAN)? | **Solo `127.0.0.1`**; exponer exige autenticación y aviso de privacidad |
| **D6** | ¿Los activos de `.opencode/skills/**` se versionan? | **No versionarlos** (herramienta personal); si se mantienen, excluirlos de los hooks |

---

## 12. Estrategia de pruebas

| Nivel | Qué cubre | Dónde | Requiere display |
|---|---|---|---|
| Unidad dominio | `overlay` (forma, rango, paridad) | `tests/test_overlay.py` | No |
| Unidad servicio | validaciones, temporales, lock, serialización | `tests/test_web_service.py` | No |
| Integración HTTP | rutas con `app.test_client()`, errores y plantillas | `tests/test_web_routes.py` | No |
| Arquitectura (AST) | `web/` no importa `tkinter`/`tensorflow`; `ui.py` sigue igual | `tests/test_web_routes.py` | No |
| Regresión escritorio | los 120 tests actuales, sin cambios | `tests/` | Sí (xvfb) |

Los tests web se **mockean** igual que los actuales (`patch("web.service.integrator.predict")`),
de modo que la suite sigue siendo rápida y no carga el `.h5` de 112 MB.

---

## 13. Estrategia de rollback

| Fase | Reversión |
|---|---|
| 0 | Revertir exclusiones; la CI vuelve a su estado (rojo actual) |
| 1 | Borrar `src/overlay.py` y su test |
| 2 | Borrar `web/`, `web_server.py`, target `web`, y `uv remove flask` |
| 3 | Borrar módulos de reporte; `historial.csv` no se toca |
| 4 | Borrar `Dockerfile.web` |
| 5 | Irreversible sin la rama previa; por eso es explícita |

Ninguna fase modifica el punto de entrada del escritorio, así que **la app actual nunca deja
de funcionar** durante la migración.

---

## 14. Anexos

### 14.1 Variables de entorno previstas

| Variable | Default | Uso |
|---|---|---|
| `MODEL_PATH` | `model/conv_MLP_84.h5` | Ruta de los pesos (resuelve 7.1) |
| `MAX_UPLOAD_MB` | `20` | Límite de subida (7.9) |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Escucha local (7.10) |
| `HISTORIAL_PATH` | `instance/historial.csv` | Persistencia (Fase 3) |
| `REPORTS_DIR` | `instance/reportes` | PDF generados (Fase 3) |
| `STUDY_TTL_SECONDS` / `MAX_STUDIES` | `3600` / `8` | Estado en memoria (Fase 3) |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM` | — | Envío por correo (Fase 3) |

### 14.2 Comandos previstos (tras Fase 2)

```bash
make run    # escritorio, sin cambios
make web    # navegador en http://127.0.0.1:5000
make check  # lint + formato + pruebas (ambas interfaces)
```

### 14.3 Criterio de éxito global

1. `make check` verde y CI verde.
2. `make run` idéntico al comportamiento verificado hoy (120 tests + predicción real).
3. `make web` permite cargar un DICOM, ver original + heatmap + etiqueta + probabilidad en
   menos de ~10 s en un portátil, sin instalar nada además de `uv sync`.
4. Ningún archivo de `src/` existente modificado (verificable con `git diff --stat`).

---

## 15. Estado de implementación (2026-11-25)

| Fase | Estado | Evidencia |
|---|---|---|
| 0 · Higiene y gobierno | Completada | Se retiró la copia vendida de `jan-project-standard` y sus exclusiones de Ruff/pre-commit; solo se versiona `frontend-design` como guía de diseño |
| 1 · `src/overlay.py` | Completada | `tests/test_overlay.py` (20 pruebas) |
| 2 · Web mínima | Completada | `web/`, `web_server.py`, `make web`, pruebas HTTP con `test_client()` |
| 3 · Persistencia y reporte | Completada | PDF con ReportLab, historial CSV y correo SMTP |
| 4 · Empaquetado | Pendiente | `Dockerfile.web` no creado; el Dockerfile actual sigue siendo de escritorio |
| 5 · Retiro de Tkinter | Ejecutada (2026-11-30) | Se retiraron `detector_neumonia.py`, `src/ui.py` y las pruebas de la vista; `make run` eliminado |

Desviaciones respecto del plan original:

1. **PDF**: se usa ReportLab en lugar de `img2pdf` (permite texto, escape y metadatos).
2. **Estado**: `StudyStore` con token, TTL y límite, en vez de "sin estado" puro; el
   resultado se consulta por URL y no se recalcula al refrescar.
3. **Artefactos**: `instance/reportes` e `instance/historial.csv` en lugar de
   `web/reportes` y `historial.csv` en la raíz.
4. **Correo**: `smtplib` con configuración por entorno; no se añadió dependencia externa.
5. **Seguridad**: CSRF y cabeceras añadidas; el plan original solo contemplaba
   `127.0.0.1`.
6. **Identidad visual**: tipografías auto-hospedadas (Newsreader y Public Sans) en
   `web/static/fonts/`, con `font-src 'self'` en la CSP, para que la interfaz no dependa
   de Google Fonts.
7. **Lectura y regiones**: `web/diagnostico.py` centraliza el texto clínico y
   `src/regions.py` convierte el Grad-CAM en círculos rojos; el PDF y el correo reutilizan
   la misma lectura. Se añadieron las páginas de preguntas frecuentes y desarrolladores.

## 16. Cierre de la migración (2026-11-30)

Se ejecutó la fase 5 del plan:

- Se retiraron `detector_neumonia.py` y `src/ui.py`, junto con las pruebas de la vista
  Tkinter.
- `tests/test_integrator_ui.py` se convirtió en `tests/test_integrator.py`; se conservaron
  las pruebas del orquestador que usa la web.
- `make run` desaparece: `make web` es la única forma de abrir la aplicación.
- `src/` mantiene el dominio sin dependencias de escritorio; la web es la única vista.
- `README.md`, `CONSTITUTION.md` y `AGENTS.md` reflejan el estado final.

## 17. Evolución posterior: historial clínico y reportes (2026-11-30)

Con la web como única vista, se amplió la capa de entrega para cubrir el flujo clínico
completo (ver [ADR 0003](../adr/0003-historial-clinico-sqlite.md)):

- **Persistencia:** SQLite en `instance/clinica.db` con las tablas `analisis`,
  `operadores` y `auditoria`; las imágenes viven en `instance/evidencias/<uuid>/`.
- **Historial:** búsqueda por nombre, documento y rango de fechas, filtro por
  positivos/negativos, orden, paginación y ficha individual.
- **Dashboard:** KPIs, serie diaria de 14 días, serie mensual de 12 meses y
  distribución por clase con Chart.js.
- **Reportes:** PDF individual, PDF ejecutivo con gráficas, Excel con resumen y
  gráfica nativa, y CSV.
- **Correo:** informe al paciente con copia opcional al médico y adjuntos.
- **Seguridad:** sesión Flask con PBKDF2, CSRF, auditoría y servicio de evidencias
  confinado a `EVIDENCE_DIR`.
- **UI:** Bootstrap 5 y Chart.js vendorizados para mantener el CSP sin CDN; el
  historial conserva el resultado del estudio recién predicho y enlaza a la ficha.
- **Compatibilidad:** se mantiene la ruta `/estudio/<token>/guardar` y el CSV
  heredado; el historial principal es la base de datos.
