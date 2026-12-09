"""Pruebas del cálculo de indicadores (KPIs)."""

import pandas as pd
import pytest

from conftest import FECHA, METAS, lote
from indicadores import calcular_indicadores, formato_numero


def tabla(filas):
    return pd.DataFrame(filas)


def test_kpis_del_dia_son_ponderados_por_kilos():
    # Cola: 1000 kg con 400 de merma (40 %, sobre la meta de 38 %)
    # Entero: 3000 kg con 120 de merma (4 %, dentro de la meta de 6 %)
    dia = tabla([lote("A1", "Cola", 1000, 400), lote("A2", "Entero", 3000, 120)])

    ind = calcular_indicadores(dia, None, FECHA, METAS)
    resumen = ind["resumen"]

    assert resumen["kg_recibidos"] == 4000
    assert resumen["merma_pct"] == 13.0            # (400 + 120) / 4000, NO el promedio de 40 % y 4 %
    assert resumen["rendimiento_pct"] == 87.0
    assert resumen["meta_ponderada_pct"] == 14.0   # (1000 x 38 + 3000 x 6) / 4000
    assert resumen["lotes_fuera_de_meta"] == 1
    assert [l["lote_id"] for l in ind["lotes_fuera_de_meta"]] == ["A1"]
    cola = next(p for p in ind["por_proceso"] if p["proceso"] == "Cola")
    assert cola["diferencia_vs_meta_pp"] == 2.0 and cola["estado"] == "sobre la meta"


def test_comparacion_contra_los_ultimos_7_dias():
    historico = tabla([lote(f"H{i}", "Cola", 1000, 350, fecha=f"2026-11-{23 + i}") for i in range(7)]
                      + [lote("VIEJO", "Cola", 1000, 900, fecha="2026-11-01")])   # fuera de la ventana
    dia = tabla([lote("A1", "Cola", 1000, 370)])

    ind = calcular_indicadores(dia, historico, FECHA, METAS, dias_comparacion=7)

    assert ind["promedio_7_dias"]["dias_con_datos"] == 7
    assert ind["promedio_7_dias"]["merma_pct"] == 35.0
    assert ind["variacion_vs_7_dias"]["merma_pp"] == 2.0
    assert ind["por_proceso"][0]["diferencia_vs_7_dias_pp"] == 2.0


def test_sin_historial_no_inventa_comparaciones():
    ind = calcular_indicadores(tabla([lote("A1")]), pd.DataFrame(), FECHA, METAS)
    assert ind["promedio_7_dias"] is None
    assert ind["variacion_vs_7_dias"] is None


def test_top_causas_y_dia_sin_datos():
    dia = tabla([lote("A1", merma=300, causa="Cabeza rota"), lote("A2", merma=100, causa="Mancha negra")])
    ind = calcular_indicadores(dia, None, FECHA, METAS)
    assert ind["top_causas_merma"][0] == {"causa": "Cabeza rota", "kg_merma": 300.0, "participacion_pct": 75.0}

    vacio = calcular_indicadores(tabla([]).reindex(columns=dia.columns), None, FECHA, METAS)
    assert vacio["resumen"] == {"lotes": 0} and vacio["por_proceso"] == []


@pytest.mark.parametrize("valor, esperado", [(1234.56, "1.234,6"), (30.14, "30,1"), (-0.5, "-0,5"), (None, "s/d")])
def test_formato_numero_en_espanol(valor, esperado):
    assert formato_numero(valor) == esperado
