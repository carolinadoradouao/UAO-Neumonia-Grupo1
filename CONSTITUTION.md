# CONSTITUTION — UAO Neumonía Grupo 1

> **Verdad central del proyecto.** Este documento define el propósito, el stack, la
> estructura, las convenciones y el flujo de trabajo de `UAO Neumonía Grupo 1`. Si algo aquí
> contradice al código, el código manda **y este archivo se actualiza**.

> **Directiva de mantenimiento:** cada vez que se realicen cambios significativos (nuevas
> funcionalidades, cambios arquitectónicos, adición de clases/módulos o ajustes de
> tecnologías), **se debe actualizar este archivo en el mismo commit** para mantener la
> verdad central del proyecto bien documentada.

---

## 0. Identidad del proyecto

| Campo | Valor |
|-------|-------|
| **Nombre** | UAO Neumonía Grupo 1 |
| **Descripción** | Detección rápida de neumonía con Deep Learning y Grad-CAM |
| **Repositorio** | https://github.com/carolinadoradouao/UAO-Neumonia-Grupo1 |
| **Autoría** | UAO Neumonía Grupo 1 — roberto_ale.baez@uaovirtual.edu.co |
| **Licencia** | MIT |
| **Rama principal** | `main` |
| **Estado** | Operativo (escritorio + web local) |

## 1. Propósito y no-propósito

### Propósito

Clasificar radiografías de tórax en formato DICOM en tres categorías (neumonía bacteriana,
neumonía viral o sin neumonía) y explicar la decisión del modelo con mapas de calor Grad-CAM
a través de una interfaz de escritorio (Tkinter) o de una interfaz local en el navegador.

### No-propósito

No es un dispositivo médico ni sustituye el diagnóstico de un profesional. No entrena ni
redistribuye modelos ni datos clínicos reales dentro del repositorio.

## 2. Alcance

### Dentro del alcance

- Lectura y preprocesamiento de imágenes DICOM.
- Inferencia con la CNN preentrenada (`conv_MLP_84.h5`).
- Generación de mapas Grad-CAM para explicar la predicción.
- Interfaz gráfica (Tkinter) para cargar imágenes, predecir, guardar CSV y exportar PDF.
- Interfaz web local (Flask) para cargar imágenes, predecir desde el navegador, generar el
  informe PDF, enviarlo por correo (SMTP) y guardarlo en un historial CSV local, en
  coexistencia con la de escritorio.
- Almacenamiento local de artefactos en `instance/` (PDF e historial), fuera de Git.

### Fuera del alcance (por ahora)

- Entrenamiento o ajuste fino del modelo.
- API pública, servicio remoto multiusuario o despliegue en internet: la interfaz web
  escucha solo en `127.0.0.1` y no tiene autenticación.
- Almacenamiento de historias clínicas reales.
- Despliegue clínico o validación regulatoria.

## 3. Stack técnico

