"""
Paso 6 del flujo: llenar la plantilla HTML (Jinja2) y convertirla a PDF.

Se usa xhtml2pdf (construido sobre reportlab) porque funciona igual en Windows y Linux
sin instalar programas externos.
"""

import base64
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from indicadores import formato_numero

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
MAXIMO_FILAS_REVISION = 8


def fecha_larga(fecha):
    """'2026-11-30' -> 'lunes 30 de noviembre de 2026'."""
    dia = datetime.strptime(str(fecha), "%Y-%m-%d")
    return f"{DIAS[dia.weekday()]} {dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def con_signo(valor, sufijo=""):
    if valor is None:
        return "s/d"
    return ("+" if valor > 0 else "") + formato_numero(valor, sufijo=sufijo)


def imagen_incrustada(ruta):
    """PNG -> 'data:image/png;base64,...'. Así el PDF no depende de la carpeta desde donde se ejecuta
    (xhtml2pdf no lee archivos fuera de la carpeta de trabajo, por seguridad)."""
    return "data:image/png;base64," + base64.b64encode(Path(ruta).read_bytes()).decode("ascii")


def tarjeta(nombre, valor, sufijo, variacion, sufijo_variacion, subir_es_malo=None, malo=False):
    """Una tarjeta de KPI. subir_es_malo: True (merma), False (rendimiento), None (neutral)."""
    delta_malo = False
    if variacion is None:
        delta = "sin historial"
    else:
        delta = f"{con_signo(variacion, sufijo_variacion)} vs 7 días"
        if subir_es_malo is not None and variacion != 0:
            delta_malo = (variacion > 0) == subir_es_malo
    return {"nombre": nombre, "valor": formato_numero(valor, 0 if sufijo == "" else 1, sufijo),
            "delta": delta, "delta_malo": delta_malo, "malo": malo}


def armar_tarjetas(indicadores):
    resumen = indicadores["resumen"]
    if not resumen.get("lotes"):
        return []
    v = indicadores["variacion_vs_7_dias"] or {}
    merma_sobre_meta = any(p["diferencia_vs_meta_pp"] > 0 for p in indicadores["por_proceso"])
    return [
        tarjeta("Kg recibidos", resumen["kg_recibidos"], "", v.get("kg_recibidos_pct"), " %"),
        tarjeta("Kg procesados", resumen["kg_procesados"], "", None, ""),
        tarjeta("Rendimiento", resumen["rendimiento_pct"], " %", v.get("rendimiento_pp"), " pp", subir_es_malo=False),
        tarjeta("Merma", resumen["merma_pct"], " %", v.get("merma_pp"), " pp", subir_es_malo=True, malo=merma_sobre_meta),
        tarjeta("Lotes", resumen["lotes"], "", None, ""),
        tarjeta("Lotes fuera de meta", resumen["lotes_fuera_de_meta_pct"], " %", v.get("lotes_fuera_de_meta_pp"),
                " pp", subir_es_malo=True, malo=resumen["lotes_fuera_de_meta"] > 0),
    ]


