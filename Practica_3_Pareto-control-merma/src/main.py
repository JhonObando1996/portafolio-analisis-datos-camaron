"""
main.py
Ejecuta el análisis completo siguiendo el ciclo DMAIC:

  Definir   -> el problema es la merma (kg de camarón que se pierden)
  Medir     -> cargar datos y (paso explícito) ajustar los datos sintéticos
  Analizar  -> Pareto, estratificación línea × turno, gráficos de control,
               capacidad del proceso, Ishikawa y 5 porqués
  Mejorar   -> contramedidas en el informe A3
  Controlar -> qué gráfico de control vigilar (informe A3)

Uso:
    python src/main.py               # con el ajuste documentado de datos sintéticos
    python src/main.py --sin-ajuste  # datos originales del proyecto 1, sin ajuste
"""

import argparse
import sys
from pathlib import Path

# Permite ejecutar "python src/main.py" desde la raíz o importarlo desde el notebook
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from ajuste_datos import ajustar_datos, resumen_ajuste  # noqa: E402
from capacidad import calcular_capacidad, grafico_capacidad  # noqa: E402
from causa_raiz import dibujar_ishikawa  # noqa: E402
from cargar import RAIZ, cargar_datos  # noqa: E402
from graficos_control import generar_graficos_control  # noqa: E402
from informe import generar_informe_a3  # noqa: E402
from pareto import generar_paretos, grafico_matriz_linea_turno  # noqa: E402


def _exportar(tabla: pd.DataFrame, ruta: Path) -> None:
    """CSV con ';' y coma decimal para abrirlo directo en Excel en español."""
    tabla.round(3).to_csv(ruta, index=False, sep=";", decimal=",", encoding="utf-8-sig")


def ejecutar(ajustar: bool = True, verbose: bool = True) -> dict:
    """Corre todo el análisis y devuelve un diccionario con los resultados."""
    sufijo = "" if ajustar else "_sin_ajuste"
    carpeta_graficos = RAIZ / "graficos" / ("" if ajustar else "sin_ajuste")
    carpeta_resultados = RAIZ / "resultados" / ("" if ajustar else "sin_ajuste")
    carpeta_graficos.mkdir(parents=True, exist_ok=True)
    carpeta_resultados.mkdir(parents=True, exist_ok=True)

    def log(texto: str) -> None:
        if verbose:
            print(texto)

    # ---------------- MEDIR ----------------
    log("[1/6] Cargando datos...")
    original, fuente = cargar_datos()
    log(f"      Fuente: {fuente} - {len(original)} lotes")

    if ajustar:
        log("[2/6] Ajuste EXPLÍCITO de datos sintéticos (ver src/ajuste_datos.py)...")
        datos, bitacora = ajustar_datos(original)
        texto_ajuste = resumen_ajuste(original, datos, bitacora)
        _exportar(bitacora, carpeta_resultados / "00_bitacora_ajustes.csv")
        log(f"      {texto_ajuste}")
    else:
        log("[2/6] Sin ajuste: se usan los datos originales.")
        datos, bitacora, texto_ajuste = original, pd.DataFrame(), "Sin ajuste."

    # ---------------- ANALIZAR ----------------
    log("[3/6] Pareto y estratificación...")
    tablas_pareto = generar_paretos(datos, carpeta_graficos)
    for nombre, tabla in tablas_pareto.items():
        _exportar(tabla, carpeta_resultados / f"01_pareto_{nombre}.csv")
    matriz = grafico_matriz_linea_turno(datos, carpeta_graficos)
    _exportar(matriz.reset_index(), carpeta_resultados / "02_matriz_linea_turno.csv")

    log("[4/6] Gráficos de control (I-MR y X̄-R) con reglas de Western Electric...")
    senales, limites = generar_graficos_control(datos, carpeta_graficos)
    _exportar(senales, carpeta_resultados / "03_senales_fuera_de_control.csv")
    _exportar(limites, carpeta_resultados / "04_limites_de_control.csv")

    log("[5/6] Capacidad del proceso (Cpk)...")
    capacidad = calcular_capacidad(datos)
    grafico_capacidad(datos, capacidad, carpeta_graficos / "11_capacidad.png")
    _exportar(capacidad, carpeta_resultados / "05_capacidad.csv")

    causa_principal = tablas_pareto["general"]["causa_merma"].iat[0]
    dibujar_ishikawa(causa_principal, carpeta_graficos / "12_ishikawa.png")

    resultados = {
        "fuente": fuente,
        "ajustado": ajustar,
        "texto_ajuste": texto_ajuste,
        "datos": datos,
        "bitacora": bitacora,
        "pareto": tablas_pareto,
        "matriz_linea_turno": matriz,
        "senales": senales,
        "limites": limites,
        "capacidad": capacidad,
        "causa_principal": causa_principal,
    }

    # ---------------- MEJORAR / CONTROLAR ----------------
    log("[6/6] Generando informe A3...")
    ruta_informe = RAIZ / "informe" / f"informe_A3{sufijo}.md"
    ruta_informe.parent.mkdir(exist_ok=True)
    ruta_informe.write_text(generar_informe_a3(resultados), encoding="utf-8")

    def relativa(ruta: Path) -> str:
        return ruta.relative_to(RAIZ).as_posix()

    log(f"\nListo. Gráficos en {relativa(carpeta_graficos)}/")
    log(f"       Tablas en  {relativa(carpeta_resultados)}/")
    log(f"       Informe en {relativa(ruta_informe)}")
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Análisis de merma con herramientas DMAIC.")
    parser.add_argument("--sin-ajuste", action="store_true",
                        help="usa los datos originales, sin el ajuste de datos sintéticos")
    argumentos = parser.parse_args()
    ejecutar(ajustar=not argumentos.sin_ajuste)
