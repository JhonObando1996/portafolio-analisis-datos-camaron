"""
Genera datos SINTÉTICOS (inventados) de producción de una planta de camarón.

1. Crea ~1.200 lotes "correctos" entre septiembre y noviembre de 2026.
2. Introduce a propósito errores típicos de los registros reales de planta.
3. Mezcla las filas y guarda el resultado en datos/produccion_planta_camaron.xlsx.

La semilla fija (SEMILLA) hace que siempre se generen exactamente los mismos datos.
"""

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Parámetros
# ---------------------------------------------------------------------------
SEMILLA = 42
NUM_LOTES = 1200
FECHA_INICIO = pd.Timestamp("2026-09-01")
FECHA_FIN = pd.Timestamp("2026-11-30")

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_SALIDA = RAIZ / "datos" / "produccion_planta_camaron.xlsx"

TURNOS = ["Mañana", "Tarde", "Noche"]
LINEAS = ["L1", "L2", "L3", "L4"]
PROCESOS = ["Entero", "Cola", "Pelado"]
TALLAS = ["16-20", "21-25", "26-30", "31-35", "36-40", "41-50"]
CAUSAS_MERMA = [
    "Cabeza rota", "Deshidratación", "Mancha negra",
    "Tamaño fuera de rango", "Caparazón blando", "Error de clasificación",
]
COLUMNAS_PESO = ["peso_recibido_kg", "peso_procesado_kg", "merma_kg"]

# Merma esperada por proceso: (promedio, desviación estándar) como fracción del peso recibido
MERMA_POR_PROCESO = {
    "Entero": (0.04, 0.008),
    "Cola": (0.35, 0.03),
    "Pelado": (0.45, 0.03),
}


# ---------------------------------------------------------------------------
# Paso 1: datos correctos
# ---------------------------------------------------------------------------
def generar_datos_correctos(rng):
    """Crea la tabla de lotes sin errores, respetando recibido - procesado = merma."""
    dias_periodo = (FECHA_FIN - FECHA_INICIO).days
    dias = np.sort(rng.integers(0, dias_periodo + 1, NUM_LOTES))
    fechas = FECHA_INICIO + pd.to_timedelta(dias, unit="D")

    procesos = rng.choice(PROCESOS, NUM_LOTES, p=[0.3, 0.4, 0.3])
    recibido = rng.normal(1200, 120, NUM_LOTES).clip(850, 1550).round(2)

    fraccion_merma = np.array([rng.normal(*MERMA_POR_PROCESO[p]) for p in procesos])
    procesado = (recibido * (1 - fraccion_merma.clip(0.01, 0.6))).round(2)
    merma = (recibido - procesado).round(2)

    datos = pd.DataFrame({
        "lote_id": [f"LT-{26000 + i}" for i in range(NUM_LOTES)],
        "fecha": fechas.strftime("%Y-%m-%d"),
        "turno": rng.choice(TURNOS, NUM_LOTES),
        "linea": rng.choice(LINEAS, NUM_LOTES),
        "proceso": procesos,
        "talla": rng.choice(TALLAS, NUM_LOTES),
        "peso_recibido_kg": recibido,
        "peso_procesado_kg": procesado,
        "merma_kg": merma,
        "causa_merma": rng.choice(CAUSAS_MERMA, NUM_LOTES),
        "operador_id": [f"OP-{n:03d}" for n in rng.integers(1, 41, NUM_LOTES)],
    })
    # "object" permite mezclar números y texto en una misma columna (como en Excel real)
    return datos.astype(object)


# ---------------------------------------------------------------------------
# Paso 2: funciones que "ensucian" un valor
# ---------------------------------------------------------------------------
def quitar_tildes(texto):
    """'Mañana' -> 'Manana'."""
    normalizado = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normalizado if unicodedata.category(c) != "Mn")


def elegir(opciones, rng):
    """Elige una opción al azar de una lista."""
    return opciones[rng.integers(len(opciones))]


def ensuciar_turno(turno, rng):
    opciones = [turno.lower(), quitar_tildes(turno).upper(), turno + " ", " " + turno.lower()]
    return elegir(opciones, rng)


def ensuciar_linea(linea, rng):
    numero = linea[1]
    opciones = [f"L-{numero}", f"l{numero}", f"Linea {numero}", f"LINEA {numero}", f"L {numero}"]
    return elegir(opciones, rng)


def ensuciar_formato_fecha(fecha_iso, rng):
    fecha = pd.Timestamp(fecha_iso)
    return fecha.strftime(elegir(["%d/%m/%Y", "%d-%m-%Y"], rng))


def ensuciar_talla(talla, rng):
    menor, mayor = talla.split("-")
    opciones = [f"{menor}/{mayor}", f"{menor} - {mayor}", f"{menor} / {mayor}"]
    return elegir(opciones, rng)


def peso_como_texto(peso):
    """1250.5 -> '1250,50' (coma decimal, guardado como texto)."""
    return f"{peso:.2f}".replace(".", ",")


