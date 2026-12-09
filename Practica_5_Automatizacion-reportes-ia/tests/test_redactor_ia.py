"""Pruebas del redactor: verificación de números de la IA y respaldo sin IA.

Ninguna prueba se conecta a la API: se usa un cliente falso con la misma forma.
"""

import logging
from unittest.mock import patch

import anthropic

import redactor_ia
from conftest import cliente_falso, respuesta_falsa
from redactor_ia import (FUENTE_IA, FUENTE_RESPALDO, extraer_numeros, numeros_no_verificados,
                         numeros_permitidos, redactar, redactar_con_reglas)

OBSERVACIONES_CORRECTAS = [
    "La merma total fue 33,9 %, 5,1 puntos más que el promedio de los últimos 7 días.",
    "Pelado cerró en 49,2 %, 1,2 puntos sobre su meta de 48,0 %.",
    "Cola representó 56,4 % de los kg recibidos, frente a 41,5 % en los días anteriores.",
]
ACCIONES_CORRECTAS = ["Revisar en piso los 10 lotes fuera de meta, empezando por Pelado."]


# ---------------------------------------------------------------------------
# Extracción y verificación de números
# ---------------------------------------------------------------------------
def test_extraer_numeros_entiende_formato_espanol_e_ignora_codigos():
    texto = "El 2026-11-30 la línea L3 (lote LT-261130N04, talla 21-25) procesó 52.869,5 kg con 33,9 % y 42 lotes."
    assert [(valor, decimales) for valor, decimales, _ in extraer_numeros(texto)] == [(52869.5, 1), (33.9, 1), (42, 0)]


def test_verificacion_acepta_numeros_del_json_con_redondeo(indicadores_ejemplo):
    permitidos = numeros_permitidos(indicadores_ejemplo)
    for texto in OBSERVACIONES_CORRECTAS + ACCIONES_CORRECTAS:
        assert numeros_no_verificados(texto, permitidos) == []
    # "34 %" es 33,9 redondeado a entero: se acepta; "52.870 kg" es 52.869,5 redondeado: se acepta
    assert numeros_no_verificados("La merma fue cerca de 34 % sobre 52.870 kg.", permitidos) == []


def test_verificacion_detecta_numero_inventado(indicadores_ejemplo):
    permitidos = numeros_permitidos(indicadores_ejemplo)
    assert numeros_no_verificados("La merma de Pelado fue 51,7 %.", permitidos) == ["51,7"]


# ---------------------------------------------------------------------------
# Camino con IA (cliente falso)
# ---------------------------------------------------------------------------
def test_ia_respuesta_correcta_pasa_y_registra_costo(indicadores_ejemplo, config_ia):
    cliente = cliente_falso(respuesta_falsa(OBSERVACIONES_CORRECTAS, ACCIONES_CORRECTAS, 2000, 500))

    resultado = redactar(indicadores_ejemplo, config_ia, api_key="clave-de-prueba", cliente=cliente)

    assert resultado.fuente == FUENTE_IA
    assert resultado.observaciones == OBSERVACIONES_CORRECTAS
    assert resultado.descartadas == []
    assert (resultado.tokens_entrada, resultado.tokens_salida) == (2000, 500)
    assert round(resultado.costo_usd, 4) == 0.018       # 2000 x 4 / 1e6 + 500 x 20 / 1e6
    assert "Redactadas con IA" in resultado.etiqueta


def test_ia_observacion_con_numero_inventado_se_descarta(indicadores_ejemplo, config_ia, caplog):
    inventada = "La línea L3 tuvo 61,3 % de merma en el turno Noche."      # 61,3 no existe en el JSON
    cliente = cliente_falso(respuesta_falsa(OBSERVACIONES_CORRECTAS + [inventada], ACCIONES_CORRECTAS))

    with caplog.at_level(logging.WARNING, logger="reporte"):
        resultado = redactar(indicadores_ejemplo, config_ia, api_key="clave-de-prueba", cliente=cliente)

    assert resultado.fuente == FUENTE_IA
    assert inventada not in resultado.observaciones
    assert resultado.descartadas == [(inventada, ["61,3"])]
    assert "se descartó una observación" in caplog.text
    assert "Se descartaron 1" in resultado.etiqueta


