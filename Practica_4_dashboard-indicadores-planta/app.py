"""
app.py
Punto de entrada del dashboard:  streamlit run app.py

1. Configura la página y carga los datos (con caché).
2. Dibuja la barra lateral de filtros (compartida por todas las páginas).
3. Define el menú de páginas y muestra la elegida.
   La primera página, "Resumen", está definida aquí mismo (función resumen()).
"""

import streamlit as st

from src import indicadores as ind
from src.datos import cargar_lotes
from src.filtros import barra_lateral, exigir_datos, obtener_contexto, texto_periodo

st.set_page_config(page_title="Indicadores de planta", page_icon="🦐", layout="wide",
                   initial_sidebar_state="auto")

ICONOS_SEMAFORO = {"verde": "🟢", "amarillo": "🟡", "rojo": "🔴"}
TEXTO_SEMAFORO = {"verde": "Bajo la meta, con margen", "amarillo": "Cerca de la meta",
                  "rojo": "Sobre la meta"}


def resumen() -> None:
    """Página de inicio: cómo va la planta en 30 segundos."""
    ctx = obtener_contexto()
    st.title("🦐 Resumen de planta")
    st.caption(texto_periodo(ctx))
    exigir_datos(ctx.df)

    # --- Tarjetas de KPI (2 filas de 3: se leen bien también en el celular) ---
    tarjetas = ind.tarjetas_kpi(ctx.df, ctx.df_anterior, ctx.metas)
    for fila in (tarjetas[:3], tarjetas[3:]):
        columnas = st.columns(3)
        for columna, t in zip(columnas, fila):
            columna.metric(t["titulo"], t["valor"], t["delta"], border=True,
                           delta_color="inverse" if t["bajar_es_bueno"] else "normal",
                           help="Variación contra el periodo anterior de la misma duración. "
                                + ("En este indicador, que baje es bueno (verde)."
                                   if t["bajar_es_bueno"] else ""))
    if ctx.df_anterior.empty:
        st.caption("No hay datos del periodo anterior para comparar.")
    metas_texto = " · ".join(f"{p} {ind.formato_numero(m)} %" for p, m in ctx.metas.items())
    st.caption(f"**Metas de merma (supuestos):** {metas_texto}. Se cambian en la barra lateral.")

    izquierda, derecha = st.columns([1, 1.3], gap="large")

    # --- Semáforo por línea ---
    with izquierda:
        st.subheader("Semáforo por línea")
        st.caption("Merma de cada línea frente a su meta, ponderada por la mezcla de procesos que trabajó.")
        for fila in ind.semaforo_lineas(ctx.df, ctx.metas).itertuples():
            st.markdown(
                f"{ICONOS_SEMAFORO[fila.estado]} **Línea {fila.linea}** · "
                f"merma {ind.formato_numero(fila.merma_pct)} % · meta {ind.formato_numero(fila.meta_pct)} % "
                f"({'+' if fila.brecha_pp > 0 else ''}{ind.formato_numero(fila.brecha_pp)} pp) · "
                f"*{TEXTO_SEMAFORO[fila.estado]}*")

    # --- Alertas automáticas ---
    with derecha:
        st.subheader("Alertas")
        alertas = ind.generar_alertas(ctx.df, ctx.metas, ctx.df_anterior)
        if not alertas:
            st.success("Sin alertas con los filtros actuales.")
        mostrar = {"error": st.error, "aviso": st.warning, "info": st.info}
        iconos = {"error": "🚨", "aviso": "⚠️", "info": "ℹ️"}
        for alerta in alertas:
            mostrar[alerta["nivel"]](alerta["texto"], icon=iconos[alerta["nivel"]])


# --- Datos, filtros y navegación ---------------------------------------------
lotes, fuente = cargar_lotes()
barra_lateral(lotes, fuente)

pagina = st.navigation([
    st.Page(resumen, title="Resumen", icon=":material/dashboard:", default=True),
    st.Page("pages/1_Produccion.py", url_path="produccion", title="Producción", icon=":material/factory:"),
    st.Page("pages/2_Merma.py", url_path="merma", title="Merma", icon=":material/trending_down:"),
    st.Page("pages/3_Control_de_proceso.py", url_path="control-de-proceso", title="Control de proceso", icon=":material/monitoring:"),
    st.Page("pages/4_Calidad_de_datos.py", url_path="calidad-de-datos", title="Calidad de datos", icon=":material/fact_check:"),
    st.Page("pages/5_Detalle_de_lotes.py", url_path="detalle-de-lotes", title="Detalle de lotes", icon=":material/table:"),
])
pagina.run()
