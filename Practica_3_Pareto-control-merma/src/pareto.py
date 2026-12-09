"""
pareto.py
Análisis de Pareto de las causas de merma (principio 80/20) y
estratificación por línea y turno.

Idea del Pareto: ordenar las causas de mayor a menor impacto (kg perdidos)
y ver cuántas hacen falta para explicar el 80 % del problema. Esas son las
"pocas causas vitales" donde conviene concentrar el esfuerzo de mejora.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter

from estilo import (AZUL, GRIS, GRIS_OSCURO, NARANJA, ORDEN_PROCESOS,
                    ORDEN_TURNOS, ROJO, guardar)

UMBRAL_PARETO = 80.0  # %


def tabla_pareto(df: pd.DataFrame, columna: str = "causa_merma",
                 umbral: float = UMBRAL_PARETO) -> pd.DataFrame:
    """
    Tabla de Pareto: kg de merma por categoría, % y % acumulado.
    Una categoría es "vital" si, al llegar a ella, el acumulado anterior
    todavía no alcanzaba el umbral (así se incluye la causa que cruza el 80 %).
    """
    tabla = (
        df.groupby(columna)
        .agg(lotes=("lote_id", "count"), kg_merma=("merma_kg", "sum"))
        .sort_values("kg_merma", ascending=False)
        .reset_index()
    )
    tabla["pct"] = tabla["kg_merma"] / tabla["kg_merma"].sum() * 100
    tabla["pct_acumulado"] = tabla["pct"].cumsum()
    acumulado_previo = tabla["pct_acumulado"] - tabla["pct"]
    tabla["vital"] = acumulado_previo < umbral
    return tabla


def causas_vitales(df: pd.DataFrame, umbral: float = UMBRAL_PARETO) -> list[str]:
    """Devuelve las causas que, juntas, explican el `umbral` % de la merma (en kg)."""
    tabla = tabla_pareto(df, umbral=umbral)
    return tabla.loc[tabla["vital"], "causa_merma"].tolist()


def dibujar_pareto(ax, tabla: pd.DataFrame, titulo: str, columna: str = "causa_merma") -> None:
    """Dibuja un Pareto en el eje `ax`: barras (kg) + línea de % acumulado (eje derecho)."""
    x = np.arange(len(tabla))
    colores = [AZUL if v else GRIS for v in tabla["vital"]]
    ax.bar(x, tabla["kg_merma"] / 1000, color=colores, edgecolor="white", zorder=2)
    ax.set_xticks(x)
    ax.set_xticklabels(tabla[columna], rotation=35, ha="right")
    ax.set_ylabel("Merma (miles de kg)")
    ax.set_title(titulo)

    # Valor encima de cada barra
    for xi, kg in zip(x, tabla["kg_merma"]):
        ax.annotate(f"{kg / 1000:,.1f}", (xi, kg / 1000), ha="center", va="bottom",
                    fontsize=8, color=GRIS_OSCURO, xytext=(0, 2), textcoords="offset points")

    # Eje secundario con el % acumulado
    ax2 = ax.twinx()
    ax2.plot(x, tabla["pct_acumulado"], color=NARANJA, marker="o", lw=2, zorder=3)
    ax2.axhline(UMBRAL_PARETO, color=GRIS_OSCURO, ls="--", lw=1)
    ax2.set_ylim(0, 105)
    ax2.yaxis.set_major_formatter(PercentFormatter())
    ax2.set_ylabel("% acumulado de la merma")
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    for xi, pct in zip(x, tabla["pct_acumulado"]):
        ax2.annotate(f"{pct:.0f}%", (xi, pct), ha="center", va="bottom", fontsize=8,
                     color=NARANJA, fontweight="bold", xytext=(0, 5), textcoords="offset points",
                     bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none",
                               alpha=0.85))


def _leyenda_pareto(figura) -> None:
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    elementos = [
        Patch(color=AZUL, label="Causas vitales (hasta 80 %)"),
        Patch(color=GRIS, label="Resto de causas"),
        Line2D([], [], color=NARANJA, marker="o", label="% acumulado"),
        Line2D([], [], color=GRIS_OSCURO, ls="--", label="Umbral 80 %"),
    ]
    figura.legend(handles=elementos, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.02))


def generar_paretos(df: pd.DataFrame, carpeta: Path) -> dict[str, pd.DataFrame]:
    """Genera los 3 gráficos de Pareto y devuelve las tablas para exportar."""
    tablas = {}

    # 1) Pareto general
    tabla = tabla_pareto(df)
    tablas["general"] = tabla
    fig, ax = plt.subplots(figsize=(10, 5.5))
    dibujar_pareto(ax, tabla, "Pareto de causas de merma - planta completa (kg perdidos)")
    _leyenda_pareto(fig)
    fig.subplots_adjust(bottom=0.3)
    guardar(fig, carpeta / "01_pareto_causas.png")

    # 2) Un Pareto por proceso
    fig, ejes = plt.subplots(1, 3, figsize=(17, 5.5))
    for ax, proceso in zip(ejes, ORDEN_PROCESOS):
        t = tabla_pareto(df[df["proceso"] == proceso])
        tablas[f"proceso_{proceso}"] = t
        dibujar_pareto(ax, t, f"Proceso {proceso}")
    fig.suptitle("Pareto de causas de merma por proceso", fontsize=14, fontweight="bold")
    _leyenda_pareto(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 0.97))
    guardar(fig, carpeta / "02_pareto_por_proceso.png")

    # 3) Un Pareto por línea
    lineas = sorted(df["linea"].unique())
    fig, ejes = plt.subplots(2, 2, figsize=(14, 10))
    for ax, linea in zip(ejes.flat, lineas):
        t = tabla_pareto(df[df["linea"] == linea])
        tablas[f"linea_{linea}"] = t
        dibujar_pareto(ax, t, f"Línea {linea}")
    fig.suptitle("Pareto de causas de merma por línea", fontsize=14, fontweight="bold")
    _leyenda_pareto(fig)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    guardar(fig, carpeta / "03_pareto_por_linea.png")

    return tablas


def matriz_linea_turno(df: pd.DataFrame) -> pd.DataFrame:
    """
    Desvío promedio de merma (en puntos porcentuales) de cada combinación
    línea × turno respecto al promedio de SU proceso.
    Se resta el promedio del proceso a cada lote para no mezclar procesos:
    Pelado pierde ~45 % por naturaleza y Entero ~4 %.
    """
    promedio_proceso = df.groupby("proceso")["porcentaje_merma"].transform("mean")
    desvio = df.assign(desvio_pp=df["porcentaje_merma"] - promedio_proceso)
    return (
        desvio.pivot_table(index="linea", columns="turno", values="desvio_pp", aggfunc="mean")
        [ORDEN_TURNOS]
    )


def grafico_matriz_linea_turno(df: pd.DataFrame, carpeta: Path) -> pd.DataFrame:
    """Mapa de calor línea × turno del desvío de merma vs. el promedio del proceso."""
    matriz = matriz_linea_turno(df)
    lotes = df.pivot_table(index="linea", columns="turno", values="lote_id",
                           aggfunc="count")[ORDEN_TURNOS]

    limite = max(abs(matriz.values).max(), 0.5)
    fig, ax = plt.subplots(figsize=(7, 5))
    imagen = ax.imshow(matriz.values, cmap="RdBu_r", vmin=-limite, vmax=limite)
    ax.set_xticks(range(len(matriz.columns)), matriz.columns)
    ax.set_yticks(range(len(matriz.index)), matriz.index)
    ax.set_xlabel("Turno")
    ax.set_ylabel("Línea")
    ax.grid(False)
    for i in range(matriz.shape[0]):
        for j in range(matriz.shape[1]):
            valor = matriz.iat[i, j]
            ax.text(j, i, f"{valor:+.2f} pp\n({lotes.iat[i, j]} lotes)", ha="center", va="center",
                    fontsize=9, color="white" if abs(valor) > limite * 0.6 else "black",
                    fontweight="bold" if abs(valor) > limite * 0.6 else "normal")
    barra = fig.colorbar(imagen, ax=ax, shrink=0.85)
    barra.set_label("Desvío vs. promedio del proceso (puntos porcentuales)")
    ax.set_title("Merma por línea y turno\n(rojo = pierde más de lo esperado para su proceso)")
    # Recuadro en la celda con mayor desvío
    i_max, j_max = np.unravel_index(np.nanargmax(matriz.values), matriz.shape)
    ax.add_patch(plt.Rectangle((j_max - 0.5, i_max - 0.5), 1, 1, fill=False, ec=ROJO, lw=3))
    guardar(fig, carpeta / "04_matriz_linea_turno.png")
    return matriz
