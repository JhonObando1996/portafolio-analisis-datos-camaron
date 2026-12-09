"""
Limpieza y control de calidad de datos de producción de una planta de camarón.

Regla principal: NO inventar datos.
  - Solo se corrige automáticamente lo que es seguro corregir (formatos, cálculos).
  - Lo que no se puede corregir con certeza se envía a revisión.
  - Cada cambio o hallazgo queda registrado como una incidencia.

Entrada: datos/produccion_planta_camaron.xlsx
Salida:  salida/reporte_calidad_datos.xlsx (hojas: resumen, datos_limpios,
         para_revision, incidencias)
"""

import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_ENTRADA = RAIZ / "datos" / "produccion_planta_camaron.xlsx"
ARCHIVO_SALIDA = RAIZ / "salida" / "reporte_calidad_datos.xlsx"

FECHA_CORTE = datetime(2026, 11, 30)  # fechas posteriores se consideran futuras
TOLERANCIA_MERMA_KG = 0.5             # diferencia aceptada por redondeo
FACTOR_IQR = 3                        # límite de atípicos: Q3 + 3 * IQR
TEXTO_SIN_DATO = "SIN DATO"

TURNOS = {"manana": "Mañana", "tarde": "Tarde", "noche": "Noche"}
PROCESOS = ["Entero", "Cola", "Pelado"]
TALLAS = ["16-20", "21-25", "26-30", "31-35", "36-40", "41-50"]

COLUMNAS = [
    "lote_id", "fecha", "turno", "linea", "proceso", "talla",
    "peso_recibido_kg", "peso_procesado_kg", "merma_kg", "causa_merma", "operador_id",
]
COLUMNAS_PESO = ["peso_recibido_kg", "peso_procesado_kg", "merma_kg"]
COLUMNAS_OBLIGATORIAS = ["lote_id", "fecha", "turno", "linea", "proceso", "talla", "peso_recibido_kg"]
COLUMNAS_OPCIONALES = ["causa_merma", "operador_id"]

# Acciones posibles
CORREGIDO = "Corregido automáticamente"
REVISION = "Enviado a revisión"
ELIMINADO = "Eliminado"

# Catálogo de reglas de calidad: código -> (descripción, acción)
CATALOGO_REGLAS = {
    "R01": ("Fila duplicada exacta", ELIMINADO),
    "R02": ("Turno escrito con otro formato", CORREGIDO),
    "R03": ("Línea escrita con otro formato", CORREGIDO),
    "R04": ("Fecha en otro formato (DD/MM/AAAA o DD-MM-AAAA)", CORREGIDO),
    "R05": ("Fecha inválida o ilegible", REVISION),
    "R06": ("Fecha futura (posterior a la fecha de corte)", REVISION),
    "R07": ("Peso guardado como texto", CORREGIDO),
    "R08": ("Peso negativo o no numérico", REVISION),
    "R09": ("Talla escrita con otro formato", CORREGIDO),
    "R10": ("Valor fuera del catálogo permitido", REVISION),
    "R11": ("Dato obligatorio vacío", REVISION),
    "R12": ("Peso procesado vacío, recalculado como recibido - merma", CORREGIDO),
    "R13": ("Peso procesado mayor al recibido", REVISION),
    "R14": ("Merma mal calculada, recalculada como recibido - procesado", CORREGIDO),
    "R15": ("Mismo lote_id con datos distintos", REVISION),
    "R16": ("Valor atípico (mayor a Q3 + 3*IQR)", REVISION),
    "R17": ("Campo opcional vacío, completado con 'SIN DATO'", CORREGIDO),
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def esta_vacio(valor):
    """True si la celda está vacía o solo tiene espacios."""
    if isinstance(valor, str):
        return valor.strip() == ""
    return pd.isna(valor)


def quitar_tildes(texto):
    """'Mañana' -> 'Manana'."""
    normalizado = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normalizado if unicodedata.category(c) != "Mn")


def como_texto(valor):
    """Representa el valor original tal como venía, para el registro de incidencias."""
    return "(vacío)" if esta_vacio(valor) else str(valor)


# ---------------------------------------------------------------------------
# Limpiadores por columna
# Cada uno recibe un valor NO vacío y devuelve (valor_limpio, código_de_regla).
# El código es None si el valor ya estaba bien.
# Si el valor va a revisión, se devuelve el valor original sin tocar.
# ---------------------------------------------------------------------------
def limpiar_turno(valor):
    clave = quitar_tildes(str(valor)).strip().lower()
    turno = TURNOS.get(clave)
    if turno is None:
        return valor, "R10"
    return turno, ("R02" if turno != valor else None)


