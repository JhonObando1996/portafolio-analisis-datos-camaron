"""
Paso 5 del flujo: redactar las observaciones del día.

Dos caminos, y el reporte SIEMPRE sale:
1. Con IA (API de Claude): solo si config.yaml tiene usar_ia: true y hay ANTHROPIC_API_KEY en .env.
2. Respaldo automático: plantillas de texto basadas en reglas, sin costo.

Controles de seguridad del camino con IA:
- A la IA se le envía SOLO el JSON de indicadores ya calculados, nunca los datos de los lotes.
- La respuesta se pide en JSON con un esquema fijo (observaciones y acciones) y se valida.
- Verificación contra alucinaciones: se extraen los números del texto de la IA y se comprueba
  que existan en el JSON de indicadores (con tolerancia de redondeo). La observación con un
  número que no existe se descarta y queda en el log.
- Si no hay clave, falla la conexión o la respuesta no pasa la validación -> respaldo automático.
"""

import json
import logging
import re
from dataclasses import dataclass, field

from indicadores import formato_numero

log = logging.getLogger("reporte")

FUENTE_IA = "ia"
FUENTE_RESPALDO = "respaldo"
MINIMO_OBSERVACIONES_VALIDAS = 2

# Modelos que aceptan el respaldo del lado del servidor (si el modelo rechaza la
# solicitud, la API la repite con otro modelo dentro de la misma llamada).
MODELOS_CON_RESPALDO_SERVIDOR = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5",
                                 "claude-fable-5-2", "claude-fable-5-1"}

PROMPT_SISTEMA = """Eres un analista de mejora continua en una planta procesadora de camarón.
Recibirás un JSON con los indicadores de producción de UN día, ya calculados por un programa.

Escribe para el jefe de planta:
- Entre 3 y 5 observaciones cortas (máximo 2 oraciones cada una), en español, de la más importante a la menos importante.
- 1 o 2 acciones sugeridas, concretas y verificables.

Reglas estrictas:
- Usa SOLO números que aparezcan en el JSON. No calcules números nuevos: nada de restas, sumas, promedios ni porcentajes propios.
- Escribe los números como en el JSON, con coma decimal y 1 decimal (por ejemplo: 30,1 %). Los campos terminados en "_pp" son puntos porcentuales.
- No inventes causas, nombres de personas, equipos ni datos que no estén en el JSON. La "causa_merma" es lo que registró el operador, no una causa raíz confirmada.
- Si algo no se puede concluir con estos datos (poco historial, turnos faltantes, filas en revisión), dilo con claridad.
- Prioridad: turnos faltantes, procesos sobre la meta, cambios frente al promedio de los últimos días, línea o turno con mayor desvío, calidad de datos.
- No uses markdown, viñetas ni emojis dentro del texto."""

ESQUEMA_RESPUESTA = {
    "type": "object",
    "properties": {
        "observaciones": {"type": "array", "items": {"type": "string"}},
        "acciones": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["observaciones", "acciones"],
    "additionalProperties": False,
}


class RespuestaInvalida(Exception):
    """La respuesta de la IA no tiene la forma esperada o no pasó la verificación."""


@dataclass
class ResultadoRedaccion:
    observaciones: list
    acciones: list
    fuente: str                                   # "ia" o "respaldo"
    motivo_respaldo: str = ""                     # por qué no se usó la IA
    modelo: str = ""
    descartadas: list = field(default_factory=list)   # [(texto, números no encontrados)]
    tokens_entrada: int = 0
    tokens_salida: int = 0
    costo_usd: float = 0.0

    @property
    def etiqueta(self):
        """Texto que se muestra en el PDF para que el lector sepa quién escribió las observaciones."""
        if self.fuente == FUENTE_IA:
            extra = f" Se descartaron {len(self.descartadas)} por contener números no verificables." if self.descartadas else ""
            return (f"Redactadas con IA ({self.modelo}) a partir de los indicadores; "
                    f"cada número fue verificado contra los datos calculados.{extra}")
        return f"Redactadas por el respaldo automático basado en reglas (sin IA). Motivo: {self.motivo_respaldo}"


# ---------------------------------------------------------------------------
# Verificación de números (control de alucinaciones)
# ---------------------------------------------------------------------------
# Textos con dígitos que NO son cantidades: fechas, lotes, operadores, líneas, tallas, reglas
PATRONES_NO_NUMERICOS = [r"\d{4}-\d{2}-\d{2}", r"\bLT-\w+", r"\bOP-\d+", r"\bL\d\b", r"\bR\d{2}\b",
                         r"\b\d{2}\s*-\s*\d{2,3}\b"]
PATRON_NUMERO = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)(?![\w])")


