"""Página Producción: cuánto se produce, dónde y de qué."""

import streamlit as st

from src import graficos, indicadores as ind
from src.filtros import exigir_datos, obtener_contexto, texto_periodo

ctx = obtener_contexto()
st.title("Producción")
st.caption(texto_periodo(ctx))
exigir_datos(ctx.df)

st.plotly_chart(graficos.produccion_diaria(ind.produccion_diaria(ctx.df)), width="stretch")
st.caption("Las barras muestran cada día; la línea suaviza el ruido diario con el promedio de los "
           "últimos 7 días calendario (los días sin producción cuentan como 0).")

st.plotly_chart(graficos.produccion_linea_turno(ind.produccion_linea_turno(ctx.df)), width="stretch")

izquierda, derecha = st.columns(2)
with izquierda:
    st.plotly_chart(graficos.mezcla(ind.mezcla(ctx.df, "proceso"), "proceso",
                                    "Mezcla de procesos (kg recibidos)"), width="stretch")
with derecha:
    st.plotly_chart(graficos.mezcla(ind.mezcla(ctx.df, "talla"), "talla",
                                    "Mezcla de tallas (kg recibidos)"), width="stretch")
st.caption("La mezcla importa: si sube la proporción de Pelado, la merma total de la planta sube "
           "aunque cada proceso trabaje igual de bien.")
