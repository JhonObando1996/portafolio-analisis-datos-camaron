# Limpieza y control de calidad de datos de producción 🦐

Proyecto de portafolio en Python que toma un registro de producción de una planta
procesadora de camarón, **detecta inconsistencias, corrige solo lo que es seguro corregir
y envía el resto a revisión**, dejando trazabilidad de cada cambio.

> ⚠️ **Los datos son sintéticos (inventados).** Se generan con `src/generar_datos.py`
> usando una semilla fija, así que cualquiera puede reproducir exactamente los mismos resultados.
> No provienen de ninguna empresa real.

---

## Problema

En una planta, los registros de producción se llenan a mano o en hojas de Excel
compartidas entre turnos. Eso produce errores como:

- El mismo dato escrito de distintas formas (`"mañana"`, `"MANANA"`, `"Tarde "`; `"L-1"`, `"Linea 3"`).
- Fechas en formatos mezclados, imposibles (`2026-02-30`) o futuras.
- Pesos guardados como texto con coma decimal (`"1250,50"`), negativos o con un cero de más.
- Merma que no cuadra con `peso recibido − peso procesado`.
- Celdas vacías, filas duplicadas y lotes repetidos con datos distintos.

Si estos datos se analizan sin revisar, los indicadores (por ejemplo, **% de merma por
línea o por turno**) salen equivocados y las decisiones de mejora se toman sobre datos falsos.

## Solución

Un script lee el Excel y aplica un **catálogo de 17 reglas de calidad (R01–R17)**.
El criterio principal es **no inventar datos**:

| Tipo de error | Regla | Acción |
|---|---|---|
| Fila duplicada exacta | R01 | 🗑️ Eliminar |
| Turno con otro formato (`"MANANA"` → `Mañana`) | R02 | ✅ Corregir |
| Línea con otro formato (`"Linea 3"` → `L3`) | R03 | ✅ Corregir |
| Fecha `DD/MM/AAAA` o `DD-MM-AAAA` → `AAAA-MM-DD` | R04 | ✅ Corregir |
| Fecha imposible o ilegible (`2026-02-30`, `"sin fecha"`) | R05 | 🔍 Revisión |
| Fecha futura (posterior a la fecha de corte 2026-11-30) | R06 | 🔍 Revisión |
| Peso como texto (`"1250,50"` → `1250.50`) | R07 | ✅ Corregir |
| Peso negativo o no numérico | R08 | 🔍 Revisión |
| Talla con otro formato (`"16/20"` → `16-20`) | R09 | ✅ Corregir |
| Valor fuera de catálogo (talla `"99-100"`, `"N/A"`) | R10 | 🔍 Revisión |
| Dato obligatorio vacío (fecha, turno, línea, talla, peso…) | R11 | 🔍 Revisión |
| Peso procesado vacío, pero hay recibido y merma | R12 | ✅ Corregir (recibido − merma) |
| Peso procesado mayor al recibido | R13 | 🔍 Revisión |
| Merma que no cuadra (tolerancia 0,5 kg) | R14 | ✅ Corregir (recibido − procesado) |
| Mismo `lote_id` con datos distintos | R15 | 🔍 Revisión |
| Valor atípico (> Q3 + 3·IQR) | R16 | 🔍 Revisión |
| Causa u operador vacío | R17 | ✅ Completar con `SIN DATO` |

Cada incidencia queda registrada con: **fila de Excel, lote, columna, regla, descripción,
valor original y acción tomada**.

## Resultado

| Indicador | Valor |
|---|---|
| Filas originales | 1.230 |
| Duplicados exactos eliminados | 20 |
| Filas únicas | 1.210 |
| Filas limpias (listas para análisis) | **1.097** |
| Filas enviadas a revisión | 113 |
| % de filas utilizables (sobre filas únicas) | **90,7 %** |
| Total de incidencias registradas | 524 |
| Incidencias corregidas automáticamente | 385 |
| Incidencias enviadas a revisión | 119 |

En los datos limpios, la merma cuadra en el 100 % de los lotes y el % de merma promedio
coincide con lo esperado por proceso: **Entero 4,0 %, Cola 35,1 %, Pelado 45,0 %**.

Incidencias por regla (de mayor a menor):

| Regla | Descripción | Cantidad |
|---|---|---|
| R02 | Turno con otro formato | 70 |
| R03 | Línea con otro formato | 70 |
| R07 | Peso guardado como texto | 60 |
| R04 | Fecha en otro formato | 50 |
| R17 | Campo opcional vacío → SIN DATO | 50 |
| R09 | Talla con otro formato | 40 |
| R14 | Merma mal calculada | 30 |
| R11 | Dato obligatorio vacío | 24 |
| R01 | Fila duplicada exacta | 20 |
| R15 | Lote repetido con datos distintos | 20 |
| R05 | Fecha inválida o ilegible | 18 |
| R10 | Valor fuera de catálogo | 15 |
| R12 | Peso procesado vacío recuperado | 15 |
| R13 | Procesado mayor al recibido | 12 |
| R16 | Valor atípico | 12 |
| R08 | Peso negativo | 10 |
| R06 | Fecha futura | 8 |

## Hojas del reporte (`salida/reporte_calidad_datos.xlsx`)

| Hoja | Contenido |
|---|---|
| `resumen` | Indicadores generales y tabla de incidencias por regla, ordenada de mayor a menor. |
| `datos_limpios` | Lotes listos para análisis, con la columna nueva `porcentaje_merma` y `fila_excel` para rastrear el origen. |
| `para_revision` | Filas con problemas que no se pueden corregir con seguridad, con la columna `motivo`. |
| `incidencias` | Registro completo: fila de Excel, lote, columna, regla, descripción, valor original y acción. |

## Cómo ejecutarlo

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Generar los datos sintéticos con errores
python src/generar_datos.py

# 3. Limpiar y generar el reporte de calidad
python src/limpieza_calidad.py
```

## Estructura

```
├── datos/                 Excel de entrada (generado)
├── salida/                Reporte de calidad (generado)
├── src/
│   ├── generar_datos.py   Crea los datos sintéticos e introduce errores
│   └── limpieza_calidad.py  Aplica las reglas y genera el reporte
├── requirements.txt
└── README.md
```

## Tecnologías

- **Python 3**
- **pandas**: lectura, transformación y escritura de datos
- **NumPy**: generación de datos y cálculo de cuartiles (IQR)
- **openpyxl**: escritura del Excel y formato de columnas

## Próximos pasos

- Leer los datos directamente desde la base de datos o el sistema de la planta en lugar de un Excel.
- Programar la ejecución diaria y enviar el reporte por correo al supervisor de calidad.
- Agregar un tablero (Power BI o Streamlit) con % de merma por línea, turno, talla y operador.
- Validar `operador_id` contra el maestro real de personal.
- Agregar pruebas automáticas (pytest) para cada regla.
- Medir la evolución de las incidencias por turno para atacar la causa raíz en el registro.