def extraer_numeros(texto):
    """Devuelve [(valor, decimales, texto_original)] de los números escritos en el texto.

    Entiende formato español ('1.234,5' y '30,1') y también punto decimal ('30.1').
    """
    limpio = texto
    for patron in PATRONES_NO_NUMERICOS:
        limpio = re.sub(patron, " ", limpio)

    numeros = []
    for coincidencia in PATRON_NUMERO.finditer(limpio):
        original = coincidencia[1]
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", original):      # 1.234 o 1.234,5
            normal = original.replace(".", "").replace(",", ".")
        else:                                                            # 30,1 o 30.1 o 30
            normal = original.replace(",", ".")
        decimales = len(normal.split(".")[1]) if "." in normal else 0
        numeros.append((float(normal), decimales, original))
    return numeros


def numeros_permitidos(indicadores):
    """Todos los valores numéricos del JSON (en valor absoluto), más conteos y partes de la fecha."""
    permitidos = set()

    def recorrer(valor):
        if isinstance(valor, bool) or valor is None:
            return
        if isinstance(valor, (int, float)):
            permitidos.add(abs(float(valor)))
        elif isinstance(valor, dict):
            for v in valor.values():
                recorrer(v)
        elif isinstance(valor, list):
            permitidos.add(float(len(valor)))        # "las 3 causas principales"
            for v in valor:
                recorrer(v)

    recorrer(indicadores)
    año, mes, dia = (float(p) for p in str(indicadores.get("fecha", "0-0-0")).split("-"))
    permitidos.update({año, mes, dia})
    return permitidos


def numero_existe(valor, decimales, permitidos):
    """True si el número coincide con algún valor del JSON, aceptando el redondeo con que se escribió.

    Ejemplo: '30' (0 decimales) acepta valores entre 29,5 y 30,5; '30,1' acepta 30,05 a 30,15.
    """
    tolerancia = 0.5 * 10 ** (-decimales) + 1e-9
    return any(abs(valor - p) <= tolerancia for p in permitidos)


def numeros_no_verificados(texto, permitidos):
    """Lista de números del texto que NO están en los indicadores."""
    return [original for valor, decimales, original in extraer_numeros(texto)
            if not numero_existe(valor, decimales, permitidos)]


def filtrar_textos(textos, permitidos, tipo):
    """Separa los textos verificados de los que tienen números inventados (y los registra)."""
    aceptados, descartados = [], []
    for texto in textos:
        malos = numeros_no_verificados(texto, permitidos)
        if malos:
            descartados.append((texto, malos))
            log.warning("IA: se descartó una %s con números que no existen en los indicadores %s: %r",
                        tipo, malos, texto)
        else:
            aceptados.append(texto)
    return aceptados, descartados