def limpiar_linea(valor):
    clave = quitar_tildes(str(valor)).strip().lower()
    coincidencia = re.fullmatch(r"(?:l|linea)\s*-?\s*([1-4])", clave)
    if coincidencia is None:
        return valor, "R10"
    linea = f"L{coincidencia[1]}"
    return linea, ("R03" if linea != valor else None)


def interpretar_fecha(texto):
    """Intenta leer la fecha en los formatos conocidos. Devuelve None si no es válida."""
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto, formato)
        except ValueError:
            continue
    return None


def limpiar_fecha(valor):
    if isinstance(valor, datetime):  # Excel ya la guardó como fecha real
        fecha = valor
    else:
        fecha = interpretar_fecha(str(valor).strip())
    if fecha is None:
        return valor, "R05"
    if fecha > FECHA_CORTE:
        return valor, "R06"
    fecha_iso = fecha.strftime("%Y-%m-%d")
    cambio = isinstance(valor, str) and fecha_iso != valor
    return fecha_iso, ("R04" if cambio else None)


def limpiar_proceso(valor):
    if valor not in PROCESOS:
        return valor, "R10"
    return valor, None


def limpiar_talla(valor):
    texto = str(valor).strip()
    coincidencia = re.fullmatch(r"(\d+)\s*[-/]\s*(\d+)", texto)
    talla = f"{coincidencia[1]}-{coincidencia[2]}" if coincidencia else texto
    if talla not in TALLAS:
        return valor, "R10"
    return talla, ("R09" if talla != valor else None)


def limpiar_peso(valor):
    regla = None
    if isinstance(valor, str):
        try:
            numero = float(valor.strip().replace(",", "."))
        except ValueError:
            return valor, "R08"
        regla = "R07"
    else:
        numero = float(valor)
    if numero < 0:
        return valor, "R08"
    return round(numero, 2), regla


LIMPIADORES = {
    "fecha": limpiar_fecha,
    "turno": limpiar_turno,
    "linea": limpiar_linea,
    "proceso": limpiar_proceso,
    "talla": limpiar_talla,
    "peso_recibido_kg": limpiar_peso,
    "peso_procesado_kg": limpiar_peso,
    "merma_kg": limpiar_peso,
}


# ---------------------------------------------------------------------------
# Registro de incidencias
# ---------------------------------------------------------------------------
def nuevo_resultado(fila):
    """Estructura que acompaña a cada fila durante la limpieza."""
    return {
        "fila_excel": fila["fila_excel"],
        "original": fila,
        "datos": {},
        "incidencias": [],
        "motivos": [],
    }


def registrar(resultado, columna, regla, valor_original):
    """Guarda una incidencia y, si la regla manda a revisión, anota el motivo."""
    descripcion, accion = CATALOGO_REGLAS[regla]
    resultado["incidencias"].append({
        "fila_excel": resultado["fila_excel"],
        "lote_id": como_texto(resultado["original"]["lote_id"]),
        "columna": columna,
        "regla": regla,
        "descripcion": descripcion,
        "valor_original": como_texto(valor_original),
        "accion": accion,
    })
    if accion == REVISION:
        resultado["motivos"].append(f"{regla} ({columna}): {descripcion}")


def tiene_revision(resultado, columnas):
    """True si alguna de estas columnas ya fue enviada a revisión."""
    return any(i["columna"] in columnas and i["accion"] == REVISION
               for i in resultado["incidencias"])


# ---------------------------------------------------------------------------
# Paso 1: duplicados exactos
# ---------------------------------------------------------------------------
def eliminar_duplicados(datos):
    """Quita filas idénticas en todas las columnas (se conserva la primera)."""
    es_duplicado = datos.duplicated(subset=COLUMNAS, keep="first")
    incidencias = [{
        "fila_excel": fila["fila_excel"],
        "lote_id": como_texto(fila["lote_id"]),
        "columna": "(toda la fila)",
        "regla": "R01",
        "descripcion": CATALOGO_REGLAS["R01"][0],
        "valor_original": "Fila idéntica a otra anterior",
        "accion": ELIMINADO,
    } for _, fila in datos[es_duplicado].iterrows()]
    return datos[~es_duplicado], incidencias


