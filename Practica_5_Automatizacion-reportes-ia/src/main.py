"""
Reporte diario de producción automatizado.

Ejecuta el flujo completo para una fecha:
  1. Buscar los Excel del día en entrada/ (si falta un turno, se avisa en el reporte)
  2. Consolidar y validar (corregir lo seguro, separar lo dudoso, contar incidencias)
  3. Calcular indicadores (vs meta y vs los últimos 7 días)
  4. Generar los gráficos
  5. Redactar observaciones (IA con verificación de números, o respaldo sin IA)
  6. Generar el PDF
  7. Enviar el correo (por defecto en modo simulación: guarda un .eml)
  8. Mover los Excel a procesados/ y dejar todo registrado en logs/

Uso:
    python src/main.py --fecha 2026-11-30
    python src/main.py --todas            # procesa en orden todas las fechas que haya en entrada/
    python src/main.py --fecha 2026-11-30 --enviar   # envío real por SMTP (datos en .env)
"""

import argparse
import logging
import os
import shutil
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import yaml
from dotenv import load_dotenv

from consolidar import consolidar, fechas_disponibles
from enviar_correo import construir_correo, cuerpo_correo, enviar_reporte
from generar_pdf import generar_pdf, preparar_contexto
from graficos import generar_graficos
from indicadores import calcular_indicadores
from redactor_ia import FUENTE_IA, redactar
from validar import validar

RAIZ = Path(__file__).resolve().parent.parent
log = logging.getLogger("reporte")


# ---------------------------------------------------------------------------
# Configuración y log
# ---------------------------------------------------------------------------
def cargar_config(raiz=RAIZ):
    with open(Path(raiz) / "config.yaml", encoding="utf-8") as archivo:
        config = yaml.safe_load(archivo)
    config["rutas"] = {nombre: Path(raiz) / ruta for nombre, ruta in config["rutas"].items()}
    return config


def configurar_log(carpeta_logs, fecha):
    """Log en consola y en logs/reporte_AAAA-MM-DD.log (se agrega al final en cada ejecución)."""
    Path(carpeta_logs).mkdir(parents=True, exist_ok=True)
    for manejador in list(log.handlers):
        log.removeHandler(manejador)
        manejador.close()
    formato = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S")
    for manejador in [logging.FileHandler(Path(carpeta_logs) / f"reporte_{fecha}.log", encoding="utf-8"),
                      logging.StreamHandler(sys.stdout)]:
        manejador.setFormatter(formato)
        log.addHandler(manejador)
    log.setLevel(logging.INFO)
    log.propagate = False


# ---------------------------------------------------------------------------
# Histórico de lotes validados (para comparar con los días anteriores)
# ---------------------------------------------------------------------------
def leer_historico(ruta):
    ruta = Path(ruta)
    return pd.read_csv(ruta, dtype={"fecha": str}) if ruta.exists() else pd.DataFrame()


