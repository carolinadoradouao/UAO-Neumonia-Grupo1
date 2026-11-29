# ADR 0002 — Informes PDF, correo SMTP e historial local

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-11-25 |
| **Decisores** | Equipo UAO Neumonía Grupo 1 |
| **Reemplaza** | Fase 3 diferida del [ADR 0001](0001-interfaz-web-con-flask.md) |
| **Documento de origen** | [`../architecture/migracion-interfaz-web.md`](../architecture/migracion-interfaz-web.md) |

## Contexto

La interfaz web ya predecía y mostraba el resultado, pero tres acciones del flujo
seguían deshabilitadas: generar/descargar el PDF, enviarlo por correo y guardar el
estudio. Además, el estado del último análisis vivía en un diccionario global
(`ULTIMO_ESTUDIO`) y los PDF se escribían en `web/reportes/`, dentro del repositorio.

Eso producía cuatro problemas:

1. **Fuga de estado**: dos peticiones simultáneas compartían el mismo diccionario.
2. **Privacidad**: los PDF incluían cédula, nombre, correo y teléfono y podían
   versionarse por accidente.
3. **Seguridad**: la cédula se usaba como nombre de archivo (path traversal) y el
   texto se pasaba a ReportLab sin escapar (inyección de marcado).
4. **Correo inexistente**: el botón estaba deshabilitado y no había configuración.

## Decisión

1. **Estado por token**: `web.store.StudyStore` guarda cada estudio en memoria con
   un token opaco, TTL de una hora y un máximo de 8 entradas. La URL del resultado
   (`/estudio/<token>`) solo expone ese token; no hay estado global compartido.
2. **PDF con ReportLab** en `web.pdf_service`. La cédula se sanea antes de formar el
   nombre (`reporte_<cedula>_<timestamp>.pdf`), todo texto se escapa con
   `html.escape` y el archivo se escribe en `instance/reportes/` (ignorado por Git).
3. **Retención configurable**: `REPORT_RETENTION_DAYS` (30 por defecto, `0` desactiva)
   elimina informes antiguos al arrancar.
4. **Correo con `smtplib`** en `web.email_service`. Configuración por entorno
   (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`,
   `SMTP_USE_TLS`, `SMTP_USE_SSL`). Si falta configuración, la interfaz muestra un
   mensaje claro; no se rompe la aplicación.
5. **Historial CSV** en `instance/historial.csv`, con escritura serializada por lock.
6. **CSRF y cabeceras**: token de sesión en todos los `POST`, `CSP`, `X-Frame-Options:
   DENY`, `nosniff`, `Referrer-Policy: no-referrer` y `Cache-Control: no-store`.
7. **Patrón PRG**: `POST /predecir` responde `303` hacia `/estudio/<token>` para evitar
   reenvíos al refrescar.

## Alternativas consideradas

| Alternativa | Motivo del rechazo |
|---|---|
| Guardar el estudio en una cookie de sesión | Los datos personales viajarían al cliente en cada petición; el tamaño y la privacidad empeoran |
| Mantener el diccionario global con un lock | Sigue mezclando estudios entre pestañas y usuarios del mismo proceso |
| `img2pdf` desde capturas/PNG | No genera un informe textual; además se retiró por no tener uso |
| Librería externa de correo | `smtplib` + `EmailMessage` cubren el caso sin dependencias nuevas |
| Escribir PDF en `web/reportes/` | Riesgo de versionar datos personales; `instance/` es el lugar estándar de Flask |
| GET para enviar el correo | Un enlace o prefetch del navegador podría disparar envíos; se exige POST + CSRF |

## Consecuencias

- Los estudios caducan: un enlace viejo devuelve `404`. Es intencional (memoria y
  privacidad); el PDF descargado o el historial siguen disponibles.
- Reiniciar el servidor invalida los tokens y la sesión CSRF (la `SECRET_KEY` es
  aleatoria si no se define). Para sesiones estables, define `SECRET_KEY`.
- El correo requiere credenciales válidas del proveedor; en Gmail/Outlook se debe usar
  un token de aplicación, no la contraseña principal.
- `instance/` debe permanecer fuera de Git; `.gitignore` ya lo excluye.
- La suite de pruebas cubre rutas, formularios, almacén, PDF, correo (SMTP simulado) e
  historial, sin cargar TensorFlow en las pruebas web.
