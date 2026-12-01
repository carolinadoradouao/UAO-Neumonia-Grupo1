#!/usr/bin/env python
"""Punto de entrada de la interfaz web de detección de neumonía.

Sirve la aplicación en el navegador local (``127.0.0.1`` por defecto). Ancla el
directorio de trabajo a la raíz del repositorio porque ``src.load_model``
resuelve ``model/conv_MLP_84.h5`` de forma relativa.
"""

from __future__ import annotations

import os
from pathlib import Path

from web import create_app
from web.config import MODEL_RELATIVE_PATH, load_env_file

REPO_ROOT = Path(__file__).resolve().parent


def main() -> int:
    """Valida el modelo, arranca el servidor y devuelve el código de salida."""
    os.chdir(REPO_ROOT)
    load_env_file()

    if not MODEL_RELATIVE_PATH.is_file():
        print(
            "No se encontró el modelo entrenado: "
            f"{MODEL_RELATIVE_PATH}. Colócalo antes de arrancar la interfaz."
        )
        return 1

    app = create_app()
    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        use_reloader=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
