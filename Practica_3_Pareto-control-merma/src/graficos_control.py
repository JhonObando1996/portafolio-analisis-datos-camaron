"""
graficos_control.py
Gráficos de control (Control Estadístico de Procesos, SPC) del % de merma.

Un gráfico de control responde: ¿la variación que veo es la normal del
proceso (causas comunes) o pasó algo especial (causa asignable)?
Para eso dibuja una línea central (LC) y límites de control (LCS / LCI)
calculados con los PROPIOS datos del proceso (a ±3 sigma).

Se generan, por cada proceso (Entero, Cola, Pelado), porque cada uno tiene
un nivel de merma distinto:
  * I-MR : valores Individuales (cada lote) + Rango Móvil entre lotes seguidos.
  * X̄-R  : promedio diario (X̄) + rango diario (R), con los lotes del día
           como subgrupo.

Constantes estándar (tablas de SPC, dependen del tamaño de subgrupo n):
  d2 : relaciona el rango promedio con sigma   ->  sigma = R̄ / d2
  A2 : 3 / (d2 * raíz(n))                     ->  límites de X̄ = X̿ ± A2·R̄
  D3, D4 : límites del gráfico de rangos      ->  LCI_R = D3·R̄ ; LCS_R = D4·R̄
"""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from estilo import (AZUL, AZUL_CLARO, GRIS, GRIS_OSCURO, ORDEN_PROCESOS, ROJO, guardar,
                    margen_superior)

# Tabla de constantes para gráficos de control por tamaño de subgrupo n
#            n:  d2      D3      D4      A2
CONSTANTES = {
    2:  (1.128, 0.000, 3.267, 1.880),
    3:  (1.693, 0.000, 2.574, 1.023),
    4:  (2.059, 0.000, 2.282, 0.729),
    5:  (2.326, 0.000, 2.114, 0.577),
    6:  (2.534, 0.000, 2.004, 0.483),
    7:  (2.704, 0.076, 1.924, 0.419),
    8:  (2.847, 0.136, 1.864, 0.373),
    9:  (2.970, 0.184, 1.816, 0.337),
    10: (3.078, 0.223, 1.777, 0.308),
    11: (3.173, 0.256, 1.744, 0.285),
    12: (3.258, 0.283, 1.717, 0.266),
    13: (3.336, 0.307, 1.693, 0.249),
    14: (3.407, 0.328, 1.672, 0.235),
    15: (3.472, 0.347, 1.653, 0.223),
}
D2_N2 = CONSTANTES[2][0]   # 1.128: el rango móvil compara 2 lotes seguidos
D4_N2 = CONSTANTES[2][2]   # 3.267

NOMBRES_REGLAS = {
    1: "R1: 1 punto fuera de ±3σ",
    2: "R2: 2 de 3 más allá de 2σ (mismo lado)",
    3: "R3: 4 de 5 más allá de 1σ (mismo lado)",
    4: "R4: 8 seguidos del mismo lado",
}


# ---------------------------------------------------------------------------
# Reglas de Western Electric
# ---------------------------------------------------------------------------
def reglas_western_electric(z: np.ndarray) -> list[set[int]]:
    """
    Recibe cada punto expresado en "sigmas desde la línea central" (z) y
    devuelve, para cada punto, el conjunto de reglas que incumple.

      Regla 1: un punto más allá de 3σ.
      Regla 2: 2 de 3 puntos seguidos más allá de 2σ, del mismo lado.
      Regla 3: 4 de 5 puntos seguidos más allá de 1σ, del mismo lado.
      Regla 4: 8 puntos seguidos del mismo lado de la línea central.

    En las reglas 2 a 4 se marcan los puntos que forman el patrón.
    Trabajar con z permite usar la misma función para límites fijos (I-MR)
    y para límites que cambian con el tamaño del subgrupo (X̄-R).
    """
    n = len(z)
    reglas = [set() for _ in range(n)]

    for i in range(n):
        # Regla 1
        if abs(z[i]) > 3:
            reglas[i].add(1)

        for lado in (1, -1):  # 1 = arriba de la LC, -1 = abajo
            # Regla 2: ventana de 3 puntos que termina en i
            if i >= 2:
                ventana = range(i - 2, i + 1)
                mas_alla = [j for j in ventana if lado * z[j] > 2]
                if len(mas_alla) >= 2:
                    for j in mas_alla:
                        reglas[j].add(2)
            # Regla 3: ventana de 5 puntos que termina en i
            if i >= 4:
                ventana = range(i - 4, i + 1)
                mas_alla = [j for j in ventana if lado * z[j] > 1]
                if len(mas_alla) >= 4:
                    for j in mas_alla:
                        reglas[j].add(3)
            # Regla 4: 8 puntos seguidos del mismo lado
            if i >= 7 and all(lado * z[j] > 0 for j in range(i - 7, i + 1)):
                for j in range(i - 7, i + 1):
                    reglas[j].add(4)
    return reglas


