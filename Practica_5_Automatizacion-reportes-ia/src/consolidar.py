"""
Paso 1 del flujo: buscar los Excel del día en entrada/ y juntarlos en una sola tabla.

Si falta el archivo de algún turno, o uno no se puede leer, NO se detiene el proceso:
se anota para avisarlo en el reporte.
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

COLUMNAS = ["lote_id", "fecha", "turno", "linea", "proceso", "talla", "peso_recibido_kg",
            "peso_procesado_kg", "merma_kg", "causa_merma", "operador_id"]

# Nombre del turno en el archivo -> nombre oficial
TURNO_POR_CLAVE = {"manana": "Mañana", "tarde": "Tarde", "noche": "Noche"}
CLAVE_POR_TURNO = {v: k for k, v in TURNO_POR_CLAVE.items()}

PATRON_ARCHIVO = re.compile(r"produccion_(\d{4}-\d{2}-\d{2})_(manana|tarde|noche)\.xlsx", re.IGNORECASE)

log = logging.getLogger("reporte")


class ErrorArchivo(Exception):
    """El archivo existe pero no se puede usar (dañado, sin las columnas esperadas, etc.)."""


@dataclass
class ResultadoConsolidacion:
    datos: pd.DataFrame                                       # todas las filas de los archivos leídos
    archivos_leidos: list = field(default_factory=list)       # rutas que se leyeron bien
    turnos_recibidos: list = field(default_factory=list)
    turnos_faltantes: list = field(default_factory=list)      # no llegó el archivo
    archivos_con_error: list = field(default_factory=list)    # [(nombre, motivo)]


def nombre_archivo(fecha, turno):
    """'2026-11-30', 'Mañana' -> 'produccion_2026-11-30_manana.xlsx'."""
    return f"produccion_{fecha}_{CLAVE_POR_TURNO[turno]}.xlsx"


def fechas_disponibles(carpeta):
    """Fechas que tienen al menos un archivo en la carpeta, ordenadas."""
    fechas = {m[1] for archivo in Path(carpeta).glob("*.xlsx") if (m := PATRON_ARCHIVO.fullmatch(archivo.name))}
    return sorted(fechas)


def leer_archivo(ruta):
    """Lee un Excel de turno tal como viene (todo como texto u objeto, sin convertir)."""
    try:
        datos = pd.read_excel(ruta, dtype=object)
    except Exception as error:                               # archivo dañado, abierto, etc.
        raise ErrorArchivo(f"no se pudo abrir ({type(error).__name__})") from error

    datos.columns = [str(c).strip().lower() for c in datos.columns]
    faltan = [c for c in COLUMNAS if c not in datos.columns]
    if faltan:
        raise ErrorArchivo(f"le faltan las columnas: {', '.join(faltan)}")
    if datos.empty:
        raise ErrorArchivo("no tiene filas")
    return datos[COLUMNAS]


def consolidar(carpeta, fecha, turnos_esperados, carpeta_procesados=None):
    """Junta los archivos de 'fecha'. Siempre devuelve un resultado, aunque falten turnos.

    Si un turno no está en 'carpeta' pero sí en 'carpeta_procesados' (el día ya se había
    procesado), se usa ese: así volver a ejecutar un día da el mismo resultado, y si un
    turno llega tarde se junta con los que ya estaban procesados.
    """
    carpeta = Path(carpeta)
    tablas = []
    resultado = ResultadoConsolidacion(datos=pd.DataFrame(columns=COLUMNAS + ["archivo_origen", "turno_archivo"]))

    for turno in turnos_esperados:
        ruta = carpeta / nombre_archivo(fecha, turno)
        if not ruta.exists() and carpeta_procesados and (Path(carpeta_procesados) / ruta.name).exists():
            ruta = Path(carpeta_procesados) / ruta.name
            log.info("El archivo %s ya estaba en procesados/; se vuelve a usar.", ruta.name)
        if not ruta.exists():
            resultado.turnos_faltantes.append(turno)
            log.warning("Falta el archivo del turno %s (%s).", turno, ruta.name)
            continue
        try:
            datos = leer_archivo(ruta)
        except ErrorArchivo as error:
            resultado.archivos_con_error.append((ruta.name, str(error)))
            resultado.turnos_faltantes.append(turno)
            log.error("El archivo %s %s. Se deja en entrada/ para corregirlo.", ruta.name, error)
            continue

        datos["archivo_origen"] = ruta.name
        datos["turno_archivo"] = turno
        datos["fila_excel"] = range(2, len(datos) + 2)        # fila 1 = encabezados
        tablas.append(datos)
        resultado.archivos_leidos.append(ruta)
        resultado.turnos_recibidos.append(turno)
        log.info("Leído %s: %d filas.", ruta.name, len(datos))

    if tablas:
        resultado.datos = pd.concat(tablas, ignore_index=True)
    return resultado
