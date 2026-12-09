"""
indicadores.py
TODOS los cálculos del dashboard. Este módulo no importa Streamlit:
recibe DataFrames y devuelve números o tablas. Por eso se puede probar
con pytest sin abrir el navegador (ver tests/test_indicadores.py).

Convenciones:
  * Los porcentajes de la planta son PONDERADOS por kg:
        merma %       = Σ merma_kg / Σ peso_recibido_kg × 100
        rendimiento % = Σ peso_procesado_kg / Σ peso_recibido_kg × 100
    (un lote de 2.000 kg pesa más que uno de 300 kg).
  * Las comparaciones entre líneas, turnos u operadores se hacen siempre
    contra el promedio de su MISMO proceso: Pelado pierde ~46 % por
    naturaleza y Entero ~4 %.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

# Metas de merma máxima por proceso (SUPUESTOS para el ejercicio)
METAS_MERMA_DEFECTO = {"Entero": 6.0, "Cola": 38.0, "Pelado": 48.0}
ORDEN_PROCESOS = ["Entero", "Cola", "Pelado"]
ORDEN_TURNOS = ["Mañana", "Tarde", "Noche"]
MARGEN_AMARILLO_PP = 1.0      # semáforo: amarillo si está a menos de 1 punto de la meta
UMBRAL_PARETO = 80.0
D2_N2 = 1.128                 # constante d2 para rangos de 2 puntos (I-MR)
D4_N2 = 3.267                 # constante D4 para rangos de 2 puntos (I-MR)
CPK_OBJETIVO = 1.33


# ---------------------------------------------------------------------------
# Formato de números (estilo Ecuador / español: 1.234,5)
# ---------------------------------------------------------------------------
def formato_numero(valor, decimales: int = 1, sufijo: str = "") -> str:
    """1234567.891 -> '1.234.567,9'. Devuelve '-' si el valor no existe."""
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return "-"
    texto = f"{valor:,.{decimales}f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{texto}{sufijo}"


# ---------------------------------------------------------------------------
# Filtros y periodos
# ---------------------------------------------------------------------------
def filtrar(df: pd.DataFrame, fecha_inicio: date, fecha_fin: date,
            procesos=None, lineas=None, turnos=None, tallas=None) -> pd.DataFrame:
    """Aplica los filtros. Una lista vacía o None significa 'todos'."""
    fechas = df["fecha"].dt.date
    mascara = (fechas >= fecha_inicio) & (fechas <= fecha_fin)
    for columna, valores in (("proceso", procesos), ("linea", lineas),
                             ("turno", turnos), ("talla", tallas)):
        if valores:
            mascara &= df[columna].isin(valores)
    return df[mascara]


def periodo_anterior(fecha_inicio: date, fecha_fin: date) -> tuple[date, date]:
    """
    Periodo inmediatamente anterior y de la misma duración.
    Ej.: 01-11 al 30-11 (30 días) -> 02-10 al 31-10 (30 días).
    """
    dias = (fecha_fin - fecha_inicio).days + 1
    fin_anterior = fecha_inicio - timedelta(days=1)
    inicio_anterior = fin_anterior - timedelta(days=dias - 1)
    return inicio_anterior, fin_anterior


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
def _division(numerador: float, denominador: float) -> float:
    return numerador / denominador * 100 if denominador else float("nan")


def rendimiento_pct(df: pd.DataFrame) -> float:
    """Rendimiento ponderado = Σ procesado / Σ recibido × 100."""
    return _division(df["peso_procesado_kg"].sum(), df["peso_recibido_kg"].sum())


def merma_pct(df: pd.DataFrame) -> float:
    """Merma ponderada = Σ merma / Σ recibido × 100."""
    return _division(df["merma_kg"].sum(), df["peso_recibido_kg"].sum())


def meta_por_lote(df: pd.DataFrame, metas: dict) -> pd.Series:
    """Meta de merma de cada lote según su proceso."""
    return df["proceso"].map(metas)


def fuera_de_meta(df: pd.DataFrame, metas: dict) -> pd.Series:
    """True si el % de merma del lote supera la meta de su proceso."""
    return df["porcentaje_merma"] > meta_por_lote(df, metas)


def calcular_kpis(df: pd.DataFrame, metas: dict) -> dict:
    """Los 6 KPIs de la página de resumen."""
    lotes = len(df)
    return {
        "kg_recibidos": df["peso_recibido_kg"].sum(),
        "kg_procesados": df["peso_procesado_kg"].sum(),
        "rendimiento_pct": rendimiento_pct(df),
        "merma_pct": merma_pct(df),
        "lotes": lotes,
        "pct_fuera_meta": fuera_de_meta(df, metas).mean() * 100 if lotes else float("nan"),
    }


def variacion(actual: float, anterior: float, tipo: str = "relativa"):
    """
    Variación contra el periodo anterior.
      tipo 'relativa': (actual - anterior) / anterior × 100   -> para kg y lotes (%)
      tipo 'puntos'  : actual - anterior                      -> para indicadores en % (pp)
    Devuelve None si no hay periodo anterior con datos.
    """
    if anterior is None or actual is None or pd.isna(anterior) or pd.isna(actual):
        return None
    if tipo == "relativa":
        return (actual - anterior) / anterior * 100 if anterior else None
    return actual - anterior


# Definición de cada tarjeta: (clave, título, formato, tipo de variación, ¿bajar es bueno?)
TARJETAS = [
    ("kg_recibidos", "Kg recibidos", "kg", "relativa", False),
    ("kg_procesados", "Kg procesados", "kg", "relativa", False),
    ("rendimiento_pct", "Rendimiento", "pct", "puntos", False),
    ("merma_pct", "Merma", "pct", "puntos", True),
    ("lotes", "Lotes procesados", "entero", "relativa", False),
    ("pct_fuera_meta", "Lotes fuera de meta", "pct", "puntos", True),
]


def tarjetas_kpi(df_actual: pd.DataFrame, df_anterior: pd.DataFrame, metas: dict) -> list[dict]:
    """Valor formateado, variación formateada y sentido de cada tarjeta."""
    actual = calcular_kpis(df_actual, metas)
    anterior = calcular_kpis(df_anterior, metas) if len(df_anterior) else {}
    tarjetas = []
    for clave, titulo, formato, tipo, bajar_es_bueno in TARJETAS:
        valor = actual[clave]
        if formato == "kg":
            texto = formato_numero(valor, 0, " kg")
        elif formato == "pct":
            texto = formato_numero(valor, 1, " %")
        else:
            texto = formato_numero(valor, 0)

        delta = variacion(valor, anterior.get(clave), tipo)
        if delta is None:
            texto_delta = None
        else:
            unidad = " %" if tipo == "relativa" else " pp"
            texto_delta = ("+" if delta > 0 else "") + formato_numero(delta, 1, unidad)
        tarjetas.append({"titulo": titulo, "valor": texto, "delta": texto_delta,
                         "valor_delta": delta, "bajar_es_bueno": bajar_es_bueno})
    return tarjetas


# ---------------------------------------------------------------------------
# Semáforo por línea
# ---------------------------------------------------------------------------
def semaforo_lineas(df: pd.DataFrame, metas: dict,
                    margen_pp: float = MARGEN_AMARILLO_PP) -> pd.DataFrame:
    """
    Cada línea procesa una mezcla distinta de Entero, Cola y Pelado, así que
    su meta es la meta PONDERADA por los kg de cada proceso que recibió:
        meta_linea = Σ (kg recibidos × meta del proceso) / Σ kg recibidos
    Estado:
        rojo     -> merma > meta
        amarillo -> merma a menos de `margen_pp` puntos por debajo de la meta
        verde    -> merma con al menos `margen_pp` puntos de holgura
    """
    datos = df.assign(meta_kg=df["peso_recibido_kg"] * meta_por_lote(df, metas))
    tabla = datos.groupby("linea").agg(
        lotes=("lote_id", "count"),
        kg_recibidos=("peso_recibido_kg", "sum"),
        kg_merma=("merma_kg", "sum"),
        meta_kg=("meta_kg", "sum"),
    )
    tabla["merma_pct"] = tabla["kg_merma"] / tabla["kg_recibidos"] * 100
    # meta_kg ya está en "kg × %", por eso aquí NO se multiplica por 100
    tabla["meta_pct"] = tabla["meta_kg"] / tabla["kg_recibidos"]
    tabla["brecha_pp"] = tabla["merma_pct"] - tabla["meta_pct"]
    tabla["estado"] = np.select(
        [tabla["brecha_pp"] > 0, tabla["brecha_pp"] > -margen_pp],
        ["rojo", "amarillo"], default="verde")
    return tabla.reset_index()[["linea", "lotes", "merma_pct", "meta_pct", "brecha_pp", "estado"]]


# ---------------------------------------------------------------------------
# Estratificación
# ---------------------------------------------------------------------------
def desvio_vs_proceso(df: pd.DataFrame) -> pd.Series:
    """Puntos porcentuales que cada lote está sobre (+) o bajo (-) el promedio de su proceso."""
    return df["porcentaje_merma"] - df.groupby("proceso")["porcentaje_merma"].transform("mean")


def matriz_linea_turno(df: pd.DataFrame) -> pd.DataFrame:
    """Desvío promedio (pp) vs. su proceso, por línea (filas) y turno (columnas)."""
    datos = df.assign(desvio_pp=desvio_vs_proceso(df))
    matriz = datos.pivot_table(index="linea", columns="turno", values="desvio_pp", aggfunc="mean")
    return matriz.reindex(columns=[t for t in ORDEN_TURNOS if t in matriz.columns])


def pareto(df: pd.DataFrame, columna: str = "causa_merma",
           umbral: float = UMBRAL_PARETO) -> pd.DataFrame:
    """
    Tabla de Pareto por kg de merma: % y % acumulado.
    'vital' = la categoría entra antes de que el acumulado llegue al umbral
    (así se incluye la que cruza el 80 %).
    """
    tabla = (df.groupby(columna)
             .agg(lotes=("lote_id", "count"), kg_merma=("merma_kg", "sum"))
             .sort_values("kg_merma", ascending=False).reset_index())
    total = tabla["kg_merma"].sum()
    tabla["pct"] = tabla["kg_merma"] / total * 100 if total else 0.0
    tabla["pct_acumulado"] = tabla["pct"].cumsum()
    tabla["vital"] = (tabla["pct_acumulado"] - tabla["pct"]) < umbral
    return tabla


def ranking_operadores(df: pd.DataFrame, proceso: str, min_lotes: int = 5) -> pd.DataFrame:
    """
    Ranking de operadores de UN proceso por % de merma ponderado.
    Solo operadores con al menos `min_lotes` lotes (un solo lote malo no define a nadie).
    """
    datos = df[df["proceso"] == proceso]
    tabla = datos.groupby("operador_id").agg(
        lotes=("lote_id", "count"),
        kg_recibidos=("peso_recibido_kg", "sum"),
        kg_merma=("merma_kg", "sum"),
    )
    tabla = tabla[tabla["lotes"] >= min_lotes].copy()
    if tabla.empty:
        return tabla.reset_index()
    tabla["merma_pct"] = tabla["kg_merma"] / tabla["kg_recibidos"] * 100
    promedio = merma_pct(datos)
    tabla["diferencia_pp"] = tabla["merma_pct"] - promedio
    tabla["ranking"] = tabla["merma_pct"].rank(ascending=False, method="min").astype(int)
    return tabla.sort_values("ranking").reset_index()


# ---------------------------------------------------------------------------
# Producción
# ---------------------------------------------------------------------------
def produccion_diaria(df: pd.DataFrame) -> pd.DataFrame:
    """Kg procesados por día y promedio móvil de 7 días de calendario."""
    diario = (df.groupby(df["fecha"].dt.normalize())["peso_procesado_kg"].sum()
              .rename("kg_procesados"))
    if diario.empty:
        return diario.to_frame().assign(promedio_movil_7d=pd.Series(dtype=float))
    # Se completan los días sin producción con 0 para que la ventana sea de 7 días reales
    calendario = pd.date_range(diario.index.min(), diario.index.max(), freq="D")
    diario = diario.reindex(calendario, fill_value=0.0)
    tabla = diario.to_frame()
    tabla["promedio_movil_7d"] = tabla["kg_procesados"].rolling(7, min_periods=1).mean()
    tabla.index.name = "fecha"
    return tabla.reset_index()


def produccion_linea_turno(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby(["linea", "turno"])["peso_procesado_kg"].sum()
            .reset_index().rename(columns={"peso_procesado_kg": "kg_procesados"}))


def mezcla(df: pd.DataFrame, columna: str) -> pd.DataFrame:
    """Participación de cada categoría (proceso o talla) en los kg recibidos."""
    tabla = (df.groupby(columna)["peso_recibido_kg"].sum()
             .rename("kg_recibidos").reset_index())
    tabla["pct"] = tabla["kg_recibidos"] / tabla["kg_recibidos"].sum() * 100
    return tabla


def tendencia_semanal(df: pd.DataFrame) -> pd.DataFrame:
    """% de merma ponderado por semana (lunes) y proceso."""
    semana = df["fecha"].dt.to_period("W-SUN").dt.start_time
    tabla = (df.assign(semana=semana)
             .groupby(["semana", "proceso"])
             .agg(kg_recibidos=("peso_recibido_kg", "sum"), kg_merma=("merma_kg", "sum"),
                  lotes=("lote_id", "count"))
             .reset_index())
    tabla["merma_pct"] = tabla["kg_merma"] / tabla["kg_recibidos"] * 100
    return tabla


# ---------------------------------------------------------------------------
# Control estadístico: I-MR, reglas de Western Electric y Cpk
# ---------------------------------------------------------------------------
def limites_imr(valores) -> dict:
    """
    Gráfico de valores Individuales y Rango Móvil:
        MR_i  = |x_i - x_(i-1)|
        sigma = MR̄ / d2              (d2 = 1,128 para rangos de 2 puntos)
        LC    = x̄ ; LCS = x̄ + 3·sigma ; LCI = x̄ - 3·sigma (mínimo 0)
        MR: LCS = D4 · MR̄ = 3,267 · MR̄
    """
    x = np.asarray(valores, dtype=float)
    if len(x) < 2:
        raise ValueError("Se necesitan al menos 2 valores para calcular un I-MR.")
    rango_movil = np.abs(np.diff(x))
    mr_promedio = rango_movil.mean()
    sigma = mr_promedio / D2_N2
    centro = x.mean()
    return {
        "centro": centro,
        "sigma": sigma,
        "lcs": centro + 3 * sigma,
        "lci": max(centro - 3 * sigma, 0.0),
        "rango_movil": np.concatenate([[np.nan], rango_movil]),
        "mr_promedio": mr_promedio,
        "mr_lcs": D4_N2 * mr_promedio,
    }


def reglas_western_electric(z) -> list[set[int]]:
    """
    z = distancia de cada punto a la línea central, en sigmas.
    Devuelve, por punto, el conjunto de reglas que incumple:
      1: un punto más allá de 3σ
      2: 2 de 3 seguidos más allá de 2σ, del mismo lado
      3: 4 de 5 seguidos más allá de 1σ, del mismo lado
      4: 8 seguidos del mismo lado de la línea central
    """
    z = np.asarray(z, dtype=float)
    reglas = [set() for _ in z]
    for i in range(len(z)):
        if abs(z[i]) > 3:
            reglas[i].add(1)
        for lado in (1, -1):
            if i >= 2:
                puntos = [j for j in range(i - 2, i + 1) if lado * z[j] > 2]
                if len(puntos) >= 2:
                    for j in puntos:
                        reglas[j].add(2)
            if i >= 4:
                puntos = [j for j in range(i - 4, i + 1) if lado * z[j] > 1]
                if len(puntos) >= 4:
                    for j in puntos:
                        reglas[j].add(3)
            if i >= 7 and all(lado * z[j] > 0 for j in range(i - 7, i + 1)):
                for j in range(i - 7, i + 1):
                    reglas[j].add(4)
    return reglas


def tabla_imr(df: pd.DataFrame, proceso: str) -> tuple[pd.DataFrame, dict]:
    """Lotes de un proceso en orden cronológico, con rango móvil, z y reglas incumplidas."""
    datos = (df[df["proceso"] == proceso].sort_values(["fecha", "lote_id"])
             .reset_index(drop=True).copy())
    limites = limites_imr(datos["porcentaje_merma"])
    datos["rango_movil"] = limites["rango_movil"]
    z = (datos["porcentaje_merma"] - limites["centro"]) / limites["sigma"]
    reglas = reglas_western_electric(z)
    datos["reglas"] = [", ".join(f"R{r}" for r in sorted(s)) for s in reglas]
    datos["fuera_de_control"] = datos["reglas"] != ""
    datos["mr_fuera"] = datos["rango_movil"] > limites["mr_lcs"]
    return datos, limites


def capacidad_superior(valores, limite_superior: float) -> dict:
    """
    Capacidad con solo límite superior (menos merma siempre es mejor):
        Cpk = (LES - promedio) / (3 · sigma_dentro)    sigma_dentro = MR̄ / d2
        Ppk = (LES - promedio) / (3 · sigma_global)    sigma_global = desv. estándar
    """
    x = np.asarray(valores, dtype=float)
    media = x.mean()
    sigma_dentro = np.abs(np.diff(x)).mean() / D2_N2
    sigma_global = x.std(ddof=1)
    return {
        "promedio": media,
        "sigma_dentro": sigma_dentro,
        "sigma_global": sigma_global,
        "cpk": (limite_superior - media) / (3 * sigma_dentro),
        "ppk": (limite_superior - media) / (3 * sigma_global),
        "pct_fuera": (x > limite_superior).mean() * 100,
    }


def interpretar_cpk(cpk: float) -> str:
    """Explicación de una línea, para un jefe de planta."""
    if cpk >= CPK_OBJETIVO:
        return "Capaz: el proceso cumple la meta con margen; casi ningún lote la supera."
    if cpk >= 1.0:
        return "Apenas capaz: cumple, pero cualquier desajuste lo saca de la meta."
    if cpk >= 0:
        return ("No capaz: el promedio está demasiado cerca de la meta para lo que varía; "
                "una parte de los lotes la supera siempre.")
    return "No capaz: el promedio ya está por encima de la meta."


# ---------------------------------------------------------------------------
# Alertas automáticas
# ---------------------------------------------------------------------------
def generar_alertas(df: pd.DataFrame, metas: dict, df_anterior: pd.DataFrame | None = None,
                    maximo: int = 5) -> list[dict]:
    """
    Alertas en lenguaje sencillo, ordenadas por gravedad. Cada una es
    {"nivel": "error" | "aviso" | "info", "texto": str}.
    """
    alertas = []
    if df.empty:
        return alertas

    # 1) Combinación línea × turno que más se aleja de su proceso
    matriz = matriz_linea_turno(df)
    if matriz.notna().any().any():
        linea, turno = matriz.stack().idxmax()
        desvio = matriz.loc[linea, turno]
        if desvio >= 1.0:
            alertas.append({"nivel": "error", "texto":
                f"La línea {linea} en el turno {turno} tiene {formato_numero(desvio)} puntos "
                f"más de merma que el promedio de su proceso."})

    # 2) Lotes fuera de los límites de control (regla 1), en una sola alerta
    fuera_por_proceso = {}
    for proceso in ORDEN_PROCESOS:
        if (df["proceso"] == proceso).sum() >= 10:
            datos, _ = tabla_imr(df, proceso)
            fuera = int(datos["reglas"].str.contains("R1").sum())
            if fuera:
                fuera_por_proceso[proceso] = fuera
    if fuera_por_proceso:
        total = sum(fuera_por_proceso.values())
        detalle = ", ".join(f"{p}: {n}" for p, n in fuera_por_proceso.items())
        alertas.append({"nivel": "error", "texto":
            f"{total} lote{'s' if total > 1 else ''} fuera de los límites de control "
            f"({detalle}). Revisar en la página Control de proceso."})

    # 3) Proceso con más lotes sobre la meta
    pct_fuera = (df.assign(fuera=fuera_de_meta(df, metas))
                 .groupby("proceso")["fuera"].mean() * 100)
    if not pct_fuera.empty and pct_fuera.max() > 10:
        proceso = pct_fuera.idxmax()
        alertas.append({"nivel": "aviso", "texto":
            f"{proceso}: {formato_numero(pct_fuera.max(), 0)} % de los lotes supera la meta "
            f"de merma de {formato_numero(metas[proceso])} %."})

    # 4) Pocas causas vitales del Pareto
    tabla = pareto(df)
    if len(tabla) >= 2:
        top2 = tabla.head(2)
        alertas.append({"nivel": "info", "texto":
            f"{top2['causa_merma'].iat[0]} y {top2['causa_merma'].iat[1]} explican el "
            f"{formato_numero(top2['pct'].sum(), 0)} % de los kg de merma."})

    # 5) Cambio de la merma contra el periodo anterior
    if df_anterior is not None and len(df_anterior):
        cambio = variacion(merma_pct(df), merma_pct(df_anterior), "puntos")
        if cambio is not None and abs(cambio) >= 0.3:
            sentido = "subió" if cambio > 0 else "bajó"
            alertas.append({"nivel": "aviso" if cambio > 0 else "info", "texto":
                f"La merma {sentido} {formato_numero(abs(cambio))} puntos frente al periodo anterior."})

    orden = {"error": 0, "aviso": 1, "info": 2}
    alertas.sort(key=lambda a: orden[a["nivel"]])
    return alertas[:maximo]


# ---------------------------------------------------------------------------
# Calidad de datos (proyecto 1)
# ---------------------------------------------------------------------------
def resumen_calidad(incidencias: pd.DataFrame, resumen: pd.DataFrame) -> dict:
    """Indicadores clave de la hoja 'resumen' y conteo de incidencias por regla y acción."""
    valores = (resumen.dropna(subset=["indicador"])
               .set_index("indicador")["valor"])

    def valor(prefijo: str):
        coincidencias = valores[valores.index.astype(str).str.startswith(prefijo)]
        return pd.to_numeric(coincidencias.iloc[0], errors="coerce") if len(coincidencias) else np.nan

    por_regla = (incidencias.groupby(["regla", "descripcion", "accion"]).size()
                 .rename("cantidad").reset_index()
                 .sort_values(["regla", "accion"]))
    por_accion = incidencias["accion"].value_counts().rename_axis("accion").rename("cantidad").reset_index()
    return {
        "filas_originales": valor("Filas originales"),
        "filas_unicas": valor("Filas únicas"),
        "filas_limpias": valor("Filas limpias"),
        "filas_revision": valor("Filas enviadas a revisión"),
        "pct_utilizables": valor("% de filas utilizables"),
        "total_incidencias": len(incidencias),
        "por_regla": por_regla,
        "por_accion": por_accion,
    }


def tabla_detalle(df: pd.DataFrame, metas: dict) -> pd.DataFrame:
    """Tabla de lotes para la página de detalle y la descarga."""
    tabla = df.assign(
        meta_merma_pct=meta_por_lote(df, metas),
        fuera_de_meta=fuera_de_meta(df, metas),
        rendimiento_pct=df["peso_procesado_kg"] / df["peso_recibido_kg"] * 100,
    )
    columnas = ["lote_id", "fecha", "proceso", "linea", "turno", "talla", "operador_id",
                "causa_merma", "peso_recibido_kg", "peso_procesado_kg", "merma_kg",
                "porcentaje_merma", "meta_merma_pct", "rendimiento_pct", "fuera_de_meta"]
    tabla = tabla[columnas].sort_values(["fecha", "lote_id"], ascending=[False, True])
    tabla["fecha"] = tabla["fecha"].dt.date
    return tabla.reset_index(drop=True)
