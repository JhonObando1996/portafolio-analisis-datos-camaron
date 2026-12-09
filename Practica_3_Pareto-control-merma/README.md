# Proyecto 3 · Análisis de merma con herramientas de mejora continua

Aplicación del ciclo **DMAIC** (Lean Six Sigma) a la merma de una planta procesadora de camarón: **Pareto**, **estratificación**, **gráficos de control** con reglas de Western Electric, **capacidad de proceso (Cpk)**, **Ishikawa**, **5 porqués** y un **informe A3** para el jefe de planta.

Continúa el [Proyecto 1 · Limpieza de datos](../Practica_1_Limpieza-datos-produccion) y el [Proyecto 2 · Base de datos y SQL](../Practica_2_Analisis-sql-produccion).

> ⚠️ **Datos sintéticos.** Los datos fueron generados por un script en el proyecto 1 y **no provienen de ninguna empresa real**. Además, en este proyecto se ajustaron en un paso explícito y documentado (ver [Ajuste de los datos sintéticos](#ajuste-de-los-datos-sintéticos)). Los límites de especificación también son **supuestos**.

---

## Problema

De cada 100 kg de camarón que entran a la planta, unos 30 kg se pierden como merma. Una parte es natural del proceso (al Pelado se le quita cabeza y caparazón), pero otra parte es evitable: producto deshidratado, cabezas rotas, errores de clasificación.

**Preguntas a responder:**
1. ¿Qué causas explican la mayor parte de la merma?
2. ¿Hay una línea o un turno que pierda más de lo esperado?
3. ¿El proceso es estable o hay eventos especiales?
4. ¿El proceso es capaz de cumplir la especificación de merma?
5. ¿Qué hacemos al respecto y cómo lo vigilamos?

---

## Metodología

**DMAIC** es el ciclo de resolución de problemas de Six Sigma. Obliga a entender el problema con datos **antes** de proponer soluciones.

| Fase | Pregunta | Herramienta | Para qué sirve |
|---|---|---|---|
| **Definir** | ¿Qué problema atacamos? | Definición del problema y del indicador | Acotar el alcance: % de merma por lote, por proceso |
| **Medir** | ¿Cuánto se pierde hoy? | Datos de los proyectos 1 y 2 | Tener una línea base confiable |
| **Analizar** | ¿Dónde se pierde? | **Pareto** | Encontrar las pocas causas que explican la mayor parte |
| | | **Estratificación** (línea × turno) | Ver si el problema se concentra en un lugar |
| | ¿Es estable? | **Gráficos de control** I-MR y X̄-R | Separar la variación normal de los eventos especiales |
| | ¿Cumple? | **Capacidad (Cpk)** | Saber si el proceso puede cumplir la especificación |
| | ¿Por qué? | **Ishikawa (6M)** y **5 porqués** | Ordenar hipótesis de causa raíz para validar en planta |
| **Mejorar** | ¿Qué hacemos? | Contramedidas en el **informe A3** | Proponer acciones con responsable y fecha |
| **Controlar** | ¿Se mantiene? | Gráficos de control | Detectar a tiempo si el proceso vuelve a empeorar |

**Regla del análisis:** todo se compara **dentro del mismo proceso**. Entero pierde ~4 %, Cola ~37 % y Pelado ~46 % por naturaleza; mezclarlos daría conclusiones falsas.

---

## Resultados

### 1. Pareto de causas

![Pareto de causas](graficos/01_pareto_causas.png)

*Deshidratación* y *Cabeza rota* explican el **77 %** de los kg perdidos. Con *Tamaño fuera de rango* se supera el 80 %. El mismo patrón aparece en los 3 procesos y en las 4 líneas ([por proceso](graficos/02_pareto_por_proceso.png), [por línea](graficos/03_pareto_por_linea.png)).

### 2. Estratificación por línea y turno

<img src="graficos/04_matriz_linea_turno.png" width="520">

La combinación **L3 · Noche** pierde **+2,9 puntos porcentuales** más que el promedio de su proceso; el resto de combinaciones está cerca de cero.

### 3. Gráficos de control

![Gráfico I-MR Pelado](graficos/07_imr_pelado.png)

Los puntos rojos rompen alguna regla de Western Electric. La tabla completa (fecha, lote, valor y regla incumplida) está en [`resultados/03_senales_fuera_de_control.csv`](resultados/03_senales_fuera_de_control.csv).

Otros gráficos: I-MR [Entero](graficos/05_imr_entero.png) · [Cola](graficos/06_imr_cola.png) · X̄-R [Entero](graficos/08_xbar_r_entero.png) · [Cola](graficos/09_xbar_r_cola.png) · [Pelado](graficos/10_xbar_r_pelado.png).

**Cómo se calculan los límites:**

| Gráfico | Línea central | Límites de control |
|---|---|---|
| I (individuales) | x̄ | x̄ ± 3·MR̄/d2 = x̄ ± 2,66·MR̄ |
| MR (rango móvil) | MR̄ | LCS = D4·MR̄ = 3,267·MR̄ ; LCI = 0 |
| X̄ (promedio diario) | X̿ | X̿ ± A2·R̄ (con n variable: X̿ ± 3σ/√n) |
| R (rango diario) | R̄ | LCS = D4·R̄ ; LCI = D3·R̄ |

**Reglas de Western Electric** implementadas: (1) un punto fuera de ±3σ; (2) 2 de 3 seguidos más allá de 2σ del mismo lado; (3) 4 de 5 seguidos más allá de 1σ del mismo lado; (4) 8 seguidos del mismo lado de la línea central.

### 4. Capacidad del proceso

![Capacidad](graficos/11_capacidad.png)

| Proceso | Merma promedio | Límite de especificación (supuesto) | Cpk | Lotes fuera de especificación |
|---|---|---|---|---|
| Entero | 4,47 % | 6 % | 0,58 | 5,4 % |
| Cola | 36,62 % | 38 % | 0,15 | 32,2 % |
| Pelado | 46,45 % | 48 % | 0,17 | 30,5 % |

**En lenguaje sencillo:** el Cpk mide cuánto "espacio" hay entre el promedio y el límite, comparado con lo que varía el proceso. Un Cpk de 1,33 o más significa que casi nunca se supera el límite. Con **0,15 en Cola**, el promedio está casi pegado al límite y **uno de cada tres lotes lo supera**. Como Cpk y Ppk son casi iguales, el proceso es **estable pero no capaz**: el problema no son eventos sueltos, es cómo está diseñado el proceso hoy.

### 5. Causa raíz: Ishikawa y 5 porqués

> ⚠️ **Son hipótesis a validar en planta con el personal, no conclusiones de los datos.** Los datos dicen *dónde* está el problema; el *por qué* se confirma en el piso con operadores, supervisores, calidad y mantenimiento.

![Ishikawa](graficos/12_ishikawa.png)

**5 porqués para la causa principal (Deshidratación):**

| # | Pregunta | Respuesta (hipótesis) |
|---|---|---|
| 1 | ¿Por qué hay tanta merma por deshidratación? | Porque el camarón pierde agua (peso) entre la recepción y el empaque. |
| 2 | ¿Por qué pierde agua? | Porque queda expuesto al aire de la sala, sin hielo suficiente, durante las esperas. |
| 3 | ¿Por qué hay esperas? | Porque se acumulan gavetas en las mesas cuando la etapa siguiente está ocupada. |
| 4 | ¿Por qué se acumulan gavetas? | Porque la recepción descarga todo el camión de una vez, sin programar según la capacidad de cada línea. |
| 5 | ¿Por qué no se programa? | Porque no existe un estándar de tiempo máximo de espera ni se mide el tiempo entre etapas. |

**Causa raíz hipotética:** falta de estándar de tiempo máximo de espera y de hielo entre etapas.

---

## Hallazgos

1. **Dos causas explican el 77 % de la merma.** *Deshidratación* (39 %) y *Cabeza rota* (38 %) suman 305.091 kg de los 395.607 kg perdidos, y encabezan el Pareto en los 3 procesos y las 4 líneas. Es un problema **de toda la planta**, ligado al método (esperas, hielo, recepción).
2. **L3 en el turno Noche es un foco localizado.** Pierde 2,9 puntos más que el promedio de su proceso. El **60 %** de sus lotes queda fuera de especificación, frente al **20 %** del resto de la planta. Tiene el 10 % de los lotes, pero genera el **23 % de las alertas** de los gráficos de control y **4 de los 6 lotes** fuera de límites.
3. **El proceso es estable pero no capaz.** Cola (Cpk 0,15) y Pelado (Cpk 0,17) tienen **1 de cada 3 lotes** fuera de especificación. Reaccionar lote por lote no alcanza: hay que cambiar el método.
4. **Dos análisis distintos apuntan a los mismos días.** El gráfico X̄-R marca en Cola el **13 y el 20 de octubre** como fuera de control, los mismos dos días con peor rendimiento que encontró la consulta SQL 12 del proyecto 2.
5. **No toda señal es mala.** En Entero hay rachas de 8 o más lotes seguidos con merma **menor** a lo normal (regla 4): conviene averiguar qué se hizo bien esos días para estandarizarlo.

---

## Propuestas de mejora

Detalle completo en el **[informe A3](informe/informe_A3.md)**.

| Problema | Contramedida |
|---|---|
| Esperas sin hielo | Estándar de tiempo máximo de espera y de hielo por gaveta, visible en la línea |
| Recepción sin programar | Programar la descarga según la capacidad de cada línea (FIFO) |
| Falta de datos de origen | Registrar hora de cosecha y temperatura de llegada de cada lote |
| Causa anotada de memoria | Registrar la causa al momento, con un criterio fotográfico de cada defecto |
| L3 · Noche | Auditoría en piso; revisar el ajuste de la clasificadora y entrenar al personal |

**Objetivo SMART propuesto:** reducir en 20 % los kg perdidos por Deshidratación y Cabeza rota (≈ 20.600 kg/mes recuperados) y bajar la brecha de L3-Noche a menos de 0,5 puntos, al 30-03-2027.

**Seguimiento:** gráfico I-MR diario por proceso, X̄-R diario, Pareto mensual y recálculo de límites cuando la mejora se confirme.

---

## Ajuste de los datos sintéticos

Los datos del proyecto 1 se generaron con las causas repartidas casi por igual y sin diferencias entre líneas o turnos: el Pareto salía "plano" y no había nada que mejorar ([así se ven sin ajuste](graficos/sin_ajuste/01_pareto_causas.png)). Para poder mostrar las herramientas, [`src/ajuste_datos.py`](src/ajuste_datos.py) aplica **dos ajustes explícitos, con semilla fija y reproducibles**:

1. **Concentración de causas:** el 70 % de los lotes con otras causas se reasigna a *Cabeza rota* o *Deshidratación*, y esos lotes reciben +0,5 sigma de merma. (*SIN DATO* no se toca.)
2. **Problema localizado:** los lotes de **L3 · Noche** reciben +1,5 sigma de merma.

Los aumentos se expresan en sigmas de cada proceso para que sean proporcionales. Después se recalculan `merma_kg` y `peso_procesado_kg` para que siga cumpliéndose **recibido = procesado + merma**. En total se modificaron 863 de 1.097 lotes, y la merma total pasó de 28,90 % a 30,07 %. Cada cambio queda registrado con su valor antes y después en [`resultados/00_bitacora_ajustes.csv`](resultados/00_bitacora_ajustes.csv).

Para analizar los datos originales sin ajuste: `python src/main.py --sin-ajuste` (resultados en `graficos/sin_ajuste/`, `resultados/sin_ajuste/` e `informe/informe_A3_sin_ajuste.md`).

---

## Cómo ejecutarlo

**Requisitos:** Python 3.10 o superior.

```bash
# 1. Copiar el reporte del proyecto 1 (ya incluido en datos/)
cp ../Practica_1_Limpieza-datos-produccion/salida/reporte_calidad_datos.xlsx datos/

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar todo el análisis: gráficos, tablas e informe A3
python src/main.py
```

**Fuente de datos:** si existe un `.env` con credenciales (copiar de `.env.example`) y la base del proyecto 2 está encendida (`docker compose up -d` en esa carpeta), los datos se leen de PostgreSQL (vista `v_lotes`). Si no, se leen del Excel en `datos/`. Las dos fuentes dan exactamente los mismos resultados.

**Notebook:** `jupyter notebook notebooks/analisis_merma.ipynb` cuenta el análisis paso a paso. GitHub lo muestra ya ejecutado.

### Qué genera

| Carpeta | Contenido |
|---|---|
| `graficos/` | 12 gráficos PNG a 150 dpi (Pareto, matriz, I-MR, X̄-R, capacidad, Ishikawa) |
| `resultados/` | Tablas CSV: bitácora del ajuste, Paretos, matriz, señales fuera de control, límites, capacidad |
| `informe/informe_A3.md` | Informe A3 de una página con los números del análisis |

### Estructura

```
Practica_3_Pareto-control-merma/
├── datos/                     Reporte del proyecto 1
├── src/
│   ├── main.py                Ejecuta todo (DMAIC)
│   ├── cargar.py              PostgreSQL si hay conexión; si no, Excel
│   ├── ajuste_datos.py        Ajuste explícito de los datos sintéticos
│   ├── pareto.py              Pareto y matriz línea × turno
│   ├── graficos_control.py    I-MR, X̄-R y reglas de Western Electric
│   ├── capacidad.py           Cpk, Ppk y % fuera de especificación
│   ├── causa_raiz.py          Ishikawa (6M) y 5 porqués
│   ├── informe.py             Genera el informe A3
│   └── estilo.py              Colores y formato común de los gráficos
├── notebooks/analisis_merma.ipynb
├── graficos/
├── resultados/
├── informe/
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Tecnologías

- **Python**: pandas y numpy (cálculo), matplotlib (gráficos), scipy (distribución normal para la capacidad)
- **SQLAlchemy + psycopg2**: lectura opcional desde la base PostgreSQL del proyecto 2
- **Jupyter**: notebook con el análisis contado paso a paso
- **Métodos**: DMAIC, Pareto, control estadístico de procesos (SPC), reglas de Western Electric, Cpk/Ppk, Ishikawa, 5 porqués, A3
