"""
capacidad.py
Capacidad del proceso: ¿el proceso, tal como funciona hoy, cumple la
especificación de merma de forma consistente?

Diferencia clave:
  * Límites de CONTROL (gráficos de control): los calcula el proceso a partir
    de sus datos. Dicen "esto es lo normal para este proceso".
  * Límites de ESPECIFICACIÓN (este módulo): los define el negocio / cliente.
    Dicen "esto es lo aceptable".

Como menos merma siempre es mejor, solo existe un límite superior (LES).
Por eso se calcula Cpk unilateral:

    Cpk = (LES - promedio) / (3 · sigma)

  Cpk >= 1,33 -> proceso capaz (casi nunca supera el límite)
  1,00 a 1,33 -> apenas capaz (cumple, pero sin margen)
  < 1,00      -> no capaz (una parte de los lotes supera el límite siempre)

Sigma "dentro" (MR̄ / d2) mide la variación de corto plazo -> Cpk.
Sigma "global" (desviación estándar de todos los datos) -> Ppk.
Si Ppk es bastante menor que Cpk, el proceso además se mueve en el tiempo.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from estilo import (AZUL, GRIS_OSCURO, NARANJA, ORDEN_PROCESOS, ROJO, VERDE, guardar,
                    margen_superior)

# SUPUESTOS: límites de especificación de % de merma por proceso.
# En una planta real se tomarían de la ficha técnica o del acuerdo con el cliente.
LIMITE_ESPECIFICACION_SUPERIOR = {
    "Entero": 6.0,
    "Cola": 38.0,
    "Pelado": 48.0,
}
CPK_OBJETIVO = 1.33
D2_N2 = 1.128


def interpretar_cpk(cpk: float) -> str:
    """Traduce el Cpk a lenguaje sencillo."""
    if cpk >= CPK_OBJETIVO:
        return "Capaz: el proceso cumple con margen."
    if cpk >= 1.0:
        return "Apenas capaz: cumple, pero cualquier desajuste lo saca de especificación."
    if cpk >= 0:
        return "No capaz: el promedio está demasiado cerca del límite para la variación que tiene."
    return "No capaz: el promedio ya está por encima del límite."


def calcular_capacidad(df: pd.DataFrame) -> pd.DataFrame:
    """Tabla con Cpk, Ppk y % de lotes fuera de especificación por proceso."""
    filas = []
    for proceso in ORDEN_PROCESOS:
        x = (df[df["proceso"] == proceso]
             .sort_values(["fecha", "lote_id"])["porcentaje_merma"].to_numpy())
        les = LIMITE_ESPECIFICACION_SUPERIOR[proceso]
        media = x.mean()
        sigma_dentro = np.abs(np.diff(x)).mean() / D2_N2
        sigma_global = x.std(ddof=1)
        cpk = (les - media) / (3 * sigma_dentro)
        ppk = (les - media) / (3 * sigma_global)
        filas.append({
            "proceso": proceso,
            "lotes": len(x),
            "LES_pct_merma": les,
            "promedio_pct": media,
            "sigma_dentro": sigma_dentro,
            "sigma_global": sigma_global,
            "Cpk": cpk,
            "Ppk": ppk,
            "lotes_fuera_espec": int((x > les).sum()),
            "pct_fuera_observado": (x > les).mean() * 100,
            "pct_fuera_esperado_normal": stats.norm.sf(les, media, sigma_global) * 100,
            # Promedio que haría falta para llegar a Cpk = 1,33 con la variación actual
            "promedio_necesario_cpk_133": les - 3 * CPK_OBJETIVO * sigma_dentro,
            "interpretacion": interpretar_cpk(cpk),
        })
    return pd.DataFrame(filas)


def grafico_capacidad(df: pd.DataFrame, tabla: pd.DataFrame, ruta: Path) -> None:
    """Histograma por proceso con la curva normal y el límite de especificación."""
    fig, ejes = plt.subplots(1, 3, figsize=(17, 5.5))
    for ax, fila in zip(ejes, tabla.itertuples()):
        x = df.loc[df["proceso"] == fila.proceso, "porcentaje_merma"]
        les = fila.LES_pct_merma

        # Barras: dentro de especificación en azul, fuera en rojo
        _, bordes, barras = ax.hist(x, bins=28, density=True, color=AZUL, alpha=0.75,
                                    edgecolor="white", label="Lotes")
        for barra, borde_izq in zip(barras, bordes[:-1]):
            if borde_izq >= les:
                barra.set_facecolor(ROJO)

        eje_x = np.linspace(min(x.min(), les) - fila.sigma_global,
                            max(x.max(), les) + fila.sigma_global, 300)
        ax.plot(eje_x, stats.norm.pdf(eje_x, fila.promedio_pct, fila.sigma_global),
                color=NARANJA, lw=2, label="Curva normal ajustada")
        ax.axvline(les, color=ROJO, ls="--", lw=2, label=f"LES = {les:.0f} % (supuesto)")
        ax.axvline(fila.promedio_pct, color=GRIS_OSCURO, lw=1.5,
                   label=f"Promedio = {fila.promedio_pct:.2f} %")

        color_cpk = ROJO if fila.Cpk < 1 else (NARANJA if fila.Cpk < CPK_OBJETIVO else VERDE)
        ax.text(0.02, 0.97,
                f"Cpk = {fila.Cpk:.2f}\nPpk = {fila.Ppk:.2f}\n"
                f"Fuera de especificación:\n{fila.pct_fuera_observado:.1f} % de los lotes",
                transform=ax.transAxes, va="top", fontsize=10, color=color_cpk,
                fontweight="bold",
                bbox=dict(boxstyle="round", facecolor="white", edgecolor=color_cpk))
        ax.set_title(f"Proceso {fila.proceso}")
        ax.set_xlabel("Merma del lote (%)")
        ax.set_ylabel("Densidad (proporción de lotes)")
        margen_superior(ax, 0.45)
        ax.legend(loc="upper right", fontsize=8)

    fig.suptitle("Capacidad del proceso: % de merma frente al límite de especificación",
                 fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    guardar(fig, ruta)