# ---------------------------------------------------------------------------
# Paso 2: limpieza fila por fila
# ---------------------------------------------------------------------------
def limpiar_celda(resultado, columna, valor):
    """Aplica la regla que corresponde a una celda y guarda el valor limpio."""
    if esta_vacio(valor):
        if columna in COLUMNAS_OPCIONALES:
            resultado["datos"][columna] = TEXTO_SIN_DATO
            registrar(resultado, columna, "R17", valor)
        elif columna in COLUMNAS_OBLIGATORIAS:
            resultado["datos"][columna] = None
            registrar(resultado, columna, "R11", valor)
        else:  # procesado o merma vacíos: se decide en revisar_pesos
            resultado["datos"][columna] = None
        return

    limpiador = LIMPIADORES.get(columna)
    valor_limpio, regla = limpiador(valor) if limpiador else (valor, None)
    resultado["datos"][columna] = valor_limpio
    if regla:
        registrar(resultado, columna, regla, valor)


def revisar_pesos(resultado):
    """Verifica la relación recibido - procesado = merma (solo si los pesos son válidos)."""
    if tiene_revision(resultado, COLUMNAS_PESO):
        return
    datos, original = resultado["datos"], resultado["original"]
    recibido, procesado, merma = (datos[c] for c in COLUMNAS_PESO)

    if procesado is None:
        if merma is None:  # no hay forma segura de recuperarlo
            registrar(resultado, "peso_procesado_kg", "R11", None)
            return
        procesado = round(recibido - merma, 2)
        datos["peso_procesado_kg"] = procesado
        registrar(resultado, "peso_procesado_kg", "R12", original["peso_procesado_kg"])

    if procesado > recibido:
        registrar(resultado, "peso_procesado_kg", "R13", original["peso_procesado_kg"])
        return

    merma_calculada = round(recibido - procesado, 2)
    if merma is None or abs(merma_calculada - merma) > TOLERANCIA_MERMA_KG:
        datos["merma_kg"] = merma_calculada
        registrar(resultado, "merma_kg", "R14", original["merma_kg"])


def procesar_fila(fila):
    resultado = nuevo_resultado(fila)
    for columna in COLUMNAS:
        limpiar_celda(resultado, columna, fila[columna])
    revisar_pesos(resultado)
    return resultado


# ---------------------------------------------------------------------------
# Paso 3: reglas que miran todo el conjunto de datos
# ---------------------------------------------------------------------------
def marcar_lotes_repetidos(resultados):
    """Si un lote_id aparece más de una vez (con datos distintos), todas sus filas van a revisión."""
    conteo = Counter(r["datos"]["lote_id"] for r in resultados if r["datos"]["lote_id"])
    for resultado in resultados:
        lote = resultado["datos"]["lote_id"]
        if lote and conteo[lote] > 1:
            registrar(resultado, "lote_id", "R15", lote)


def es_numero_valido(valor):
    return isinstance(valor, (int, float)) and not np.isnan(valor) and valor > 0


def marcar_atipicos(resultados):
    """Detecta pesos anormalmente altos con el método del rango intercuartílico."""
    for columna in ["peso_recibido_kg", "peso_procesado_kg"]:
        valores = [r["datos"][columna] for r in resultados if es_numero_valido(r["datos"][columna])]
        q1, q3 = np.percentile(valores, [25, 75])
        limite_superior = q3 + FACTOR_IQR * (q3 - q1)
        for resultado in resultados:
            valor = resultado["datos"][columna]
            if es_numero_valido(valor) and valor > limite_superior:
                registrar(resultado, columna, "R16", resultado["original"][columna])


# ---------------------------------------------------------------------------
# Paso 4: tablas de salida
# ---------------------------------------------------------------------------
def armar_datos_limpios(resultados):
    filas = [{"fila_excel": r["fila_excel"], **r["datos"]} for r in resultados if not r["motivos"]]
    tabla = pd.DataFrame(filas, columns=["fila_excel"] + COLUMNAS)
    tabla["fecha"] = pd.to_datetime(tabla["fecha"])
    tabla[COLUMNAS_PESO] = tabla[COLUMNAS_PESO].astype(float)
    tabla["porcentaje_merma"] = (tabla["merma_kg"] / tabla["peso_recibido_kg"] * 100).round(2)
    return tabla.sort_values(["fecha", "lote_id"]).reset_index(drop=True)


def armar_para_revision(resultados):
    filas = [{"fila_excel": r["fila_excel"], **r["datos"], "motivo": "; ".join(r["motivos"])}
             for r in resultados if r["motivos"]]
    tabla = pd.DataFrame(filas, columns=["fila_excel"] + COLUMNAS + ["motivo"])
    return tabla.sort_values("fila_excel").reset_index(drop=True)