def preparar_contexto(indicadores, validacion, redaccion, graficos, config, archivos):
    """Convierte todo a textos ya formateados: la plantilla solo los coloca."""
    calidad = validacion.resumen()
    promedio = indicadores["promedio_7_dias"]
    tarjetas = armar_tarjetas(indicadores)
    if tarjetas:   # kg procesados y lotes no tienen comparación propia: se indica el valor del día
        tarjetas[1]["delta"] = f"de {formato_numero(indicadores['resumen']['kg_recibidos'], 0)} kg"
        tarjetas[4]["delta"] = f"{len(indicadores['turnos_recibidos'])} de {len(config['turnos_esperados'])} turnos"

    avisos = []
    if indicadores["turnos_faltantes"]:
        avisos.append(f"no llegó o no se pudo leer el archivo del turno {', '.join(indicadores['turnos_faltantes'])}. "
                      "Los indicadores del día están incompletos.")
    if not indicadores["resumen"].get("lotes"):
        avisos.append("no hay lotes válidos en esta fecha.")

    revision = validacion.revision.head(MAXIMO_FILAS_REVISION)
    return {
        "planta": config["planta"],
        "fecha": indicadores["fecha"],
        "fecha_larga": fecha_larga(indicadores["fecha"]),
        "generado": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "avisos": avisos,
        "tarjetas": tarjetas,
        "dias_comparacion": indicadores["dias_comparacion"],
        "texto_historial": (f"{promedio['dias_con_datos']} días con datos" if promedio else "sin historial disponible"),
        "texto_esperada": (f"Merma esperada según la mezcla del día: "
                           f"{formato_numero(indicadores['resumen']['meta_ponderada_pct'], sufijo=' %')}. "
                           if indicadores["resumen"].get("lotes") else ""),
        "texto_metas": ", ".join(f"{p} {formato_numero(m)} %" for p, m in config["metas_merma_pct"].items()),
        "observaciones": redaccion.observaciones,
        "acciones": redaccion.acciones,
        "etiqueta_fuente": redaccion.etiqueta,
        "graficos": {nombre: imagen_incrustada(ruta) for nombre, ruta in graficos.items()},
        "procesos": [{
            "proceso": p["proceso"], "lotes": p["lotes"], "kg": formato_numero(p["kg_recibidos"], 0),
            "merma": formato_numero(p["merma_pct"], sufijo=" %"), "meta": formato_numero(p["meta_pct"], sufijo=" %"),
            "vs_meta": con_signo(p["diferencia_vs_meta_pp"]), "promedio": formato_numero(p["promedio_7_dias_pct"], sufijo=" %"),
            "vs_7": con_signo(p["diferencia_vs_7_dias_pp"]), "malo": p["diferencia_vs_meta_pp"] > 0,
        } for p in indicadores["por_proceso"]],
        "total_fuera": indicadores["resumen"].get("lotes_fuera_de_meta", 0),
        "lotes_fuera": [{
            **l, "merma": formato_numero(l["merma_pct"], sufijo=" %"), "meta": formato_numero(l["meta_pct"], sufijo=" %"),
            "exceso": con_signo(l["exceso_pp"]),
        } for l in indicadores["lotes_fuera_de_meta"]],
        "lotes_no_listados": indicadores["lotes_fuera_de_meta_no_listados"],
        "calidad": {**calidad, "porcentaje_utilizable": formato_numero(calidad["porcentaje_utilizable"], sufijo=" %")},
        "archivos": ", ".join(archivos) if archivos else "ninguno",
        "reglas": validacion.tabla_por_regla().to_dict("records"),
        "revision": [{"archivo": r["archivo_origen"], "fila": r["fila_excel"], "lote": r["lote_id"] or "(vacío)",
                      "motivo": r["motivo"]} for _, r in revision.iterrows()],
    }


def renderizar_html(contexto, plantilla):
    plantilla = Path(plantilla)
    entorno = Environment(loader=FileSystemLoader(plantilla.parent), autoescape=select_autoescape(["html"]))
    return entorno.get_template(plantilla.name).render(**contexto)


def html_a_pdf(html, ruta_pdf):
    """Convierte el HTML a PDF. Lanza RuntimeError si xhtml2pdf reporta errores."""
    from xhtml2pdf import pisa

    ruta_pdf = Path(ruta_pdf)
    ruta_pdf.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta_pdf, "wb") as archivo:
        resultado = pisa.CreatePDF(html, dest=archivo, encoding="utf-8")
    if resultado.err:
        raise RuntimeError(f"xhtml2pdf encontró {resultado.err} errores al crear el PDF")
    return ruta_pdf


def generar_pdf(contexto, plantilla, ruta_pdf):
    return html_a_pdf(renderizar_html(contexto, plantilla), ruta_pdf)
