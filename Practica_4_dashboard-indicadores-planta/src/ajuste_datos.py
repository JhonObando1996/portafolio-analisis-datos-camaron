"""
ajuste_datos.py  (copia del proyecto 3)
PASO EXPLÍCITO DE AJUSTE DE LOS DATOS SINTÉTICOS (no es un paso de una planta real).

¿Por qué existe?
  Los datos sintéticos del proyecto 1 se generaron con las causas de merma
  repartidas casi por igual y sin diferencias entre líneas o turnos. Así, el
  Pareto sale "plano" y no hay nada que mejorar, lo que no sirve para mostrar
  las herramientas de mejora continua.

¿Qué hace? (dos ajustes, ambos con semilla fija y reproducibles)
  1. Concentración de causas: una parte de los lotes con otras causas pasa a
     registrarse como "Cabeza rota" o "Deshidratación", y los lotes con esas
     dos causas reciben algo más de merma. ("SIN DATO" no se toca.)
  2. Problema localizado: los lotes de la línea L3 en el turno Noche reciben
     más merma, para simular una causa especial (por ejemplo, un equipo o un
     método de trabajo distinto en ese turno).

Cómo se respeta la física del proceso:
  Los aumentos se expresan en desviaciones estándar del proceso (sigma), así
  el efecto es proporcional: +1 sigma en Entero es ~0,8 puntos y en Pelado
  ~2,9 puntos. Después de cambiar el % de merma se recalculan merma_kg y
  peso_procesado_kg para que siga cumpliéndose:
      peso_recibido = peso_procesado + merma

Transparencia:
  Cada cambio queda en una bitácora (resultados/ajustes_aplicados.csv) con el
  valor antes y después. Para analizar los datos originales sin ajuste:
      python src/main.py --sin-ajuste
"""

import numpy as np
import pandas as pd

# --- Parámetros del ajuste (todo lo que se cambia está aquí) ---------------
SEMILLA = 2026
CAUSAS_DOMINANTES = ["Cabeza rota", "Deshidratación"]
CAUSAS_NO_REASIGNAR = ["SIN DATO"]          # dato faltante: se deja como está
PROPORCION_REASIGNADA = 0.70                # 70 % de los lotes con otras causas
AUMENTO_CAUSA_DOMINANTE_SIGMAS = 0.5        # merma extra en lotes de esas causas
LINEA_PROBLEMA = "L3"
TURNO_PROBLEMA = "Noche"
AUMENTO_LINEA_TURNO_SIGMAS = 1.5            # merma extra en L3 - Noche


def ajustar_datos(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Devuelve (datos_ajustados, bitacora). No modifica el DataFrame original.
    """
    rng = np.random.default_rng(SEMILLA)
    datos = df.copy()
    original = df.copy()

    # Sigma de cada proceso calculada sobre los datos ORIGINALES
    sigma_proceso = original.groupby("proceso")["porcentaje_merma"].std()
    sigma_lote = datos["proceso"].map(sigma_proceso)

    # --- Ajuste 1a: reasignar causas -------------------------------------
    candidatos = ~datos["causa_merma"].isin(CAUSAS_DOMINANTES + CAUSAS_NO_REASIGNAR)
    sorteo = rng.random(len(datos)) < PROPORCION_REASIGNADA
    reasignar = candidatos & sorteo
    datos.loc[reasignar, "causa_merma"] = rng.choice(CAUSAS_DOMINANTES, size=reasignar.sum())

    # --- Ajuste 1b: más merma en las causas dominantes --------------------
    es_dominante = datos["causa_merma"].isin(CAUSAS_DOMINANTES)
    datos.loc[es_dominante, "porcentaje_merma"] += (
        AUMENTO_CAUSA_DOMINANTE_SIGMAS * sigma_lote[es_dominante]
    )

    # --- Ajuste 2: problema localizado en L3 - Noche ----------------------
    es_l3_noche = (datos["linea"] == LINEA_PROBLEMA) & (datos["turno"] == TURNO_PROBLEMA)
    datos.loc[es_l3_noche, "porcentaje_merma"] += (
        AUMENTO_LINEA_TURNO_SIGMAS * sigma_lote[es_l3_noche]
    )

    # --- Recalcular pesos para mantener el balance de masa ----------------
    datos["porcentaje_merma"] = datos["porcentaje_merma"].clip(upper=99)
    datos["merma_kg"] = (datos["peso_recibido_kg"] * datos["porcentaje_merma"] / 100).round(2)
    datos["peso_procesado_kg"] = (datos["peso_recibido_kg"] - datos["merma_kg"]).round(2)
    datos["porcentaje_merma"] = datos["merma_kg"] / datos["peso_recibido_kg"] * 100

    # --- Bitácora: una fila por lote modificado ---------------------------
    motivo = np.select(
        [reasignar & es_l3_noche, reasignar, es_l3_noche & es_dominante, es_l3_noche, es_dominante],
        [
            "Causa reasignada + L3-Noche",
            "Causa reasignada",
            "Causa dominante + L3-Noche",
            "L3-Noche",
            "Causa dominante",
        ],
        default="",
    )
    cambiado = motivo != ""
    bitacora = pd.DataFrame({
        "lote_id": datos.loc[cambiado, "lote_id"],
        "proceso": datos.loc[cambiado, "proceso"],
        "linea": datos.loc[cambiado, "linea"],
        "turno": datos.loc[cambiado, "turno"],
        "motivo": motivo[cambiado],
        "causa_antes": original.loc[cambiado, "causa_merma"],
        "causa_despues": datos.loc[cambiado, "causa_merma"],
        "pct_merma_antes": original.loc[cambiado, "porcentaje_merma"].round(2),
        "pct_merma_despues": datos.loc[cambiado, "porcentaje_merma"].round(2),
    })
    return datos, bitacora


def resumen_ajuste(original: pd.DataFrame, ajustado: pd.DataFrame, bitacora: pd.DataFrame) -> str:
    """Texto corto con el efecto del ajuste, para mostrar en consola e informe."""
    def pct_total(d):
        return d["merma_kg"].sum() / d["peso_recibido_kg"].sum() * 100

    return (
        f"Lotes modificados: {len(bitacora)} de {len(original)} "
        f"({len(bitacora) / len(original):.0%}); "
        f"causas reasignadas: {(bitacora['causa_antes'] != bitacora['causa_despues']).sum()}; "
        f"merma total: {pct_total(original):.2f} % -> {pct_total(ajustado):.2f} %"
    )
