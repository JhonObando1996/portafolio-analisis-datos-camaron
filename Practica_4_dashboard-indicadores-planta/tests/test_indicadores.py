"""
Pruebas de los indicadores del dashboard.
Usan datos pequeños inventados cuyo resultado se puede calcular a mano,
así se comprueba que cada fórmula hace exactamente lo que dice.

Ejecutar:  pytest -v
"""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from src import indicadores as ind

METAS = {"Entero": 6.0, "Cola": 38.0, "Pelado": 48.0}


def crear_lotes(filas):
    """filas: (lote, fecha, proceso, linea, turno, recibido, procesado)."""
    df = pd.DataFrame(filas, columns=["lote_id", "fecha", "proceso", "linea", "turno",
                                      "peso_recibido_kg", "peso_procesado_kg"])
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["merma_kg"] = df["peso_recibido_kg"] - df["peso_procesado_kg"]
    df["porcentaje_merma"] = df["merma_kg"] / df["peso_recibido_kg"] * 100
    df["talla"] = "16-20"
    df["causa_merma"] = "Cabeza rota"
    df["operador_id"] = "OP-001"
    return df


@pytest.fixture
def lotes():
    return crear_lotes([
        ("A", "2026-11-01", "Entero", "L1", "Mañana", 1000, 950),   # 5 % merma
        ("B", "2026-11-01", "Entero", "L1", "Noche", 1000, 930),    # 7 % (sobre la meta de 6 %)
        ("C", "2026-11-02", "Pelado", "L2", "Tarde", 2000, 1000),   # 50 % (sobre la meta de 48 %)
        ("D", "2026-11-02", "Cola", "L2", "Mañana", 1000, 650),     # 35 %
    ])


# --- Rendimiento y merma ----------------------------------------------------
def test_rendimiento_es_ponderado_por_kg(lotes):
    # (950 + 930 + 1000 + 650) / (1000 + 1000 + 2000 + 1000) = 3530 / 5000
    assert ind.rendimiento_pct(lotes) == pytest.approx(70.6)


def test_merma_ponderada_mas_rendimiento_suman_100(lotes):
    assert ind.merma_pct(lotes) == pytest.approx(29.4)
    assert ind.merma_pct(lotes) + ind.rendimiento_pct(lotes) == pytest.approx(100)


def test_merma_sin_datos_devuelve_nan_y_no_error(lotes):
    vacio = lotes.iloc[0:0]
    assert np.isnan(ind.merma_pct(vacio))
    assert np.isnan(ind.calcular_kpis(vacio, METAS)["pct_fuera_meta"])


def test_lotes_fuera_de_meta_usan_la_meta_de_su_proceso(lotes):
    # B (7 % > 6 %) y C (50 % > 48 %) están fuera; A y D no.
    assert ind.fuera_de_meta(lotes, METAS).tolist() == [False, True, True, False]
    assert ind.calcular_kpis(lotes, METAS)["pct_fuera_meta"] == pytest.approx(50.0)


# --- Variación contra el periodo anterior ------------------------------------
def test_periodo_anterior_tiene_la_misma_duracion():
    inicio, fin = ind.periodo_anterior(date(2026, 11, 1), date(2026, 11, 30))
    assert (inicio, fin) == (date(2026, 10, 2), date(2026, 10, 31))
    assert (fin - inicio).days + 1 == 30


def test_variacion_relativa_y_en_puntos():
    assert ind.variacion(110, 100, "relativa") == pytest.approx(10.0)
    assert ind.variacion(30.5, 32.0, "puntos") == pytest.approx(-1.5)
    assert ind.variacion(30.5, None, "puntos") is None
    assert ind.variacion(30.5, float("nan"), "puntos") is None