# ---------------------------------------------------------------------------
# Llamada a la API de Claude
# ---------------------------------------------------------------------------
def validar_estructura(datos):
    """Comprueba que la IA devolvió listas de textos con la cantidad pedida."""
    if not isinstance(datos, dict):
        raise RespuestaInvalida("la respuesta no es un objeto JSON")
    observaciones, acciones = datos.get("observaciones"), datos.get("acciones")
    for nombre, lista in [("observaciones", observaciones), ("acciones", acciones)]:
        if not isinstance(lista, list) or not all(isinstance(t, str) and t.strip() for t in lista):
            raise RespuestaInvalida(f"'{nombre}' no es una lista de textos")
    if not 3 <= len(observaciones) <= 5:
        raise RespuestaInvalida(f"se pidieron 3 a 5 observaciones y llegaron {len(observaciones)}")
    if not 1 <= len(acciones) <= 2:
        raise RespuestaInvalida(f"se pidieron 1 o 2 acciones y llegaron {len(acciones)}")
    return [t.strip() for t in observaciones], [t.strip() for t in acciones]


def mensaje_usuario(indicadores):
    return ("Indicadores del día en JSON:\n```json\n"
            + json.dumps(indicadores, ensure_ascii=False, indent=1)
            + "\n```\nDevuelve las observaciones y las acciones.")


def llamar_api(cliente, indicadores, config_ia):
    """Una sola llamada a la API. Devuelve (datos_json, tokens_entrada, tokens_salida)."""
    parametros = dict(
        model=config_ia["modelo"],
        max_tokens=config_ia.get("max_tokens", 4000),
        system=PROMPT_SISTEMA,
        messages=[{"role": "user", "content": mensaje_usuario(indicadores)}],
        output_config={"effort": config_ia.get("esfuerzo", "low"),
                       "format": {"type": "json_schema", "schema": ESQUEMA_RESPUESTA}},
    )
    if config_ia["modelo"] in MODELOS_CON_RESPALDO_SERVIDOR:
        respuesta = cliente.beta.messages.create(**parametros, betas=["server-side-fallback-2026-07-01"],
                                                 fallbacks="default")
    else:
        respuesta = cliente.messages.create(**parametros)

    # Los tokens se cobran aunque la respuesta luego no sirva: se registran de inmediato
    tokens = (respuesta.usage.input_tokens or 0, respuesta.usage.output_tokens or 0)
    log.info("IA: tokens de entrada %d, tokens de salida %d, costo aproximado US$ %.4f",
             *tokens, costo_aproximado(*tokens, config_ia))
    if respuesta.stop_reason == "refusal":
        raise RespuestaInvalida("el modelo no respondió a la solicitud (refusal)")
    if respuesta.stop_reason == "max_tokens":
        raise RespuestaInvalida("la respuesta se cortó por el límite de tokens")
    texto = next((b.text for b in respuesta.content if b.type == "text"), None)
    if texto is None:
        raise RespuestaInvalida("la respuesta no trae texto")
    try:
        return json.loads(texto), *tokens
    except json.JSONDecodeError as error:
        raise RespuestaInvalida("la respuesta no es JSON válido") from error


def costo_aproximado(tokens_entrada, tokens_salida, config_ia):
    return (tokens_entrada * config_ia.get("precio_entrada_usd_por_millon", 0)
            + tokens_salida * config_ia.get("precio_salida_usd_por_millon", 0)) / 1_000_000


def crear_cliente(api_key, config_ia):
    """Cliente de la API. Se le pasa la clave del .env de forma explícita para que nunca
    use otras credenciales guardadas en el equipo (así no hay costos inesperados)."""
    import anthropic                     # importado aquí: sin IA, el paquete ni se carga
    return anthropic.Anthropic(api_key=api_key, timeout=config_ia.get("timeout_segundos", 60), max_retries=2)


