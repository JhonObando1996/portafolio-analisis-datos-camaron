"""
graficos.py
Funciones que reciben tablas ya calculadas (de indicadores.py) y devuelven
figuras de Plotly. No calculan indicadores: solo dibujan.

Estilo: pocos colores. Azul para los datos, gris para lo secundario y
ROJO solo para lo que está mal (fuera de meta o fuera de control).
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.indicadores import ORDEN_PROCESOS, ORDEN_TURNOS

AZUL = "#1f4e79"
AZUL_MEDIO = "#5b8cc0"
AZUL_CLARO = "#a9c6e8"
GRIS = "#9aa5b1"
GRIS_OSCURO = "#52606d"
ROJO = "#c0392b"
VERDE = "#2e7d32"
AMARILLO = "#e0a800"
TONOS_AZUL = [AZUL, AZUL_MEDIO, AZUL_CLARO, "#d4e3f3", "#7f9bb5", "#334e68"]


def _estilo(fig: go.Figure, titulo: str, alto: int = 380) -> go.Figure:
    """Formato común: título, fuente, separadores españoles (1.234,5) y márgenes."""
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15)),
        template="simple_white",
        height=alto,
        margin=dict(l=10, r=10, t=55, b=10),
        separators=",.",                # decimal ",", miles "."
        font=dict(family="sans-serif", size=12, color="#1f2933"),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        hoverlabel=dict(bgcolor="white"),
    )
    return fig


# ---------------------------------------------------------------------------
# Producción
# ---------------------------------------------------------------------------
def produccion_diaria(tabla: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=tabla["fecha"], y=tabla["kg_procesados"], name="Kg procesados del día",
                marker_color=AZUL_CLARO,
                hovertemplate="%{x|%d-%m-%Y}<br>%{y:,.0f} kg<extra></extra>")
    fig.add_scatter(x=tabla["fecha"], y=tabla["promedio_movil_7d"], name="Promedio móvil 7 días",
                    mode="lines", line=dict(color=AZUL, width=3),
                    hovertemplate="%{x|%d-%m-%Y}<br>Prom. 7 días: %{y:,.0f} kg<extra></extra>")
    fig.update_yaxes(title="Kg procesados", tickformat=",.0f")
    fig.update_xaxes(title="Fecha", tickformat="%d-%b")
    return _estilo(fig, "Producción diaria (kg procesados)")


def produccion_linea_turno(tabla: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for turno, color in zip(ORDEN_TURNOS, [AZUL, AZUL_MEDIO, AZUL_CLARO]):
        datos = tabla[tabla["turno"] == turno]
        fig.add_bar(x=datos["linea"], y=datos["kg_procesados"], name=turno, marker_color=color,
                    hovertemplate=f"{turno}<br>%{{x}}: %{{y:,.0f}} kg<extra></extra>")
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Kg procesados", tickformat=",.0f")
    fig.update_xaxes(title="Línea")
    return _estilo(fig, "Producción por línea y turno")


def mezcla(tabla: pd.DataFrame, columna: str, titulo: str) -> go.Figure:
    tabla = tabla.sort_values("kg_recibidos")
    fig = go.Figure(go.Bar(
        x=tabla["pct"], y=tabla[columna], orientation="h", marker_color=AZUL,
        text=[f"{p:,.1f} %".replace(".", ",") for p in tabla["pct"]], textposition="outside",
        customdata=tabla["kg_recibidos"],
        hovertemplate="%{y}: %{x:,.1f} % (%{customdata:,.0f} kg)<extra></extra>"))
    fig.update_xaxes(title="% de los kg recibidos", range=[0, tabla["pct"].max() * 1.25], ticksuffix=" %")
    fig.update_yaxes(title=None)
    return _estilo(fig, titulo, alto=320)


# ---------------------------------------------------------------------------
# Merma
# ---------------------------------------------------------------------------
def pareto(tabla: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    colores = [AZUL if v else GRIS for v in tabla["vital"]]
    fig.add_bar(x=tabla["causa_merma"], y=tabla["kg_merma"], marker_color=colores,
                name="Kg de merma (azul = causas vitales)",
                hovertemplate="%{x}<br>%{y:,.0f} kg<extra></extra>", secondary_y=False)
    fig.add_scatter(x=tabla["causa_merma"], y=tabla["pct_acumulado"], name="% acumulado",
                    mode="lines+markers+text", line=dict(color=GRIS_OSCURO, width=2),
                    text=[f"{p:.0f} %" for p in tabla["pct_acumulado"]], textposition="top center",
                    hovertemplate="%{x}<br>Acumulado: %{y:,.1f} %<extra></extra>", secondary_y=True)
    fig.add_scatter(x=[tabla["causa_merma"].iat[0], tabla["causa_merma"].iat[-1]], y=[80, 80],
                    mode="lines", line=dict(color=GRIS_OSCURO, dash="dash", width=1),
                    name="Umbral 80 %", hoverinfo="skip", secondary_y=True)
    fig.update_yaxes(title="Kg de merma", tickformat=",.0f", secondary_y=False)
    fig.update_yaxes(title="% acumulado", range=[0, 110], tickvals=[0, 20, 40, 60, 80, 100],
                     ticksuffix=" %", showgrid=False, secondary_y=True)
    return _estilo(fig, "Pareto de causas de merma", alto=420)


def mapa_calor_linea_turno(matriz: pd.DataFrame) -> go.Figure:
    limite = max(float(np.nanmax(np.abs(matriz.values))), 0.5)
    texto = [[f"{v:+.1f} pp".replace(".", ",") if pd.notna(v) else "-" for v in fila]
             for fila in matriz.values]
    fig = go.Figure(go.Heatmap(
        z=matriz.values, x=matriz.columns, y=matriz.index, text=texto, texttemplate="%{text}",
        textfont=dict(size=14), zmin=-limite, zmax=limite,
        colorscale=[[0, AZUL_MEDIO], [0.5, "#ffffff"], [1, ROJO]],
        colorbar=dict(title="pp"),
        hovertemplate="Línea %{y} · %{x}<br>%{text} vs. su proceso<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title="Línea")
    fig.update_xaxes(title="Turno", side="bottom")
    return _estilo(fig, "Merma por línea y turno (puntos sobre o bajo el promedio de su proceso)",
                   alto=380)


def tendencia_semanal(tabla: pd.DataFrame, metas: dict) -> go.Figure:
    procesos = [p for p in ORDEN_PROCESOS if p in set(tabla["proceso"])]
    fig = make_subplots(rows=1, cols=max(len(procesos), 1), subplot_titles=procesos,
                        horizontal_spacing=0.08)
    for i, proceso in enumerate(procesos, start=1):
        datos = tabla[tabla["proceso"] == proceso]
        sobre_meta = datos["merma_pct"] > metas[proceso]
        fig.add_scatter(x=datos["semana"], y=datos["merma_pct"], mode="lines+markers",
                        line=dict(color=AZUL, width=2),
                        marker=dict(color=np.where(sobre_meta, ROJO, AZUL), size=8),
                        name=proceso, showlegend=False, row=1, col=i,
                        hovertemplate="Semana del %{x|%d-%m}<br>Merma: %{y:,.1f} %<extra></extra>")
        fig.add_hline(y=metas[proceso], line=dict(color=ROJO, dash="dash", width=1),
                      annotation_text=f"Meta {metas[proceso]:.0f} %", annotation_position="top left",
                      row=1, col=i)
        fig.update_yaxes(ticksuffix=" %", row=1, col=i)
        fig.update_xaxes(tickformat="%d-%b", row=1, col=i)
    fig.update_yaxes(title="Merma semanal", row=1, col=1)
    return _estilo(fig, "Tendencia semanal de la merma por proceso (cada uno con su escala)", alto=380)


def ranking_operadores(tabla: pd.DataFrame, proceso: str) -> go.Figure:
    datos = tabla.sort_values("diferencia_pp")
    colores = [ROJO if d > 0 else AZUL for d in datos["diferencia_pp"]]
    fig = go.Figure(go.Bar(
        x=datos["diferencia_pp"], y=datos["operador_id"], orientation="h", marker_color=colores,
        customdata=np.stack([datos["merma_pct"], datos["lotes"]], axis=1),
        hovertemplate="%{y}<br>Merma %{customdata[0]:,.1f} % · %{customdata[1]} lotes"
                      "<br>%{x:+,.1f} pp vs. promedio<extra></extra>"))
    fig.add_vline(x=0, line=dict(color=GRIS_OSCURO, width=1))
    fig.update_xaxes(title=f"Puntos de merma sobre (+) o bajo (-) el promedio de {proceso}")
    fig.update_yaxes(title=None)
    return _estilo(fig, f"Operadores de {proceso}: merma frente al promedio del proceso",
                   alto=max(320, 22 * len(datos) + 120))


# ---------------------------------------------------------------------------
# Control de proceso
# ---------------------------------------------------------------------------
def grafico_imr(datos: pd.DataFrame, limites: dict, proceso: str) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.68, 0.32],
                        vertical_spacing=0.12,
                        subplot_titles=("Valores individuales (% de merma por lote)",
                                        "Rango móvil entre lotes seguidos"))
    x = np.arange(1, len(datos) + 1)
    datos_hover = np.stack([datos["lote_id"], datos["fecha"].dt.strftime("%d-%m-%Y"),
                            datos["linea"], datos["turno"], datos["reglas"]], axis=1)
    hover = ("Lote %{customdata[0]} · %{customdata[1]}<br>%{customdata[2]} · %{customdata[3]}"
             "<br>Merma: %{y:,.2f} %<br>Reglas: %{customdata[4]}<extra></extra>")

    normal = ~datos["fuera_de_control"]
    fig.add_scatter(x=x, y=datos["porcentaje_merma"], mode="lines", line=dict(color=AZUL_CLARO, width=1),
                    showlegend=False, hoverinfo="skip", row=1, col=1)
    fig.add_scatter(x=x[normal], y=datos.loc[normal, "porcentaje_merma"], mode="markers",
                    marker=dict(color=AZUL, size=5), name="Lote",
                    customdata=datos_hover[normal], hovertemplate=hover, row=1, col=1)
    fig.add_scatter(x=x[~normal], y=datos.loc[~normal, "porcentaje_merma"], mode="markers",
                    marker=dict(color=ROJO, size=9), name="Fuera de control",
                    customdata=datos_hover[~normal], hovertemplate=hover, row=1, col=1)

    for valor, nombre, estilo in ((limites["centro"], "LC", "solid"),
                                  (limites["lcs"], "LCS", "dash"),
                                  (limites["lci"], "LCI", "dash")):
        color = GRIS_OSCURO if nombre == "LC" else ROJO
        fig.add_hline(y=valor, line=dict(color=color, dash=estilo, width=1.5),
                      annotation_text=f"{nombre} {valor:,.2f} %".replace(".", ","),
                      annotation_position="top left", annotation_font_size=11, row=1, col=1)

    mr_fuera = datos["mr_fuera"].to_numpy()
    fig.add_scatter(x=x, y=datos["rango_movil"], mode="lines+markers", line=dict(color=AZUL_CLARO, width=1),
                    marker=dict(color=np.where(mr_fuera, ROJO, AZUL), size=np.where(mr_fuera, 8, 4)),
                    showlegend=False, hovertemplate="Rango móvil: %{y:,.2f} pp<extra></extra>", row=2, col=1)
    fig.add_hline(y=limites["mr_promedio"], line=dict(color=GRIS_OSCURO, width=1.5), row=2, col=1)
    fig.add_hline(y=limites["mr_lcs"], line=dict(color=ROJO, dash="dash", width=1.5),
                  annotation_text=f"LCS {limites['mr_lcs']:,.2f}".replace(".", ","),
                  annotation_position="top left", annotation_font_size=11, row=2, col=1)
    fig.update_yaxes(title="% merma", ticksuffix=" %", row=1, col=1)
    fig.update_yaxes(title="pp", row=2, col=1)
    fig.update_xaxes(title="Lotes en orden cronológico", row=2, col=1)
    return _estilo(fig, f"Gráfico de control I-MR · {proceso}", alto=560)


def histograma_capacidad(valores: pd.Series, limite: float, promedio: float) -> go.Figure:
    fig = go.Figure()
    dentro, fuera = valores[valores <= limite], valores[valores > limite]
    fig.add_histogram(x=dentro, name="Dentro de la meta", marker_color=AZUL, opacity=0.85,
                      xbins=dict(size=(valores.max() - valores.min()) / 30 or 1))
    fig.add_histogram(x=fuera, name="Sobre la meta", marker_color=ROJO, opacity=0.85,
                      xbins=dict(size=(valores.max() - valores.min()) / 30 or 1))
    fig.add_vline(x=limite, line=dict(color=ROJO, dash="dash", width=2),
                  annotation_text=f"Meta {limite:,.1f} %".replace(".", ","))
    fig.add_vline(x=promedio, line=dict(color=GRIS_OSCURO, width=1.5),
                  annotation_text="Promedio", annotation_position="top left")
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(title="% de merma del lote", ticksuffix=" %")
    fig.update_yaxes(title="Cantidad de lotes")
    return _estilo(fig, "Distribución de la merma frente a la meta", alto=340)


# ---------------------------------------------------------------------------
# Calidad de datos
# ---------------------------------------------------------------------------
def incidencias_por_regla(por_regla: pd.DataFrame) -> go.Figure:
    colores = {"Corregido automáticamente": AZUL, "Enviado a revisión": AMARILLO}
    fig = go.Figure()
    etiquetas = por_regla.assign(etiqueta=por_regla["regla"] + " · " + por_regla["descripcion"])
    orden = (etiquetas.groupby("etiqueta")["cantidad"].sum().sort_values().index.tolist())
    for accion, datos in etiquetas.groupby("accion"):
        fig.add_bar(y=datos["etiqueta"], x=datos["cantidad"], name=accion, orientation="h",
                    marker_color=colores.get(accion, GRIS),
                    hovertemplate="%{y}<br>%{x} incidencias<extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_yaxes(categoryorder="array", categoryarray=orden, title=None)
    fig.update_xaxes(title="Cantidad de incidencias")
    return _estilo(fig, "Incidencias por regla de calidad", alto=max(420, 26 * len(orden) + 120))
