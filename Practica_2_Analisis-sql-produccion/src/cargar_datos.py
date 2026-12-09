"""
cargar_datos.py
Carga la hoja "datos_limpios" del reporte del proyecto 1 en PostgreSQL.

Pasos:
  1. Lee el Excel con pandas.
  2. Llena los catálogos (turnos, lineas, procesos, tallas, causas_merma,
     operadores) sin duplicar valores.
  3. Traduce cada nombre a su id (FK) y carga la tabla de hechos "lotes".
  4. Imprime cuántos registros quedó en cada tabla.

Todo ocurre dentro de UNA transacción: si cualquier fila incumple una regla
(CHECK, FK, tipo de dato), se hace ROLLBACK y la base queda como estaba.

Es idempotente (se puede ejecutar varias veces sin duplicar datos):
  - Catálogos:  INSERT ... ON CONFLICT (nombre) DO NOTHING
  - Lotes:      INSERT ... ON CONFLICT (lote_id) DO UPDATE  (upsert)

Uso:  python src/cargar_datos.py
"""

import os
import sys

import pandas as pd
from sqlalchemy import text

from conexion import RAIZ_PROYECTO, obtener_engine

HOJA = "datos_limpios"

# columna del Excel -> tabla catálogo
CATALOGOS = {
    "turno": "turnos",
    "linea": "lineas",
    "proceso": "procesos",
    "talla": "tallas",
    "causa_merma": "causas_merma",
    "operador_id": "operadores",
}

# Nombre de la columna id en cada catálogo
ID_CATALOGO = {
    "turnos": "turno_id",
    "lineas": "linea_id",
    "procesos": "proceso_id",
    "tallas": "talla_id",
    "causas_merma": "causa_id",
    "operadores": "operador_id",
}

COLUMNAS_REQUERIDAS = [
    "lote_id", "fecha", "turno", "linea", "proceso", "talla",
    "peso_recibido_kg", "peso_procesado_kg", "merma_kg",
    "causa_merma", "operador_id",
]


def leer_excel() -> pd.DataFrame:
    """Lee la hoja datos_limpios y deja los textos sin espacios sobrantes."""
    ruta = RAIZ_PROYECTO / os.getenv("ARCHIVO_EXCEL", "datos/reporte_calidad_datos.xlsx")
    if not ruta.exists():
        sys.exit(f"No se encontró {ruta}. Copia ahí el reporte del proyecto 1.")

    df = pd.read_excel(ruta, sheet_name=HOJA)

    faltantes = set(COLUMNAS_REQUERIDAS) - set(df.columns)
    if faltantes:
        sys.exit(f"Faltan columnas en la hoja {HOJA}: {sorted(faltantes)}")

    for col in CATALOGOS:
        df[col] = df[col].astype(str).str.strip()
    df["lote_id"] = df["lote_id"].astype(str).str.strip()
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date

    print(f"Leídas {len(df)} filas de la hoja '{HOJA}' ({ruta.name})")
    return df


def cargar_catalogos(conexion, df: pd.DataFrame) -> dict[str, dict[str, int]]:
    """
    Inserta los valores nuevos de cada catálogo y devuelve un diccionario
    {tabla: {nombre: id}} para traducir los nombres a FK.
    """
    mapas = {}
    for columna, tabla in CATALOGOS.items():
        valores = sorted(df[columna].unique())

        # ON CONFLICT DO NOTHING: si el nombre ya existe, no lo vuelve a insertar
        conexion.execute(
            text(f"INSERT INTO {tabla} (nombre) VALUES (:nombre) ON CONFLICT (nombre) DO NOTHING"),
            [{"nombre": v} for v in valores],
        )

        filas = conexion.execute(text(f"SELECT nombre, {ID_CATALOGO[tabla]} FROM {tabla}"))
        mapas[tabla] = {nombre: id_ for nombre, id_ in filas}
    return mapas


def cargar_lotes(conexion, df: pd.DataFrame, mapas: dict[str, dict[str, int]]) -> None:
    """Reemplaza cada nombre por su id de catálogo y hace upsert de los lotes."""
    lotes = pd.DataFrame({
        "lote_id": df["lote_id"],
        "fecha": df["fecha"],
        "turno_id": df["turno"].map(mapas["turnos"]),
        "linea_id": df["linea"].map(mapas["lineas"]),
        "proceso_id": df["proceso"].map(mapas["procesos"]),
        "talla_id": df["talla"].map(mapas["tallas"]),
        "causa_id": df["causa_merma"].map(mapas["causas_merma"]),
        "operador_id": df["operador_id"].map(mapas["operadores"]),
        "peso_recibido_kg": df["peso_recibido_kg"].round(2),
        "peso_procesado_kg": df["peso_procesado_kg"].round(2),
        "merma_kg": df["merma_kg"].round(2),
    })

    # Convierte tipos de numpy a tipos nativos de Python para el driver
    registros = [
        {k: (int(v) if k.endswith("_id") and k != "lote_id" else v) for k, v in fila.items()}
        for fila in lotes.astype(object).to_dict(orient="records")
    ]

    conexion.execute(
        text("""
            INSERT INTO lotes (
                lote_id, fecha, turno_id, linea_id, proceso_id, talla_id,
                causa_id, operador_id, peso_recibido_kg, peso_procesado_kg, merma_kg
            )
            VALUES (
                :lote_id, :fecha, :turno_id, :linea_id, :proceso_id, :talla_id,
                :causa_id, :operador_id, :peso_recibido_kg, :peso_procesado_kg, :merma_kg
            )
            ON CONFLICT (lote_id) DO UPDATE SET
                fecha             = EXCLUDED.fecha,
                turno_id          = EXCLUDED.turno_id,
                linea_id          = EXCLUDED.linea_id,
                proceso_id        = EXCLUDED.proceso_id,
                talla_id          = EXCLUDED.talla_id,
                causa_id          = EXCLUDED.causa_id,
                operador_id       = EXCLUDED.operador_id,
                peso_recibido_kg  = EXCLUDED.peso_recibido_kg,
                peso_procesado_kg = EXCLUDED.peso_procesado_kg,
                merma_kg          = EXCLUDED.merma_kg
        """),
        registros,
    )


def imprimir_conteos(engine) -> None:
    """Muestra cuántos registros tiene cada tabla después de la carga."""
    print("\nRegistros por tabla:")
    with engine.connect() as conexion:
        for tabla in [*CATALOGOS.values(), "lotes"]:
            total = conexion.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar_one()
            print(f"  {tabla:<14} {total:>6}")


def main() -> None:
    df = leer_excel()
    engine = obtener_engine()

    try:
        # engine.begin() abre una transacción: COMMIT al final si todo sale bien,
        # ROLLBACK automático si se lanza cualquier excepción dentro del bloque.
        with engine.begin() as conexion:
            mapas = cargar_catalogos(conexion, df)
            cargar_lotes(conexion, df, mapas)
    except Exception as error:
        print(f"\nERROR: la carga se canceló y no se guardó nada (ROLLBACK).\n{error}")
        sys.exit(1)

    print("Carga completada (COMMIT).")
    imprimir_conteos(engine)


if __name__ == "__main__":
    main()
