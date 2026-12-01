"""Conexión y esquema de la base clínica SQLite.

El historial clínico vive en ``instance/clinica.db`` (configurable con
``DATABASE_PATH``). Se usa ``sqlite3`` de la biblioteca estándar para no añadir
un servidor de base de datos a una aplicación que corre en un solo equipo.

El esquema guarda tres tablas:

* ``analisis`` — un registro por radiografía procesada, con la ruta relativa de
  las imágenes dentro de ``EVIDENCE_DIR``.
* ``operadores`` — cuentas que pueden consultar el historial y firmar análisis.
* ``auditoria`` — traza de accesos y acciones sensibles (borrar, exportar,
  enviar correo).

Las rutas de las imágenes nunca se construyen con datos del usuario: siempre se
resuelven contra ``EVIDENCE_DIR`` y solo se sirven si la fila existe.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import Flask, current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS operadores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL DEFAULT 'operador',
    activo INTEGER NOT NULL DEFAULT 1,
    debe_cambiar INTEGER NOT NULL DEFAULT 0,
    creado_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analisis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    nombre TEXT NOT NULL,
    cedula TEXT NOT NULL,
    edad INTEGER NOT NULL,
    sexo TEXT NOT NULL,
    correo TEXT NOT NULL DEFAULT '',
    correo_medico TEXT NOT NULL DEFAULT '',
    telefono TEXT NOT NULL DEFAULT '',
    medico TEXT NOT NULL DEFAULT '',
    observaciones TEXT NOT NULL DEFAULT '',
    resultado TEXT NOT NULL,
    probabilidad REAL NOT NULL,
    ruta_original TEXT NOT NULL,
    ruta_heatmap TEXT NOT NULL,
    ruta_anotada TEXT NOT NULL DEFAULT '',
    usuario TEXT NOT NULL,
    enviado_en TEXT,
    creado_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    usuario TEXT NOT NULL,
    accion TEXT NOT NULL,
    detalle TEXT NOT NULL DEFAULT '',
    ip TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_analisis_cedula ON analisis(cedula);
CREATE INDEX IF NOT EXISTS idx_analisis_fecha ON analisis(fecha);
CREATE INDEX IF NOT EXISTS idx_analisis_nombre ON analisis(nombre);
CREATE INDEX IF NOT EXISTS idx_analisis_resultado ON analisis(resultado);
CREATE INDEX IF NOT EXISTS idx_auditoria_fecha ON auditoria(fecha);
"""


def connect(path: Path) -> sqlite3.Connection:
    """Abre una conexión SQLite configurada para la aplicación.

    Args:
        path: Archivo de base de datos.

    Returns:
        Conexión con filas tipo diccionario y claves foráneas activas.
    """
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def get_db() -> sqlite3.Connection:
    """Devuelve la conexión de la petición actual, creándola si hace falta."""
    if "db" not in g:
        ruta = Path(current_app.config["DATABASE_PATH"])
        ruta.parent.mkdir(parents=True, exist_ok=True)
        g.db = connect(ruta)
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    """Cierra la conexión al terminar la petición."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_app(app: Flask) -> None:
    """Registra el cierre de la conexión en el ciclo de vida de Flask."""
    app.teardown_appcontext(close_db)


def init_database(app: Flask) -> Path:
    """Crea el archivo, el esquema y la cuenta inicial si no existen.

    Args:
        app: Aplicación ya configurada.

    Returns:
        Ruta del archivo de base de datos.
    """
    ruta = Path(app.config["DATABASE_PATH"])
    ruta.parent.mkdir(parents=True, exist_ok=True)

    connection = connect(ruta)
    try:
        connection.executescript(SCHEMA)
        connection.commit()
        _seed_admin(app, connection)
    finally:
        connection.close()
    return ruta


def _seed_admin(app: Flask, connection: sqlite3.Connection) -> None:
    """Crea el administrador inicial cuando la tabla está vacía."""
    total = connection.execute("SELECT COUNT(*) FROM operadores").fetchone()[0]
    if total:
        return

    from datetime import datetime

    from web.auth import hash_password
    from web.config import DEFAULT_ADMIN_PASSWORD

    password = app.config["ADMIN_PASSWORD"]
    connection.execute(
        """
        INSERT INTO operadores
            (usuario, nombre, password_hash, rol, activo, debe_cambiar, creado_en)
        VALUES (?, ?, ?, 'admin', 1, ?, ?)
        """,
        (
            app.config["ADMIN_USER"],
            app.config["ADMIN_NAME"],
            hash_password(password),
            1 if password == DEFAULT_ADMIN_PASSWORD else 0,
            datetime.now().isoformat(timespec="seconds"),
        ),
    )
    connection.commit()
