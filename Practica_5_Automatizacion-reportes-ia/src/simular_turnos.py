"""
Genera archivos Excel SINTÉTICOS (inventados) como los que entrega cada turno.

Crea un archivo por día y turno en entrada/, por ejemplo:
    entrada/produccion_2026-11-30_manana.xlsx

Los datos traen a propósito errores típicos de digitación (los mismos tipos del
proyecto 1) para que la validación tenga trabajo. Además:
- El 2026-11-28 falta el archivo del turno Noche (para probar el aviso).
- La línea L3 en el turno Noche tiene más merma (un problema que se repite).
- El último día, Pelado sube su merma (para que el reporte tenga algo que contar).

Uso:
    python src/simular_turnos.py                       # 15 días hasta 2026-11-30
    python src/simular_turnos.py --hasta 2026-11-30 --dias 15 --reiniciar
"""

import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SEMILLA = 2026

TURNOS = {"manana": "Mañana", "tarde": "Tarde", "noche": "Noche"}
LINEAS = ["L1", "L2", "L3", "L4"]
PROCESOS = ["Entero", "Cola", "Pelado"]
TALLAS = ["16-20", "21-25", "26-30", "31-35", "36-40", "41-50"]
CAUSAS = ["Deshidratación", "Cabeza rota", "Mancha negra",
          "Tamaño fuera de rango", "Caparazón blando", "Error de clasificación"]
PESO_CAUSAS = [0.30, 0.25, 0.15, 0.12, 0.10, 0.08]   # unas causas se registran más que otras

# Merma normal por proceso: (promedio, desviación) como fracción del peso recibido
MERMA_POR_PROCESO = {"Entero": (0.042, 0.009), "Cola": (0.352, 0.022), "Pelado": (0.455, 0.022)}

DIA_SIN_TURNO_NOCHE = "2026-11-28"


def generar_lotes(fecha, clave_turno, rng, dia_final):
    """Lotes correctos de un turno (antes de meter errores)."""
    turno = TURNOS[clave_turno]
    cantidad = int(rng.integers(12, 17))
    procesos = rng.choice(PROCESOS, cantidad, p=[0.3, 0.4, 0.3])
    lineas = rng.choice(LINEAS, cantidad)
    recibido = rng.normal(1200, 120, cantidad).clip(850, 1550).round(2)

    fracciones = []
    for proceso, linea in zip(procesos, lineas):
        promedio, desviacion = MERMA_POR_PROCESO[proceso]
        if proceso != "Entero" and linea == "L3" and turno == "Noche":
            promedio += 0.04                       # problema recurrente en L3 de noche
        if proceso == "Pelado" and dia_final:
            promedio += 0.035                      # el último día Pelado empeora
        fracciones.append(rng.normal(promedio, desviacion))
    procesado = (recibido * (1 - np.clip(fracciones, 0.01, 0.6))).round(2)

    prefijo = pd.Timestamp(fecha).strftime("%y%m%d")
    letra = clave_turno[0].upper()                 # M, T o N
    return pd.DataFrame({
        "lote_id": [f"LT-{prefijo}{letra}{i:02d}" for i in range(1, cantidad + 1)],
        "fecha": fecha,
        "turno": turno,
        "linea": lineas,
        "proceso": procesos,
        "talla": rng.choice(TALLAS, cantidad),
        "peso_recibido_kg": recibido,
        "peso_procesado_kg": procesado,
        "merma_kg": (recibido - procesado).round(2),
        "causa_merma": rng.choice(CAUSAS, cantidad, p=PESO_CAUSAS),
        "operador_id": [f"OP-{n:03d}" for n in rng.integers(1, 41, cantidad)],
    }).astype(object)


