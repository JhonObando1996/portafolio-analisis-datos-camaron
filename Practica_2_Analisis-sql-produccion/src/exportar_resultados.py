"""
exportar_resultados.py
Ejecuta cada consulta de sql/03_consultas_analisis.sql y guarda su resultado
como CSV en resultados/.

Cada consulta del archivo SQL empieza con una etiqueta:
    -- @archivo: 05_pareto_causas
y su resultado se guarda en resultados/05_pareto_causas.csv.

Los CSV usan separador ";" y coma decimal, y codificación UTF-8 con BOM,
para que Excel en español los abra directamente con tildes y números correctos.

Uso:  python src/exportar_resultados.py
"""

import re
import sys

import pandas as pd
from sqlalchemy import text

from conexion import RAIZ_PROYECTO, obtener_engine

ARCHIVO_SQL = RAIZ_PROYECTO / "sql" / "03_consultas_analisis.sql"
CARPETA_SALIDA = RAIZ_PROYECTO / "resultados"
ETIQUETA = re.compile(r"^--\s*@archivo:\s*(\S+)\s*$", re.MULTILINE)


def leer_consultas() -> list[tuple[str, str]]:
    """Divide el archivo SQL en (nombre, consulta) usando las etiquetas @archivo."""
    contenido = ARCHIVO_SQL.read_text(encoding="utf-8")
    partes = ETIQUETA.split(contenido)
    # split con un grupo devuelve: [encabezado, nombre1, sql1, nombre2, sql2, ...]
    consultas = []
    for nombre, sql in zip(partes[1::2], partes[2::2]):
        sql = sql.strip().rstrip(";").strip()
        if sql:
            consultas.append((nombre, sql))
    return consultas


def main() -> None:
    consultas = leer_consultas()
    if not consultas:
        sys.exit(f"No se encontraron etiquetas '-- @archivo:' en {ARCHIVO_SQL}")

    CARPETA_SALIDA.mkdir(exist_ok=True)
    engine = obtener_engine()

    print(f"Ejecutando {len(consultas)} consultas de {ARCHIVO_SQL.name}\n")
    errores = 0
    with engine.connect() as conexion:
        for nombre, sql in consultas:
            try:
                resultado = pd.read_sql(text(sql), conexion)
            except Exception as error:
                errores += 1
                conexion.rollback()  # deja la conexión lista para la siguiente consulta
                print(f"  ERROR  {nombre}: {error.__class__.__name__}: {str(error).splitlines()[0]}")
                continue

            destino = CARPETA_SALIDA / f"{nombre}.csv"
            resultado.to_csv(destino, index=False, sep=";", decimal=",", encoding="utf-8-sig")
            print(f"  OK     {destino.name:<34} {len(resultado):>5} filas")

    print(f"\nResultados en: {CARPETA_SALIDA}")
    if errores:
        sys.exit(f"{errores} consulta(s) fallaron.")


if __name__ == "__main__":
    main()