def redactar_con_ia(indicadores, config_ia, api_key, cliente=None):
    """Intenta redactar con IA. Lanza RespuestaInvalida o errores de conexión si algo falla."""
    import anthropic

    cliente = cliente or crear_cliente(api_key, config_ia)
    try:
        datos, tokens_entrada, tokens_salida = llamar_api(cliente, indicadores, config_ia)
    except anthropic.AuthenticationError as error:
        raise RespuestaInvalida("la API key no es válida") from error
    except anthropic.RateLimitError as error:
        raise RespuestaInvalida("se superó el límite de uso de la API; probar más tarde") from error
    except anthropic.APIConnectionError as error:
        raise RespuestaInvalida("no hubo conexión con la API (internet o tiempo de espera)") from error
    except anthropic.APIStatusError as error:
        raise RespuestaInvalida(f"la API respondió con error {error.status_code}") from error

    costo = costo_aproximado(tokens_entrada, tokens_salida, config_ia)

    observaciones, acciones = validar_estructura(datos)
    permitidos = numeros_permitidos(indicadores)
    observaciones, descartadas = filtrar_textos(observaciones, permitidos, "observación")
    acciones, acciones_descartadas = filtrar_textos(acciones, permitidos, "acción")
    if len(observaciones) < MINIMO_OBSERVACIONES_VALIDAS or not acciones:
        raise RespuestaInvalida(f"tras la verificación de números quedaron {len(observaciones)} observaciones "
                                f"y {len(acciones)} acciones válidas")
    return ResultadoRedaccion(observaciones, acciones, FUENTE_IA, modelo=config_ia["modelo"],
                              descartadas=descartadas + acciones_descartadas,
                              tokens_entrada=tokens_entrada, tokens_salida=tokens_salida, costo_usd=costo)


# ---------------------------------------------------------------------------
# Respaldo automático (sin IA, sin costo)
# ---------------------------------------------------------------------------
def con_signo(valor):
    return ("+" if valor > 0 else "") + formato_numero(valor)


