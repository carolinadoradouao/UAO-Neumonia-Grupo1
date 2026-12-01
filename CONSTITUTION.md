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
| **Estado** | Operativo (interfaz web local) |

## 1. Propósito y no-propósito

### Propósito

Clasificar radiografías de tórax en formato DICOM en tres categorías (neumonía bacteriana,
neumonía viral o sin neumonía) y explicar la decisión del modelo con mapas de calor Grad-CAM
a través de una interfaz local en el navegador.

### No-propósito

No es un dispositivo médico ni sustituye el diagnóstico de un profesional. No entrena ni
redistribuye modelos ni datos clínicos reales dentro del repositorio.

## 2. Alcance

### Dentro del alcance

- Lectura y preprocesamiento de imágenes DICOM.
- Inferencia con la CNN preentrenada (`conv_MLP_84.h5`).
- Generación de mapas Grad-CAM para explicar la predicción.
- Interfaz web local (Flask) para cargar imágenes, predecir desde el navegador, generar el
  informe PDF, enviarlo por correo (SMTP) y registrarlo en el historial clínico SQLite.
- Historial clínico con búsqueda, filtros, orden, paginación, dashboard de KPIs y
  exportaciones en PDF, Excel y CSV.
- Detección de regiones del Grad-CAM y marcado con círculos rojos sobre la radiografía.
- Páginas informativas de preguntas frecuentes y desarrolladores.
- Almacenamiento local de artefactos en `instance/` (BD, imágenes y PDF), fuera de Git.
- Autenticación local, auditoría de acciones sensibles y protección de evidencias.

### Fuera del alcance (por ahora)

- Entrenamiento o ajuste fino del modelo.
- API pública, servicio remoto multiusuario o despliegue en internet: la interfaz web
  escucha solo en `127.0.0.1` y usa una cuenta local, no un directorio corporativo.
- Interoperabilidad con historia clínica electrónica (HL7/FHIR) o historia clínica completa.
- Despliegue clínico o validación regulatoria.

## 3. Stack técnico

