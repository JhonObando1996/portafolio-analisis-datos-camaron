"""
informe.py
Genera informe/informe_A3.md: un informe tipo A3 de una página, con los
números reales del análisis, escrito para un jefe de planta.

El A3 (por el tamaño de hoja) es la forma Lean de resumir un problema y su
solución en una sola página: antecedentes -> situación -> objetivo ->
causas -> contramedidas -> plan -> seguimiento.
"""

import pandas as pd

from capacidad import CPK_OBJETIVO
from causa_raiz import CAUSA_RAIZ_HIPOTETICA, CINCO_PORQUES

# Parámetros del objetivo SMART (meta propuesta, ajustable)
REDUCCION_OBJETIVO_CAUSAS = 0.20     # -20 % de kg perdidos por las 2 causas principales
BRECHA_MAXIMA_OBJETIVO_PP = 0.5      # la peor combinación línea × turno a menos de 0,5 pp


def _n(valor: float, decimales: int = 0) -> str:
    """Formato numérico español: 1.234,5"""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def generar_informe_a3(r: dict) -> str:
    datos: pd.DataFrame = r["datos"]
    pareto = r["pareto"]["general"]
    capacidad: pd.DataFrame = r["capacidad"]
    senales: pd.DataFrame = r["senales"]
    matriz: pd.DataFrame = r["matriz_linea_turno"]

    # --- Números de la situación actual ---
    inicio, fin = datos["fecha"].min(), datos["fecha"].max()
    meses = (fin - inicio).days / 30.4
    kg_recibidos = datos["peso_recibido_kg"].sum()
    kg_merma = datos["merma_kg"].sum()
    pct_merma = kg_merma / kg_recibidos * 100

    vitales = pareto[pareto["vital"]]
    top2 = pareto.head(2)
    nombres_top2 = " y ".join(top2["causa_merma"])
    pct_top2 = top2["pct"].sum()
    kg_top2_mes = top2["kg_merma"].sum() / meses
    kg_ahorro_mes = kg_top2_mes * REDUCCION_OBJETIVO_CAUSAS

    linea_peor, turno_peor = matriz.stack().idxmax()
    brecha_peor = matriz.loc[linea_peor, turno_peor]

    imr = senales[senales["grafico"] == "I-MR"]
    imr_peor = ((imr["linea"] == linea_peor) & (imr["turno"] == turno_peor)).sum()
    lotes_peor = ((datos["linea"] == linea_peor) & (datos["turno"] == turno_peor)).sum()
    fuera_limites = imr["regla_incumplida"].str.contains("R1").sum()

    cap = capacidad.set_index("proceso")
    peor_cap = capacidad.sort_values("Cpk").iloc[0]

    procesos_no_capaces = (capacidad["Cpk"] < CPK_OBJETIVO).sum()
    if procesos_no_capaces == len(capacidad):
        texto_capacidad = "**Ningún proceso cumple la especificación de forma confiable**"
    elif procesos_no_capaces:
        texto_capacidad = f"**{procesos_no_capaces} de {len(capacidad)} procesos no cumplen la especificación de forma confiable**"
    else:
        texto_capacidad = "**Todos los procesos cumplen la especificación**"

    if brecha_peor > BRECHA_MAXIMA_OBJETIVO_PP:
        objetivo_2 = (f"Bajar la brecha de {linea_peor}-{turno_peor} de {_n(brecha_peor, 1)} "
                      f"a menos de {_n(BRECHA_MAXIMA_OBJETIVO_PP, 1)} puntos.")
    else:
        objetivo_2 = (f"Mantener todas las combinaciones línea × turno a menos de "
                      f"{_n(BRECHA_MAXIMA_OBJETIVO_PP, 1)} puntos del promedio de su proceso.")

    causa = r["causa_principal"]
    porques = CINCO_PORQUES[causa]

    # --- Fechas del plan (a partir del cierre de los datos) ---
    def semana(n: int) -> str:
        return (fin + pd.Timedelta(days=7 * n)).strftime("%d-%m-%Y")
    fecha_meta = (fin + pd.Timedelta(days=120)).strftime("%d-%m-%Y")

    nota_datos = (
        "> **Datos sintéticos**, ajustados a propósito para el ejercicio "
        "(ver `src/ajuste_datos.py`). Los límites de especificación son supuestos."
        if r["ajustado"] else
        "> **Datos sintéticos** del proyecto 1, sin ajuste. Los límites de especificación son supuestos."
    )

    filas_cap = "\n".join(
        f"| {p} | {_n(f.promedio_pct, 1)} % | {_n(f.LES_pct_merma, 0)} % | "
        f"{_n(f.Cpk, 2)} | {_n(f.pct_fuera_observado, 1)} % |"
        for p, f in cap.iterrows()
    )

    return f"""# Informe A3 · Reducción de merma en planta procesadora de camarón

**Periodo analizado:** {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} · **Lotes:** {_n(len(datos))} · **Fuente:** {r["fuente"]}
**Preparado por:** Área de Mejora Continua · **Método:** DMAIC

{nota_datos}

## 1. Antecedentes
La merma (camarón recibido que no sale como producto) es el principal costo variable de la planta.
Cada punto de merma que se reduce es producto vendible que hoy se pierde.

## 2. Situación actual
- Se recibieron **{_n(kg_recibidos)} kg** y se perdieron **{_n(kg_merma)} kg ({_n(pct_merma, 1)} %)**.
- **{nombres_top2}** explican el **{_n(pct_top2, 0)} %** de los kg perdidos
  (≈ {_n(kg_top2_mes)} kg por mes). Con {len(vitales)} de {len(pareto)} causas se supera el 80 %.
- La combinación **línea {linea_peor} · turno {turno_peor}** pierde **{_n(brecha_peor, 1)} puntos más**
  que el promedio de su proceso. Tiene el {_n(lotes_peor / len(datos) * 100, 0)} % de los lotes, pero
  el {_n(imr_peor / max(len(imr), 1) * 100, 0)} % de las alertas de los gráficos de control.
- {fuera_limites} lotes salieron de los límites de control: son señales de una causa especial que hay que investigar.
- {texto_capacidad} (meta: Cpk ≥ {_n(CPK_OBJETIVO, 2)}):

| Proceso | Merma promedio | Límite (supuesto) | Cpk | Lotes fuera del límite |
|---|---|---|---|---|
{filas_cap}

<img src="../graficos/01_pareto_causas.png" width="49%"> <img src="../graficos/04_matriz_linea_turno.png" width="40%">

## 3. Objetivo (SMART)
Al **{fecha_meta}**:
1. Reducir en **{_n(REDUCCION_OBJETIVO_CAUSAS * 100)} %** los kg perdidos por {nombres_top2}
   (de ≈ {_n(kg_top2_mes)} a ≈ {_n(kg_top2_mes - kg_ahorro_mes)} kg/mes; **≈ {_n(kg_ahorro_mes)} kg/mes recuperados**).
2. {objetivo_2}

## 4. Análisis de causa raíz (hipótesis a validar en planta)
- **Ishikawa (6M)** para *{causa}*: ver `graficos/12_ishikawa.png`.
- **5 porqués:** {porques[0][1]} → {porques[1][1]} → {porques[2][1]} → {porques[3][1]} → **{porques[4][1]}**
- **Causa raíz probable:** {CAUSA_RAIZ_HIPOTETICA[causa]}
- **{linea_peor}-{turno_peor}:** por confirmar en piso. Hipótesis: ajuste de la máquina, personal o supervisión distintos en ese turno.

## 5. Contramedidas propuestas
| Problema | Contramedida | Tipo |
|---|---|---|
| Esperas sin hielo | Estándar de tiempo máximo de espera y de hielo por gaveta, visible en la línea | Método |
| Falta de datos de origen | Registrar hora de cosecha y temperatura de llegada de cada lote | Medición |
| Causa anotada de memoria | Registrar la causa al momento, con criterio fotográfico de cada defecto | Medición |
| {linea_peor}-{turno_peor} | Auditoría en piso del turno; revisar ajuste de la clasificadora y entrenar al personal | Máquina / Mano de obra |
| Recepción sin programar | Programar la descarga según la capacidad de cada línea (FIFO) | Método |

## 6. Plan de implementación
| Qué | Quién | Cuándo |
|---|---|---|
| Validar hipótesis en piso (observación y entrevistas) | Mejora continua + supervisores | {semana(1)} |
| Auditoría de {linea_peor}-{turno_peor} y ajuste de la clasificadora | Mantenimiento + supervisor de noche | {semana(2)} |
| Registro de hora de cosecha y temperatura de llegada | Calidad + recepción | {semana(3)} |
| Estándar de espera e hielo; capacitación de operadores | Jefe de producción + mejora continua | {semana(4)} |
| Programación de descarga por capacidad de línea | Jefe de planta + recepción | {semana(6)} |
| Revisión de resultados y ajuste del plan | Jefe de planta + equipo | {fecha_meta} |

## 7. Seguimiento
- **Gráfico I-MR del % de merma por lote** de {peor_cap["proceso"]} y del resto de procesos, revisado a diario: cualquier punto rojo se investiga ese mismo día.
- **Gráfico X̄-R diario** para ver si el promedio baja de forma sostenida (8 días seguidos bajo la línea central = mejora real).
- **Pareto mensual de causas** para confirmar que {nombres_top2} pierden peso.
- Cuando la mejora se confirme, **recalcular los límites de control** con los datos nuevos y estandarizar.
"""
