"""Datos y utilidades compartidas por las pruebas. Ninguna prueba llama a la API real."""

import json
from types import SimpleNamespace

import pandas as pd
import pytest

from consolidar import COLUMNAS

FECHA = "2026-11-30"
METAS = {"Entero": 6.0, "Cola": 38.0, "Pelado": 48.0}


def lote(lote_id, proceso="Cola", recibido=1000.0, merma=350.0, linea="L1", turno="Mañana",
         fecha=FECHA, causa="Deshidratación"):
    """Un lote correcto (procesado = recibido - merma)."""
    return {"lote_id": lote_id, "fecha": fecha, "turno": turno, "linea": linea, "proceso": proceso,
            "talla": "21-25", "peso_recibido_kg": recibido, "peso_procesado_kg": recibido - merma,
            "merma_kg": merma, "causa_merma": causa, "operador_id": "OP-001"}


def guardar_turno(carpeta, turno_clave, filas, fecha=FECHA):
    ruta = carpeta / f"produccion_{fecha}_{turno_clave}.xlsx"
    pd.DataFrame(filas, columns=COLUMNAS).to_excel(ruta, index=False)
    return ruta


def como_consolidado(filas, turno="Mañana", archivo="produccion_2026-11-30_manana.xlsx"):
    """Simula la salida de consolidar() sin pasar por Excel."""
    datos = pd.DataFrame(filas, columns=COLUMNAS).astype(object)
    datos["archivo_origen"] = archivo
    datos["turno_archivo"] = turno
    datos["fila_excel"] = range(2, len(datos) + 2)
    return datos


@pytest.fixture
def config_ia():
    return {"usar_ia": True, "modelo": "claude-opus-5-5", "esfuerzo": "low", "max_tokens": 4000,
            "precio_entrada_usd_por_millon": 4.0, "precio_salida_usd_por_millon": 20.0}


@pytest.fixture
def indicadores_ejemplo():
    """Indicadores pequeños con valores conocidos (lo que vería la IA)."""
    return {
        "fecha": FECHA, "dias_comparacion": 7, "turnos_recibidos": ["Mañana", "Tarde", "Noche"],
        "turnos_faltantes": [],
        "resumen": {"lotes": 42, "kg_recibidos": 52869.5, "kg_procesados": 34942.0, "rendimiento_pct": 66.1,
                    "merma_pct": 33.9, "meta_ponderada_pct": 35.5, "lotes_fuera_de_meta": 10,
                    "lotes_fuera_de_meta_pct": 23.8},
        "promedio_7_dias": {"dias_con_datos": 7, "kg_recibidos_por_dia": 46134.2, "rendimiento_pct": 71.2,
                            "merma_pct": 28.8, "meta_ponderada_pct": 31.0, "lotes_fuera_de_meta_pct": 13.0},
        "variacion_vs_7_dias": {"kg_recibidos_pct": 14.6, "rendimiento_pp": -5.1, "merma_pp": 5.1,
                                "meta_ponderada_pp": 4.5, "lotes_fuera_de_meta_pp": 10.8},
        "por_proceso": [
            {"proceso": "Cola", "lotes": 23, "kg_recibidos": 29816.0, "participacion_kg_pct": 56.4,
             "participacion_kg_7_dias_pct": 41.5, "merma_pct": 35.1, "meta_pct": 38.0, "diferencia_vs_meta_pp": -2.9,
             "promedio_7_dias_pct": 35.5, "diferencia_vs_7_dias_pp": -0.4, "estado": "dentro de la meta"},
            {"proceso": "Pelado", "lotes": 12, "kg_recibidos": 14449.0, "participacion_kg_pct": 27.3,
             "participacion_kg_7_dias_pct": 29.0, "merma_pct": 49.2, "meta_pct": 48.0, "diferencia_vs_meta_pp": 1.2,
             "promedio_7_dias_pct": 45.9, "diferencia_vs_7_dias_pp": 3.3, "estado": "sobre la meta"},
        ],
        "por_linea": [], "por_turno": [],
        "linea_turno_con_mayor_desvio": {"linea": "L1", "turno": "Noche", "lotes": 5, "merma_pct": 41.1,
                                         "meta_ponderada_pct": 39.9, "diferencia_vs_meta_pp": 1.2},
        "top_causas_merma": [{"causa": "Deshidratación", "kg_merma": 6827.0, "participacion_pct": 38.1},
                             {"causa": "Cabeza rota", "kg_merma": 5683.0, "participacion_pct": 31.7},
                             {"causa": "Caparazón blando", "kg_merma": 2475.0, "participacion_pct": 13.8}],
        "lotes_fuera_de_meta": [], "lotes_fuera_de_meta_no_listados": 0,
        "calidad_datos": {"filas_recibidas": 44, "filas_validas": 42, "filas_en_revision": 1,
                          "duplicados_eliminados": 1, "correcciones_automaticas": 5, "porcentaje_utilizable": 95.5},
    }


def respuesta_falsa(observaciones, acciones, tokens_entrada=1800, tokens_salida=400):
    """Imita la respuesta de la API de Claude (sin conectarse a nada)."""
    texto = json.dumps({"observaciones": observaciones, "acciones": acciones}, ensure_ascii=False)
    return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=texto)],
                           usage=SimpleNamespace(input_tokens=tokens_entrada, output_tokens=tokens_salida))


def cliente_falso(respuesta=None, error=None):
    """Cliente con la misma forma que anthropic.Anthropic: client.beta.messages.create(...)."""
    def create(**_):
        if error:
            raise error
        return respuesta
    mensajes = SimpleNamespace(create=create)
    return SimpleNamespace(messages=mensajes, beta=SimpleNamespace(messages=mensajes))
