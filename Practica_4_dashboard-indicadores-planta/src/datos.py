"""
datos.py
Carga de datos con caché de Streamlit.

  * Por defecto: Excel del proyecto 1 (datos/reporte_calidad_datos.xlsx).
  * Opcional: PostgreSQL del proyecto 2 (vista v_lotes), si existe un .env
    con POSTGRES_PASSWORD y la base responde. Si falla, vuelve al Excel.

@st.cache_data guarda el resultado de la función: la primera vez lee el
archivo (lento); en los clics siguientes devuelve la copia en memoria
(instantáneo). La caché se renueva sola cada hora (ttl).
"""

import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.ajuste_datos import ajustar_datos

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_EXCEL = RAIZ / "datos" / "reporte_calidad_datos.xlsx"

# Igual que en el proyecto 3: los datos sintéticos se ajustan de forma explícita
# para que tengan patrones que mostrar (2 causas dominantes y L3-Noche con más merma).
# Ver src/ajuste_datos.py. Poner en False para ver los datos originales.
AJUSTAR_DATOS_SINTETICOS = True

COLUMNAS = ["lote_id", "fecha", "turno", "linea", "proceso", "talla",
            "peso_recibido_kg", "peso_procesado_kg", "merma_kg",
            "causa_merma", "operador_id", "porcentaje_merma"]


def _leer_postgres() -> pd.DataFrame | None:
    load_dotenv(RAIZ / ".env")
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        return None
    try:
        from sqlalchemy import URL, create_engine, text
        url = URL.create(
            drivername="postgresql+psycopg2",
            username=os.getenv("POSTGRES_USER", "analista"),
            password=password,
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5433")),
            database=os.getenv("POSTGRES_DB", "planta_camaron"),
        )
        engine = create_engine(url, connect_args={"connect_timeout": 3})
        with engine.connect() as conexion:
            return pd.read_sql(text("""
                SELECT lote_id, fecha, turno, linea, proceso, talla,
                       peso_recibido_kg, peso_procesado_kg, merma_kg, causa_merma,
                       operador AS operador_id, pct_merma AS porcentaje_merma
                FROM v_lotes"""), conexion)
    except Exception:
        return None


@st.cache_data(ttl=3600, show_spinner="Cargando datos de producción...")
def cargar_lotes() -> tuple[pd.DataFrame, str]:
    """Devuelve (lotes, descripción de la fuente)."""
    df = _leer_postgres()
    fuente = "PostgreSQL (proyecto 2)"
    if df is None:
        df = pd.read_excel(ARCHIVO_EXCEL, sheet_name="datos_limpios")
        fuente = "Excel del proyecto 1"

    df = df[COLUMNAS].copy()
    df["fecha"] = pd.to_datetime(df["fecha"])
    for columna in ["peso_recibido_kg", "peso_procesado_kg", "merma_kg"]:
        df[columna] = df[columna].astype(float)
    df["porcentaje_merma"] = df["merma_kg"] / df["peso_recibido_kg"] * 100
    df = df.sort_values(["fecha", "lote_id"]).reset_index(drop=True)

    if AJUSTAR_DATOS_SINTETICOS:
        df, _ = ajustar_datos(df)
        fuente += " · datos sintéticos ajustados"
    else:
        fuente += " · datos sintéticos"
    return df, fuente


@st.cache_data(ttl=3600)
def cargar_calidad() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hojas 'incidencias' y 'resumen' del reporte del proyecto 1."""
    incidencias = pd.read_excel(ARCHIVO_EXCEL, sheet_name="incidencias")
    resumen = pd.read_excel(ARCHIVO_EXCEL, sheet_name="resumen")
    return incidencias, resumen
