"""Configuración de la interfaz web, derivada de variables de entorno.

Los valores por defecto están pensados para uso local: escucha solo en
``127.0.0.1``, limita el tamaño de las subidas y guarda los artefactos
generados (PDF e historial) dentro de ``instance/``, que no se versiona.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
DEFAULT_MAX_UPLOAD_MB = 20
DEFAULT_STUDY_TTL_SECONDS = 3600
DEFAULT_MAX_STUDIES = 8
DEFAULT_REPORT_RETENTION_DAYS = 30

#: Raíz del repositorio, calculada desde este archivo y no desde el CWD.
REPO_ROOT = Path(__file__).resolve().parent.parent

#: Ruta del modelo entrenado, relativa a la raíz del repositorio.
MODEL_RELATIVE_PATH = Path("model") / "conv_MLP_84.h5"

#: Archivo de variables locales (ignorado por Git).
DEFAULT_ENV_FILE = REPO_ROOT / ".env"

#: Artefactos generados: fuera de Git, dentro de ``instance/``.
DEFAULT_INSTANCE_DIR = REPO_ROOT / "instance"
DEFAULT_REPORTS_DIR = DEFAULT_INSTANCE_DIR / "reportes"
DEFAULT_HISTORIAL_PATH = DEFAULT_INSTANCE_DIR / "historial.csv"
DEFAULT_DATABASE_PATH = DEFAULT_INSTANCE_DIR / "clinica.db"
DEFAULT_EVIDENCE_DIR = DEFAULT_INSTANCE_DIR / "evidencias"

#: Historial clínico paginado.
DEFAULT_PAGE_SIZE = 10

#: Cuenta inicial del historial clínico. Cámbiala con ``ADMIN_PASSWORD``.
DEFAULT_ADMIN_USER = "admin"
DEFAULT_ADMIN_NAME = "Administrador clínico"
DEFAULT_ADMIN_PASSWORD = "admin123"

_TRUE_VALUES = frozenset({"1", "true", "yes", "si", "sí", "on"})
_FALSE_VALUES = frozenset({"0", "false", "no", "off"})


def _read_int(env, key: str, default: int, minimum: int, maximum: int) -> int:
    """Lee un entero del entorno y valida su rango."""
    raw = env.get(key)
    if raw is None or str(raw).strip() == "":
        return default

    try:
        value = int(str(raw).strip())
    except ValueError as error:
        raise ValueError(f"{key} debe ser un número entero, no {raw!r}.") from error

    if not minimum <= value <= maximum:
        raise ValueError(f"{key} debe estar entre {minimum} y {maximum}, no {value}.")
    return value


def _read_bool(env, key: str, default: bool) -> bool:
    """Lee un booleano tolerante del entorno."""
    raw = env.get(key)
    if raw is None or str(raw).strip() == "":
        return default

    value = str(raw).strip().lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ValueError(f"{key} debe ser un booleano (true/false), no {raw!r}.")


def _read_path(env, key: str, default: Path) -> Path:
    """Lee una ruta del entorno y la resuelve contra la raíz del repo."""
    raw = env.get(key)
    if raw is None or str(raw).strip() == "":
        return default

    path = Path(str(raw).strip()).expanduser()
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def load_env_file(path: Path | None = None, environ=None) -> dict[str, str]:
    """Carga un archivo ``.env`` sin sobrescribir variables ya definidas.

    Reconoce ``CLAVE=valor``, comentarios con ``#`` en su propia línea, el
    prefijo opcional ``export`` y valores entre comillas simples o dobles. No
    expande variables ni recorta comentarios al final de la línea para no
    corromper contraseñas que contengan ``#``.

    Args:
        path: Ruta del archivo. Por defecto, ``.env`` en la raíz del repo.
        environ: Mapa de variables donde se vuelcan los valores. Por defecto,
            ``os.environ``.

    Returns:
        Solo las variables añadidas, útil para diagnóstico y pruebas.
    """
    env = os.environ if environ is None else environ
    archivo = path or DEFAULT_ENV_FILE
    if not archivo.is_file():
        return {}

    cargadas: dict[str, str] = {}
    texto = archivo.read_text(encoding="utf-8-sig")
    for linea in texto.splitlines():
        contenido = linea.strip()
        if not contenido or contenido.startswith("#"):
            continue
        if contenido.startswith("export "):
            contenido = contenido[len("export ") :].lstrip()

        clave, separador, valor = contenido.partition("=")
        if not separador:
            continue
        clave = clave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if not clave or " " in clave or clave in env:
            continue

        env[clave] = valor
        cargadas[clave] = valor
    return cargadas


def load_config(environ=None) -> dict:
    """Construye la configuración de Flask a partir del entorno.

    Args:
        environ: Mapa de variables de entorno. Si se omite, se usa
            ``os.environ``.

    Returns:
        Diccionario con las claves que consume Flask (``HOST``, ``PORT`` y
        ``MAX_CONTENT_LENGTH``, entre otras).

    Raises:
        ValueError: Si ``PORT``, ``MAX_UPLOAD_MB`` o los límites de estudios
            no son enteros válidos, o si un booleano no se reconoce.
    """
    env = os.environ if environ is None else environ

    port = _read_int(env, "PORT", DEFAULT_PORT, 1, 65535)
    max_upload_mb = _read_int(env, "MAX_UPLOAD_MB", DEFAULT_MAX_UPLOAD_MB, 1, 200)
    study_ttl = _read_int(
        env, "STUDY_TTL_SECONDS", DEFAULT_STUDY_TTL_SECONDS, 60, 86_400
    )
    max_studies = _read_int(env, "MAX_STUDIES", DEFAULT_MAX_STUDIES, 1, 100)
    retention = _read_int(
        env, "REPORT_RETENTION_DAYS", DEFAULT_REPORT_RETENTION_DAYS, 0, 3650
    )

    return {
        "HOST": env.get("HOST", DEFAULT_HOST),
        "PORT": port,
        "MAX_UPLOAD_MB": max_upload_mb,
        "MAX_CONTENT_LENGTH": max_upload_mb * 1024 * 1024,
        "SECRET_KEY": env.get("SECRET_KEY") or secrets.token_hex(32),
        "REPORTS_DIR": _read_path(env, "REPORTS_DIR", DEFAULT_REPORTS_DIR),
        "HISTORIAL_PATH": _read_path(env, "HISTORIAL_PATH", DEFAULT_HISTORIAL_PATH),
        "DATABASE_PATH": _read_path(env, "DATABASE_PATH", DEFAULT_DATABASE_PATH),
        "EVIDENCE_DIR": _read_path(env, "EVIDENCE_DIR", DEFAULT_EVIDENCE_DIR),
        "PAGE_SIZE": _read_int(env, "PAGE_SIZE", DEFAULT_PAGE_SIZE, 5, 100),
        "ADMIN_USER": (env.get("ADMIN_USER") or DEFAULT_ADMIN_USER).strip(),
        "ADMIN_NAME": (env.get("ADMIN_NAME") or DEFAULT_ADMIN_NAME).strip(),
        "ADMIN_PASSWORD": env.get("ADMIN_PASSWORD") or DEFAULT_ADMIN_PASSWORD,
        "LOGIN_DISABLED": _read_bool(env, "LOGIN_DISABLED", False),
        "DEFAULT_OPERATOR": "operador-local",
        "STUDY_TTL_SECONDS": study_ttl,
        "MAX_STUDIES": max_studies,
        "REPORT_RETENTION_DAYS": retention,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": _read_bool(env, "SESSION_COOKIE_SECURE", False),
    }
