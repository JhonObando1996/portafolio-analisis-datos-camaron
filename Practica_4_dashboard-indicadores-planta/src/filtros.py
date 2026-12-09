"""
filtros.py
Barra lateral de filtros compartida por todas las páginas.

Se dibuja UNA sola vez en app.py (antes de mostrar la página elegida), así
los filtros no se pierden al cambiar de página. El resultado se guarda en
st.session_state["contexto"] y cada página lo lee con obtener_contexto().
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from src import indicadores as ind

DIAS_POR_DEFECTO = 30   # al abrir, se muestran los últimos 30 días (para comparar con los 30 anteriores)


@dataclass
class Contexto:
    df: pd.DataFrame                 # lotes con todos los filtros
    df_anterior: pd.DataFrame        # mismo filtro, periodo anterior de igual duración
    df_completo: pd.DataFrame        # todos los lotes, sin filtros
    metas: dict
    fecha_inicio: date
    fecha_fin: date
    inicio_anterior: date
    fin_anterior: date
    fuente: str
    filtros: dict = field(default_factory=dict)


def _valores_por_defecto(df: pd.DataFrame) -> dict:
    fecha_max = df["fecha"].max().date()
    fecha_min = df["fecha"].min().date()
    inicio = max(fecha_min, fecha_max - timedelta(days=DIAS_POR_DEFECTO - 1))
    return {
        "f_fechas": (inicio, fecha_max),
        "f_procesos": [],
        "f_lineas": [],
        "f_turnos": [],
        "f_tallas": [],
    }


def _limpiar_filtros(valores: dict) -> None:
    for clave, valor in valores.items():
        st.session_state[clave] = valor


def barra_lateral(df: pd.DataFrame, fuente: str) -> Contexto:
    defectos = _valores_por_defecto(df)
    for clave, valor in defectos.items():
        st.session_state.setdefault(clave, valor)
    for proceso, meta in ind.METAS_MERMA_DEFECTO.items():
        st.session_state.setdefault(f"meta_{proceso}", meta)

    barra = st.sidebar
    barra.header("Filtros")
    fecha_min, fecha_max = df["fecha"].min().date(), df["fecha"].max().date()
    fechas = barra.date_input("Rango de fechas", key="f_fechas", min_value=fecha_min,
                              max_value=fecha_max, format="DD/MM/YYYY")
    # Mientras el usuario elige, el calendario devuelve solo la fecha de inicio
    if isinstance(fechas, (list, tuple)):
        fecha_inicio = fechas[0]
        fecha_fin = fechas[1] if len(fechas) > 1 else fechas[0]
    else:
        fecha_inicio = fecha_fin = fechas

    def opciones(columna, orden=None):
        valores = sorted(df[columna].dropna().unique())
        return [v for v in orden if v in valores] if orden else valores

    procesos = barra.multiselect("Proceso", opciones("proceso", ind.ORDEN_PROCESOS),
                                 key="f_procesos", placeholder="Todos")
    lineas = barra.multiselect("Línea", opciones("linea"), key="f_lineas", placeholder="Todas")
    turnos = barra.multiselect("Turno", opciones("turno", ind.ORDEN_TURNOS),
                               key="f_turnos", placeholder="Todos")
    tallas = barra.multiselect("Talla", opciones("talla"), key="f_tallas", placeholder="Todas")
    barra.button("Limpiar filtros", on_click=_limpiar_filtros, args=(defectos,),
                 width="stretch")

    filtrado = ind.filtrar(df, fecha_inicio, fecha_fin, procesos, lineas, turnos, tallas)
    inicio_ant, fin_ant = ind.periodo_anterior(fecha_inicio, fecha_fin)
    anterior = ind.filtrar(df, inicio_ant, fin_ant, procesos, lineas, turnos, tallas)

    barra.metric("Lotes con los filtros aplicados", ind.formato_numero(len(filtrado), 0))

    with barra.expander("Metas de merma por proceso (supuestos)"):
        st.caption("Merma máxima aceptable. Son supuestos del ejercicio; "
                   "en planta se toman de la ficha técnica o del cliente.")
        metas = {}
        for proceso in ind.ORDEN_PROCESOS:
            metas[proceso] = st.number_input(f"{proceso} (%)", key=f"meta_{proceso}",
                                             min_value=0.0, max_value=100.0, step=0.5, format="%.1f")

    barra.caption(f"Fuente: {fuente}")
    barra.caption("⚠️ Datos sintéticos, no provienen de ninguna empresa real.")

    contexto = Contexto(
        df=filtrado, df_anterior=anterior, df_completo=df, metas=metas,
        fecha_inicio=fecha_inicio, fecha_fin=fecha_fin,
        inicio_anterior=inicio_ant, fin_anterior=fin_ant, fuente=fuente,
        filtros={"procesos": procesos, "lineas": lineas, "turnos": turnos, "tallas": tallas},
    )
    st.session_state["contexto"] = contexto
    return contexto


def obtener_contexto() -> Contexto:
    """Lo usan las páginas para leer los datos filtrados."""
    return st.session_state["contexto"]


def exigir_datos(df: pd.DataFrame, minimo: int = 1) -> None:
    """Si los filtros no dejan datos suficientes, muestra un mensaje y detiene la página."""
    if len(df) < minimo:
        st.info("No hay lotes suficientes con los filtros elegidos. "
                "Amplía el rango de fechas o usa **Limpiar filtros** en la barra lateral.",
                icon="🔍")
        st.stop()


def texto_periodo(ctx: Contexto) -> str:
    return (f"{ctx.fecha_inicio:%d/%m/%Y} al {ctx.fecha_fin:%d/%m/%Y} · "
            f"comparado con {ctx.inicio_anterior:%d/%m/%Y} al {ctx.fin_anterior:%d/%m/%Y}")