def test_ia_con_casi_todo_inventado_usa_el_respaldo(indicadores_ejemplo, config_ia):
    inventadas = ["La merma fue 40,0 %.", "Pelado llegó a 55,5 %.", "Se perdieron 9.999 kg."]
    cliente = cliente_falso(respuesta_falsa(inventadas, ACCIONES_CORRECTAS))

    resultado = redactar(indicadores_ejemplo, config_ia, api_key="clave-de-prueba", cliente=cliente)

    assert resultado.fuente == FUENTE_RESPALDO
    assert "verificación de números" in resultado.motivo_respaldo


def test_ia_respuesta_con_forma_incorrecta_usa_el_respaldo(indicadores_ejemplo, config_ia):
    cliente = cliente_falso(respuesta_falsa(["Solo una observación de 33,9 %."], ACCIONES_CORRECTAS))
    resultado = redactar(indicadores_ejemplo, config_ia, api_key="clave-de-prueba", cliente=cliente)
    assert resultado.fuente == FUENTE_RESPALDO
    assert "3 a 5 observaciones" in resultado.motivo_respaldo


def test_ia_sin_conexion_usa_el_respaldo(indicadores_ejemplo, config_ia):
    cliente = cliente_falso(error=anthropic.APIConnectionError(request=None))
    resultado = redactar(indicadores_ejemplo, config_ia, api_key="clave-de-prueba", cliente=cliente)
    assert resultado.fuente == FUENTE_RESPALDO
    assert "no hubo conexión" in resultado.motivo_respaldo
    assert resultado.observaciones                       # el reporte igual tiene observaciones


# ---------------------------------------------------------------------------
# Respaldo sin IA
# ---------------------------------------------------------------------------
def test_sin_api_key_usa_respaldo_y_no_crea_cliente(indicadores_ejemplo, config_ia):
    with patch.object(redactor_ia, "crear_cliente") as crear:
        resultado = redactar(indicadores_ejemplo, config_ia, api_key=None)
    crear.assert_not_called()                            # nunca se intentó conectar: costo cero
    assert resultado.fuente == FUENTE_RESPALDO
    assert "ANTHROPIC_API_KEY" in resultado.motivo_respaldo
    assert "sin IA" in resultado.etiqueta


def test_ia_desactivada_en_config_no_se_usa_aunque_haya_clave(indicadores_ejemplo, config_ia):
    config_ia["usar_ia"] = False
    with patch.object(redactor_ia, "crear_cliente") as crear:
        resultado = redactar(indicadores_ejemplo, config_ia, api_key="clave-de-prueba")
    crear.assert_not_called()
    assert resultado.fuente == FUENTE_RESPALDO


def test_respaldo_escribe_observaciones_utiles_y_verificables(indicadores_ejemplo):
    observaciones, acciones = redactar_con_reglas(indicadores_ejemplo)

    assert 3 <= len(observaciones) <= 5 and 1 <= len(acciones) <= 2
    assert any("Pelado fue 49,2 %, 1,2 puntos sobre la meta de 48,0 %" in o for o in observaciones)
    assert any("mezcla de productos" in o for o in observaciones)
    # El respaldo pasa la misma verificación que se exige a la IA
    permitidos = numeros_permitidos(indicadores_ejemplo)
    assert all(numeros_no_verificados(t, permitidos) == [] for t in observaciones + acciones)


def test_respaldo_avisa_turno_faltante_primero(indicadores_ejemplo):
    indicadores_ejemplo["turnos_faltantes"] = ["Noche"]
    observaciones, acciones = redactar_con_reglas(indicadores_ejemplo)
    assert observaciones[0].startswith("Falta la información del turno Noche")
    assert acciones[0].startswith("Solicitar el archivo del turno Noche")
