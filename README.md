# UAO Neumonía Grupo 1

[![CI](https://github.com/carolinadoradouao/UAO-Neumonia-Grupo1/actions/workflows/ci.yml/badge.svg)](https://github.com/carolinadoradouao/UAO-Neumonia-Grupo1/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![uv](https://img.shields.io/badge/managed%20by-uv-black.svg)](https://docs.astral.sh/uv/)
[![Ruff](https://img.shields.io/badge/linted%20with-Ruff-black.svg)](https://docs.astral.sh/ruff/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

> Detección rápida de neumonía en radiografías de tórax (DICOM) con Deep Learning y Grad-CAM.

## Tabla de contenidos

- [Descripción](#descripción)
- [Uso de la herramienta](#uso-de-la-herramienta)
- [Interfaz web local](#interfaz-web-local)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Arquitectura](#arquitectura)
- [Módulos del proyecto](#módulos-del-proyecto)
- [Acerca del modelo](#acerca-del-modelo)
- [Acerca de Grad-CAM](#acerca-de-grad-cam)
- [Contribución](#contribución)
- [Licencia](#licencia)
- [Créditos](#proyecto-original-realizado-por)

## Descripción

Bienvenido a la herramienta para la detección rápida de neumonía.

Deep Learning aplicado en el procesamiento de imágenes radiográficas de tórax en formato DICOM con el fin de clasificarlas en 3 categorías diferentes:

1. Neumonía Bacteriana

2. Neumonía Viral

3. Sin Neumonía

Aplicación de una técnica de explicación llamada Grad-CAM para resaltar con un mapa de calor las regiones relevantes de la imagen de entrada.

---

## Uso de la herramienta:

### Requisitos

- [uv](https://docs.astral.sh/uv/) (gestor de entornos y dependencias)
- `make` (opcional, para usar los atajos del Makefile)
- Python 3.13 (uv lo instala automáticamente si no está disponible)

La versión de Python está fijada en `.python-version` y todas las dependencias se declaran en `pyproject.toml`.

### Instalación reproducible

```bash
# Instalar Python 3.13 y crear el entorno con todas las dependencias
uv sync

# Alternativa usando Make
make install
```

### Ejecución

```bash
# Abrir la interfaz web local (http://127.0.0.1:5000)
uv run python web_server.py

# Alternativa usando Make
make web
```

### Pruebas y calidad de código

```bash
# Ejecutar la suite de pruebas
uv run pytest

# Ejecutar el linter y verificar el formato
uv run ruff check .
uv run ruff format --check .

# Instalar los hooks de pre-commit
uv run pre-commit install

# Alternativa usando Make
make dev      # uv sync + hooks de pre-commit
make test
make check    # lint + formato + pruebas
```

### Uso de la interfaz web

- Completa los datos del paciente: cédula, nombre, edad, sexo, correo, teléfono, médico
  tratante, correo del médico y observaciones.
- Adjunta la radiografía en formato DICOM, JPG o PNG (imágenes de prueba en
  https://drive.google.com/drive/folders/1WOuL0wdVC6aojy8IfssHcqZ4Up14dy0g?usp=drive_link).
- Presiona **Analizar** y espera unos segundos: verás la radiografía original, el mapa de
  calor Grad-CAM y las regiones señaladas con círculos rojos.
- El análisis se guarda **automáticamente** en el historial clínico con fecha, paciente,
  imágenes, resultado, probabilidad y usuario.
- Descarga el informe en PDF, imprímelo o envíalo por correo al paciente con copia al
  médico.
- Consulta el historial clínico con búsqueda y filtros, revisa el dashboard y exporta
  reportes en PDF, Excel o CSV.

---

## Interfaz web local

La web reutiliza el dominio de inferencia de `src/integrator.py` y añade el informe PDF,
el envío por correo, el historial clínico en SQLite, el dashboard y las exportaciones.

```bash
# Arrancar el servidor local (http://127.0.0.1:5000)
make web
# o
uv run python web_server.py
```

Flujo: inicio de sesión → formulario del paciente → predicción → resultado con original y
Grad-CAM → guardado automático en el historial → descargar PDF → enviar por correo →
consultar dashboard y reportes.

En el primer arranque se crea la base `instance/clinica.db` y la cuenta inicial definida
por `ADMIN_USER` y `ADMIN_PASSWORD` (por defecto `admin` / `admin123`). La aplicación
obliga a cambiarla desde **Mi cuenta**; no expongas el servidor fuera de `127.0.0.1`.

Rutas principales:

| Ruta | Contenido |
|------|-----------|
| `/` | Formulario de un nuevo estudio |
| `/dashboard` | KPIs y gráficas de evolución, composición, confianza y perfil de casos positivos/negativos |
| `/historial` | Búsqueda, filtros, orden y paginación del historial clínico |
| `/historial/<id>` | Ficha completa con imágenes, interpretación y acciones |
| `/reportes` | Exportaciones CSV/Excel/PDF, gráficas del periodo y auditoría reciente |
| `/auditoria` | Traza de accesos, borrados, exportaciones y envíos |
| `/ingresar`, `/cuenta/contrasena` | Acceso y cambio de contraseña |

### Informes y reportes

- **PDF individual:** logo vectorial, datos del paciente, resultado, probabilidad,
  interpretación, radiografía, Grad-CAM, conclusión automática y aviso legal.
- **PDF ejecutivo:** indicadores, gráficas apiladas de positivos/negativos por mes y
  por día, detalle mensual y lectura ejecutiva.
- **Excel:** hoja de pacientes con autofiltro y hoja de resumen con gráfica nativa.
- **CSV:** mismas columnas que Excel, con `utf-8-sig` para conservar las tildes.

La lógica vive en `web/medical_reports.py`, `web/exports.py` y `web/clinical.py`; las rutas
solo orquestan y registran la acción en auditoría. La decisión completa está en el
[ADR 0003](docs/adr/0003-historial-clinico-sqlite.md) y el estándar de documentos en las
skills `.opencode/skills/professional-medical-reports/` y
`.opencode/skills/medical-report-generator/`. Las gráficas siguen la skill
`.opencode/skills/professional-medical-charts/` y el resumen versionado
[docs/architecture/graficas-clinicas.md](docs/architecture/graficas-clinicas.md).

### Seguridad del historial clínico

- Sesión Flask con contraseña derivada por PBKDF2-HMAC-SHA256 y sal aleatoria.
- CSRF en todos los formularios, cabeceras CSP estrictas y `no-store`.
- Validación y escapado de todo texto del paciente (Jinja2 y ReportLab).
- Las imágenes se sirven por `/evidencias/<id>/<tipo>` y solo si la ruta resuelta queda
  dentro de `EVIDENCE_DIR`.
- Cada acceso, borrado, descarga, exportación y envío deja un evento en `auditoria`.

La interfaz sigue una estética de estación de lectura: fondo de papel frío, tipografía
editorial para los títulos y paneles oscuros para las radiografías. Las fuentes
(Newsreader y Public Sans) se sirven desde `web/static/fonts/`, así que la aplicación
funciona sin conexión y sin peticiones a terceros. Bootstrap 5 y Chart.js están
vendorizados en `web/static/vendor/` para respetar el CSP (sin CDN ni scripts inline).

El resultado incluye una lectura detallada (hallazgos, recomendaciones, signos de alarma
y limitaciones) y una tercera imagen con las regiones de mayor atención del Grad-CAM
encerradas en círculos rojos. También hay dos páginas informativas:
`/preguntas-frecuentes` y `/desarrolladores`.

### Configurar el correo (SMTP)

Copia [`.env.example`](./.env.example) como `.env` en la raíz y rellena las variables.
`web_server.py` carga ese archivo al arrancar; si una variable ya está exportada en el
shell, el entorno tiene prioridad.

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=tu-correo@example.com
SMTP_PASSWORD=tu-token-de-aplicacion
SMTP_FROM=tu-correo@example.com
SMTP_USE_TLS=true
SMTP_USE_SSL=false
```

| Proveedor | `SMTP_HOST` | `SMTP_PORT` | Seguridad |
|-----------|-------------|-------------|-----------|
| **UAO institucional** (`@uao.edu.co`, `@uaovirtual.edu.co`) | `smtp.gmail.com` | `587` | STARTTLS + contraseña de aplicación (Google Workspace) |
| Gmail | `smtp.gmail.com` | `587` | STARTTLS + token de aplicación |
| Outlook / Microsoft 365 | `smtp.office365.com` | `587` | STARTTLS |
| Outlook.com / Hotmail (`@hotmail.com`, `@outlook.com`, `@live.com`) | `smtp-mail.outlook.com` | `587` | STARTTLS, **solo OAuth2** (Microsoft deshabilitó la contraseña) |
| Zoho | `smtp.zoho.com` | `587` | STARTTLS |
| SMTP con SSL directo | según proveedor | `465` | `SMTP_USE_SSL=true`, `SMTP_USE_TLS=false` |

> El correo de la UAO está alojado en Google Workspace, por eso comparte servidor
> con Gmail. `SMTP_USER` y `SMTP_FROM` deben ser la misma cuenta institucional y
> la contraseña debe ser una **contraseña de aplicación** (16 caracteres), no la
> del portal. Si la universidad bloquea las contraseñas de aplicación, la USU
> (`usu@uao.edu.co`) puede habilitar un relay SMTP o entregar credenciales
> equivalentes. Google limita cada mensaje a ~20 MB: si el informe con las tres
> imágenes lo supera, el envío se rechazará y habrá que reducir los adjuntos.
>
> **Outlook.com y Hotmail ya no admiten contraseña para SMTP.** Microsoft retiró
> la autenticación básica el 16 de septiembre de 2024, también con contraseñas de
> aplicación: el servidor anuncia `LOGIN` y `XOAUTH2`, pero rechaza `LOGIN` con
> `5.7.139 Authentication unsuccessful`. Este proyecto usa `smtplib` con usuario
> y contraseña, así que **no puede enviar** desde una cuenta personal de
> Microsoft; haría falta implementar OAuth2 (`XOAUTH2`) o usar otro proveedor
> (Gmail, Zoho, relay institucional o un servicio de pruebas SMTP).

Comprueba la configuración sin enviar nada y después con un correo de prueba:

```powershell
make correo
make correo CORREO_DESTINO=tu-correo@example.com
# equivalente: uv run python -m web.email_check --destino tu-correo@example.com
```

- En Gmail/Outlook usa un **token de aplicación**, no la contraseña principal.
- Si `SMTP_HOST` no está definido, la aplicación sigue funcionando y avisa al intentar
  enviar el informe.
- El destinatario principal es el correo del paciente; si el formulario incluye
  **correo del médico**, este recibe una copia (campo `Cc`).
- El mensaje adjunta el PDF y las imágenes del estudio. Las direcciones se validan antes
  de construir las cabeceras para impedir inyección.

### Privacidad y datos

- La base clínica, las imágenes y los PDF se guardan en `instance/`, **fuera de Git**:
  `clinica.db`, `evidencias/<uuid>/` y `reportes/`.
- La aplicación escucha solo en `127.0.0.1`, exige inicio de sesión y no debe exponerse a
  internet ni a la red local. Cambia la contraseña inicial en el primer uso.
- Los estudios en memoria caducan a la hora (`STUDY_TTL_SECONDS`) y los PDF se retienen
  30 días por defecto (`REPORT_RETENTION_DAYS`).
- El borrado de un análisis elimina la fila y su carpeta de evidencias, y queda auditado.

---

## Estructura del proyecto

```
UAO-Neumonia-Grupo1/
├── web_server.py            # Punto de entrada de la interfaz web (Flask)
├── src/                     # Dominio de la aplicación (namespace `src.*`)
│   ├── load_model.py
│   ├── read_img.py
│   ├── preprocess_img.py
│   ├── grad_cam.py
│   ├── overlay.py           # Composición Grad-CAM sobre la radiografía
│   ├── regions.py           # Regiones del Grad-CAM en círculos rojos
│   └── integrator.py
├── web/                     # Capa de entrega HTTP
│   ├── __init__.py          # create_app(), BD y manejo de errores
│   ├── config.py            # Configuración por entorno
│   ├── auth.py              # Sesión, PBKDF2 y cambio de contraseña
│   ├── audit.py             # Traza de acciones sensibles
│   ├── clinical.py          # Historial SQLite, filtros y estadísticas
│   ├── db.py                # Esquema y conexión SQLite
│   ├── diagnostico.py       # Lectura clínica detallada (web, PDF y correo)
│   ├── exports.py           # Exportación CSV y Excel
│   ├── medical_reports.py   # Informes PDF clínicos y ejecutivos
│   ├── clinical_email.py    # Correo al paciente con copia al médico
│   ├── forms.py             # Validación del formulario
│   ├── routes.py            # Rutas HTTP
│   ├── service.py           # Predicción y lock de inferencia
│   ├── store.py             # Estudios recientes por token
│   ├── pdf_service.py       # PDF del estudio recién predicho
│   ├── email_service.py     # Envío SMTP
│   ├── history.py           # Historial CSV heredado
│   ├── security.py          # CSRF y cabeceras
│   ├── render.py            # Imágenes → data URI
│   ├── templates/
│   └── static/              # CSS, JS, fuentes y vendor (Bootstrap/Chart.js)
├── instance/                # BD, evidencias y PDF generados (no versionado)
├── model/                   # Pesos entrenados (no versionados)
├── tests/                   # Pruebas automatizadas
├── docs/                    # Documentación, ADRs e investigación
├── .github/                 # PR/issue templates, CI, labels y Dependabot
├── .opencode/rules/         # Reglas para agentes (tgrep)
├── .env.example             # Plantilla de variables SMTP
├── AGENTS.md                # Contexto para asistentes LLM
├── CONSTITUTION.md          # Fuente única de verdad
├── CONTRIBUTING.md          # Guía de contribución
├── CODE_OF_CONDUCT.md       # Código de conducta
├── LICENSE                  # Licencia MIT
├── .python-version          # Python 3.13 fijado con uv
├── .pre-commit-config.yaml  # Hooks de calidad
├── pyproject.toml           # Dependencias y configuración de Ruff/pytest
├── uv.lock                  # Lockfile determinista (versionado)
└── Makefile                 # Automatización de tareas
```

> El modelo `conv_MLP_84.h5` no se versiona: colócalo en `model/` antes de arrancar la
> interfaz web.

## Arquitectura

La interfaz web es la única capa de presentación. `web/routes.py` recibe la petición,
`web/service.py` valida y serializa la inferencia, y `src/integrator.py` coordina el
dominio reutilizable.

```
Navegador
   │ HTTP + CSRF + sesión
   ▼
web/ (Flask)
   ├── routes.py ───────► service.py ──► src/integrator.py
   │                                        ├── read_img
   │                                        ├── preprocess_img
   │                                        ├── load_model
   │                                        └── grad_cam ──► src/overlay.py
   ├── auth.py (sesión, PBKDF2) ──► db.py (SQLite)
   ├── clinical.py (historial, filtros, KPIs) ──► db.py
   ├── diagnostico.py (lectura clínica)
   ├── medical_reports.py (ReportLab) ──► instance/reportes/
   ├── exports.py (openpyxl / CSV) ─────► instance/reportes/
   ├── clinical_email.py (SMTP + adjuntos)
   ├── pdf_service.py (ReportLab) ──────► instance/reportes/
   ├── email_service.py (SMTP)
   ├── history.py (CSV heredado) ───────► instance/historial.csv
   ├── audit.py ────────────────────────► auditoria
   └── store.py (token + TTL)
```

- **Dominio:** `read_img.py`, `preprocess_img.py`, `grad_cam.py` y `load_model.py`.
- **Orquestador:** `integrator.py` conserva el orden de ejecución y devuelve etiqueta,
  probabilidad y mapa de calor.
- **Presentación:** `web/` renderiza el formulario, el resultado, el historial, el
  dashboard, los reportes y el correo; `diagnostico.py` traduce la predicción a una
  lectura comprensible.
- **Persistencia:** SQLite (`instance/clinica.db`) guarda análisis, operadores y auditoría;
  las imágenes viven en `instance/evidencias/<uuid>/`.

### Arquitectura de runtime (web)

El diagrama se renderiza directamente en GitHub. La fuente editable del mapa de arquitectura
está en [`docs/arquitectura.json`](./docs/arquitectura.json).

```mermaid
flowchart LR
    N[Navegador] -->|HTTP + CSRF + sesión| W[web/ Flask]
    W --> I[src/integrator]
    I --> R[read_img]
    I --> P[preprocess_img]
    I --> M[load_model]
    I --> G[grad_cam]
    G --> O[src/overlay]
    G --> RG[src/regions]
    W --> A[auth]
    W --> C[clinical]
    W --> S[StudyStore<br/>token + TTL]
    W --> MR[medical_reports<br/>ReportLab]
    W --> X[exports<br/>CSV / Excel]
    W --> CE[clinical_email<br/>SMTP + adjuntos]
    W --> PDF[pdf_service<br/>ReportLab]
    W --> EM[email_service<br/>SMTP]
    W --> H[history<br/>CSV heredado]
    A --> DB[(instance/clinica.db)]
    C --> DB
    C --> E[(instance/evidencias)]
    MR --> D[(instance/reportes)]
    X --> D
    PDF --> D
    H --> D2[(instance/historial.csv)]
```

---

## Módulos del proyecto

### Dominio (`src/`)

#### src/integrator.py

Integra los demás módulos y retorna solo lo necesario para la interfaz web: la clase, la
probabilidad y el mapa de calor generado por Grad-CAM.

#### src/read_img.py

Lee la imagen en formato DICOM o convencional, la convierte a arreglo y la deja lista para
el preprocesamiento y la vista previa.

#### src/preprocess_img.py

Recibe el arreglo proveniente de `read_img.py` y realiza:

- resize a 512x512
- conversión a escala de grises
- ecualización del histograma con CLAHE
- normalización de la imagen entre 0 y 1
- conversión del arreglo de imagen a formato de batch (tensor)

#### src/load_model.py

Lee el archivo binario del modelo de red neuronal convolucional previamente entrenado
llamado `conv_MLP_84.h5`.

#### src/grad_cam.py

Obtiene la predicción y la capa convolucional de interés para generar el mapa de calor con
las características relevantes de la imagen.

#### src/overlay.py

Compone el mapa de calor sobre la radiografía con los parámetros originales (JET, 60/40,
512x512) para que la web no dependa de ninguna biblioteca de escritorio.

#### src/regions.py

Agrupa los picos del Grad-CAM y dibuja un círculo rojo por región, con ubicación y
extensión aproximadas.

### Capa web (`web/`)

- `routes.py` — rutas HTTP delgadas (formulario, resultado, historial clínico, dashboard,
  reportes, evidencias, PDF, correo, FAQ y desarrolladores).
- `auth.py` — sesión, PBKDF2, guardián global y cambio de contraseña.
- `db.py` — esquema SQLite, conexión por petición y cuenta inicial.
- `clinical.py` — persistencia del historial, búsquedas, paginación, KPIs y evidencias.
- `audit.py` — traza de accesos y acciones sensibles.
- `medical_reports.py` — informes PDF individuales y ejecutivos con ReportLab.
- `exports.py` — exportación del historial a CSV y Excel con resumen y gráfica.
- `clinical_email.py` — envío del informe al paciente con copia al médico.
- `service.py` — orquesta la predicción y serializa la inferencia con un lock.
- `diagnostico.py` — lectura clínica detallada compartida por web, PDF y correo.
- `store.py` — estudios recientes en memoria con token y TTL.
- `pdf_service.py` / `email_service.py` — PDF del estudio recién predicho y SMTP.
- `history.py` — historial CSV heredado (compatibilidad y exportación ligera).
- `security.py` — CSRF por sesión y cabeceras de seguridad.
- `forms.py` — validación de los datos del paciente.
- `render.py` — imágenes a PNG y data URI.

---

## Acerca del Modelo

La red neuronal convolucional implementada (CNN) es basada en el modelo implementado por F. Pasa, V.Golkov, F. Pfeifer, D. Cremers & D. Pfeifer
en su artículo Efcient Deep Network Architectures for Fast Chest X-Ray Tuberculosis Screening and Visualization.

Está compuesta por 5 bloques convolucionales, cada uno contiene 3 convoluciones; dos secuenciales y una conexión 'skip' que evita el desvanecimiento del gradiente a medida que se avanza en profundidad.
Con 16, 32, 48, 64 y 80 filtros de 3x3 para cada bloque respectivamente.

Después de cada bloque convolucional se encuentra una capa de max pooling y después de la última una capa de Average Pooling seguida por tres capas fully-connected (Dense) de 1024, 1024 y 3 neuronas respectivamente.

Para regularizar el modelo utilizamos 3 capas de Dropout al 20%; dos en los bloques 4 y 5 conv y otra después de la 1ra capa Dense.

## Acerca de Grad-CAM

Es una técnica utilizada para resaltar las regiones de una imagen que son importantes para la clasificación. Un mapeo de activaciones de clase para una categoría en particular indica las regiones de imagen relevantes utilizadas por la CNN para identificar esa categoría.

Grad-CAM realiza el cálculo del gradiente de la salida correspondiente a la clase a visualizar con respecto a las neuronas de una cierta capa de la CNN. Esto permite tener información de la importancia de cada neurona en el proceso de decisión de esa clase en particular. Una vez obtenidos estos pesos, se realiza una combinación lineal entre el mapa de activaciones de la capa y los pesos, de esta manera, se captura la importancia del mapa de activaciones para la clase en particular y se ve reflejado en la imagen de entrada como un mapa de calor con intensidades más altas en aquellas regiones relevantes para la red con las que clasificó la imagen en cierta categoría.

## Proyecto original realizado por:

Isabella Torres Revelo - https://github.com/isa-tr
Nicolas Diaz Salazar - https://github.com/nicolasdiazsalazar

---

## Contribución

Lee [`CONTRIBUTING.md`](./CONTRIBUTING.md) y el [`Código de conducta`](./CODE_OF_CONDUCT.md)
antes de abrir un Pull Request. La documentación técnica central está en
[`CONSTITUTION.md`](./CONSTITUTION.md).

```bash
git clone git@github.com:carolinadoradouao/UAO-Neumonia-Grupo1.git
cd UAO-Neumonia-Grupo1
make dev      # uv sync + hooks de pre-commit
make check    # lint + formato + pruebas
```

## Licencia

Este proyecto se distribuye bajo la [Licencia MIT](./LICENSE).