def meter_errores(datos, rng):
    """Introduce entre 1 y 4 errores de digitación en filas distintas del archivo."""
    filas = list(rng.permutation(len(datos)))
    errores = ["turno_formato", "linea_formato", "peso_texto", "merma_no_cuadra", "talla_formato",
               "causa_vacia", "peso_negativo", "procesado_mayor", "talla_invalida", "duplicado"]
    probabilidades = [0.16, 0.16, 0.16, 0.12, 0.12, 0.10, 0.05, 0.05, 0.04, 0.04]
    elegidos = rng.choice(errores, int(rng.integers(1, 5)), replace=False, p=probabilidades)

    for error in elegidos:
        i = filas.pop()
        if error == "turno_formato":
            datos.at[i, "turno"] = str(datos.at[i, "turno"]).upper().replace("Ñ", "N")
        elif error == "linea_formato":
            datos.at[i, "linea"] = f"Linea {datos.at[i, 'linea'][1]}"
        elif error == "peso_texto":
            datos.at[i, "peso_recibido_kg"] = f"{datos.at[i, 'peso_recibido_kg']:.2f}".replace(".", ",")
        elif error == "merma_no_cuadra":
            datos.at[i, "merma_kg"] = round(datos.at[i, "merma_kg"] + rng.uniform(5, 30), 2)
        elif error == "talla_formato":
            datos.at[i, "talla"] = datos.at[i, "talla"].replace("-", "/")
        elif error == "causa_vacia":
            datos.at[i, "causa_merma"] = None
        elif error == "peso_negativo":
            datos.at[i, "peso_procesado_kg"] = -datos.at[i, "peso_procesado_kg"]
        elif error == "procesado_mayor":
            datos.at[i, "peso_procesado_kg"] = round(datos.at[i, "peso_recibido_kg"] + rng.uniform(20, 60), 2)
        elif error == "talla_invalida":
            datos.at[i, "talla"] = "99-100"
        elif error == "duplicado":
            datos = pd.concat([datos, datos.loc[[i]]], ignore_index=True)
    return datos


def simular(hasta="2026-11-30", dias=15, carpeta=RAIZ / "entrada", semilla=SEMILLA):
    """Crea los archivos de 'dias' días que terminan en 'hasta'. Devuelve la lista de archivos."""
    rng = np.random.default_rng(semilla)
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    fechas = pd.date_range(end=hasta, periods=dias).strftime("%Y-%m-%d")

    creados = []
    for fecha in fechas:
        for clave_turno in TURNOS:
            datos = meter_errores(generar_lotes(fecha, clave_turno, rng, fecha == fechas[-1]), rng)
            if fecha == DIA_SIN_TURNO_NOCHE and clave_turno == "noche":
                continue                           # este archivo "no llegó"
            ruta = carpeta / f"produccion_{fecha}_{clave_turno}.xlsx"
            datos.to_excel(ruta, index=False)
            creados.append(ruta)
    return creados


def reiniciar_carpetas():
    """Borra lo generado por ejecuciones anteriores para empezar la demostración desde cero."""
    for nombre in ["entrada", "procesados", "reportes", "logs"]:
        for archivo in (RAIZ / nombre).glob("*"):
            if archivo.is_dir():
                shutil.rmtree(archivo)
            elif archivo.name != ".gitkeep":
                archivo.unlink()
    shutil.rmtree(RAIZ / "historico", ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Genera Excel sintéticos de los turnos.")
    parser.add_argument("--hasta", default="2026-11-30", help="último día (AAAA-MM-DD)")
    parser.add_argument("--dias", type=int, default=15, help="cantidad de días a generar")
    parser.add_argument("--reiniciar", action="store_true",
                        help="borra entrada/, procesados/, reportes/, logs/ e histórico antes de generar")
    argumentos = parser.parse_args()

    if argumentos.reiniciar:
        reiniciar_carpetas()
    creados = simular(argumentos.hasta, argumentos.dias)
    print(f"Se crearon {len(creados)} archivos en {RAIZ.name}/entrada/ "
          f"(el {DIA_SIN_TURNO_NOCHE} falta a propósito el turno Noche).")


if __name__ == "__main__":
    main()
