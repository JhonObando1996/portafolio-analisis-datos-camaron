"""Página Calidad de datos: el dashboard se alimenta de datos validados (proyecto 1)."""

import streamlit as st

from src import graficos, indicadores as ind
from src.datos import cargar_calidad

st.title("Calidad de datos")
st.caption("Resultado de la limpieza del proyecto 1. Esta página no depende de los filtros: "
           "muestra el proceso completo de validación del registro original.")

incidencias, resumen = cargar_calidad()
calidad = ind.resumen_calidad(incidencias, resumen)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Filas originales", ind.formato_numero(calidad["filas_originales"], 0), border=True)
c2.metric("Filas utilizables", ind.formato_numero(calidad["filas_limpias"], 0), border=True)
c3.metric("% utilizables", ind.formato_numero(calidad["pct_utilizables"], 1, " %"), border=True,
          help="Filas limpias sobre filas únicas (después de quitar duplicados exactos).")
c4.metric("Enviadas a revisión", ind.formato_numero(calidad["filas_revision"], 0), border=True)

st.markdown(
    f"Se detectaron **{ind.formato_numero(calidad['total_incidencias'], 0)} incidencias** con "
    "17 reglas de calidad. Solo se corrigió automáticamente lo que era seguro corregir "
    "(formatos, textos, cálculos); lo dudoso se envió a revisión en lugar de inventar datos.")

izquierda, derecha = st.columns([2, 1], gap="large")
with izquierda:
    st.plotly_chart(graficos.incidencias_por_regla(calidad["por_regla"]), width="stretch")
with derecha:
    st.subheader("Qué se hizo con cada incidencia")
    st.dataframe(calidad["por_accion"].rename(columns={"accion": "Acción", "cantidad": "Incidencias"}),
                 hide_index=True, width="stretch")
    st.caption("Corregido automáticamente: el dato se arregló con una regla segura y quedó registrado. "
               "Enviado a revisión: el lote se separó para que una persona lo valide.")
