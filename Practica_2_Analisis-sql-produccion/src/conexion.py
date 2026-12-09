"""
conexion.py
Crea el "engine" de SQLAlchemy leyendo las credenciales desde el archivo .env.
Lo usan cargar_datos.py y exportar_resultados.py para no repetir código.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

# Carpeta raíz del proyecto (un nivel arriba de src/)
RAIZ_PROYECTO = Path(__file__).resolve().parent.parent

# Carga las variables de .env (si no existe, se usan las del sistema)
load_dotenv(RAIZ_PROYECTO / ".env")


def obtener_engine() -> Engine:
    """Devuelve un engine conectado a PostgreSQL con las credenciales del .env."""
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise RuntimeError(
            "Falta POSTGRES_PASSWORD. Copia .env.example como .env y completa las credenciales."
        )

    # URL.create escapa caracteres especiales de la contraseña (@, :, /...)
    url = URL.create(
        drivername="postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "analista"),
        password=password,
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        database=os.getenv("POSTGRES_DB", "planta_camaron"),
    )
    return create_engine(url)
