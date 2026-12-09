"""
Paso 4 del flujo: 3 gráficos pequeños para el PDF (PNG).

Usan solo el diccionario de indicadores. Colores sobrios; el rojo se reserva para lo malo.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")                     # sin ventana: funciona en el Programador de tareas
import matplotlib.pyplot as plt           # noqa: E402

from indicadores import formato_numero    # noqa: E402

AZUL = "#1f4e79"
AZUL_CLARO = "#9dbad5"
GRIS = "#8c8c8c"
ROJO = "#c0392b"
TAMANO = (5.2, 2.6)


def _estilo(ax, titulo, eje_cuadricula="y"):
    ax.set_title(titulo, fontsize=10, loc="left", color="#222222")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=8)
    ax.grid(axis=eje_cuadricula, color="#e5e5e5", linewidth=0.6)
    ax.set_axisbelow(True)


def _guardar(fig, ruta):
    fig.tight_layout()
    fig.savefig(ruta, dpi=160)
    plt.close(fig)
    return Path(ruta)


def merma_por_proceso(indicadores, ruta):
    """Barras: merma del día por proceso; marca de la meta y del promedio de 7 días."""
    filas = indicadores["por_proceso"]
    procesos = [f["proceso"] for f in filas]
    posiciones = range(len(filas))
    colores = [ROJO if f["merma_pct"] > f["meta_pct"] else AZUL for f in filas]

    fig, ax = plt.subplots(figsize=TAMANO)
    barras = ax.bar(posiciones, [f["merma_pct"] for f in filas], width=0.55, color=colores, label="Día")
    for i, f in enumerate(filas):
        ax.hlines(f["meta_pct"], i - 0.38, i + 0.38, colors="#222222", linestyles="--", linewidth=1,
                  label="Meta" if i == 0 else None)
        if f["promedio_7_dias_pct"] is not None:
            ax.plot(i, f["promedio_7_dias_pct"], marker="D", color=GRIS, markersize=5,
                    linestyle="none", label="Promedio 7 días" if i == 0 else None)
    for barra, f in zip(barras, filas):
        ax.annotate(formato_numero(f["merma_pct"], sufijo=" %"), (barra.get_x() + barra.get_width() / 2, f["merma_pct"]),
                    xytext=(0, -11), textcoords="offset points", ha="center", fontsize=8, color="white",
                    fontweight="bold")
    ax.set_xticks(list(posiciones), procesos)
    ax.set_ylabel("% merma", fontsize=8)
    ax.set_ylim(0, max([f["meta_pct"] for f in filas] + [f["merma_pct"] for f in filas]) * 1.25)
    ax.legend(fontsize=7, frameon=False, loc="upper left", ncols=3)
    _estilo(ax, "Merma por proceso vs meta y promedio de 7 días")
    return _guardar(fig, ruta)


def desvio_linea_turno(indicadores, ruta):
    """Barras: puntos sobre (o bajo) la meta ponderada, por línea y por turno."""
    grupos = ([(f["linea"], f["diferencia_vs_meta_pp"]) for f in indicadores["por_linea"]]
              + [(None, None)]
              + [(f["turno"], f["diferencia_vs_meta_pp"]) for f in indicadores["por_turno"]])
    etiquetas = [g[0] or "" for g in grupos]
    valores = [g[1] or 0 for g in grupos]
    colores = [ROJO if v > 0 else AZUL_CLARO for v in valores]

    fig, ax = plt.subplots(figsize=TAMANO)
    ax.bar(range(len(grupos)), valores, color=colores, width=0.6)
    ax.axhline(0, color="#222222", linewidth=0.8)
    for i, (etiqueta, valor) in enumerate(grupos):
        if etiqueta:
            ax.annotate(formato_numero(valor), (i, valor), xytext=(0, 3 if valor >= 0 else -10),
                        textcoords="offset points", ha="center", fontsize=8)
    ax.set_xticks(range(len(grupos)), etiquetas)
    ax.set_ylabel("puntos vs meta", fontsize=8)
    margen = max(abs(v) for v in valores) * 1.35 or 1
    ax.set_ylim(-margen, margen)
    _estilo(ax, "Desvío de merma vs meta por línea y turno (pp)")
    return _guardar(fig, ruta)


def top_causas(indicadores, ruta):
    """Barras horizontales: kg de merma de las causas principales."""
    causas = list(reversed(indicadores["top_causas_merma"]))
    fig, ax = plt.subplots(figsize=(5.2, 1.9))
    ax.barh([c["causa"] for c in causas], [c["kg_merma"] for c in causas], color=AZUL, height=0.55)
    for i, c in enumerate(causas):
        ax.annotate(f"{formato_numero(c['kg_merma'], 0)} kg ({formato_numero(c['participacion_pct'], sufijo=' %')})",
                    (c["kg_merma"], i), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8)
    ax.set_xlim(0, max(c["kg_merma"] for c in causas) * 1.45)
    _estilo(ax, "Causas de merma más registradas (kg)", eje_cuadricula="x")
    return _guardar(fig, ruta)


def generar_graficos(indicadores, carpeta, fecha):
    """Crea los 3 gráficos. Devuelve {nombre: ruta}; si no hay datos devuelve {}."""
    if not indicadores["por_proceso"]:
        return {}
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = {
        "merma_proceso": merma_por_proceso(indicadores, carpeta / f"grafico_{fecha}_merma_proceso.png"),
        "desvio_linea_turno": desvio_linea_turno(indicadores, carpeta / f"grafico_{fecha}_linea_turno.png"),
    }
    if indicadores["top_causas_merma"]:
        rutas["top_causas"] = top_causas(indicadores, carpeta / f"grafico_{fecha}_causas.png")
    return rutas