| Categoría | Tecnología |
|-----------|------------|
| **Lenguaje** | Python 3.13+ |
| **Gestor de paquetes y entorno** | [`uv`](https://docs.astral.sh/uv/) |
| **Modo de proyecto** | Aplicación (módulos planos en `src/`, sin paquete publicable) |
| **Interfaz** | Flask + Jinja2 (navegador, local) |
| **Informes** | ReportLab (PDF) y openpyxl (Excel) |
| **Correo** | SMTP vía `smtplib` (biblioteca estándar), con adjuntos |
| **Persistencia web** | SQLite (`instance/clinica.db`) + evidencias en `instance/evidencias/` |
| **Seguridad web** | Sesión Flask + PBKDF2, CSRF por sesión, auditoría y cabeceras (`CSP`, `X-Frame-Options`, `nosniff`) |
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
├── web_server.py            # punto de entrada (navegador)
├── src/                     # dominio de la aplicación (namespace package `src.*`)
│   ├── load_model.py
│   ├── read_img.py
│   ├── preprocess_img.py
│   ├── grad_cam.py
│   ├── overlay.py
│   ├── regions.py           # regiones del Grad-CAM (detección y círculos)
│   └── integrator.py
├── web/                     # capa de entrega HTTP (blueprints, plantillas, estáticos)
│   ├── __init__.py          # create_app() (application factory) y manejo de errores
│   ├── config.py            # configuración por entorno y rutas de artefactos
│   ├── auth.py              # sesión, PBKDF2 y cambio de contraseña
│   ├── db.py                # esquema SQLite (análisis, operadores, auditoría)
│   ├── clinical.py          # historial clínico, filtros, KPIs y evidencias
│   ├── audit.py             # traza de acciones sensibles
│   ├── exports.py           # exportación CSV y Excel
│   ├── medical_reports.py   # informes PDF clínicos y ejecutivos
│   ├── clinical_email.py    # correo al paciente con copia al médico
│   ├── diagnostico.py       # lectura detallada, riesgo y recomendaciones
│   ├── forms.py             # validación de los datos del paciente
│   ├── history.py           # historial CSV heredado (compatibilidad)
│   ├── email_service.py     # envío SMTP del informe
│   ├── pdf_service.py       # informe PDF del estudio + retención
│   ├── routes.py            # rutas HTTP (delgadas)
│   ├── security.py          # CSRF y cabeceras de seguridad
│   ├── service.py           # orquestación de la predicción y lock de inferencia
│   ├── render.py            # imágenes → PNG → data URI
│   ├── store.py             # estudios recientes en memoria (token + TTL)
│   ├── templates/
│   └── static/              # CSS, JS, fuentes y vendor (Bootstrap, Chart.js)
├── instance/                # BD, evidencias y PDF generados (NO versionado)
├── model/                   # pesos entrenados (no versionados)
├── tests/                   # pruebas (pytest)
├── docs/                    # documentación, ADRs e investigación
├── .github/                 # gobernanza (PR/issue templates, CI, Dependabot, labels)
├── .opencode/skills/        # guías locales para agentes (no versionadas)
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
| `web.create_app()` | configuración | aplicación Flask lista para servir |
| `web.forms.StudyForm.from_request(request)` | formulario HTTP | datos validados del paciente |
| `web.store.StudyStore.save(study)` | estudio | token opaco de acceso |
| `web.store.StudyStore.get(token)` | token | `Study` o `None` si caducó |
| `web.pdf_service.generar_pdf(study, reports_dir)` | estudio + directorio | ruta del PDF generado |
| `web.medical_reports.generar_reporte_clinico(analisis, rutas, dir, generado_por)` | análisis + imágenes + directorio | ruta del informe clínico |
| `web.medical_reports.generar_reporte_estadistico(datos, dir, generado_por)` | KPIs y series | ruta del reporte ejecutivo |
| `web.exports.exportar_csv(filas, destino)` / `exportar_excel(filas, datos, destino)` | filas + destino | ruta del archivo exportado |
| `web.clinical.save_analysis(study, usuario)` | estudio + cuenta | identificador del análisis |
| `web.clinical.list_analyses(...)` | filtros + paginación | `Page` de `Analysis` |
| `web.clinical.statistics()` | — | totales, porcentaje, series diaria/mensual, clases, perfil por edad/sexo y confianza de positivos |
| `web.clinical_email.enviar_informe(config, analisis, adjuntos)` | configuración SMTP + análisis + archivos | destinatarios o excepción tipada |
| `web.auth.authenticate(usuario, password)` | credenciales | cuenta o `None` |
| `web.audit.registrar(accion, detalle)` | acción + contexto | fila en `auditoria` |
| `web.email_service.send_report_email(config, to, study, pdf)` | configuración SMTP + estudio + PDF | envío o excepción tipada |
| `web.history.guardar_estudio(study, path)` | estudio + ruta | historial CSV actualizado |

> `web_server.py` es el único punto de entrada: crea la aplicación con
> `web.create_app`; la vista no contiene lógica de dominio.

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
  - El punto de entrada es `web_server.py`; la lógica reutilizable vive en `src/` y la
    entrega HTTP en `web/`.
  - La web escapa toda entrada del usuario (Jinja2 y `html.escape` en ReportLab) y valida
    con `StudyForm` antes de tocar el dominio.
  - Todo formulario `POST` exige token CSRF; las respuestas no se cachean (`no-store`).
  - Los datos personales (BD, imágenes, PDF) se guardan en `instance/`, nunca en Git.
  - El historial clínico exige sesión iniciada; la cuenta inicial se siembra desde
    `ADMIN_USER`/`ADMIN_PASSWORD` y se marca para cambio si usa la contraseña por defecto.
  - Las contraseñas se derivan con PBKDF2-HMAC-SHA256 (sal aleatoria) y se comparan en
    tiempo constante.
  - Las imágenes del historial se resuelven contra `EVIDENCE_DIR` y se sirven solo por
    `/evidencias/<id>/<tipo>`; nunca se acepta una ruta del usuario.
  - Borrados, exportaciones, descargas y envíos dejan un evento en `auditoria`.

## 6. Calidad y automatización

| Herramienta | Rol | Comando |
|-------------|-----|---------|
| `uv` | Entornos y dependencias | `uv sync` |
| Ruff | Lint + formato | `make lint` / `make format` |
| `pytest` | Pruebas (dominio, web, historial, PDF, exportaciones, correo) | `make test` |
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
| 2026-11-30 | Retirar la interfaz de escritorio (Tkinter), `detector_neumonia.py` y sus pruebas; la web queda como única vista | Elimina dependencia de display, evita duplicar vistas y simplifica la CI |
| 2026-11-30 | Historial clínico en SQLite (`instance/clinica.db`) en lugar de CSV | Permite búsquedas, filtros, orden, paginación, KPIs y auditoría sin releer el archivo |
| 2026-11-30 | Autenticación propia con sesión Flask y PBKDF2 | El historial contiene datos de salud y no puede quedar abierto en `localhost` |
| 2026-11-30 | Evidencias en `instance/evidencias/<uuid>/` y servidas por ruta controlada | Evita rutas arbitrarias y conserva original, heatmap y anotada por análisis |
| 2026-11-30 | Informes PDF/Excel/CSV con ReportLab y openpyxl; Bootstrap 5 y Chart.js vendorizados | Documentos profesionales y UI tabular sin romper el CSP estricto |
| 2026-11-30 | Enviar el informe al paciente con copia opcional al médico | Cierra el flujo clínico solicitado; el correo se valida antes de las cabeceras |
| 2026-11-30 | Skills `professional-medical-reports` y `medical-report-generator` | Fijan el estándar de documentos y el procedimiento de generación para agentes |
| 2026-12-01 | Skill `professional-medical-charts` y dashboard clínico con series apiladas y tasa de positividad | Unifica la lectura de positivos/negativos, evita comparar totales con subconjuntos y alinea web, PDF y Excel |

> El detalle del historial clínico, la autenticación y los reportes está en
> [`docs/adr/0003-historial-clinico-sqlite.md`](./docs/adr/0003-historial-clinico-sqlite.md).
> El estándar de gráficas está en
> [`docs/architecture/graficas-clinicas.md`](./docs/architecture/graficas-clinicas.md).

## 10. Notas y tareas pendientes

- [ ] Migrar `src/` a un paquete `src/uao_neumonia_grupo1/` cuando se permita modificar su contenido.
- [ ] Subir `line-length` de Ruff a 100 y reformatear todo el proyecto.
- [ ] Incorporar el modelo `conv_MLP_84.h5` fuera de Git y documentar su descarga.
- [ ] Configurar la protección de la rama `main` en GitHub.
- [ ] Definir el roadmap de nuevas funcionalidades.
- [x] Añadir PDF e historial a la interfaz web (fase 3 del plan de migración).
- [x] Retirar las dependencias sin uso `pyautogui`, `tkcap` e `img2pdf`.
- [x] Retirar la interfaz de escritorio (Tkinter), sus pruebas y `detector_neumonia.py`.
- [ ] Probar el envío SMTP contra un proveedor real (Gmail/Outlook) en un entorno de
      aceptación y documentar el resultado.
- [ ] Añadir una prueba de concurrencia del `StudyStore` y del lock de inferencia.
- [x] Generar el diagrama de arquitectura con Archify (`docs/arquitectura.json` y `.html`).
- [x] Añadir historial clínico en SQLite, dashboard, reportes PDF/Excel/CSV y correo con copia al médico.
- [x] Incorporar autenticación, auditoría y Skills de informes médicos.
- [x] Estandarizar las gráficas clínicas con la skill `professional-medical-charts`.
- [ ] Probar el flujo completo con el modelo real y un lote de radiografías de aceptación.
- [ ] Revisar la retención de PDF (30 días por defecto) con el equipo clínico.
- [ ] Valorar un límite de intentos de acceso (rate limiting) si el equipo se comparte.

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
| `HISTORIAL_PATH` | `instance/historial.csv` | Historial CSV heredado (no versionado) |
| `DATABASE_PATH` | `instance/clinica.db` | Base SQLite del historial clínico |
| `EVIDENCE_DIR` | `instance/evidencias` | Imágenes originales y Grad-CAM |
| `PAGE_SIZE` | `10` | Filas por página del historial (5–100) |
| `ADMIN_USER` / `ADMIN_NAME` | `admin` / `Administrador clínico` | Cuenta inicial sembrada al crear la BD |
| `ADMIN_PASSWORD` | `admin123` | Contraseña inicial; se marca para cambio |
| `LOGIN_DISABLED` | `false` | Solo pruebas: desactiva la exigencia de sesión |
| `SESSION_COOKIE_SECURE` | `false` | Activar solo detrás de HTTPS |
| `STUDY_TTL_SECONDS` | `3600` | Caducidad de un estudio en memoria |
| `MAX_STUDIES` | `8` | Estudios simultáneos conservados |
| `REPORT_RETENTION_DAYS` | `30` | Retención de PDF (`0` desactiva) |
| `SMTP_HOST` | — | Servidor SMTP; sin él el correo queda deshabilitado |
| `SMTP_PORT` | `587` | Puerto SMTP |
| `SMTP_USER` / `SMTP_PASSWORD` | — | Credenciales SMTP |
| `SMTP_FROM` | `SMTP_USER` | Remitente visible |
| `SMTP_USE_TLS` / `SMTP_USE_SSL` | `true` / `false` | Seguridad de la conexión |
| `SMTP_TIMEOUT` | `15` | Espera de red en segundos |

> Las credenciales viven solo en el entorno local. Copia `.env.example` como `.env`:
> `web_server.py` lo carga al arrancar y las variables exportadas en el shell tienen
> prioridad. `make correo` describe la configuración sin secretos y, con
> `CORREO_DESTINO`, envía una prueba real.