def test_tarjeta_de_merma_marca_que_bajar_es_bueno(lotes):
    actual = lotes[lotes["fecha"] == "2026-11-02"]      # merma 45 %
    anterior = lotes[lotes["fecha"] == "2026-11-01"]    # merma 6 %
    tarjetas = {t["titulo"]: t for t in ind.tarjetas_kpi(actual, anterior, METAS)}
    assert tarjetas["Merma"]["bajar_es_bueno"] is True
    assert tarjetas["Merma"]["delta"] == "+39,0 pp"


# --- Límites de control y reglas ----------------------------------------------
def test_limites_imr_con_valores_conocidos():
    # Valores 10, 12, 10, 12 -> MR = 2, 2, 2 -> MR̄ = 2 -> sigma = 2 / 1,128
    limites = ind.limites_imr([10, 12, 10, 12])
    sigma = 2 / 1.128
    assert limites["centro"] == pytest.approx(11)
    assert limites["sigma"] == pytest.approx(sigma)
    assert limites["lcs"] == pytest.approx(11 + 3 * sigma)
    assert limites["mr_lcs"] == pytest.approx(3.267 * 2)


def test_lci_nunca_es_negativo():
    limites = ind.limites_imr([0.5, 5.0, 0.5, 5.0])
    assert limites["lci"] == 0.0


def test_reglas_western_electric():
    z = [0, 3.5, 0, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]
    reglas = ind.reglas_western_electric(z)
    assert 1 in reglas[1]                                   # regla 1: fuera de 3 sigma
    assert all(4 in reglas[i] for i in range(3, 11))        # regla 4: 8 seguidos arriba
    assert reglas[0] == set()


# --- Capacidad ---------------------------------------------------------------
def test_cpk_con_valores_conocidos():
    # promedio 11, MR̄ 2 -> sigma 1,773; LES 17 -> Cpk = (17 - 11) / (3 · 1,773) = 1,128
    resultado = ind.capacidad_superior([10, 12, 10, 12], limite_superior=17)
    assert resultado["cpk"] == pytest.approx(6 / (3 * 2 / 1.128))
    assert resultado["pct_fuera"] == 0
    assert "Apenas capaz" in ind.interpretar_cpk(resultado["cpk"])


# --- Pareto, semáforo y formato -----------------------------------------------
def test_pareto_ordenado_acumulado_y_vitales():
    df = crear_lotes([
        ("A", "2026-11-01", "Cola", "L1", "Mañana", 1000, 300),  # 700 kg
        ("B", "2026-11-01", "Cola", "L1", "Mañana", 1000, 800),  # 200 kg
        ("C", "2026-11-01", "Cola", "L1", "Mañana", 1000, 900),  # 100 kg
    ])
    df["causa_merma"] = ["Deshidratación", "Cabeza rota", "Mancha negra"]
    tabla = ind.pareto(df)
    assert tabla["causa_merma"].tolist() == ["Deshidratación", "Cabeza rota", "Mancha negra"]
    assert tabla["pct_acumulado"].tolist() == pytest.approx([70, 90, 100])
    # La que cruza el 80 % (Cabeza rota) se incluye como vital
    assert tabla["vital"].tolist() == [True, True, False]


def test_semaforo_por_linea(lotes):
    tabla = ind.semaforo_lineas(lotes, METAS).set_index("linea")
    # L1: merma 6 % = meta ponderada 6 % -> amarillo (sin holgura, pero no la supera)
    assert tabla.loc["L1", "estado"] == "amarillo"
    # L2: merma (1000 + 350) / 3000 = 45 %; meta (2000·48 + 1000·38) / 3000 = 44,67 % -> rojo
    assert tabla.loc["L2", "meta_pct"] == pytest.approx(44.6667, rel=1e-4)
    assert tabla.loc["L2", "estado"] == "rojo"


def test_formato_numero_estilo_espanol():
    assert ind.formato_numero(1234567.891) == "1.234.567,9"
    assert ind.formato_numero(29.44, 1, " %") == "29,4 %"
    assert ind.formato_numero(float("nan")) == "-"
