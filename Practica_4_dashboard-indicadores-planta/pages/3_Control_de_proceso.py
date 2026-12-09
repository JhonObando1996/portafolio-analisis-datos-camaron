"""Página Control de proceso: ¿el proceso es estable y capaz?"""

import streamlit as st

from src import graficos, indicadores as ind
from src.filtros import exigir_datos, obtener_contexto, texto_periodo

ctx = obtener_contexto()
st.title("Control de proceso")
st.caption(texto_periodo(ctx))
exigir_datos(ctx.df)

procesos = [p for p in ind.ORDEN_PROCESOS if (ctx.df["proceso"] == p).sum() >= 10]
if not procesos:
    st.info("Se necesitan al menos 10 lotes de un proceso para un gráfico de control. "
            "Amplía el rango de fechas.", icon="🔍")
    st.stop()

proceso = st.segmented_control("Proceso", procesos, default=procesos[-1], key="proceso_control")
proceso = proceso or procesos[-1]

datos, limites = ind.tabla_imr(ctx.df, proceso)
meta = ctx.metas[proceso]
capacidad = ind.capacidad_superior(datos["porcentaje_merma"], meta)

# --- Indicadores de capacidad ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Cpk", ind.formato_numero(capacidad["cpk"], 2), border=True,
          help="Cpk = (meta − promedio) / (3 × sigma). Meta habitual: 1,33 o más.")
c2.metric("Merma promedio", ind.formato_numero(capacidad["promedio"], 1, " %"), border=True)
c3.metric("Lotes sobre la meta", ind.formato_numero(capacidad["pct_fuera"], 1, " %"), border=True)
c4.metric("Lotes con señal", ind.formato_numero(int(datos["fuera_de_control"].sum()), 0), border=True,
          help="Lotes que rompen alguna regla de Western Electric.")

mensaje = ind.interpretar_cpk(capacidad["cpk"])
(st.success if capacidad["cpk"] >= ind.CPK_OBJETIVO else st.warning)(
    f"**Cpk {ind.formato_numero(capacidad['cpk'], 2)} · {mensaje}**")

# --- I-MR ---
st.plotly_chart(graficos.grafico_imr(datos, limites, proceso), width="stretch")
st.caption("Los límites de control (LCS / LCI) los calcula el propio proceso: marcan la variación normal. "
           "La meta, en cambio, la define el negocio. Un proceso puede ser estable y aun así no cumplir la meta.")

with st.expander("¿Cómo se calculan los límites y qué significan los puntos rojos?"):
    st.markdown(f"""
- **Línea central (LC)** = promedio de la merma = {ind.formato_numero(limites['centro'], 2)} %
- **Sigma** = rango móvil promedio / 1,128 = {ind.formato_numero(limites['sigma'], 2)} pp
- **LCS / LCI** = LC ± 3 sigma = {ind.formato_numero(limites['lcs'], 2)} % / {ind.formato_numero(limites['lci'], 2)} %

Un punto es **rojo** si rompe alguna **regla de Western Electric**:
1. **R1:** un punto fuera de los límites (±3 sigma).
2. **R2:** 2 de 3 puntos seguidos más allá de 2 sigma, del mismo lado.
3. **R3:** 4 de 5 puntos seguidos más allá de 1 sigma, del mismo lado.
4. **R4:** 8 puntos seguidos del mismo lado de la línea central.
""")

# --- Distribución y lotes con señal ---
izquierda, derecha = st.columns(2)
with izquierda:
    st.plotly_chart(graficos.histograma_capacidad(datos["porcentaje_merma"], meta,
                                                  capacidad["promedio"]), width="stretch")
with derecha:
    st.subheader("Lotes con señal")
    senales = datos[datos["fuera_de_control"]]
    if senales.empty:
        st.success("Ningún lote rompe las reglas de Western Electric.")
    else:
        vista = (senales[["fecha", "lote_id", "linea", "turno", "causa_merma", "porcentaje_merma", "reglas"]]
                 .rename(columns={"fecha": "Fecha", "lote_id": "Lote", "linea": "Línea", "turno": "Turno",
                                  "causa_merma": "Causa", "porcentaje_merma": "% merma",
                                  "reglas": "Reglas"}))
        st.dataframe(vista.style
                     .format(precision=2, decimal=",", subset=["% merma"])
                     .format(lambda f: f.strftime("%d/%m/%Y"), subset=["Fecha"]),
                     hide_index=True, width="stretch", height=300)