| Categoría | Tecnología |
|-----------|------------|
| **Lenguaje** | Python 3.13+ |
| **Gestor de paquetes y entorno** | [`uv`](https://docs.astral.sh/uv/) |
| **Modo de proyecto** | Aplicación (módulos planos en `src/`, sin paquete publicable) |
| **Interfaz** | Tkinter (escritorio) y Flask + Jinja2 (navegador, local) |
| **Informes** | ReportLab (PDF) |
| **Correo** | SMTP vía `smtplib` (biblioteca estándar) |
| **Persistencia web** | CSV local en `instance/` (no versionado) |
| **Seguridad web** | CSRF por sesión + cabeceras (`CSP`, `X-Frame-Options`, `nosniff`) |
| **Deep Learning** | TensorFlow / Keras |
| **Visión por computador** | OpenCV, Pillow, pydicom |
| **Testing** | [`pytest`](https://docs.pytest.org/) |
| **Linting / Formato** | [Ruff](https://docs.astral.sh/ruff/) |
| **Pre-commit** | [pre-commit](https://pre-commit.com) |
| **CI/CD** | [GitHub Actions](.github/workflows/ci.yml) |
| **Dependencias automáticas** | [Dependabot](.github/dependabot.yml) |

> **Regla dura:** toda gestión de dependencias y entornos pasa por `uv`. Está
> **prohibido** `pip` y `requirements.txt`.

## 4. Estructura del repositorio

```text
UAO-Neumonia-Grupo1/
├── detector_neumonia.py     # punto de entrada (Tkinter)
├── web_server.py            # punto de entrada (navegador)
├── src/                     # módulos de la aplicación (namespace package `src.*`)
│   ├── load_model.py
│   ├── read_img.py
│   ├── preprocess_img.py
│   ├── grad_cam.py
│   ├── overlay.py
│   ├── regions.py           # regiones del Grad-CAM (detección y círculos)
│   ├── integrator.py
│   └── ui.py
├── web/                     # capa de entrega HTTP (blueprints, plantillas, estáticos)
│   ├── __init__.py          # create_app() (application factory) y manejo de errores
│   ├── config.py            # configuración por entorno y rutas de artefactos
│   ├── diagnostico.py       # lectura detallada, riesgo y recomendaciones
│   ├── forms.py             # validación de los datos del paciente
│   ├── history.py           # historial CSV local (escritura serializada)
│   ├── email_service.py     # envío SMTP del informe
│   ├── pdf_service.py       # informe PDF con ReportLab + retención
│   ├── routes.py            # rutas HTTP (delgadas)
│   ├── security.py          # CSRF y cabeceras de seguridad
│   ├── service.py           # orquestación de la predicción y lock de inferencia
│   ├── render.py            # imágenes → PNG → data URI
│   ├── store.py             # estudios recientes en memoria (token + TTL)
│   ├── templates/
│   └── static/              # CSS, JS y fuentes locales (Newsreader, Public Sans)
├── instance/                # PDF e historial generados (NO versionado)
├── model/                   # pesos entrenados (no versionados)
├── tests/                   # pruebas (pytest)
├── docs/                    # documentación, ADRs e investigación
├── .github/                 # gobernanza (PR/issue templates, CI, Dependabot, labels)
├── .opencode/rules/         # reglas para agentes (tgrep)
├── AGENTS.md                # contexto para agentes LLM
├── CONSTITUTION.md          # este archivo — verdad central
├── README.md                # puerta de entrada pública
├── CONTRIBUTING.md          # guía de contribución
├── CODE_OF_CONDUCT.md       # código de conducta
├── Makefile                 # automatización de tareas
├── pyproject.toml           # metadatos y dependencias (uv)
├── uv.lock                  # lockfile determinista (versionado)
├── .python-version          # versión de Python fijada
└── .pre-commit-config.yaml  # hooks de calidad
```

> **Nota sobre `src/`:** los módulos se importan como `src.<modulo>` (namespace package) y
> así los consumen los tests. Por restricción del proyecto, el contenido de `src/` **no se
> reorganiza** en `src/<paquete>/`; se declara explícitamente el modo aplicación.

### Contratos entre módulos

| Módulo | Entrada | Salida |
|--------|---------|--------|
| `read_img.load_image(path)` | Ruta de archivo | `np.ndarray` uint8 |
| `preprocess_img.preprocess_image(array)` | `np.ndarray` | batch `(1, 512, 512, 1)` float32 |
| `load_model.get_model()` | — | modelo Keras (singleton) |
| `grad_cam.generate_gradcam(batch, model)` | batch + modelo | mapa de calor `(512, 512)` float32 en [0,1] |
| `overlay.compose_gradcam(base, heatmap)` | imagen + heatmap 2D | imagen RGB uint8 `(512, 512, 3)` |
| `integrator.load_image(path)` | Ruta de archivo | `(np.ndarray, PIL.Image)` |
| `integrator.predict(array)` | `np.ndarray` | `(etiqueta, probabilidad, heatmap 2D)` |
| `ui.App` | — | compone el heatmap sobre la imagen y lo muestra |
| `web.create_app()` | configuración | aplicación Flask lista para servir |
| `web.forms.StudyForm.from_request(request)` | formulario HTTP | datos validados del paciente |
| `web.store.StudyStore.save(study)` | estudio | token opaco de acceso |
| `web.store.StudyStore.get(token)` | token | `Study` o `None` si caducó |
| `web.pdf_service.generar_pdf(study, reports_dir)` | estudio + directorio | ruta del PDF generado |
| `web.email_service.send_report_email(config, to, study, pdf)` | configuración SMTP + estudio + PDF | envío o excepción tipada |
| `web.history.guardar_estudio(study, path)` | estudio + ruta | historial CSV actualizado |

> `detector_neumonia.py` es un punto de entrada fino que delega en `src.ui.main`.
> `web_server.py` hace lo propio con `web.create_app`; ninguna de las dos vistas contiene
> lógica de dominio.

## 5. Convenciones de código

- **Estilo:** [PEP 8](https://peps.python.org/pep-0008/) y [PEP 257](https://peps.python.org/pep-0257/),
  impuesto por **Ruff** (comillas dobles).
- **Longitud de línea:** se mantiene el valor por defecto de Ruff (88) para no alterar el
  código existente de `src/`. La migración a 100 queda como tarea pendiente (ver §10).
- **Tipado:** anotaciones en funciones y firmas públicas.
- **Nomenclatura:** `snake_case` (funciones/variables), `PascalCase` (clases),
  `UPPER_CASE` (constantes).
- **Docstrings:** en módulos, clases y funciones públicas.
- **Pruebas:** `pytest` con el patrón **AAA** (*Arrange · Act · Assert*).
- **Idioma:** UI, comentarios y commits en español; identificadores de código en inglés.
- **Reglas propias:**
  - `src/` es de solo lectura para tareas de estandarización: se documenta, no se reorganiza.
  - El punto de entrada es `detector_neumonia.py`; la lógica reutilizable vive en `src/`.
  - La web escapa toda entrada del usuario (Jinja2 y `html.escape` en ReportLab) y valida
    con `StudyForm` antes de tocar el dominio.
  - Todo formulario `POST` exige token CSRF; las respuestas no se cachean (`no-store`).
  - Los datos personales (PDF, historial) se guardan en `instance/`, nunca en Git.

## 6. Calidad y automatización

| Herramienta | Rol | Comando |
|-------------|-----|---------|
| `uv` | Entornos y dependencias | `uv sync` |
| Ruff | Lint + formato | `make lint` / `make format` |
| `pytest` | Pruebas (dominio, web, PDF, correo) | `make test` |
| `pre-commit` | Hooks antes de cada commit | `make pre-commit` |
| GitHub Actions | CI (pre-commit + pruebas) | `.github/workflows/ci.yml` |
| Flask | Interfaz web local | `make web` |

- Ningún commit se salta los hooks (`--no-verify` está prohibido salvo causa justificada y documentada).
- La **CI debe estar en verde** antes de fusionar un Pull Request.
- Toda dependencia nueva entra con `uv add` / `uv add --dev` (nunca editando `uv.lock` a mano).

## 7. Repositorio y Git

- **Remoto (SSH):** `git@github.com:carolinadoradouao/UAO-Neumonia-Grupo1.git`
- **Remoto (HTTPS):** `https://github.com/carolinadoradouao/UAO-Neumonia-Grupo1.git`
- **Rama principal:** `main`
- **Estrategia de ramas:** `feat/...`, `fix/...`, `docs/...`, `refactor/...`, `test/...`,
  `chore/...`; integración vía Pull Request.
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/) —
  `feat:`, `fix:`, `docs:`, `refactor:`, `style:`, `test:`, `chore:`.
- **Identidad git:** configuración local de la máquina (ver §11).

## 8. Flujo diario (commit + push)

```bash
# 1. Ver cambios
git status

# 2. Verificación completa (lint + formato + pruebas)
make check

# 3. Agregar y commitear (los hooks se ejecutan solos)
git add -A
git commit -m "tipo: mensaje descriptivo"

# 4. Subir a GitHub
git push
```

## 9. Historial de decisiones técnicas

| Fecha | Decisión | Motivo |
|-------|----------|--------|
| 2026-11-24 | Adoptar `uv` como gestor único de entornos y dependencias | Reproducibilidad; se elimina `requirements.txt` |
| 2026-11-24 | Adoptar Ruff (lint + formato) y pre-commit | Calidad automatizada antes de cada commit |
| 2026-11-24 | Adoptar Conventional Commits | Historial legible y automatizable |
| 2026-11-24 | Adoptar licencia MIT y `CONSTITUTION.md` como fuente única de verdad | Claridad legal y operativa |
| 2026-11-24 | Declarar el proyecto como aplicación (módulos planos en `src/`) | No se puede modificar `src/`; los tests importan `src.*` |
| 2026-11-24 | Mantener `line-length = 88` en Ruff | Evitar reformatear código existente de `src/` |
| 2026-11-24 | Alinear contratos entre módulos | `integrator.load_image` devuelve `(array, PIL)` y `integrator.predict` entrega el heatmap 2D a la UI, que compone la superposición |
| 2026-11-24 | `detector_neumonia.py` delega en `src.ui.main` | Eliminar la duplicación legacy y respetar la responsabilidad única |
| 2026-11-24 | Dockerfile migrado a `uv` (`uv sync --frozen --no-dev`) | Cumplir la prohibición de `pip` y `requirements.txt` |
| 2026-11-24 | `load_model.get_model` carga con `compile=False` | El `.h5` legado usa `reduction=auto`, rechazado por Keras 3 al recompilar; la inferencia no necesita optimizador |
| 2026-11-24 | Ruta por defecto `model/conv_MLP_84.h5` (minúsculas) | Compatibilidad con sistemas de archivos sensibles a mayúsculas (Linux/CI/Docker) |
| 2026-11-24 | Adoptar Flask para la interfaz web, en coexistencia con Tkinter | Menor superficie de dependencias que FastAPI; plantillas incluidas; `src/` intacto |
| 2026-11-24 | Extraer la composición Grad-CAM a `src/overlay.py` (archivo nuevo) | Compartir la vista web sin modificar `ui.py` ni sus tests |
| 2026-11-24 | Interfaz web sin estado (una petición = una predicción) | Evita sesiones y las carreras del modelo singleton |
| 2026-11-25 | Dejar de versionar `.opencode/skills/` y retirar sus exclusiones de Ruff/pre-commit | Es tooling global, no producto; las exclusiones ocultaban el problema |
| 2026-11-25 | Sustituir el estado global por `StudyStore` con token, TTL y límite de entradas | Evitar fugas de datos entre peticiones y carreras entre usuarios |
| 2026-11-25 | Guardar PDF e historial en `instance/` (ignorado por Git) | Contienen datos personales; no deben versionarse |
| 2026-11-25 | Generar PDF con ReportLab y sanear cédula + escapar texto | Evitar path traversal e inyección de marcado en el informe |
| 2026-11-25 | Añadir CSRF por sesión y cabeceras de seguridad | Un sitio externo podría enviar formularios a `localhost` |
| 2026-11-25 | Enviar el informe por SMTP (`smtplib`) configurable por entorno | Funcionalidad solicitada sin añadir dependencias de terceros |
| 2026-11-25 | Retirar `pyautogui`, `tkcap` e `img2pdf` | Dependencias sin uso; reducen superficie y peso |
| 2026-11-25 | Informe PDF, correo e historial pasan a estar dentro del alcance | El ADR 0002 reemplaza la fase 3 diferida del ADR 0001 |
| 2026-11-25 | Diagrama de arquitectura con Archify en `docs/arquitectura.json`/`.html` | Fuente reproducible y mapa interactivo enlazado desde el README |
| 2026-11-25 | Instalar la skill `frontend-design` en `.opencode/skills/` y adoptar una identidad de “estación de lectura” | La web necesitaba una jerarquía y un lenguaje visual propios, no una plantilla genérica |
| 2026-11-29 | Detectar regiones del Grad-CAM y encerrarlas en círculos rojos sobre la radiografía | El mapa de calor continuo no explica con precisión dónde miró el modelo |
| 2026-11-29 | Centralizar la lectura clínica en `web/diagnostico.py` (web, PDF y correo) | Evitar textos divergentes entre canales y hacer el riesgo dependiente de la clase |
| 2026-11-29 | Añadir páginas estáticas de preguntas frecuentes y desarrolladores | Información solicitada sin ampliar el estado ni las dependencias |

## 10. Notas y tareas pendientes

- [ ] Migrar `src/` a un paquete `src/uao_neumonia_grupo1/` cuando se permita modificar su contenido.
- [ ] Subir `line-length` de Ruff a 100 y reformatear todo el proyecto.
- [ ] Incorporar el modelo `conv_MLP_84.h5` fuera de Git y documentar su descarga.
- [ ] Añadir pruebas de integración de la interfaz gráfica en CI (requiere entorno con display).
- [ ] Configurar la protección de la rama `main` en GitHub.
- [ ] Definir el roadmap de nuevas funcionalidades.
- [ ] Unificar `src/overlay.py` con `ui.App._display_heatmap` (exige modificar `ui.py` y su
      test de imports: requiere autorización explícita).
- [x] Añadir PDF e historial a la interfaz web (fase 3 del plan de migración).
- [x] Retirar las dependencias sin uso `pyautogui`, `tkcap` e `img2pdf`.
- [ ] Probar el envío SMTP contra un proveedor real (Gmail/Outlook) en un entorno de
      aceptación y documentar el resultado.
- [ ] Añadir una prueba de concurrencia del `StudyStore` y del lock de inferencia.
- [x] Generar el diagrama de arquitectura con Archify (`docs/arquitectura.json` y `.html`).
- [ ] Revisar la retención de PDF (30 días por defecto) con el equipo clínico.

## 11. Configuración local (no trackear)

> Configuración específica de la máquina local. **NO incluir en commits.**

Dentro de la carpeta de proyectos, `~/.gitconfig` puede aplicar un perfil con `includeIf`:

```ini
[includeIf "gitdir:~/Repos/"]
    path = ~/.gitconfig-personal
```

`~/.gitconfig-personal`:

```ini
[user]
    name = <Tu Nombre>
    email = <tu-correo>
[core]
    sshCommand = ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes
```

> Ajusta la carpeta y tus datos. Guía completa (macOS/Windows) en el skill
> `jan-project-standard` → `references/git-identity.md`.

## 12. Variables de entorno

| Variable | Default | Uso |
|----------|---------|-----|
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Escucha local de Flask |
| `MAX_UPLOAD_MB` | `20` | Límite de subida |
| `SECRET_KEY` | aleatoria por proceso | Firma de la sesión (CSRF) |
| `REPORTS_DIR` | `instance/reportes` | Salida de PDF (no versionada) |
| `HISTORIAL_PATH` | `instance/historial.csv` | Historial local (no versionado) |
| `STUDY_TTL_SECONDS` | `3600` | Caducidad de un estudio en memoria |
| `MAX_STUDIES` | `8` | Estudios simultáneos conservados |
| `REPORT_RETENTION_DAYS` | `30` | Retención de PDF (`0` desactiva) |
| `SMTP_HOST` | — | Servidor SMTP; sin él el correo queda deshabilitado |
| `SMTP_PORT` | `587` | Puerto SMTP |
| `SMTP_USER` / `SMTP_PASSWORD` | — | Credenciales SMTP |
| `SMTP_FROM` | `SMTP_USER` | Remitente visible |
| `SMTP_USE_TLS` / `SMTP_USE_SSL` | `true` / `false` | Seguridad de la conexión |
| `SMTP_TIMEOUT` | `15` | Espera de red en segundos |

> Las credenciales viven solo en el entorno local (`.env`, ignorado por Git). La
> plantilla está en `.env.example`.
