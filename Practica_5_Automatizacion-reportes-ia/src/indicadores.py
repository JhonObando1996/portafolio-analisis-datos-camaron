"""
Paso 3 del flujo: indicadores del día, comparados con la meta y con los últimos 7 días.

El resultado es un diccionario con números ya redondeados a 1 decimal. Ese mismo
diccionario es lo ÚNICO que se envía a la IA (nunca los datos crudos de los lotes).

Fórmulas (todas ponderadas por kilos, no promedio de porcentajes):
    rendimiento % = kg procesados / kg recibidos x 100
    merma %       = kg de merma  / kg recibidos x 100
    meta ponderada de un grupo = suma(kg recibidos x meta del proceso) / kg recibidos
    (sirve para comparar líneas, turnos o días que procesan mezclas distintas de productos:
    si un día se procesa más Pelado, la merma total sube aunque ningún proceso empeore)
"""

import pandas as pd

MAXIMO_LOTES_EN_JSON = 10
UMBRAL_DESVIO_PP = 1.0      # desde cuántos puntos sobre la meta se considera relevante


def formato_numero(valor, decimales=1, sufijo=""):
    """1234.56 -> '1.234,6' (formato español). None -> 's/d'."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return "s/d"
    texto = f"{valor:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return texto + sufijo


def redondear(valor, decimales=1):
    return None if valor is None or pd.isna(valor) else round(float(valor), decimales)


def merma_pct(datos):
    """Merma ponderada en % (None si no hay kilos)."""
    recibido = datos["peso_recibido_kg"].sum()
    return 100 * datos["merma_kg"].sum() / recibido if recibido else None


def rendimiento_pct(datos):
    recibido = datos["peso_recibido_kg"].sum()
    return 100 * datos["peso_procesado_kg"].sum() / recibido if recibido else None


def preparar(datos, metas):
    """Agrega a cada lote su % de merma, su meta y si quedó fuera de meta."""
    datos = datos.copy()
    datos["merma_pct"] = 100 * datos["merma_kg"] / datos["peso_recibido_kg"]
    datos["meta_pct"] = datos["proceso"].map(metas)
    datos["meta_kg"] = datos["peso_recibido_kg"] * datos["meta_pct"] / 100
    datos["fuera_de_meta"] = datos["merma_pct"] > datos["meta_pct"]
    return datos


def meta_ponderada_pct(datos):
    recibido = datos["peso_recibido_kg"].sum()
    return 100 * datos["meta_kg"].sum() / recibido if recibido else None


def resumen_general(datos):
    lotes = len(datos)
    fuera = int(datos["fuera_de_meta"].sum()) if lotes else 0
    return {
        "lotes": lotes,
        "kg_recibidos": redondear(datos["peso_recibido_kg"].sum()),
        "kg_procesados": redondear(datos["peso_procesado_kg"].sum()),
        "rendimiento_pct": redondear(rendimiento_pct(datos)),
        "merma_pct": redondear(merma_pct(datos)),
        "meta_ponderada_pct": redondear(meta_ponderada_pct(datos)),
        "lotes_fuera_de_meta": fuera,
        "lotes_fuera_de_meta_pct": redondear(100 * fuera / lotes) if lotes else None,
    }


def historial_previo(historico, fecha, dias):
    """Lotes de los 'dias' días anteriores a 'fecha' (sin incluir 'fecha')."""
    if historico is None or historico.empty:
        return historico.iloc[0:0] if historico is not None else None
    dia = pd.Timestamp(fecha)
    fechas = pd.to_datetime(historico["fecha"])
    return historico[(fechas >= dia - pd.Timedelta(days=dias)) & (fechas < dia)]


def promedio_periodo(previo):
    """Indicadores de referencia de los días anteriores (o None si no hay historial)."""
    if previo is None or previo.empty:
        return None
    dias_con_datos = previo["fecha"].nunique()
    fuera = previo["fuera_de_meta"].sum()
    return {
        "dias_con_datos": int(dias_con_datos),
        "kg_recibidos_por_dia": redondear(previo["peso_recibido_kg"].sum() / dias_con_datos),
        "rendimiento_pct": redondear(rendimiento_pct(previo)),
        "merma_pct": redondear(merma_pct(previo)),
        "meta_ponderada_pct": redondear(meta_ponderada_pct(previo)),
        "lotes_fuera_de_meta_pct": redondear(100 * fuera / len(previo)),
    }


def diferencia(actual, referencia):
    """actual - referencia, con 1 decimal (None si falta alguno)."""
    if actual is None or referencia is None:
        return None
    return round(actual - referencia, 1)


def por_proceso(dia, previo, metas):
    kg_dia = dia["peso_recibido_kg"].sum()
    kg_previo = previo["peso_recibido_kg"].sum() if previo is not None else 0
    filas = []
    for proceso, meta in metas.items():
        grupo = dia[dia["proceso"] == proceso]
        if grupo.empty:
            continue
        merma = redondear(merma_pct(grupo))
        anterior = previo[previo["proceso"] == proceso] if previo is not None else None
        promedio = redondear(merma_pct(anterior)) if anterior is not None and len(anterior) else None
        filas.append({
            "proceso": proceso,
            "lotes": len(grupo),
            "kg_recibidos": redondear(grupo["peso_recibido_kg"].sum()),
            "participacion_kg_pct": redondear(100 * grupo["peso_recibido_kg"].sum() / kg_dia),
            "participacion_kg_7_dias_pct": (redondear(100 * anterior["peso_recibido_kg"].sum() / kg_previo)
                                            if anterior is not None and kg_previo else None),
            "merma_pct": merma,
            "meta_pct": meta,
            "diferencia_vs_meta_pp": diferencia(merma, meta),
            "promedio_7_dias_pct": promedio,
            "diferencia_vs_7_dias_pp": diferencia(merma, promedio),
            "estado": "sobre la meta" if merma > meta else "dentro de la meta",
        })
    return filas


def por_grupo(dia, columna, orden=None):
    """Merma de cada línea o turno contra su meta ponderada (según su mezcla de procesos)."""
    filas = []
    for valor, grupo in dia.groupby(columna):
        merma, meta = redondear(merma_pct(grupo)), redondear(meta_ponderada_pct(grupo))
        filas.append({columna: valor, "lotes": len(grupo), "merma_pct": merma,
                      "meta_ponderada_pct": meta, "diferencia_vs_meta_pp": diferencia(merma, meta)})
    if orden:
        filas.sort(key=lambda f: orden.index(f[columna]) if f[columna] in orden else 99)
    return filas


def peor_combinacion_linea_turno(dia):
    """La combinación línea-turno que más se pasa de su meta ponderada (si se pasa)."""
    peor = None
    for (linea, turno), grupo in dia.groupby(["linea", "turno"]):
        exceso = diferencia(redondear(merma_pct(grupo)), redondear(meta_ponderada_pct(grupo)))
        if exceso is not None and exceso >= UMBRAL_DESVIO_PP and (peor is None or exceso > peor["diferencia_vs_meta_pp"]):
            peor = {"linea": linea, "turno": turno, "lotes": len(grupo),
                    "merma_pct": redondear(merma_pct(grupo)), "meta_ponderada_pct": redondear(meta_ponderada_pct(grupo)),
                    "diferencia_vs_meta_pp": exceso}
    return peor


def top_causas(dia, cantidad=3):
    total = dia["merma_kg"].sum()
    causas = (dia[dia["causa_merma"] != "SIN DATO"].groupby("causa_merma")["merma_kg"].sum()
              .sort_values(ascending=False).head(cantidad))
    return [{"causa": causa, "kg_merma": redondear(kg), "participacion_pct": redondear(100 * kg / total)}
            for causa, kg in causas.items()]


def lotes_fuera_de_meta(dia):
    fuera = dia[dia["fuera_de_meta"]].assign(exceso_pp=lambda d: d["merma_pct"] - d["meta_pct"])
    fuera = fuera.sort_values("exceso_pp", ascending=False)
    return [{"lote_id": f.lote_id, "proceso": f.proceso, "linea": f.linea, "turno": f.turno,
             "merma_pct": redondear(f.merma_pct), "meta_pct": f.meta_pct, "exceso_pp": redondear(f.exceso_pp)}
            for f in fuera.itertuples()]


def calcular_indicadores(validos, historico, fecha, metas, dias_comparacion=7,
                         calidad=None, turnos_recibidos=None, turnos_faltantes=None):
    """Arma el diccionario completo de indicadores del día."""
    dia = preparar(validos, metas)
    previo = historial_previo(historico, fecha, dias_comparacion)
    previo = preparar(previo, metas) if previo is not None and not previo.empty else None

    resumen = resumen_general(dia) if len(dia) else {"lotes": 0}
    promedio = promedio_periodo(previo)
    variacion = None
    if promedio and len(dia):
        variacion = {
            "kg_recibidos_pct": redondear(100 * (resumen["kg_recibidos"] / promedio["kg_recibidos_por_dia"] - 1)),
            "rendimiento_pp": diferencia(resumen["rendimiento_pct"], promedio["rendimiento_pct"]),
            "merma_pp": diferencia(resumen["merma_pct"], promedio["merma_pct"]),
            "meta_ponderada_pp": diferencia(resumen["meta_ponderada_pct"], promedio["meta_ponderada_pct"]),
            "lotes_fuera_de_meta_pp": diferencia(resumen["lotes_fuera_de_meta_pct"], promedio["lotes_fuera_de_meta_pct"]),
        }

    lista_fuera = lotes_fuera_de_meta(dia) if len(dia) else []
    return {
        "fecha": str(fecha),
        "dias_comparacion": dias_comparacion,
        "turnos_recibidos": list(turnos_recibidos or []),
        "turnos_faltantes": list(turnos_faltantes or []),
        "resumen": resumen,
        "promedio_7_dias": promedio,
        "variacion_vs_7_dias": variacion,
        "por_proceso": por_proceso(dia, previo, metas) if len(dia) else [],
        "por_linea": por_grupo(dia, "linea") if len(dia) else [],
        "por_turno": por_grupo(dia, "turno", ["Mañana", "Tarde", "Noche"]) if len(dia) else [],
        "linea_turno_con_mayor_desvio": peor_combinacion_linea_turno(dia) if len(dia) else None,
        "top_causas_merma": top_causas(dia) if len(dia) else [],
        "lotes_fuera_de_meta": lista_fuera[:MAXIMO_LOTES_EN_JSON],
        "lotes_fuera_de_meta_no_listados": max(0, len(lista_fuera) - MAXIMO_LOTES_EN_JSON),
        "calidad_datos": calidad or {},
    }