def _texto_reglas(conjunto: set[int]) -> str:
    return "; ".join(NOMBRES_REGLAS[r] for r in sorted(conjunto))


# ---------------------------------------------------------------------------
# Gráfico I-MR (individuales y rango móvil)
# ---------------------------------------------------------------------------
def calcular_imr(valores: np.ndarray) -> dict:
    """
    Fórmulas I-MR:
      MR_i  = |x_i - x_(i-1)|              (rango móvil entre lotes seguidos)
      sigma = MR̄ / d2   con d2 = 1,128      (n = 2 porque compara 2 lotes)
      I : LC = x̄ ; LCS = x̄ + 3·sigma ; LCI = x̄ - 3·sigma   (3/1,128 = 2,66·MR̄)
      MR: LC = MR̄ ; LCS = D4·MR̄ = 3,267·MR̄ ; LCI = D3·MR̄ = 0
    """
    rango_movil = np.abs(np.diff(valores))
    mr_promedio = rango_movil.mean()
    sigma = mr_promedio / D2_N2
    centro = valores.mean()
    return {
        "centro": centro,
        "sigma": sigma,
        "lcs": centro + 3 * sigma,
        "lci": max(centro - 3 * sigma, 0.0),  # la merma no puede ser negativa
        "rango_movil": np.concatenate([[np.nan], rango_movil]),
        "mr_promedio": mr_promedio,
        "mr_lcs": D4_N2 * mr_promedio,
    }


def grafico_imr(df_proceso: pd.DataFrame, proceso: str, ruta: Path) -> pd.DataFrame:
    """Dibuja el I-MR de un proceso y devuelve la tabla de puntos fuera de control."""
    datos = df_proceso.sort_values(["fecha", "lote_id"]).reset_index(drop=True)
    x = datos["porcentaje_merma"].to_numpy()
    lim = calcular_imr(x)
    z = (x - lim["centro"]) / lim["sigma"]
    reglas = reglas_western_electric(z)
    alerta = np.array([bool(r) for r in reglas])
    mr_alerta = lim["rango_movil"] > lim["mr_lcs"]
    indice = np.arange(len(x))

    fig, (ax_i, ax_mr) = plt.subplots(2, 1, figsize=(14, 8), sharex=True,
                                      gridspec_kw={"height_ratios": [2, 1]})

    # --- Gráfico I ---
    ax_i.plot(indice, x, color=AZUL_CLARO, lw=0.8, zorder=1)
    ax_i.scatter(indice[~alerta], x[~alerta], s=10, color=AZUL, zorder=2, label="Lote")
    ax_i.scatter(indice[alerta], x[alerta], s=28, color=ROJO, zorder=3,
                 label="Rompe una regla de Western Electric")
    ax_i.axhline(lim["centro"], color=GRIS_OSCURO, lw=1.5, label=f"LC = {lim['centro']:.2f} %")
    ax_i.axhline(lim["lcs"], color=ROJO, ls="--", lw=1.2, label=f"LCS = {lim['lcs']:.2f} %")
    ax_i.axhline(lim["lci"], color=ROJO, ls="--", lw=1.2, label=f"LCI = {lim['lci']:.2f} %")
    for k in (1, 2):  # zonas de 1 y 2 sigma (usadas por las reglas 2 y 3)
        for signo in (1, -1):
            ax_i.axhline(lim["centro"] + signo * k * lim["sigma"], color=GRIS, ls=":", lw=0.8)
    ax_i.set_ylabel("Merma del lote (%)")
    ax_i.set_title(f"Gráfico I-MR - % de merma por lote - proceso {proceso} "
                   f"({alerta.sum()} de {len(x)} lotes con señal)")
    margen_superior(ax_i)
    ax_i.legend(loc="upper left", ncol=3, fontsize=8)

    # --- Gráfico MR ---
    mr = lim["rango_movil"]
    ax_mr.plot(indice, mr, color=AZUL_CLARO, lw=0.8)
    ax_mr.scatter(indice[~mr_alerta], mr[~mr_alerta], s=8, color=AZUL)
    ax_mr.scatter(indice[mr_alerta], mr[mr_alerta], s=24, color=ROJO)
    ax_mr.axhline(lim["mr_promedio"], color=GRIS_OSCURO, lw=1.5,
                  label=f"MR̄ = {lim['mr_promedio']:.2f} pp")
    ax_mr.axhline(lim["mr_lcs"], color=ROJO, ls="--", lw=1.2,
                  label=f"LCS = {lim['mr_lcs']:.2f} pp")
    ax_mr.set_ylabel("Rango móvil (pp)")
    ax_mr.set_xlabel("Lotes en orden cronológico (las etiquetas indican la fecha)")
    margen_superior(ax_mr, 0.25)
    ax_mr.legend(loc="upper left", ncol=2, fontsize=8)

    # Etiquetas del eje X con la fecha del primer lote de cada mes
    primer_lote_mes = datos.groupby(datos["fecha"].dt.to_period("M")).head(1)
    ax_mr.set_xticks(primer_lote_mes.index,
                     primer_lote_mes["fecha"].dt.strftime("%d-%b-%Y"))
    fig.tight_layout()
    guardar(fig, ruta)

    # --- Tabla de señales ---
    filas = datos.loc[alerta, ["fecha", "lote_id", "linea", "turno", "causa_merma"]].copy()
    filas.insert(0, "grafico", "I-MR")
    filas.insert(1, "proceso", proceso)
    filas["valor_pct_merma"] = x[alerta].round(2)
    filas["regla_incumplida"] = [_texto_reglas(reglas[i]) for i in np.where(alerta)[0]]
    limites = {"proceso": proceso, "grafico": "I-MR", "LC": lim["centro"], "LCS": lim["lcs"],
               "LCI": lim["lci"], "sigma": lim["sigma"], "MR_promedio": lim["mr_promedio"],
               "LCS_MR": lim["mr_lcs"], "puntos": len(x), "puntos_con_senal": int(alerta.sum())}
    return filas, limites


