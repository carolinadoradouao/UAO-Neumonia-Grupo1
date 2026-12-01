"""Historial clínico: persistencia, búsquedas y estadísticas.

La base SQLite guarda una fila por análisis y las imágenes se escriben en
``EVIDENCE_DIR`` (por defecto ``instance/evidencias``). Este módulo es la única
puerta de entrada a esas tablas: las rutas y las plantillas no escriben SQL.

Convenciones:

* ``fecha`` se guarda como ISO 8601 local (``2026-11-30T14:05:00``).
* Un estudio es positivo cuando la clase del modelo no es ``normal``.
* Las rutas de imagen son relativas a ``EVIDENCE_DIR`` y nunca provienen del
  usuario.
"""

from __future__ import annotations

import shutil
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import current_app

from web import db
from web.diagnostico import build_diagnosis, condition_name
from web.store import Study

ORDER_OPTIONS = {
    "fecha_desc": "fecha DESC, id DESC",
    "fecha_asc": "fecha ASC, id ASC",
    "nombre_asc": "nombre COLLATE NOCASE ASC, id DESC",
    "nombre_desc": "nombre COLLATE NOCASE DESC, id DESC",
    "probabilidad_desc": "probabilidad DESC, id DESC",
    "probabilidad_asc": "probabilidad ASC, id DESC",
}
DEFAULT_ORDER = "fecha_desc"
RESULT_FILTERS = {
    "todos": "",
    "positivos": "resultado <> 'normal'",
    "negativos": "resultado = 'normal'",
}
POSITIVE_LABEL = "normal"
MAX_PAGE_SIZE = 100

# Órdenes estables para las series del dashboard: aunque la base no tenga
# filas de una categoría, la gráfica conserva el mismo eje y el mismo color.
SEX_LABELS = ("Femenino", "Masculino", "Otro")
AGE_BANDS = (
    ("0-17 años", 0, 18),
    ("18-39 años", 18, 40),
    ("40-59 años", 40, 60),
    ("60 años o más", 60, 200),
)
CONFIDENCE_BANDS = (
    ("< 60 %", 0, 60),
    ("60-79 %", 60, 80),
    ("80-89 %", 80, 90),
    ("90 % o más", 90, 101),
)


@dataclass(frozen=True)
class Analysis:
    """Un análisis clínico persistido.

    Attributes:
        id: Clave primaria.
        fecha: Momento del análisis.
        nombre: Nombre completo del paciente.
        cedula: Documento de identidad.
        edad: Edad en años.
        sexo: Sexo registrado.
        correo: Correo del paciente.
        correo_medico: Correo del médico tratante.
        telefono: Teléfono de contacto.
        medico: Nombre del médico tratante.
        observaciones: Notas clínicas.
        resultado: Clase cruda del modelo (``normal``, ``bacteriana``...).
        probabilidad: Probabilidad de la clase, en porcentaje.
        ruta_original: Imagen original, relativa a ``EVIDENCE_DIR``.
        ruta_heatmap: Mapa de calor, relativa a ``EVIDENCE_DIR``.
        ruta_anotada: Imagen con regiones señaladas, si existe.
        usuario: Cuenta que realizó el análisis.
        enviado_en: Último envío por correo, si hubo.
        creado_en: Marca de inserción en la base.
    """

    id: int
    fecha: datetime
    nombre: str
    cedula: str
    edad: int
    sexo: str
    correo: str
    correo_medico: str
    telefono: str
    medico: str
    observaciones: str
    resultado: str
    probabilidad: float
    ruta_original: str
    ruta_heatmap: str
    ruta_anotada: str
    usuario: str
    enviado_en: str
    creado_en: str

    @property
    def positivo(self) -> bool:
        """Indica si el modelo detectó neumonía."""
        return self.resultado.strip().lower() != POSITIVE_LABEL

    @property
    def condicion(self) -> str:
        """Nombre legible de la clase detectada."""
        return condition_name(self.resultado)

    @property
    def diagnostico(self):
        """Lectura clínica completa reutilizada por PDF y correo."""
        return build_diagnosis(self.resultado, self.probabilidad)

    @property
    def fecha_texto(self) -> str:
        """Fecha corta para tablas y PDF."""
        return self.fecha.strftime("%d/%m/%Y %H:%M")

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Analysis:
        """Convierte una fila de ``analisis`` en el objeto de dominio."""
        return cls(
            id=row["id"],
            fecha=datetime.fromisoformat(row["fecha"]),
            nombre=row["nombre"],
            cedula=row["cedula"],
            edad=row["edad"],
            sexo=row["sexo"],
            correo=row["correo"],
            correo_medico=row["correo_medico"],
            telefono=row["telefono"],
            medico=row["medico"],
            observaciones=row["observaciones"],
            resultado=row["resultado"],
            probabilidad=float(row["probabilidad"]),
            ruta_original=row["ruta_original"],
            ruta_heatmap=row["ruta_heatmap"],
            ruta_anotada=row["ruta_anotada"],
            usuario=row["usuario"],
            enviado_en=row["enviado_en"] or "",
            creado_en=row["creado_en"],
        )


