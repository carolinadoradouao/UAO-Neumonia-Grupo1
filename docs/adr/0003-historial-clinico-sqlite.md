# ADR 0003 — Historial clínico en SQLite, autenticación y reportes profesionales

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-11-30 |
| **Decisores** | Equipo UAO Neumonía Grupo 1 |
| **Relacionado** | [ADR 0002](0002-informes-correo-e-historial.md) |
| **Documento de origen** | [`../architecture/migracion-interfaz-web.md`](../architecture/migracion-interfaz-web.md) |

## Contexto

El ADR 0002 resolvió el PDF, el correo y un historial CSV con metadatos. Ese
historial permitía guardar y listar, pero no responder preguntas clínicas ni
empresariales: buscar por nombre o documento, filtrar positivos, ordenar por
probabilidad, paginar, calcular indicadores, exportar reportes o auditar quién
borró un registro. Además, el CSV no guardaba las imágenes y la interfaz no
tenía autenticación, aunque el equipo almacena datos personales de salud.

La nueva funcionalidad solicitada exige:

- Registro automático de cada análisis con fecha, paciente, imágenes, resultado,
  probabilidad, observaciones y usuario.
- Historial clínico con búsqueda, filtros, orden y paginación.
- Dashboard con totales, porcentaje de neumonía y series diarias y mensuales.
- Reportes PDF, Excel y CSV con indicadores y gráficas.
- Envío del informe al paciente con copia al médico y adjuntos.
- UI Bootstrap 5 con búsqueda en tiempo real, tarjetas, modal y tablas.
- Validación, sanitización, auditoría y protección de archivos.

## Decisión

1. **SQLite con `sqlite3` estándar** en `instance/clinica.db`. Tres tablas:
   `analisis`, `operadores` y `auditoria`. El esquema se crea al arrancar y se
   siembra una cuenta inicial desde `ADMIN_USER`/`ADMIN_PASSWORD`.
2. **Evidencias en disco** bajo `instance/evidencias/<uuid>/` con
   `original.png`, `heatmap.png` y `anotada.png`. La base guarda rutas relativas;
   `clinical.evidence_path` resuelve y confina la ruta a `EVIDENCE_DIR`.
3. **Autenticación propia** con sesión Flask y PBKDF2-HMAC-SHA256 (240 000
   iteraciones, sal aleatoria, comparación en tiempo constante). Un
   `before_request` global exige sesión salvo en `/ingresar` y estáticos.
   `LOGIN_DISABLED` queda reservado a pruebas.
4. **Historial como servicio**: `web/clinical.py` concentra SQL, filtros
   (`q`, `cedula`, `desde`, `hasta`, `resultado`, `orden`), paginación, KPIs y
   borrado con su carpeta de evidencias. Las rutas no escriben SQL.
5. **Informes profesionales** con ReportLab: informe individual con folio, datos
   del paciente, resultado, imágenes, interpretación, conclusión automática y
   aviso legal; reporte ejecutivo con KPIs, gráficas de barras y detalle mensual.
   Todo texto se escapa con `html.escape`.
6. **Exportaciones** CSV (`utf-8-sig`) y Excel (`openpyxl`) con las mismas
   columnas, hoja de resumen y gráfica nativa.
7. **Correo clínico** con `EmailMessage`: valida paciente y médico, adjunta PDF e
   imágenes, pone al médico en `Cc` y registra el envío en la base y la auditoría.
8. **UI Bootstrap 5 y Chart.js vendorizados** en `web/static/vendor/`. El CSP
   sigue sin CDN ni scripts inline; los datos de las gráficas viajan en
   `<script type="application/json">` y se leen desde JS local.
9. **Auditoría** de accesos, fallos de acceso, borrados, descargas, exportaciones
   y envíos en la tabla `auditoria`.
10. **Compatibilidad**: se conserva `POST /estudio/<token>/guardar` y
    `web/history.py` (CSV) para no romper enlaces ni pruebas existentes; el
    historial principal es la base.

## Alternativas consideradas

| Alternativa | Motivo del rechazo |
|---|---|
| Mantener el CSV como historial principal | Sin índices, sin filtros ni concurrencia; no guarda imágenes ni auditoría |
| PostgreSQL/MySQL | Añade un servidor a una aplicación de un solo equipo; SQLite cubre el volumen |
| ORM (SQLAlchemy) | Dependencia y capa extra para tres tablas; `sqlite3` es suficiente y explícito |
| Autenticación con Flask-Login | La sesión y el hash caben en ~100 líneas; menos dependencias y control total |
| CDN para Bootstrap/Chart.js | El CSP `script-src 'self'` lo impide; vendorizar mantiene el modo sin conexión |
| Guardar imágenes como BLOB | Hincha la base y complica la retención; el sistema de archivos ya está disponible |

## Consecuencias

- `instance/` pasa a contener datos personales de salud (base, imágenes y PDF).
  Debe permanecer fuera de Git y con permisos restringidos al equipo.
- La contraseña inicial (`admin123`) se marca con `debe_cambiar`; la interfaz
  insiste en cambiarla. Si se define `ADMIN_PASSWORD`, la marca se omite.
- Reiniciar el servidor no invalida la base ni la cuenta, pero sí las sesiones si
  `SECRET_KEY` es aleatoria.
- El borrado de un análisis elimina la fila y su carpeta; no hay papelera. La
  acción queda auditada.
- Las pruebas usan `LOGIN_DISABLED=true` y directorios temporales; los flujos de
  autenticación se prueban con una aplicación propia.
- El correo sigue dependiendo de SMTP configurado; sin él, la web avisa y no
  rompe el resto del flujo.