# ---------------------------------------------------------------------------
# Gráfico X̄-R (promedio y rango diario)
# ---------------------------------------------------------------------------
def calcular_xbar_r(df_proceso: pd.DataFrame) -> pd.DataFrame:
    """
    Subgrupo = los lotes de un mismo día. Como cada día tiene un número
    distinto de lotes (n), se usan límites variables:

      Fórmulas clásicas (n constante):
        X̄ : LC = X̿ ; LCS/LCI = X̿ ± A2·R̄
        R  : LC = R̄ ; LCS = D4·R̄ ; LCI = D3·R̄

      Adaptación a n variable (método estándar):
        sigma = promedio de (R_i / d2(n_i))        -> una sola sigma del proceso
        X̄ : LCS/LCI_i = X̿ ± 3·sigma / raíz(n_i)    (equivale a A2(n_i)·R̄(n_i))
        R  : LC_i = d2(n_i)·sigma ; LCS_i = D4(n_i)·LC_i ; LCI_i = D3(n_i)·LC_i

      Los días con un solo lote no tienen rango y se excluyen.
    """
    diario = (
        df_proceso.groupby("fecha")["porcentaje_merma"]
        .agg(n="count", promedio="mean", rango=lambda s: s.max() - s.min())
        .reset_index()
    )
    diario = diario[diario["n"] >= 2].copy()
    diario["n_tabla"] = diario["n"].clip(upper=max(CONSTANTES))
    d2 = diario["n_tabla"].map(lambda n: CONSTANTES[n][0])
    d3 = diario["n_tabla"].map(lambda n: CONSTANTES[n][1])
    d4 = diario["n_tabla"].map(lambda n: CONSTANTES[n][2])

    sigma = (diario["rango"] / d2).mean()
    gran_promedio = (diario["promedio"] * diario["n"]).sum() / diario["n"].sum()

    diario["LC"] = gran_promedio
    diario["sigma_xbar"] = sigma / np.sqrt(diario["n"])
    diario["LCS"] = gran_promedio + 3 * diario["sigma_xbar"]
    diario["LCI"] = gran_promedio - 3 * diario["sigma_xbar"]
    diario["R_LC"] = d2 * sigma
    diario["R_LCS"] = d4 * diario["R_LC"]
    diario["R_LCI"] = d3 * diario["R_LC"]
    diario["z"] = (diario["promedio"] - gran_promedio) / diario["sigma_xbar"]
    diario.attrs["sigma"] = sigma
    return diario.reset_index(drop=True)