@dataclass(frozen=True)
class Page:
    """Resultado paginado de una búsqueda."""

    items: tuple[Analysis, ...]
    total: int
    page: int
    per_page: int

    @property
    def pages(self) -> int:
        """Número total de páginas (mínimo una)."""
        return max(1, -(-self.total // self.per_page))

    @property
    def has_previous(self) -> bool:
        """Hay una página anterior."""
        return self.page > 1

    @property
    def has_next(self) -> bool:
        """Hay una página siguiente."""
        return self.page < self.pages


def _now() -> datetime:
    """Fecha actual aislada para pruebas."""
    return datetime.now()


def _escaped_like(value: str) -> str:
    """Escapa comodines de ``LIKE`` para buscar texto literal."""
    limpio = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{limpio}%"


def _where(
    q: str = "",
    cedula: str = "",
    desde: str = "",
    hasta: str = "",
    resultado: str = "",
) -> tuple[str, list[str]]:
    """Construye el ``WHERE`` de la búsqueda con parámetros seguros."""
    condiciones: list[str] = []
    parametros: list[str] = []

    if q.strip():
        condiciones.append("nombre LIKE ? ESCAPE '\\'")
        parametros.append(_escaped_like(q.strip()))
    if cedula.strip():
        condiciones.append("cedula LIKE ? ESCAPE '\\'")
        parametros.append(_escaped_like(cedula.strip()))
    if desde.strip():
        condiciones.append("substr(fecha, 1, 10) >= ?")
        parametros.append(desde.strip())
    if hasta.strip():
        condiciones.append("substr(fecha, 1, 10) <= ?")
        parametros.append(hasta.strip())

    filtro = RESULT_FILTERS.get(resultado, "")
    if filtro:
        condiciones.append(filtro)

    if not condiciones:
        return "", parametros
    return " WHERE " + " AND ".join(condiciones), parametros


def save_analysis(
    study: Study,
    usuario: str,
    evidence_dir: Path | None = None,
) -> int:
    """Persiste un análisis y sus imágenes.

    Args:
        study: Estudio recién predicho.
        usuario: Cuenta que firma el análisis.
        evidence_dir: Directorio de evidencias. Si se omite, se toma de la
            configuración de la aplicación.

    Returns:
        Identificador del análisis guardado.
    """
    base = Path(evidence_dir or current_app.config["EVIDENCE_DIR"])
    base.mkdir(parents=True, exist_ok=True)
    carpeta = base / uuid.uuid4().hex
    carpeta.mkdir(parents=True, exist_ok=True)

    original = _write_png(carpeta / "original.png", study.original_png)
    heatmap = _write_png(carpeta / "heatmap.png", study.heatmap_png)
    anotada = _write_png(carpeta / "anotada.png", study.annotated_png)

    fecha = study.created_at or _now()
    connection = db.get_db()
    try:
        cursor = connection.execute(
            """
            INSERT INTO analisis (
                fecha, nombre, cedula, edad, sexo, correo, correo_medico,
                telefono, medico, observaciones, resultado, probabilidad,
                ruta_original, ruta_heatmap, ruta_anotada, usuario, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fecha.isoformat(timespec="seconds"),
                study.nombre,
                study.cedula,
                study.edad,
                study.sexo,
                study.correo,
                study.correo_medico,
                study.telefono,
                study.medico,
                study.observaciones,
                study.label,
                float(study.probability),
                original,
                heatmap,
                anotada,
                usuario,
                _now().isoformat(timespec="seconds"),
            ),
        )
        connection.commit()
    except sqlite3.Error:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise
    return int(cursor.lastrowid)


def _write_png(destino: Path, contenido: bytes) -> str:
    """Escribe un PNG si hay contenido y devuelve su ruta relativa."""
    if not contenido:
        return ""
    destino.write_bytes(contenido)
    return f"{destino.parent.name}/{destino.name}"


def get_analysis(analysis_id: int) -> Analysis | None:
    """Recupera un análisis por identificador."""
    fila = (
        db.get_db()
        .execute(
            "SELECT * FROM analisis WHERE id = ?",
            (int(analysis_id),),
        )
        .fetchone()
    )
    return Analysis.from_row(fila) if fila else None


def list_analyses(
    page: int = 1,
    per_page: int = 10,
    q: str = "",
    cedula: str = "",
    desde: str = "",
    hasta: str = "",
    resultado: str = "todos",
    orden: str = DEFAULT_ORDER,
) -> Page:
    """Devuelve una página de análisis filtrada y ordenada."""
    where, params = _where(q, cedula, desde, hasta, resultado)
    order = ORDER_OPTIONS.get(orden, ORDER_OPTIONS[DEFAULT_ORDER])
    tamano = max(1, min(int(per_page), MAX_PAGE_SIZE))

    connection = db.get_db()
    total = connection.execute(
        f"SELECT COUNT(*) FROM analisis{where}",
        params,
    ).fetchone()[0]
    paginas = max(1, -(-total // tamano))
    actual = max(1, min(int(page), paginas))

    filas = connection.execute(
        f"SELECT * FROM analisis{where} ORDER BY {order} LIMIT ? OFFSET ?",
        [*params, tamano, (actual - 1) * tamano],
    ).fetchall()

    return Page(
        items=tuple(Analysis.from_row(fila) for fila in filas),
        total=total,
        page=actual,
        per_page=tamano,
    )


def all_analyses(
    q: str = "",
    cedula: str = "",
    desde: str = "",
    hasta: str = "",
    resultado: str = "todos",
    orden: str = DEFAULT_ORDER,
) -> list[Analysis]:
    """Devuelve todos los análisis que cumplen los filtros (para exportar)."""
    where, params = _where(q, cedula, desde, hasta, resultado)
    order = ORDER_OPTIONS.get(orden, ORDER_OPTIONS[DEFAULT_ORDER])
    filas = (
        db.get_db()
        .execute(
            f"SELECT * FROM analisis{where} ORDER BY {order}",
            params,
        )
        .fetchall()
    )
    return [Analysis.from_row(fila) for fila in filas]


def delete_analysis(analysis_id: int) -> bool:
    """Elimina un análisis y su carpeta de evidencias."""
    analisis = get_analysis(analysis_id)
    if analisis is None:
        return False

    connection = db.get_db()
    connection.execute("DELETE FROM analisis WHERE id = ?", (int(analysis_id),))
    connection.commit()
    _remove_evidence(analisis)
    return True


def _remove_evidence(analisis: Analysis) -> None:
    """Borra la carpeta de imágenes asociada, siempre dentro de la base."""
    if not analisis.ruta_original:
        return
    base = Path(current_app.config["EVIDENCE_DIR"]).resolve()
    carpeta = (base / analisis.ruta_original).parent.resolve()
    if base not in carpeta.parents:
        return
    shutil.rmtree(carpeta, ignore_errors=True)


def evidence_path(analisis: Analysis, tipo: str) -> Path | None:
    """Resuelve la imagen solicitada sin aceptar rutas arbitrarias.

    Args:
        analisis: Análisis cuya evidencia se quiere servir.
        tipo: ``original``, ``heatmap`` o ``anotada``.

    Returns:
        Ruta absoluta si el archivo existe dentro de ``EVIDENCE_DIR``.
    """
    relativa = {
        "original": analisis.ruta_original,
        "heatmap": analisis.ruta_heatmap,
        "anotada": analisis.ruta_anotada,
    }.get(tipo)
    if not relativa:
        return None

    base = Path(current_app.config["EVIDENCE_DIR"]).resolve()
    candidata = (base / relativa).resolve()
    if base != candidata.parent and base not in candidata.parents:
        return None
    return candidata if candidata.is_file() else None


def mark_sent(analysis_id: int) -> None:
    """Registra la fecha del último envío por correo."""
    connection = db.get_db()
    connection.execute(
        "UPDATE analisis SET enviado_en = ? WHERE id = ?",
        (_now().isoformat(timespec="seconds"), int(analysis_id)),
    )
    connection.commit()


def _series_por_sexo(connection: sqlite3.Connection) -> list[dict]:
    """Cuenta análisis y positivos por sexo en un orden estable.

    Args:
        connection: Conexión SQLite de la petición.

    Returns:
        Una fila por sexo conocido (y por cualquier valor inesperado) con
        ``sexo``, ``total`` y ``positivos``.
    """
    acumulado = {
        fila["sexo"]: (int(fila["total"]), int(fila["positivos"] or 0))
        for fila in connection.execute(
            """
            SELECT sexo,
                   COUNT(*) AS total,
                   SUM(CASE WHEN resultado <> 'normal' THEN 1 ELSE 0 END)
                       AS positivos
            FROM analisis
            GROUP BY sexo
            """
        ).fetchall()
    }
    orden = list(SEX_LABELS)
    orden.extend(sorted(clave for clave in acumulado if clave not in SEX_LABELS))
    return [
        {
            "sexo": sexo,
            "total": acumulado.get(sexo, (0, 0))[0],
            "positivos": acumulado.get(sexo, (0, 0))[1],
        }
        for sexo in orden
    ]


def _series_por_edad(connection: sqlite3.Connection) -> list[dict]:
    """Agrupa los análisis en los rangos de edad del tablero.

    Args:
        connection: Conexión SQLite de la petición.

    Returns:
        Una fila por rango, siempre presente, con ``grupo``, ``total`` y
        ``positivos``.
    """
    acumulado = {
        fila["grupo"]: (int(fila["total"]), int(fila["positivos"] or 0))
        for fila in connection.execute(
            """
            SELECT CASE
                       WHEN edad < 18 THEN '0-17 años'
                       WHEN edad < 40 THEN '18-39 años'
                       WHEN edad < 60 THEN '40-59 años'
                       ELSE '60 años o más'
                   END AS grupo,
                   COUNT(*) AS total,
                   SUM(CASE WHEN resultado <> 'normal' THEN 1 ELSE 0 END)
                       AS positivos
            FROM analisis
            GROUP BY grupo
            """
        ).fetchall()
    }
    return [
        {
            "grupo": etiqueta,
            "total": acumulado.get(etiqueta, (0, 0))[0],
            "positivos": acumulado.get(etiqueta, (0, 0))[1],
        }
        for etiqueta, _, _ in AGE_BANDS
    ]


def _series_confianza_positivos(
    connection: sqlite3.Connection,
) -> list[dict]:
    """Distribuye los casos positivos por confianza del modelo.

    La probabilidad guardada es la confianza en la clase predicha, no la
    probabilidad clínica de enfermedad. La serie ayuda a separar los
    hallazgos rotundos de los dudosos.

    Args:
        connection: Conexión SQLite de la petición.

    Returns:
        Una fila por banda de confianza, siempre presente, con ``banda`` y
        ``total``.
    """
    acumulado = {
        fila["banda"]: int(fila["total"])
        for fila in connection.execute(
            """
            SELECT CASE
                       WHEN probabilidad < 60 THEN '< 60 %'
                       WHEN probabilidad < 80 THEN '60-79 %'
                       WHEN probabilidad < 90 THEN '80-89 %'
                       ELSE '90 % o más'
                   END AS banda,
                   COUNT(*) AS total
            FROM analisis
            WHERE resultado <> 'normal'
            GROUP BY banda
            """
        ).fetchall()
    }
    return [
        {"banda": etiqueta, "total": acumulado.get(etiqueta, 0)}
        for etiqueta, _, _ in CONFIDENCE_BANDS
    ]


def statistics() -> dict:
    """Calcula los indicadores del tablero y las series temporales.

    Returns:
        Diccionario con totales, porcentaje de neumonía, series diarias y
        mensuales (rellenas con ceros), conteo por clase y los perfiles de
        edad, sexo y confianza de los casos positivos.
    """
    connection = db.get_db()
    fila = connection.execute(
        """
        SELECT COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN resultado <> 'normal' THEN 1 ELSE 0 END), 0)
                   AS positivos
        FROM analisis
        """
    ).fetchone()

    total = int(fila["total"])
    positivos = int(fila["positivos"])
    negativos = total - positivos
    porcentaje = (positivos / total * 100) if total else 0.0

    por_clase = {
        fila["resultado"]: int(fila["total"])
        for fila in connection.execute(
            "SELECT resultado, COUNT(*) AS total FROM analisis GROUP BY resultado"
        ).fetchall()
    }

    hoy = _now().date()
    dias = [
        {
            "fecha": (hoy - timedelta(days=indice)).isoformat(),
            "total": 0,
            "positivos": 0,
        }
        for indice in range(13, -1, -1)
    ]
    indices = {item["fecha"]: item for item in dias}
    for fila in connection.execute(
        """
        SELECT substr(fecha, 1, 10) AS dia,
               COUNT(*) AS total,
               SUM(CASE WHEN resultado <> 'normal' THEN 1 ELSE 0 END) AS positivos
        FROM analisis
        WHERE substr(fecha, 1, 10) >= ?
        GROUP BY dia
        """,
        ((hoy - timedelta(days=13)).isoformat(),),
    ).fetchall():
        if fila["dia"] in indices:
            indices[fila["dia"]]["total"] = int(fila["total"])
            indices[fila["dia"]]["positivos"] = int(fila["positivos"] or 0)

    meses = _last_months(hoy, 12)
    indices_mes = {item["mes"]: item for item in meses}
    for fila in connection.execute(
        """
        SELECT substr(fecha, 1, 7) AS mes,
               COUNT(*) AS total,
               SUM(CASE WHEN resultado <> 'normal' THEN 1 ELSE 0 END) AS positivos
        FROM analisis
        WHERE substr(fecha, 1, 7) >= ?
        GROUP BY mes
        """,
        (meses[0]["mes"],),
    ).fetchall():
        if fila["mes"] in indices_mes:
            indices_mes[fila["mes"]]["total"] = int(fila["total"])
            indices_mes[fila["mes"]]["positivos"] = int(fila["positivos"] or 0)

    return {
        "total": total,
        "positivos": positivos,
        "negativos": negativos,
        "porcentaje": round(porcentaje, 2),
        "por_clase": por_clase,
        "por_dia": dias,
        "por_mes": meses,
        "por_sexo": _series_por_sexo(connection),
        "por_edad": _series_por_edad(connection),
        "confianza_positivos": _series_confianza_positivos(connection),
        "ultimos": list_analyses(page=1, per_page=5).items,
    }


def _last_months(hoy: date, cantidad: int) -> list[dict]:
    """Genera los últimos ``cantidad`` meses con contadores en cero."""
    meses: list[dict] = []
    anio, mes = hoy.year, hoy.month
    for _ in range(cantidad):
        meses.append({"mes": f"{anio:04d}-{mes:02d}", "total": 0, "positivos": 0})
        mes -= 1
        if mes == 0:
            mes = 12
            anio -= 1
    return list(reversed(meses))


def summary_for(analisis: list[Analysis]) -> dict:
    """Resume una lista ya filtrada con la misma forma que ``statistics``.

    Args:
        analisis: Filas que se van a exportar.

    Returns:
        Totales, porcentaje y serie mensual de doce meses.
    """
    total = len(analisis)
    positivos = sum(1 for item in analisis if item.positivo)
    hoy = _now().date()
    dias = [
        {
            "fecha": (hoy - timedelta(days=indice)).isoformat(),
            "total": 0,
            "positivos": 0,
        }
        for indice in range(13, -1, -1)
    ]
    indices_dia = {item["fecha"]: item for item in dias}
    meses = _last_months(hoy, 12)
    indices = {item["mes"]: item for item in meses}
    for item in analisis:
        clave_mes = item.fecha.strftime("%Y-%m")
        if clave_mes in indices:
            indices[clave_mes]["total"] += 1
            if item.positivo:
                indices[clave_mes]["positivos"] += 1
        clave_dia = item.fecha.strftime("%Y-%m-%d")
        if clave_dia in indices_dia:
            indices_dia[clave_dia]["total"] += 1
            if item.positivo:
                indices_dia[clave_dia]["positivos"] += 1

    return {
        "total": total,
        "positivos": positivos,
        "negativos": total - positivos,
        "porcentaje": round(positivos / total * 100, 2) if total else 0.0,
        "por_mes": meses,
        "por_dia": dias,
    }