# ---------------------------------------------------------------------------
# Paso 3: introducir los errores en filas distintas
# ---------------------------------------------------------------------------
def inyectar_errores(datos, rng):
    """Aplica cada tipo de error a un grupo distinto de filas y devuelve el conteo."""
    filas_disponibles = list(rng.permutation(len(datos)))
    conteo = {}

    def tomar(cantidad, nombre_error):
        """Saca 'cantidad' filas que todavía no tienen error."""
        elegidas = filas_disponibles[:cantidad]
        del filas_disponibles[:cantidad]
        conteo[nombre_error] = cantidad
        return elegidas

    # 1. Turnos escritos de distintas formas
    for i in tomar(70, "Turno con otro formato"):
        datos.at[i, "turno"] = ensuciar_turno(datos.at[i, "turno"], rng)

    # 2. Líneas con otro formato
    for i in tomar(70, "Línea con otro formato"):
        datos.at[i, "linea"] = ensuciar_linea(datos.at[i, "linea"], rng)

    # 3. Fechas con otro formato, imposibles, como texto y futuras
    for i in tomar(50, "Fecha DD/MM/AAAA o DD-MM-AAAA"):
        datos.at[i, "fecha"] = ensuciar_formato_fecha(datos.at[i, "fecha"], rng)
    for i in tomar(10, "Fecha imposible"):
        datos.at[i, "fecha"] = elegir(["2026-02-30", "2026-09-31", "2026-11-31", "2026-10-32"], rng)
    for i in tomar(8, "Fecha como texto"):
        datos.at[i, "fecha"] = elegir(["sin fecha", "pendiente", "??"], rng)
    for i in tomar(8, "Fecha futura"):
        dia_futuro = pd.Timestamp("2027-01-01") + pd.Timedelta(days=int(rng.integers(0, 180)))
        datos.at[i, "fecha"] = dia_futuro.strftime("%Y-%m-%d")

    # 4. Pesos guardados como texto con coma decimal
    for i in tomar(60, "Peso como texto con coma"):
        columna = elegir(COLUMNAS_PESO, rng)
        datos.at[i, columna] = peso_como_texto(datos.at[i, columna])

    # 5. Pesos negativos
    for i in tomar(10, "Peso negativo"):
        columna = elegir(["peso_recibido_kg", "peso_procesado_kg"], rng)
        datos.at[i, columna] = -datos.at[i, columna]

    # 6. Peso procesado mayor al recibido
    for i in tomar(12, "Procesado mayor al recibido"):
        datos.at[i, "peso_procesado_kg"] = round(datos.at[i, "peso_recibido_kg"] + rng.uniform(20, 80), 2)

    # 7. Merma que no cuadra con los pesos
    for i in tomar(30, "Merma que no cuadra"):
        datos.at[i, "merma_kg"] = round(datos.at[i, "merma_kg"] + rng.uniform(5, 40), 2)

    # 8. Valores atípicos: alguien escribió un cero de más
    for i in tomar(6, "Valor atípico (cero de más)"):
        for columna in COLUMNAS_PESO:
            datos.at[i, columna] = round(datos.at[i, columna] * 10, 2)

    # 9. Tallas con otro formato o fuera del catálogo
    for i in tomar(40, "Talla con otro formato"):
        datos.at[i, "talla"] = ensuciar_talla(datos.at[i, "talla"], rng)
    for i in tomar(15, "Talla inválida"):
        datos.at[i, "talla"] = elegir(["99-100", "N/A", "15-19", "61-70"], rng)

    # 10. Celdas vacías
    for columna, cantidad in [("turno", 10), ("linea", 10), ("causa_merma", 25),
                              ("operador_id", 25), ("peso_procesado_kg", 15)]:
        for i in tomar(cantidad, f"Vacío en {columna}"):
            datos.at[i, columna] = None
    for i in tomar(4, "Vacío en procesado y merma"):
        datos.at[i, "peso_procesado_kg"] = None
        datos.at[i, "merma_kg"] = None

    # 11 y 12 se agregan como filas nuevas, copiando filas que no tienen errores
    duplicados = datos.loc[tomar(20, "Fila duplicada exacta")].copy()
    repetidos = crear_lotes_repetidos(datos.loc[tomar(10, "Lote repetido con datos distintos")], rng)

    return pd.concat([datos, duplicados, repetidos], ignore_index=True), conteo


def crear_lotes_repetidos(filas, rng):
    """Copia filas manteniendo el lote_id, pero cambiando turno y pesos."""
    copias = filas.copy()
    for i in copias.index:
        otros_turnos = [t for t in TURNOS if t != copias.at[i, "turno"]]
        copias.at[i, "turno"] = elegir(otros_turnos, rng)
        aumento = round(rng.uniform(30, 120), 2)
        copias.at[i, "peso_recibido_kg"] = round(copias.at[i, "peso_recibido_kg"] + aumento, 2)
        copias.at[i, "peso_procesado_kg"] = round(copias.at[i, "peso_procesado_kg"] + aumento, 2)
    return copias


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def main():
    rng = np.random.default_rng(SEMILLA)

    datos = generar_datos_correctos(rng)
    datos, conteo_errores = inyectar_errores(datos, rng)
    datos = datos.sample(frac=1, random_state=SEMILLA).reset_index(drop=True)  # mezclar filas

    ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    datos.to_excel(ARCHIVO_SALIDA, index=False, sheet_name="produccion")

    print(f"Archivo generado: {ARCHIVO_SALIDA}")
    print(f"Filas totales: {len(datos)}\n")
    print("Errores introducidos a propósito (filas afectadas):")
    for nombre_error, cantidad in conteo_errores.items():
        print(f"  - {nombre_error}: {cantidad}")


if __name__ == "__main__":
    main()