def grafico_xbar_r(df_proceso: pd.DataFrame, proceso: str, ruta: Path):
    """Dibuja el X̄-R diario de un proceso y devuelve (señales, límites)."""
    d = calcular_xbar_r(df_proceso)
    reglas = reglas_western_electric(d["z"].to_numpy())
    alerta = np.array([bool(r) for r in reglas])
    r_alerta = (d["rango"] > d["R_LCS"]).to_numpy()
    fechas = d["fecha"]

    fig, (ax_x, ax_r) = plt.subplots(2, 1, figsize=(14, 8), sharex=True,
                                     gridspec_kw={"height_ratios": [2, 1]})

    # --- X̄ ---
    ax_x.plot(fechas, d["promedio"], color=AZUL_CLARO, lw=1)
    ax_x.scatter(fechas[~alerta], d["promedio"][~alerta], s=16, color=AZUL, zorder=2,
                 label="Promedio del día")
    ax_x.scatter(fechas[alerta], d["promedio"][alerta], s=36, color=ROJO, zorder=3,
                 label="Rompe una regla de Western Electric")
    ax_x.axhline(d["LC"].iat[0], color=GRIS_OSCURO, lw=1.5, label=f"LC = {d['LC'].iat[0]:.2f} %")
    ax_x.step(fechas, d["LCS"], where="mid", color=ROJO, ls="--", lw=1.1,
              label="LCS / LCI (varían según lotes del día)")
    ax_x.step(fechas, d["LCI"], where="mid", color=ROJO, ls="--", lw=1.1)
    ax_x.set_ylabel("Merma promedio del día (%)")
    ax_x.set_title(f"Gráfico X̄-R - % de merma promedio diario - proceso {proceso} "
                   f"({alerta.sum()} de {len(d)} días con señal)")
    margen_superior(ax_x)
    ax_x.legend(loc="upper left", ncol=2, fontsize=8)

    # --- R ---
    ax_r.plot(fechas, d["rango"], color=AZUL_CLARO, lw=1)
    ax_r.scatter(fechas[~r_alerta], d["rango"][~r_alerta], s=12, color=AZUL)
    ax_r.scatter(fechas[r_alerta], d["rango"][r_alerta], s=30, color=ROJO)
    ax_r.step(fechas, d["R_LC"], where="mid", color=GRIS_OSCURO, lw=1.2, label="LC del rango")
    ax_r.step(fechas, d["R_LCS"], where="mid", color=ROJO, ls="--", lw=1.1, label="LCS del rango")
    ax_r.set_ylabel("Rango del día (pp)")
    ax_r.set_xlabel("Fecha")
    ax_r.xaxis.set_major_formatter(mdates.DateFormatter("%d-%b"))
    margen_superior(ax_r, 0.25)
    ax_r.legend(loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    guardar(fig, ruta)

    filas = d.loc[alerta, ["fecha", "n", "promedio"]].rename(
        columns={"n": "lotes_del_dia", "promedio": "valor_pct_merma"})
    filas["valor_pct_merma"] = filas["valor_pct_merma"].round(2)
    filas.insert(0, "grafico", "X̄-R")
    filas.insert(1, "proceso", proceso)
    filas["regla_incumplida"] = [_texto_reglas(reglas[i]) for i in np.where(alerta)[0]]
    limites = {"proceso": proceso, "grafico": "X̄-R", "LC": d["LC"].iat[0],
               "sigma": d.attrs["sigma"], "puntos": len(d), "puntos_con_senal": int(alerta.sum())}
    return filas, limites


def generar_graficos_control(df: pd.DataFrame, carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Genera I-MR y X̄-R para cada proceso. Devuelve (señales, límites)."""
    senales, limites = [], []
    for numero, proceso in enumerate(ORDEN_PROCESOS):
        datos = df[df["proceso"] == proceso]
        s, l = grafico_imr(datos, proceso, carpeta / f"{5 + numero:02d}_imr_{proceso.lower()}.png")
        senales.append(s)
        limites.append(l)
        s, l = grafico_xbar_r(datos, proceso, carpeta / f"{8 + numero:02d}_xbar_r_{proceso.lower()}.png")
        senales.append(s)
        limites.append(l)

    tabla_senales = pd.concat(senales, ignore_index=True)
    tabla_senales["fecha"] = pd.to_datetime(tabla_senales["fecha"]).dt.date
    columnas = ["grafico", "proceso", "fecha", "lote_id", "lotes_del_dia", "linea", "turno",
                "causa_merma", "valor_pct_merma", "regla_incumplida"]
    tabla_senales = tabla_senales.reindex(columns=columnas)
    return tabla_senales, pd.DataFrame(limites)
