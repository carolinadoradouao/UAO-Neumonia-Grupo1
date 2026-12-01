"""Autenticación local y control de acceso al historial clínico.

La aplicación corre en un solo equipo, pero el historial contiene datos de
salud: por eso toda la interfaz exige una cuenta con sesión iniciada. La cuenta
inicial se crea en la base al arrancar (ver ``web.db``) y se puede cambiar la
contraseña desde ``/cuenta/contrasena``.

Las contraseñas se guardan con PBKDF2-HMAC-SHA256 y sal aleatoria. La
verificación usa comparación en tiempo constante para no filtrar información.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime

from flask import (
    Blueprint,
    Flask,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from web import audit, db

bp = Blueprint("auth", __name__)

SESSION_USER = "usuario"
SESSION_NAME = "nombre"
SESSION_ROLE = "rol"
SESSION_MUST_CHANGE = "debe_cambiar"

HASH_ALGORITHM = "pbkdf2_sha256"
HASH_ITERATIONS = 240_000
MIN_PASSWORD = 8
PUBLIC_ENDPOINTS = frozenset({"auth.ingresar", "static"})


def hash_password(password: str, salt: str | None = None) -> str:
    """Deriva una contraseña con PBKDF2 y devuelve el registro serializado.

    Args:
        password: Contraseña en texto plano.
        salt: Sal opcional (útil en pruebas). Si se omite, se genera.

    Returns:
        Cadena ``pbkdf2_sha256$iteraciones$sal$hash``.
    """
    sal = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        sal.encode("utf-8"),
        HASH_ITERATIONS,
    ).hex()
    return f"{HASH_ALGORITHM}${HASH_ITERATIONS}${sal}${digest}"


def verify_password(stored: str, password: str) -> bool:
    """Comprueba una contraseña contra el registro almacenado."""
    try:
        algoritmo, iteraciones, sal, digest = stored.split("$", 3)
        vueltas = int(iteraciones)
    except (AttributeError, ValueError):
        return False
    if algoritmo != HASH_ALGORITHM:
        return False

    calculado = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        sal.encode("utf-8"),
        vueltas,
    ).hex()
    return hmac.compare_digest(calculado, digest)


def find_operator(usuario: str) -> dict | None:
    """Busca una cuenta activa por nombre de usuario."""
    fila = (
        db.get_db()
        .execute(
            """
        SELECT id, usuario, nombre, password_hash, rol, activo, debe_cambiar
        FROM operadores
        WHERE usuario = ? AND activo = 1
        """,
            ((usuario or "").strip(),),
        )
        .fetchone()
    )
    return dict(fila) if fila else None


def authenticate(usuario: str, password: str) -> dict | None:
    """Valida credenciales y devuelve la cuenta si son correctas."""
    cuenta = find_operator(usuario)
    if cuenta is None:
        return None
    if not verify_password(cuenta["password_hash"], password):
        return None
    return cuenta


def current_operator() -> dict | None:
    """Cuenta de la sesión actual, o ``None`` si no hay sesión."""
    usuario = session.get(SESSION_USER)
    if not usuario:
        return None
    return {
        "usuario": usuario,
        "nombre": session.get(SESSION_NAME, usuario),
        "rol": session.get(SESSION_ROLE, "operador"),
        "debe_cambiar": bool(session.get(SESSION_MUST_CHANGE, False)),
    }


def operator_name() -> str:
    """Nombre del usuario que firma la acción actual."""
    cuenta = current_operator()
    if cuenta is not None:
        return cuenta["usuario"]
    return current_app.config.get("DEFAULT_OPERATOR", "operador-local")


def _login_session(cuenta: dict) -> None:
    """Vuelca la cuenta en la sesión firmada."""
    session.clear()
    session[SESSION_USER] = cuenta["usuario"]
    session[SESSION_NAME] = cuenta["nombre"]
    session[SESSION_ROLE] = cuenta["rol"]
    session[SESSION_MUST_CHANGE] = bool(cuenta["debe_cambiar"])


def _safe_next(target: str | None) -> str:
    """Evita redirecciones abiertas tras iniciar sesión."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("web.index")


def init_app(app: Flask) -> None:
    """Registra el guardián global y los helpers de plantilla."""

    app.jinja_env.globals["usuario_actual"] = current_operator

    @app.before_request
    def _exigir_sesion():
        if app.config.get("LOGIN_DISABLED"):
            return None
        if request.endpoint is None or request.endpoint in PUBLIC_ENDPOINTS:
            return None
        if current_operator() is None:
            return redirect(url_for("auth.ingresar", next=request.full_path))
        return None


@bp.route("/ingresar", methods=["GET", "POST"])
def ingresar():
    """Formulario de acceso al historial clínico."""
    destino = _safe_next(request.args.get("next") or request.form.get("next"))

    if request.method == "POST":
        usuario = (request.form.get("usuario") or "").strip()
        password = request.form.get("password") or ""
        cuenta = authenticate(usuario, password)
        if cuenta is None:
            audit.registrar(
                "acceso_fallido",
                f"Usuario {usuario or '(vacío)'}",
                usuario=usuario or "anónimo",
            )
            flash("Usuario o contraseña incorrectos.", "error")
        else:
            _login_session(cuenta)
            audit.registrar("acceso", "Inicio de sesión", usuario=cuenta["usuario"])
            if cuenta["debe_cambiar"]:
                flash(
                    "Estás usando la contraseña inicial. Cámbiala en "
                    "«Mi cuenta» para proteger el historial.",
                    "error",
                )
            return redirect(destino, code=303)

    return render_template("ingresar.html", destino=destino)


@bp.post("/salir")
def salir():
    """Cierra la sesión actual."""
    cuenta = current_operator()
    if cuenta is not None:
        audit.registrar("salida", "Cierre de sesión", usuario=cuenta["usuario"])
    session.clear()
    flash("Sesión cerrada.", "exito")
    return redirect(url_for("auth.ingresar"), code=303)


@bp.route("/cuenta/contrasena", methods=["GET", "POST"])
def cambiar_contrasena():
    """Permite cambiar la contraseña de la cuenta actual."""
    cuenta = current_operator()
    if cuenta is None:
        abort(401, description="Inicia sesión para cambiar la contraseña.")

    if request.method == "POST":
        actual = request.form.get("actual") or ""
        nueva = request.form.get("nueva") or ""
        repetida = request.form.get("repetida") or ""
        registro = find_operator(cuenta["usuario"])

        if registro is None:
            abort(401, description="La cuenta ya no está activa.")
        if not verify_password(registro["password_hash"], actual):
            flash("La contraseña actual no coincide.", "error")
        elif len(nueva) < MIN_PASSWORD:
            flash(
                f"La nueva contraseña debe tener al menos {MIN_PASSWORD} caracteres.",
                "error",
            )
        elif nueva != repetida:
            flash("La confirmación no coincide con la nueva contraseña.", "error")
        else:
            connection = db.get_db()
            connection.execute(
                """
                UPDATE operadores
                SET password_hash = ?, debe_cambiar = 0
                WHERE usuario = ?
                """,
                (hash_password(nueva), cuenta["usuario"]),
            )
            connection.commit()
            session[SESSION_MUST_CHANGE] = False
            audit.registrar("cambio_contrasena", "Contraseña actualizada")
            flash("Contraseña actualizada.", "exito")
            return redirect(url_for("web.dashboard"), code=303)

    return render_template("cuenta_contrasena.html", cuenta=cuenta)


def ahora() -> datetime:
    """Devuelve la fecha actual (aislada para pruebas)."""
    return datetime.now()
