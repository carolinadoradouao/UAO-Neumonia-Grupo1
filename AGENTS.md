# AGENTS — UAO Neumonía Grupo 1

> Contexto del proyecto para sesiones con asistentes LLM (OpenCode, Antigravity,
> GitHub Copilot CLI, Claude Code, etc.). Trackeado al repositorio.

## Proyecto

Detección rápida de neumonía con Deep Learning y Grad-CAM sobre radiografías de tórax en
formato DICOM, con interfaz web local en Flask.

> La verdad técnica central —propósito, stack, estructura, convenciones, decisiones y
> flujo de trabajo— vive en [`CONSTITUTION.md`](./CONSTITUTION.md). **Léela antes de
> operar.** Ante cualquier cambio arquitectónico, tecnológico o de proceso, actualízala
> en el mismo commit.

---

## Flujo Diario (commit + push)

```bash
# 1. Ver cambios
git status

# 2. Verificación completa (lint + formato + pruebas)
make check

# 3. Agregar y commitear (los hooks de pre-commit se ejecutan solos)
git add -A
git commit -m "tipo: mensaje descriptivo"

# 4. Subir a GitHub
git push
```

**Convención de commits:** [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` — nueva funcionalidad
- `fix:` — corrección de bug
- `docs:` — documentación
- `refactor:` — refactorización
- `style:` — formato, linting (sin cambio de lógica)
- `test:` — pruebas
- `chore:` — mantenimiento o configuración

---

## Comandos del proyecto (`make`)

```bash
make help      # lista los objetivos disponibles
make dev       # entorno + hooks de pre-commit
make check     # lint + formato + pruebas
make lint      # Ruff (lint)
make format    # Ruff (formato)
make test      # pytest
make web       # abre la interfaz web local (127.0.0.1:5000)
```

> **Regla dura:** toda gestión de dependencias y entornos pasa por `uv`. Está
> **prohibido** `pip` y `requirements.txt`.

---

## Búsqueda de código: `tgrep`

Si [`tgrep`](https://github.com/microsoft/tgrep) está instalado, úsalo para búsquedas de
código en lugar de `grep` o `find` (índice de trigramas en `.tgrep/`, ignorado por Git):

```bash
tgrep -- "patrón" .            # búsqueda regex (usa -- antes del patrón)
tgrep -F -- "simbolo" .        # coincidencia literal
tgrep -t py -- "def " .        # filtrar por tipo de archivo
tgrep -g "src/**" -- "kw" .    # filtrar por ruta
tgrep -l -- "import tensorflow" .   # listar archivos coincidentes
tgrep index .                  # (re)indexar
```

En OpenCode la preferencia se aplica automáticamente mediante la regla
[`.opencode/rules/tgrep.md`](./.opencode/rules/tgrep.md).

---

## Estructura y convenciones

- `web_server.py` — único punto de entrada de la aplicación (Flask).
- `src/` — módulos reutilizables, importados como `src.<modulo>` (namespace package).
  - `src/regions.py` — detecta las regiones del Grad-CAM y las encierra en círculos rojos.
- `web/` — capa HTTP: formularios, rutas, servicio, PDF, correo, historial clínico,
  dashboard, reportes y CSRF.
  - `web/diagnostico.py` — lectura clínica detallada compartida por web, PDF y correo.
  - `web/db.py` + `web/clinical.py` — SQLite del historial (análisis, filtros, KPIs).
  - `web/auth.py` + `web/audit.py` — sesión, PBKDF2 y traza de acciones sensibles.
  - `web/medical_reports.py` + `web/exports.py` — PDF profesional, Excel y CSV.
  - `web/clinical_email.py` — informe al paciente con copia al médico y adjuntos.
- `tests/` — pruebas con `pytest` (patrón AAA).
- `docs/` — documentación, ADRs y notas de investigación.
- `.opencode/skills/frontend-design/` — guía de dirección visual para la interfaz web.
- `.opencode/skills/professional-medical-reports/` — estándar de informes clínicos.
- `.opencode/skills/medical-report-generator/` — procedimiento del informe individual.
- `.opencode/skills/professional-medical-charts/` — estándar de gráficas clínicas
  (positivos/negativos, confianza, perfil demográfico y paridad con el PDF).
- `instance/` — base clínica, evidencias y PDF (NO versionar; datos personales).
- `model/` — pesos entrenados (no versionados).
- `CONSTITUTION.md` — fuente única de verdad.

> El correo SMTP se configura por entorno (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`,
> `SMTP_FROM`); la plantilla está en `.env.example`. Sin configuración la web funciona,
> pero avisa al intentar enviar. El destinatario es el paciente y el médico va en copia.
>
> El historial clínico exige sesión (`ADMIN_USER`/`ADMIN_PASSWORD`); la contraseña inicial
> se marca para cambio. `LOGIN_DISABLED=true` existe solo para pruebas automatizadas.
- Estilo impuesto por **Ruff** (comillas dobles; `line-length = 88`).
- Idioma: UI, comentarios y commits en español; identificadores en inglés.

> **Restricción vigente:** el contenido de `src/` no se reorganiza ni reformatea en tareas
> de estandarización. Añade archivos nuevos; no modifiques los existentes sin coordinarlo.