def armar_resumen(filas_originales, duplicados, limpios, revision, incidencias):
    filas_unicas = filas_originales - duplicados
    indicadores = pd.DataFrame([
        ("Filas originales", filas_originales),
        ("Duplicados exactos eliminados", duplicados),
        ("Filas únicas", filas_unicas),
        ("Filas limpias (listas para análisis)", len(limpios)),
        ("Filas enviadas a revisión", len(revision)),
        ("% de filas utilizables (sobre filas únicas)", round(len(limpios) / filas_unicas * 100, 1)),
        ("Total de incidencias", len(incidencias)),
        ("Incidencias corregidas automáticamente", int((incidencias["accion"] == CORREGIDO).sum())),
        ("Incidencias enviadas a revisión", int((incidencias["accion"] == REVISION).sum())),
    ], columns=["indicador", "valor"], dtype=object)

    por_regla = (incidencias.groupby(["regla", "descripcion", "accion"])
                 .size().reset_index(name="cantidad")
                 .sort_values(["cantidad", "regla"], ascending=[False, True]))
    return indicadores, por_regla


# ---------------------------------------------------------------------------
# Paso 5: guardar el reporte en Excel
# ---------------------------------------------------------------------------
def dar_formato(hoja):
    """Encabezados en negrita y ancho de columnas según el contenido."""
    from openpyxl.styles import Font
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for columna in hoja.columns:
        largo = max((len(str(c.value)) for c in columna if c.value is not None), default=8)
        hoja.column_dimensions[columna[0].column_letter].width = min(largo + 2, 70)
    hoja.freeze_panes = "A2"


def guardar_reporte(indicadores, por_regla, limpios, revision, incidencias):
    ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(ARCHIVO_SALIDA, engine="openpyxl",
                        date_format="YYYY-MM-DD", datetime_format="YYYY-MM-DD") as escritor:
        fila_tabla_reglas = len(indicadores) + 3
        indicadores.to_excel(escritor, sheet_name="resumen", index=False)
        por_regla.to_excel(escritor, sheet_name="resumen", index=False, startrow=fila_tabla_reglas)
        limpios.to_excel(escritor, sheet_name="datos_limpios", index=False)
        revision.to_excel(escritor, sheet_name="para_revision", index=False)
        incidencias.to_excel(escritor, sheet_name="incidencias", index=False)

        for hoja in escritor.sheets.values():
            dar_formato(hoja)
        from openpyxl.styles import Font
        hoja_resumen = escritor.sheets["resumen"]
        hoja_resumen.cell(row=fila_tabla_reglas, column=1, value="Incidencias por regla").font = Font(bold=True)
        for celda in hoja_resumen[fila_tabla_reglas + 1]:
            celda.font = Font(bold=True)


def imprimir_resumen(indicadores, por_regla):
    print("\n=== RESUMEN DE CALIDAD DE DATOS ===")
    for _, fila in indicadores.iterrows():
        print(f"  {fila['indicador']:<46} {fila['valor']}")
    print("\n=== INCIDENCIAS POR REGLA ===")
    print(por_regla.to_string(index=False))
    print(f"\nReporte guardado en: {ARCHIVO_SALIDA}")


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def main():
    sys.stdout.reconfigure(encoding="utf-8")  # para ver bien tildes y ñ en Windows

    # keep_default_na=False: que pandas NO convierta textos como "N/A" en celdas vacías
    datos = pd.read_excel(ARCHIVO_ENTRADA, dtype=object, keep_default_na=False)
    datos.insert(0, "fila_excel", datos.index + 2)  # fila 1 = encabezados
    filas_originales = len(datos)

    datos, incidencias_duplicados = eliminar_duplicados(datos)
    resultados = [procesar_fila(fila) for _, fila in datos.iterrows()]
    marcar_lotes_repetidos(resultados)
    marcar_atipicos(resultados)

    todas = incidencias_duplicados + [i for r in resultados for i in r["incidencias"]]
    incidencias = pd.DataFrame(todas).sort_values(["fila_excel", "regla"]).reset_index(drop=True)
    limpios = armar_datos_limpios(resultados)
    revision = armar_para_revision(resultados)
    indicadores, por_regla = armar_resumen(
        filas_originales, len(incidencias_duplicados), limpios, revision, incidencias)

    guardar_reporte(indicadores, por_regla, limpios, revision, incidencias)
    imprimir_resumen(indicadores, por_regla)


if __name__ == "__main__":
    main()
