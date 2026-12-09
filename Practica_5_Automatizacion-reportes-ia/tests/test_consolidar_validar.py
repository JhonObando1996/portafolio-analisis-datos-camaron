"""Pruebas de la consolidación de archivos y de las reglas de validación."""

import pandas as pd

from conftest import FECHA, como_consolidado, guardar_turno, lote
from consolidar import consolidar
from validar import validar

TURNOS = ["Mañana", "Tarde", "Noche"]


# ---------------------------------------------------------------------------
# Consolidación
# ---------------------------------------------------------------------------
def test_consolidar_con_un_turno_faltante_no_falla(tmp_path):
    guardar_turno(tmp_path, "manana", [lote("A1"), lote("A2")])
    guardar_turno(tmp_path, "tarde", [lote("B1", turno="Tarde")])

    resultado = consolidar(tmp_path, FECHA, TURNOS)

    assert resultado.turnos_recibidos == ["Mañana", "Tarde"]
    assert resultado.turnos_faltantes == ["Noche"]
    assert len(resultado.datos) == 3
    assert set(resultado.datos["archivo_origen"]) == {"produccion_2026-11-30_manana.xlsx",
                                                      "produccion_2026-11-30_tarde.xlsx"}


def test_consolidar_archivo_danado_se_reporta_y_sigue(tmp_path):
    guardar_turno(tmp_path, "manana", [lote("A1")])
    (tmp_path / "produccion_2026-11-30_tarde.xlsx").write_text("esto no es un Excel")
    pd.DataFrame({"otra_columna": [1]}).to_excel(tmp_path / "produccion_2026-11-30_noche.xlsx", index=False)

    resultado = consolidar(tmp_path, FECHA, TURNOS)

    assert resultado.turnos_recibidos == ["Mañana"]
    assert resultado.turnos_faltantes == ["Tarde", "Noche"]
    motivos = dict(resultado.archivos_con_error)
    assert "no se pudo abrir" in motivos["produccion_2026-11-30_tarde.xlsx"]
    assert "faltan las columnas" in motivos["produccion_2026-11-30_noche.xlsx"]


def test_reprocesar_usa_procesados_y_suma_el_turno_que_llego_tarde(tmp_path):
    entrada, procesados = tmp_path / "entrada", tmp_path / "procesados"
    entrada.mkdir(), procesados.mkdir()
    guardar_turno(procesados, "manana", [lote("A1")])                 # ya procesado ayer
    guardar_turno(procesados, "tarde", [lote("B1", turno="Tarde")])
    guardar_turno(entrada, "noche", [lote("C1", turno="Noche")])      # llegó tarde

    resultado = consolidar(entrada, FECHA, TURNOS, carpeta_procesados=procesados)

    assert resultado.turnos_recibidos == TURNOS and resultado.turnos_faltantes == []
    assert len(resultado.datos) == 3


def test_consolidar_sin_archivos_devuelve_tabla_vacia(tmp_path):
    resultado = consolidar(tmp_path, FECHA, TURNOS)
    assert resultado.datos.empty
    assert resultado.turnos_faltantes == TURNOS


# ---------------------------------------------------------------------------
# Validación
# ---------------------------------------------------------------------------
def test_validar_corrige_lo_seguro():
    sucio = lote("A1", linea="Linea 2")
    sucio["turno"] = "MANANA"
    sucio["talla"] = "21/25"
    sucio["peso_recibido_kg"] = "1000,00"          # peso como texto con coma
    sucio["causa_merma"] = None                   # opcional vacío

    resultado = validar(como_consolidado([sucio]), FECHA)

    fila = resultado.validos.iloc[0]
    assert (fila["turno"], fila["linea"], fila["talla"]) == ("Mañana", "L2", "21-25")
    assert fila["peso_recibido_kg"] == 1000.0
    assert fila["causa_merma"] == "SIN DATO"
    assert set(resultado.incidencias["regla"]) == {"R02", "R03", "R07", "R09", "R17"}
    assert resultado.revision.empty


def test_validar_separa_lo_dudoso_y_elimina_duplicados():
    negativo = lote("A2")
    negativo["peso_procesado_kg"] = -650.0
    mayor = lote("A3")
    mayor["peso_procesado_kg"] = 1050.0           # procesado mayor al recibido
    talla_rara = lote("A4")
    talla_rara["talla"] = "99-100"
    filas = [lote("A1"), lote("A1"), negativo, mayor, talla_rara]   # A1 viene duplicado exacto

    resultado = validar(como_consolidado(filas), FECHA)

    assert list(resultado.validos["lote_id"]) == ["A1"]
    assert resultado.duplicados == 1
    motivos = dict(zip(resultado.revision["lote_id"], resultado.revision["motivo"]))
    assert motivos == {"A2": "Peso negativo o no numérico", "A3": "Peso procesado mayor al recibido",
                       "A4": "Valor fuera del catálogo permitido"}
    assert resultado.resumen()["filas_en_revision"] == 3


def test_validar_recalcula_merma_y_marca_lote_repetido():
    mal_sumada = lote("A1")
    mal_sumada["merma_kg"] = 380.0                # debería ser 350
    repetido_1, repetido_2 = lote("B1", recibido=900.0, merma=300.0), lote("B1", recibido=950.0, merma=320.0)

    resultado = validar(como_consolidado([mal_sumada, repetido_1, repetido_2]), FECHA)

    assert resultado.validos.iloc[0]["merma_kg"] == 350.0
    assert "R14" in set(resultado.incidencias["regla"])
    assert list(resultado.revision["lote_id"]) == ["B1", "B1"]     # no se sabe cuál de los dos es el bueno


def test_validar_detecta_lote_de_otro_dia():
    resultado = validar(como_consolidado([lote("A1", fecha="2026-11-29")]), FECHA)
    assert resultado.validos.empty
    assert "distintos a los del archivo" in resultado.revision.iloc[0]["motivo"]
