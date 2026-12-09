"""
cargar.py
Obtiene los datos de lotes desde la mejor fuente disponible:

  1. PostgreSQL (vista v_lotes del proyecto 2), si existe un archivo .env
     con POSTGRES_PASSWORD y la base responde.
  2. Si no, el Excel del proyecto 1 (datos/reporte_calidad_datos.xlsx,
     hoja "datos_limpios").

Las dos fuentes se devuelven con las mismas columnas, así el resto del
análisis no necesita saber de dónde vinieron los datos.
"""

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_EXCEL = RAIZ / "datos" / "reporte_calidad_datos.xlsx"

COLUMNAS = [
    "lote_id", "fecha", "turno", "linea", "proceso", "talla",
    "peso_recibido_kg", "peso_procesado_kg", "merma_kg",
    "causa_merma", "operador_id", "porcentaje_merma",
]


def _desde_postgres() -> pd.DataFrame | None:
    """Lee v_lotes desde PostgreSQL. Devuelve None si no hay credenciales o conexión."""
    load_dotenv(RAIZ / ".env")
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        return None

    # Importación aquí: si no se usa PostgreSQL, no hace falta tener el driver
    from sqlalchemy import URL, create_engine, text

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "analista"),
        password=password,
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        database=os.getenv("POSTGRES_DB", "planta_camaron"),
    )
    consulta = text("""
        SELECT lote_id, fecha, turno, linea, proceso, talla,
               peso_recibido_kg, peso_procesado_kg, merma_kg,
               causa_merma, operador AS operador_id, pct_merma AS porcentaje_merma
        FROM v_lotes
    """)
    try:
        engine = create_engine(url, connect_args={"connect_timeout": 3})
        with engine.connect() as conexion:
            df = pd.read_sql(consulta, conexion)
    except Exception as error:
        print(f"  No se pudo leer PostgreSQL ({error.__class__.__name__}); se usa el Excel.")
        return None
    return df


def _desde_excel() -> pd.DataFrame:
    """Lee la hoja datos_limpios del reporte del proyecto 1."""
    if not ARCHIVO_EXCEL.exists():
        raise FileNotFoundError(
            f"No existe {ARCHIVO_EXCEL}. Copia ahí el reporte del proyecto 1."
        )
    return pd.read_excel(ARCHIVO_EXCEL, sheet_name="datos_limpios")


def cargar_datos() -> tuple[pd.DataFrame, str]:
    """
    Devuelve (datos, fuente). Los datos quedan ordenados por fecha y lote,
    con tipos numéricos correctos y el % de merma recalculado desde los pesos.
    """
    df = _desde_postgres()
    fuente = "PostgreSQL (v_lotes)"
    if df is None:
        df = _desde_excel()
        fuente = f"Excel ({ARCHIVO_EXCEL.name})"

    df = df[COLUMNAS].copy()
    df["fecha"] = pd.to_datetime(df["fecha"])
    for col in ["peso_recibido_kg", "peso_procesado_kg", "merma_kg"]:
        df[col] = df[col].astype(float)

    # Se recalcula para que ambas fuentes usen exactamente la misma fórmula
    df["porcentaje_merma"] = df["merma_kg"] / df["peso_recibido_kg"] * 100

    df = df.sort_values(["fecha", "lote_id"]).reset_index(drop=True)
    return df, fuente