def redactar_con_reglas(indicadores):
    """Observaciones con plantillas de texto. Usa solo números del JSON de indicadores."""
    observaciones, acciones = [], []
    resumen, variacion = indicadores["resumen"], indicadores["variacion_vs_7_dias"]
    faltantes = indicadores["turnos_faltantes"]
    calidad = indicadores.get("calidad_datos", {})

    if faltantes:
        observaciones.append(f"Falta la información del turno {', '.join(faltantes)}: los indicadores del día "
                             "están incompletos y no son comparables con un día normal.")
        acciones.append(f"Solicitar el archivo del turno {', '.join(faltantes)} y volver a generar el reporte.")

    if not resumen.get("lotes"):
        observaciones.append("No hay lotes válidos para calcular indicadores en esta fecha.")
        return observaciones, acciones or ["Revisar por qué no llegaron datos de producción."]

    texto = (f"Se procesaron {resumen['lotes']} lotes con {formato_numero(resumen['kg_recibidos'])} kg recibidos; "
             f"la merma total fue {formato_numero(resumen['merma_pct'])} % y el rendimiento "
             f"{formato_numero(resumen['rendimiento_pct'])} %")
    if variacion:
        texto += (f" ({con_signo(variacion['merma_pp'])} puntos de merma frente al promedio de los últimos "
                  f"{indicadores['dias_comparacion']} días).")
    else:
        texto += ". No hay historial suficiente para comparar con días anteriores."
    observaciones.append(texto)

    # Efecto mezcla: si cambió qué se procesó, la merma total cambia aunque ningún proceso empeore
    if variacion and variacion["meta_ponderada_pp"] is not None and abs(variacion["meta_ponderada_pp"]) >= 1.0:
        cambio = max((p for p in indicadores["por_proceso"] if p["participacion_kg_7_dias_pct"] is not None),
                     key=lambda p: abs(p["participacion_kg_pct"] - p["participacion_kg_7_dias_pct"]), default=None)
        texto = (f"Parte del cambio en la merma total se explica por la mezcla de productos: la merma esperada según "
                 f"lo procesado fue {formato_numero(resumen['meta_ponderada_pct'])} % "
                 f"({con_signo(variacion['meta_ponderada_pp'])} puntos frente al promedio)")
        if cambio:
            texto += (f"; {cambio['proceso']} representó {formato_numero(cambio['participacion_kg_pct'])} % de los kg, "
                      f"frente a {formato_numero(cambio['participacion_kg_7_dias_pct'])} % en los días anteriores")
        observaciones.append(texto + ".")

    sobre_meta = sorted((p for p in indicadores["por_proceso"] if p["diferencia_vs_meta_pp"] > 0),
                        key=lambda p: p["diferencia_vs_meta_pp"], reverse=True)
    for p in sobre_meta[:2]:
        texto = (f"La merma de {p['proceso']} fue {formato_numero(p['merma_pct'])} %, "
                 f"{formato_numero(p['diferencia_vs_meta_pp'])} puntos sobre la meta de {formato_numero(p['meta_pct'])} %")
        if p["diferencia_vs_7_dias_pp"] is not None:
            texto += f" ({con_signo(p['diferencia_vs_7_dias_pp'])} puntos frente a su promedio de 7 días)"
        observaciones.append(texto + ".")
    if not sobre_meta:
        observaciones.append("Todos los procesos quedaron dentro de su meta de merma.")

    peor = indicadores["linea_turno_con_mayor_desvio"]
    if peor:
        observaciones.append(f"La línea {peor['linea']} en el turno {peor['turno']} tuvo "
                             f"{formato_numero(peor['merma_pct'])} % de merma, {formato_numero(peor['diferencia_vs_meta_pp'])} "
                             f"puntos sobre lo esperado para su mezcla de productos ({peor['lotes']} lotes).")

    causas = indicadores["top_causas_merma"]
    if causas and len(observaciones) < 5:
        detalle = ", ".join(f"{c['causa']} ({formato_numero(c['participacion_pct'])} %)" for c in causas)
        observaciones.append(f"Causas de merma más registradas: {detalle}. Son registros del operador, "
                             "no causas raíz confirmadas.")

    if calidad.get("filas_en_revision") and len(observaciones) < 5:
        n = calidad["filas_en_revision"]
        filas = "1 fila quedó" if n == 1 else f"{n} filas quedaron"
        observaciones.append(f"{filas} en revisión por datos dudosos y no entra{'n' if n > 1 else ''} en los "
                             f"indicadores ({formato_numero(calidad['porcentaje_utilizable'])} % de las filas fue utilizable).")

    if sobre_meta:
        p = sobre_meta[0]
        acciones.append(f"Revisar en piso los lotes de {p['proceso']} fuera de meta (tabla del reporte) "
                        "para confirmar la causa antes de tomar medidas.")
    if calidad.get("filas_en_revision") and len(acciones) < 2:
        acciones.append("Corregir con los responsables de turno las filas en revisión para que entren en el histórico.")
    if not acciones:
        acciones.append("Mantener el seguimiento diario; no hay desvíos que requieran acción inmediata.")
    return observaciones[:5], acciones[:2]


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
def redactar(indicadores, config_ia, api_key=None, cliente=None, motivo_sin_ia=None):
    """Devuelve siempre un ResultadoRedaccion: con IA si se puede, con el respaldo si no."""
    motivo = motivo_sin_ia
    if motivo is None and not config_ia.get("usar_ia", False):
        motivo = "IA desactivada en config.yaml (modo sin costo)"
    elif motivo is None and not api_key:
        motivo = "no hay ANTHROPIC_API_KEY en el archivo .env"

    if motivo is None:
        try:
            return redactar_con_ia(indicadores, config_ia, api_key, cliente)
        except RespuestaInvalida as error:
            motivo = f"la IA no se pudo usar: {error}"
            log.warning("IA: %s. Se usa el respaldo automático.", error)

    caracteres = len(PROMPT_SISTEMA) + len(mensaje_usuario(indicadores))
    log.info("Observaciones con respaldo automático (%s). Si se usara IA, la entrada sería de "
             "unos %d tokens (estimado).", motivo, caracteres // 3)
    observaciones, acciones = redactar_con_reglas(indicadores)
    return ResultadoRedaccion(observaciones, acciones, FUENTE_RESPALDO, motivo_respaldo=motivo)