def guardar_en_historico(ruta, validos, fecha):
    """Reemplaza los lotes de 'fecha' en el histórico (si se reprocesa un día no se duplica)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    historico = leer_historico(ruta)
    if not historico.empty:
        historico = historico[historico["fecha"] != fecha]
    columnas = [c for c in validos.columns if c not in ("archivo_origen", "fila_excel")]
    pd.concat([historico, validos[columnas]], ignore_index=True).to_csv(ruta, index=False)


def mover_a_procesados(archivos, carpeta_procesados):
    Path(carpeta_procesados).mkdir(parents=True, exist_ok=True)
    movidos = 0
    for archivo in archivos:
        destino = Path(carpeta_procesados) / Path(archivo).name
        if Path(archivo).resolve() == destino.resolve():
            continue                                 # ya estaba en procesados/ (reproceso)
        shutil.move(str(archivo), str(destino))
        movidos += 1
    if movidos:
        log.info("Se movieron %d archivos a procesados/.", movidos)


# ---------------------------------------------------------------------------
# Flujo de un día
# ---------------------------------------------------------------------------
def ejecutar(fecha, config, enviar=False, sin_ia=False, motivo_sin_ia=None):
    """Genera el reporte de 'fecha'. Devuelve un resumen. Lanza excepción solo si no se pudo crear el PDF."""
    inicio = time.perf_counter()
    rutas = config["rutas"]
    log.info("===== Reporte del %s =====", fecha)

    # 1-2. Consolidar y validar
    consolidado = consolidar(rutas["entrada"], fecha, config["turnos_esperados"], rutas["procesados"])
    if not consolidado.archivos_leidos:
        log.warning("No hay ningún archivo utilizable del %s en entrada/. El reporte saldrá sin datos.", fecha)
    validacion = validar(consolidado.datos, fecha)
    calidad = validacion.resumen()
    log.info("Validación: %d filas recibidas, %d válidas, %d en revisión, %d duplicadas, %d correcciones.",
             calidad["filas_recibidas"], calidad["filas_validas"], calidad["filas_en_revision"],
             calidad["duplicados_eliminados"], calidad["correcciones_automaticas"])
    for _, fila in validacion.revision.iterrows():
        log.warning("En revisión: %s fila %s (lote %s): %s", fila["archivo_origen"], fila["fila_excel"],
                    fila["lote_id"], fila["motivo"])

    # 3. Indicadores
    indicadores = calcular_indicadores(
        validacion.validos, leer_historico(rutas["historico"]), fecha, config["metas_merma_pct"],
        config["dias_comparacion"], calidad, consolidado.turnos_recibidos, consolidado.turnos_faltantes)
    resumen = indicadores["resumen"]
    if resumen.get("lotes"):
        log.info("Indicadores: %d lotes, %.1f kg recibidos, merma %.1f %%, %d lotes fuera de meta.",
                 resumen["lotes"], resumen["kg_recibidos"], resumen["merma_pct"], resumen["lotes_fuera_de_meta"])

    # 4. Gráficos (si fallan, el reporte sale igual sin ellos)
    try:
        graficos = generar_graficos(indicadores, rutas["reportes"] / "graficos", fecha)
    except Exception:
        log.exception("No se pudieron crear los gráficos; el reporte saldrá sin ellos.")
        graficos = {}

    # 5. Observaciones
    if sin_ia and motivo_sin_ia is None:
        motivo_sin_ia = "se ejecutó con la opción --sin-ia"
    redaccion = redactar(indicadores, config["ia"], os.getenv("ANTHROPIC_API_KEY"), motivo_sin_ia=motivo_sin_ia)
    log.info("Observaciones redactadas por: %s.", "IA" if redaccion.fuente == FUENTE_IA else "respaldo automático")

    # 6. PDF (sin PDF no hay reporte: este error sí detiene el flujo)
    nombres = [Path(a).name for a in consolidado.archivos_leidos]
    contexto = preparar_contexto(indicadores, validacion, redaccion, graficos, config, nombres)
    ruta_pdf = generar_pdf(contexto, rutas["plantilla"], rutas["reportes"] / f"reporte_produccion_{fecha}.pdf")
    log.info("PDF generado: %s", ruta_pdf.name)

    # 7. Correo
    simulacion = config["correo"].get("modo_simulacion", True) and not enviar
    mensaje = construir_correo(config["correo"], fecha, ruta_pdf, cuerpo_correo(fecha, redaccion, contexto["avisos"]))
    modo_correo, _ = enviar_reporte(mensaje, rutas["reportes"], fecha, simulacion=simulacion)

    # 8. Histórico y archivos
    if not validacion.validos.empty:
        guardar_en_historico(rutas["historico"], validacion.validos, fecha)
    mover_a_procesados(consolidado.archivos_leidos, rutas["procesados"])

    segundos = time.perf_counter() - inicio
    log.info("Terminado en %.1f segundos.", segundos)
    return {"fecha": fecha, "pdf": ruta_pdf, "fuente_observaciones": redaccion.fuente, "correo": modo_correo,
            "turnos_faltantes": consolidado.turnos_faltantes, "costo_ia_usd": redaccion.costo_usd,
            "segundos": round(segundos, 1)}


# ---------------------------------------------------------------------------
# Línea de comandos
# ---------------------------------------------------------------------------
def fecha_valida(texto):
    try:
        return datetime.strptime(texto, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{texto}' no es una fecha AAAA-MM-DD") from None


def main(argumentos=None):
    parser = argparse.ArgumentParser(description="Genera el reporte diario de producción.")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--fecha", type=fecha_valida, help="día a reportar (AAAA-MM-DD). Por defecto: ayer")
    grupo.add_argument("--todas", action="store_true", help="procesa en orden todas las fechas de entrada/")
    parser.add_argument("--enviar", action="store_true", help="envía el correo de verdad (por defecto se simula)")
    parser.add_argument("--sin-ia", action="store_true", help="no usa la IA aunque esté activada en config.yaml")
    opciones = parser.parse_args(argumentos)

    load_dotenv(RAIZ / ".env")
    config = cargar_config()

    if opciones.todas:
        fechas = fechas_disponibles(config["rutas"]["entrada"])
        if not fechas:
            print("No hay archivos en entrada/. Primero ejecute: python src/simular_turnos.py")
            return 1
    else:
        fechas = [opciones.fecha or (date.today() - timedelta(days=1)).isoformat()]

    codigo = 0
    for fecha in fechas:
        configurar_log(config["rutas"]["logs"], fecha)
        # Al ponerse al día con varias fechas, la IA solo se usa en la más reciente (ahorro de costo)
        motivo = None
        if fecha != fechas[-1]:
            motivo = "reporte de un día atrasado; la IA solo se usa en el más reciente para no generar costo"
        try:
            resultado = ejecutar(fecha, config, enviar=opciones.enviar, sin_ia=opciones.sin_ia, motivo_sin_ia=motivo)
            print(f"Reporte del {fecha}: {resultado['pdf'].relative_to(RAIZ)} "
                  f"(observaciones: {resultado['fuente_observaciones']}, correo: {resultado['correo']})")
        except Exception:
            log.exception("El reporte del %s no se pudo generar. Los archivos se quedan en entrada/.", fecha)
            codigo = 1
    return codigo


if __name__ == "__main__":
    sys.exit(main())
