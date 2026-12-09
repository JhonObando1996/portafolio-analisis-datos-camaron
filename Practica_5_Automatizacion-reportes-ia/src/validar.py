"""
Paso 2 del flujo: reglas de calidad de datos (las del proyecto 1, adaptadas a un día).

Criterio:
- Lo SEGURO se corrige solo (formato de turno, línea, talla, peso como texto, merma mal sumada).
- Lo DUDOSO se separa "en revisión" y NO entra en los indicadores (peso negativo, talla
  inexistente, procesado mayor que recibido, lote repetido con datos distintos...).
- Cada corrección o envío a revisión queda registrado como una incidencia.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from consolidar import COLUMNAS

CORREGIDO = "Corregido automáticamente"
REVISION = "Enviado a revisión"
ELIMINADO = "Eliminado"

# Código -> (descripción, acción). Los códigos R01-R17 son los mismos del proyecto 1.
REGLAS = {
    "R01": ("Fila duplicada exacta", ELIMINADO),
    "R02": ("Turno escrito con otro formato", CORREGIDO),
    "R03": ("Línea escrita con otro formato", CORREGIDO),
    "R04": ("Fecha en otro formato", CORREGIDO),
    "R05": ("Fecha inválida o ilegible", REVISION),
    "R07": ("Peso guardado como texto", CORREGIDO),
    "R08": ("Peso negativo o no numérico", REVISION),
    "R09": ("Talla escrita con otro formato", CORREGIDO),
    "R10": ("Valor fuera del catálogo permitido", REVISION),
    "R11": ("Dato obligatorio vacío", REVISION),
    "R12": ("Peso procesado vacío, recalculado como recibido - merma", CORREGIDO),
    "R13": ("Peso procesado mayor al recibido", REVISION),
    "R14": ("Merma mal calculada, recalculada como recibido - procesado", CORREGIDO),
    "R15": ("Mismo lote_id con datos distintos", REVISION),
    "R16": ("Peso recibido fuera del rango razonable (300 a 3.000 kg)", REVISION),
    "R17": ("Campo opcional vacío, completado con 'SIN DATO'", CORREGIDO),
    "R18": ("Turno o fecha vacíos, completados con los del nombre del archivo", CORREGIDO),
    "R19": ("Fecha o turno distintos a los del archivo", REVISION),
}

TURNOS = {"manana": "Mañana", "tarde": "Tarde", "noche": "Noche"}
PROCESOS = ["Entero", "Cola", "Pelado"]
TALLAS = ["16-20", "21-25", "26-30", "31-35", "36-40", "41-50"]
COLUMNAS_PESO = ["peso_recibido_kg", "peso_procesado_kg", "merma_kg"]
OBLIGATORIAS = ["lote_id", "linea", "proceso", "talla", "peso_recibido_kg"]
OPCIONALES = ["causa_merma", "operador_id"]
TOLERANCIA_MERMA_KG = 0.5
RANGO_RECIBIDO_KG = (300, 3000)


@dataclass
class ResultadoValidacion:
    validos: pd.DataFrame        # filas listas para calcular indicadores
    revision: pd.DataFrame       # filas dudosas, con la columna "motivo"
    incidencias: pd.DataFrame    # una fila por cada corrección o problema encontrado
    filas_recibidas: int
    duplicados: int

    def resumen(self):
        """Conteos para el reporte y para la IA."""
        corregidas = (self.incidencias["accion"] == CORREGIDO).sum() if len(self.incidencias) else 0
        utilizable = 100 * len(self.validos) / self.filas_recibidas if self.filas_recibidas else 0.0
        return {
            "filas_recibidas": int(self.filas_recibidas),
            "filas_validas": int(len(self.validos)),
            "filas_en_revision": int(len(self.revision)),
            "duplicados_eliminados": int(self.duplicados),
            "correcciones_automaticas": int(corregidas),
            "porcentaje_utilizable": round(utilizable, 1),
        }

    def tabla_por_regla(self):
        """Incidencias agrupadas por regla (para la sección 'Calidad de datos' del PDF)."""
        if self.incidencias.empty:
            return pd.DataFrame(columns=["regla", "descripcion", "accion", "cantidad"])
        return (self.incidencias.groupby(["regla", "descripcion", "accion"]).size()
                .reset_index(name="cantidad").sort_values(["cantidad", "regla"], ascending=[False, True]))


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def esta_vacio(valor):
    if isinstance(valor, str):
        return valor.strip() == ""
    return valor is None or pd.isna(valor)


def sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


# ---------------------------------------------------------------------------
# Limpiadores: reciben un valor NO vacío y devuelven (valor_limpio, regla o None).
# Si el valor va a revisión se devuelve el original sin tocar.
# ---------------------------------------------------------------------------
def limpiar_turno(valor):
    turno = TURNOS.get(sin_tildes(str(valor)).strip().lower())
    if turno is None:
        return valor, "R10"
    return turno, ("R02" if turno != valor else None)


def limpiar_linea(valor):
    coincidencia = re.fullmatch(r"(?:l|linea)\s*-?\s*([1-4])", sin_tildes(str(valor)).strip().lower())
    if coincidencia is None:
        return valor, "R10"
    linea = f"L{coincidencia[1]}"
    return linea, ("R03" if linea != valor else None)


def limpiar_fecha(valor):
    if isinstance(valor, (datetime, pd.Timestamp)):          # Excel la guardó como fecha real
        return valor.strftime("%Y-%m-%d"), None
    texto = str(valor).strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            fecha = datetime.strptime(texto, formato).strftime("%Y-%m-%d")
            return fecha, ("R04" if fecha != texto else None)
        except ValueError:
            continue
    return valor, "R05"


def limpiar_proceso(valor):
    proceso = str(valor).strip().capitalize()
    if proceso not in PROCESOS:
        return valor, "R10"
    return proceso, None


def limpiar_talla(valor):
    texto = str(valor).strip()
    coincidencia = re.fullmatch(r"(\d+)\s*[-/]\s*(\d+)", texto)
    talla = f"{coincidencia[1]}-{coincidencia[2]}" if coincidencia else texto
    if talla not in TALLAS:
        return valor, "R10"
    return talla, ("R09" if talla != valor else None)


def limpiar_peso(valor):
    regla = None
    if isinstance(valor, str):
        try:
            numero = float(valor.strip().replace(".", "").replace(",", ".")) if "," in valor \
                else float(valor.strip())
        except ValueError:
            return valor, "R08"
        regla = "R07"
    else:
        numero = float(valor)
    if numero < 0:
        return valor, "R08"
    return round(numero, 2), regla


LIMPIADORES = {"fecha": limpiar_fecha, "turno": limpiar_turno, "linea": limpiar_linea,
               "proceso": limpiar_proceso, "talla": limpiar_talla,
               "peso_recibido_kg": limpiar_peso, "peso_procesado_kg": limpiar_peso, "merma_kg": limpiar_peso}


# ---------------------------------------------------------------------------
# Validación de una fila
# ---------------------------------------------------------------------------
def validar_fila(fila, fecha_reporte):
    """Devuelve (datos_limpios, incidencias) de una fila del Excel."""
    datos = {c: fila[c] for c in COLUMNAS}
    incidencias = []

    def registrar(columna, regla):
        incidencias.append({"columna": columna, "regla": regla, "valor_original": fila[columna]})

    # Turno y fecha vacíos: se pueden completar con seguridad desde el nombre del archivo
    if esta_vacio(datos["turno"]):
        datos["turno"] = fila["turno_archivo"]
        registrar("turno", "R18")
    if esta_vacio(datos["fecha"]):
        datos["fecha"] = fecha_reporte
        registrar("fecha", "R18")

    for columna, limpiador in LIMPIADORES.items():
        if esta_vacio(datos[columna]):
            datos[columna] = None
            if columna in OBLIGATORIAS:
                registrar(columna, "R11")
            continue
        datos[columna], regla = limpiador(datos[columna])
        if regla:
            registrar(columna, regla)

    for columna in OPCIONALES:
        if esta_vacio(datos[columna]):
            datos[columna] = "SIN DATO"
            registrar(columna, "R17")
    if esta_vacio(datos["lote_id"]):
        registrar("lote_id", "R11")

    # Coherencia con el archivo: un lote de otro día o de otro turno es sospechoso
    ya_marcadas = {(i["columna"], i["regla"]) for i in incidencias}
    if ("fecha", "R05") not in ya_marcadas and datos["fecha"] != fecha_reporte:
        registrar("fecha", "R19")
    if ("turno", "R10") not in ya_marcadas and datos["turno"] != fila["turno_archivo"]:
        registrar("turno", "R19")

    revisar_pesos(datos, fila, incidencias, registrar)
    return datos, incidencias


def revisar_pesos(datos, fila, incidencias, registrar):
    """Verifica recibido - procesado = merma, solo si los tres pesos son válidos."""
    columnas_con_problema = {i["columna"] for i in incidencias if REGLAS[i["regla"]][1] == REVISION}
    if columnas_con_problema & set(COLUMNAS_PESO):
        return
    recibido, procesado, merma = (datos[c] for c in COLUMNAS_PESO)
    if recibido is None:
        return

    if not RANGO_RECIBIDO_KG[0] <= recibido <= RANGO_RECIBIDO_KG[1]:
        registrar("peso_recibido_kg", "R16")
        return

    if procesado is None:
        if merma is None:
            registrar("peso_procesado_kg", "R11")
            return
        procesado = datos["peso_procesado_kg"] = round(recibido - merma, 2)
        registrar("peso_procesado_kg", "R12")

    if procesado > recibido:
        registrar("peso_procesado_kg", "R13")
        return

    merma_calculada = round(recibido - procesado, 2)
    if merma is None or abs(merma_calculada - merma) > TOLERANCIA_MERMA_KG:
        datos["merma_kg"] = merma_calculada
        registrar("merma_kg", "R14")


# ---------------------------------------------------------------------------
# Validación de todo el día
# ---------------------------------------------------------------------------
def validar(consolidado, fecha_reporte):
    """Aplica todas las reglas al día consolidado."""
    filas_recibidas = len(consolidado)
    vacio = pd.DataFrame(columns=COLUMNAS)
    if consolidado.empty:
        return ResultadoValidacion(vacio, vacio.assign(motivo=None),
                                   pd.DataFrame(columns=["regla", "descripcion", "accion"]), 0, 0)

    # R01: duplicados exactos (misma información, aunque vengan en filas distintas)
    duplicada = consolidado.astype(str).duplicated(subset=COLUMNAS)
    incidencias = [{"archivo": f["archivo_origen"], "fila_excel": f["fila_excel"], "lote_id": f["lote_id"],
                    "columna": "(fila completa)", "regla": "R01", "valor_original": "fila repetida"}
                   for _, f in consolidado[duplicada].iterrows()]
    sin_duplicados = consolidado[~duplicada]

    filas = []
    for _, fila in sin_duplicados.iterrows():
        datos, encontradas = validar_fila(fila, fecha_reporte)
        for incidencia in encontradas:
            incidencia.update(archivo=fila["archivo_origen"], fila_excel=fila["fila_excel"], lote_id=datos["lote_id"])
        incidencias.extend(encontradas)
        motivos = [REGLAS[i["regla"]][0] for i in encontradas if REGLAS[i["regla"]][1] == REVISION]
        filas.append({**datos, "archivo_origen": fila["archivo_origen"], "fila_excel": fila["fila_excel"],
                      "motivo": "; ".join(dict.fromkeys(motivos))})
    tabla = pd.DataFrame(filas)

    # R15: el mismo lote aparece más de una vez con datos distintos -> no se sabe cuál es el bueno
    repetido = tabla["lote_id"].notna() & tabla["lote_id"].duplicated(keep=False)
    for i in tabla.index[repetido]:
        incidencias.append({"archivo": tabla.at[i, "archivo_origen"], "fila_excel": tabla.at[i, "fila_excel"],
                            "lote_id": tabla.at[i, "lote_id"], "columna": "lote_id", "regla": "R15",
                            "valor_original": tabla.at[i, "lote_id"]})
        tabla.at[i, "motivo"] = "; ".join(m for m in [tabla.at[i, "motivo"], REGLAS["R15"][0]] if m)

    tabla_incidencias = pd.DataFrame(incidencias)
    if not tabla_incidencias.empty:
        tabla_incidencias["descripcion"] = tabla_incidencias["regla"].map(lambda r: REGLAS[r][0])
        tabla_incidencias["accion"] = tabla_incidencias["regla"].map(lambda r: REGLAS[r][1])
    else:
        tabla_incidencias = pd.DataFrame(columns=["regla", "descripcion", "accion"])

    en_revision = tabla["motivo"] != ""
    validos = tabla[~en_revision].drop(columns="motivo").reset_index(drop=True)
    for columna in COLUMNAS_PESO:
        validos[columna] = validos[columna].astype(float)
    revision = tabla[en_revision].reset_index(drop=True)
    return ResultadoValidacion(validos, revision, tabla_incidencias, filas_recibidas, int(duplicada.sum()))
