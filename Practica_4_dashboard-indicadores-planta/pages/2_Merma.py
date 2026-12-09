"""Página Merma: dónde y por qué se pierde producto."""

import streamlit as st

from src import graficos, indicadores as ind
from src.filtros import exigir_datos, obtener_contexto, texto_periodo

ctx = obtener_contexto()
st.title("Merma")
st.caption(texto_periodo(ctx))
exigir_datos(ctx.df)

# --- Pareto ---
tabla_pareto = ind.pareto(ctx.df)
st.plotly_chart(graficos.pareto(tabla_pareto), width="stretch")
vitales = tabla_pareto[tabla_pareto["vital"]]
st.caption(f"**{len(vitales)} de {len(tabla_pareto)} causas** explican el 80 % de los kg perdidos: "
           f"{', '.join(vitales['causa_merma'])}. Ahí conviene concentrar el plan de mejora.")
with st.expander("Ver tabla del Pareto"):
    vista = tabla_pareto.rename(columns={
        "causa_merma": "Causa", "lotes": "Lotes", "kg_merma": "Kg merma", "pct": "% del total",
        "pct_acumulado": "% acumulado", "vital": "Vital"})
    st.dataframe(vista.style
                 .format(precision=1, thousands=".", decimal=",",
                         subset=["Kg merma", "% del total", "% acumulado"])
                 .format(lambda v: "Sí" if v else "No", subset=["Vital"]),
                 hide_index=True, width="stretch")

# --- Mapa de calor ---
st.plotly_chart(graficos.mapa_calor_linea_turno(ind.matriz_linea_turno(ctx.df)), width="stretch")
st.caption("Cada lote se compara con el promedio de SU proceso (Pelado pierde ~46 % y Entero ~4 % por "
           "naturaleza). Rojo = esa combinación pierde más de lo esperado para lo que procesa.")

# --- Tendencia semanal ---
st.plotly_chart(graficos.tendencia_semanal(ind.tendencia_semanal(ctx.df), ctx.metas), width="stretch")
st.caption("Puntos rojos = semanas sobre la meta del proceso. Las semanas de inicio y fin "
           "del rango pueden estar incompletas.")

# --- Ranking de operadores ---
st.subheader("Ranking de operadores")
st.caption("Se compara a cada operador solo con los demás del mismo proceso. Sirve para decidir a "
           "quién apoyar con capacitación, no para sancionar: la merma también depende de la materia prima.")
procesos = [p for p in ind.ORDEN_PROCESOS if p in set(ctx.df["proceso"])]
col_proceso, col_minimo = st.columns([2, 1])
proceso = col_proceso.selectbox("Proceso", procesos,
                                index=procesos.index("Pelado") if "Pelado" in procesos else 0)
minimo = col_minimo.number_input("Mínimo de lotes por operador", min_value=1, max_value=30, value=5)
ranking = ind.ranking_operadores(ctx.df, proceso, minimo)
if ranking.empty:
    st.info("Ningún operador alcanza ese mínimo de lotes con los filtros actuales.")
else:
    st.plotly_chart(graficos.ranking_operadores(ranking, proceso), width="stretch")
