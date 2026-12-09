"""Página Detalle de lotes: tabla filtrable, ordenable y descargable."""

from io import BytesIO

import pandas as pd
import streamlit as st

from src import indicadores as ind
from src.filtros import exigir_datos, obtener_contexto, texto_periodo

ctx = obtener_contexto()
st.title("Detalle de lotes")
st.caption(texto_periodo(ctx))
exigir_datos(ctx.df)

tabla = ind.tabla_detalle(ctx.df, ctx.metas)

col_buscar, col_solo = st.columns([2, 1])
buscar = col_buscar.text_input("Buscar lote, operador o causa", placeholder="Ej.: LT-26624, OP-012, Cabeza rota")
solo_fuera = col_solo.toggle("Solo lotes fuera de meta")
if buscar:
    texto = buscar.strip().lower()
    tabla = tabla[tabla[["lote_id", "operador_id", "causa_merma"]]
                  .apply(lambda columna: columna.str.lower().str.contains(texto, regex=False)).any(axis=1)]
if solo_fuera:
    tabla = tabla[tabla["fuera_de_meta"]]

fuera = int(tabla["fuera_de_meta"].sum())
st.markdown(f"**{ind.formato_numero(len(tabla), 0)} lotes** · "
            f"**{ind.formato_numero(fuera, 0)}** fuera de meta (resaltados en rojo claro). "
            "Haz clic en el encabezado de una columna para ordenar.")

if tabla.empty:
    st.info("Ningún lote coincide con la búsqueda.", icon="🔍")
    st.stop()

NOMBRES = {
    "lote_id": "Lote", "fecha": "Fecha", "proceso": "Proceso", "linea": "Línea", "turno": "Turno",
    "talla": "Talla", "operador_id": "Operador", "causa_merma": "Causa de merma",
    "peso_recibido_kg": "Recibido (kg)", "peso_procesado_kg": "Procesado (kg)", "merma_kg": "Merma (kg)",
    "porcentaje_merma": "Merma %", "meta_merma_pct": "Meta %", "rendimiento_pct": "Rendimiento %",
    "fuera_de_meta": "Fuera de meta",
}
vista = tabla.rename(columns=NOMBRES)


def resaltar(fila: pd.Series) -> list[str]:
    color = "background-color: #fde2e0" if fila["Fuera de meta"] else ""
    return [color] * len(fila)


estilo = (vista.style.apply(resaltar, axis=1)
          .format(precision=1, thousands=".", decimal=",",
                  subset=["Recibido (kg)", "Procesado (kg)", "Merma (kg)", "Merma %", "Meta %",
                          "Rendimiento %"])
          .format(lambda f: f.strftime("%d/%m/%Y"), subset=["Fecha"])
          .format(lambda v: "Sí" if v else "No", subset=["Fuera de meta"]))
st.dataframe(estilo, hide_index=True, width="stretch", height=520)

# --- Descargas ---
nombre = f"lotes_{ctx.fecha_inicio:%Y%m%d}_{ctx.fecha_fin:%Y%m%d}"
excel = BytesIO()
with pd.ExcelWriter(excel, engine="openpyxl") as escritor:
    vista.to_excel(escritor, index=False, sheet_name="lotes")
csv = vista.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")

d1, d2, _ = st.columns([1, 1, 2])
d1.download_button("Descargar Excel", excel.getvalue(), file_name=f"{nombre}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                   icon=":material/download:", width="stretch")
d2.download_button("Descargar CSV", csv, file_name=f"{nombre}.csv", mime="text/csv",
                   icon=":material/download:", width="stretch")
st.caption("Las descargas incluyen exactamente los lotes que ves en la tabla (filtros y búsqueda aplicados).")
