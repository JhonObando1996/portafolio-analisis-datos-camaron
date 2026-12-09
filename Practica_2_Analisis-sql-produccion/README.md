# Proyecto 2 · Base de datos de producción y análisis con SQL

Base de datos PostgreSQL normalizada para una planta procesadora de camarón, con reglas de calidad dentro de la propia base y 12 consultas de análisis de merma y rendimiento.

Continúa el [Proyecto 1 · Limpieza y calidad de datos](../Practica_1_Limpieza-datos-produccion): toma la hoja `datos_limpios` del reporte generado ahí y la lleva a un modelo relacional.

> **Datos sintéticos.** Todos los datos de este proyecto fueron generados por un script con fines de práctica. No corresponden a ninguna empresa real.

---

## Problema

En la planta, cada lote de camarón se registra en una hoja de Excel: fecha, turno, línea, proceso, talla, pesos y causa de merma. Este formato tiene tres limitaciones:

1. **No impide errores.** Nada evita escribir "pelado" en lugar de "Pelado" ni registrar más kg procesados que recibidos.
2. **No escala.** Cada análisis (merma por línea, tendencia semanal, Pareto) se rehace a mano con tablas dinámicas.
3. **No es una sola fuente de verdad.** Cada persona tiene su copia del archivo.

**Objetivo:** construir una base de datos que **rechace datos inválidos** y permita responder con SQL las preguntas de mejora continua: ¿dónde perdemos producto?, ¿es un problema de línea, de turno, de operador o de causa?, ¿estamos mejorando semana a semana?

---

## Modelo de datos

Esquema estrella: una tabla de hechos (`lotes`) con los pesos de cada lote, rodeada de seis catálogos.

```mermaid
erDiagram
    TURNOS        ||--o{ LOTES : "turno_id"
    LINEAS        ||--o{ LOTES : "linea_id"
    PROCESOS      ||--o{ LOTES : "proceso_id"
    TALLAS        ||--o{ LOTES : "talla_id"
    CAUSAS_MERMA  ||--o{ LOTES : "causa_id"
    OPERADORES    ||--o{ LOTES : "operador_id"

    LOTES {
        varchar lote_id PK
        date    fecha
        smallint turno_id FK
        smallint linea_id FK
        smallint proceso_id FK
        smallint talla_id FK
        smallint causa_id FK
        smallint operador_id FK
        numeric peso_recibido_kg
        numeric peso_procesado_kg
        numeric merma_kg
    }
    TURNOS {
        smallint turno_id PK
        varchar nombre UK
    }
    LINEAS {
        smallint linea_id PK
        varchar nombre UK
    }
    PROCESOS {
        smallint proceso_id PK
        varchar nombre UK
    }
    TALLAS {
        smallint talla_id PK
        varchar nombre UK
    }
    CAUSAS_MERMA {
        smallint causa_id PK
        varchar nombre UK
    }
    OPERADORES {
        smallint operador_id PK
        varchar nombre UK
    }
```

**Por qué está normalizado así:**

- Cada categoría (turno, línea, proceso...) se escribe **una sola vez** en su catálogo, con `nombre UNIQUE`. Así no pueden existir "Pelado" y "pelado" como dos procesos distintos.
- La tabla `lotes` guarda solo ids y números, así que es más liviana y rápida de agrupar.
- Las **claves foráneas (FK)** impiden registrar un lote con una línea o un turno que no existen.
- El % de merma y el % de rendimiento **no se guardan**: se calculan en la vista `v_lotes`, para que nunca queden desactualizados respecto de los pesos.

**Vistas** (`sql/02_vistas.sql`):

| Vista | Contenido |
|---|---|
| `v_lotes` | Cada lote con los nombres de sus catálogos, `pct_merma` y `pct_rendimiento` |
| `v_resumen_diario` | Por día: lotes, kg recibidos, kg procesados, kg de merma, % merma y % rendimiento (ponderados) |

---

## Reglas de calidad en la base

Las reglas viven en la base de datos (`CHECK`), no solo en Python. Se aplican a **cualquier** fuente: el script de carga, pgAdmin o un sistema futuro.

| Restricción | Regla | Ejemplo rechazado |
|---|---|---|
| `chk_pesos_no_negativos` | Todos los pesos ≥ 0 | recibido = −5 kg |
| `chk_procesado_menor_igual_recibido` | procesado ≤ recibido | 100 kg recibidos → 120 kg procesados |
| `chk_balance_de_masa` | \|merma − (recibido − procesado)\| ≤ 0,5 kg | 100 recibidos, 60 procesados, 10 de merma |
| FK a cada catálogo | El turno, línea, etc. deben existir | `turno_id = 99` |
| `PRIMARY KEY (lote_id)` | Un lote no se registra dos veces | `LT-26000` repetido |

Índices en `fecha`, `linea_id`, `turno_id` y `proceso_id`: las columnas por las que más se filtra y agrupa.

**Carga segura:** `cargar_datos.py` inserta todo dentro de una sola transacción. Si una fila incumple una regla, se hace ROLLBACK y no se guarda nada. Además es idempotente: ejecutarlo dos veces deja los mismos 1.097 lotes (usa `ON CONFLICT`).

---

## Consultas y qué responde cada una

Archivo: [`sql/03_consultas_analisis.sql`](sql/03_consultas_analisis.sql). Cada resultado se exporta a `resultados/`.

**Regla de análisis:** siempre se compara dentro del mismo proceso. Pelado pierde ~45 % por naturaleza (se le quita cabeza y caparazón) y Entero ~4 %; mezclarlos haría que la línea que más Pelado procesa parezca "la peor" sin serlo.

| # | Pregunta de negocio | Técnica SQL | Archivo |
|---|---|---|---|
| 1 | ¿Cuánto produjimos, cuánto perdimos y cuál fue el rendimiento? | Agregados, % ponderado | `01_resumen_periodo.csv` |
| 2 | ¿Cuál es el rendimiento y la merma de cada proceso? | `GROUP BY`, `STDDEV_SAMP` | `02_rendimiento_por_proceso.csv` |
| 3 | ¿Qué línea pierde más, comparada con su proceso? | CTE, `RANK() OVER (PARTITION BY)` | `03_merma_por_linea.csv` |
| 4 | ¿Hay diferencias entre turnos? | CTE, `AVG() OVER` | `04_comparacion_turnos.csv` |
| 5 | ¿Qué causas explican la mayor parte de la merma? (Pareto) | `SUM() OVER (ORDER BY)` acumulado | `05_pareto_causas.csv` |
| 6 | ¿Cómo evoluciona la producción semana a semana? | `DATE_TRUNC('week')` | `06_tendencia_semanal.csv` |
| 7 | ¿La merma subió o bajó respecto a la semana anterior? | `LAG()` | `07_variacion_semanal.csv` |
| 8 | ¿Qué operadores tienen más merma dentro de cada proceso? | `RANK()`, `PARTITION BY`, `HAVING` | `08_ranking_operadores.csv` |
| 9 | ¿Qué lotes tuvieron merma anormal (> promedio + 2σ de su proceso)? | CTE de estadísticas, z-score | `09_lotes_merma_anormal.csv` |
| 10 | ¿Cuál es la tendencia sin el ruido diario? | Promedio móvil 7 días (`RANGE INTERVAL`) | `10_promedio_movil_7d.csv` |
| 11 | ¿Qué combinaciones línea × turno son problemáticas? | Pivote con `FILTER (WHERE)` | `11_matriz_linea_turno.csv` |
| 12 | ¿Qué días el rendimiento quedó bajo la meta? | Meta parametrizada en CTE `VALUES` | `12_dias_bajo_meta.csv` |

---

## Hallazgos principales

Periodo analizado: **1 de septiembre al 30 de noviembre de 2026**, 1.097 lotes.

1. **Se perdió el 28,9 % de la materia prima.** De 1.315.673 kg recibidos se obtuvieron 935.490 kg procesados (rendimiento 71,1 %) y 380.183 kg de merma.

2. **El proceso explica casi toda la diferencia de merma.** Entero pierde 4,0 %, Cola 35,1 % y Pelado 45,0 %. Cola y Pelado generan el **96 % de los kg de merma**, así que cualquier punto de mejora en esos procesos vale mucho más que en Entero.

3. **Las líneas y los turnos se comportan casi igual.** Dentro de cada proceso, ninguna línea ni turno se aleja más de **0,3 puntos porcentuales** del promedio (el mayor caso es Pelado en turno Noche: +0,26 pp). En la matriz línea × turno, la celda más alta es L4-Noche (+0,34 pp). **Conclusión:** el problema no está en una línea o turno específico, sino en la variación de lote a lote.

4. **El Pareto es "plano": no hay pocas causas vitales.** Se necesitan **5 de 6 causas** para llegar al 80 % de la merma. Las dos primeras son *Cabeza rota* (18,1 %) y *Mancha negra* (17,3 %). Además, **25 lotes (9.712 kg, 2,6 %) no tienen causa registrada**: corregir ese registro es una mejora rápida y barata.

5. **Hay focos concretos para investigar.** 34 lotes (3,1 %) superan el límite de promedio + 2σ de su proceso; el peor es LT-27184 (Entero, 6,76 % de merma, z = 3,6). En Pelado, el operador con mayor merma (OP-001, 47,0 %) está 4,6 pp sobre el de menor merma (OP-022, 42,4 %), una brecha para revisar con capacitación y estandarización. Con las metas de ejemplo, hubo **54 días-proceso bajo la meta**, con **2.534 kg** que no se obtuvieron; Cola es el proceso con más días (24).

> Estas conclusiones salen de datos sintéticos. En una planta real, el siguiente paso sería cruzar los lotes anómalos con datos del proveedor de materia prima y de la temperatura de recepción.

---

## Cómo ejecutarlo paso a paso

**Requisitos:** Docker Desktop y Python 3.10 o superior.

```bash
# 1. Copiar el reporte del proyecto 1 a datos/
cp ../Practica_1_Limpieza-datos-produccion/salida/reporte_calidad_datos.xlsx datos/

# 2. Crear el archivo de credenciales y cambiar las contraseñas
cp .env.example .env

# 3. Levantar PostgreSQL + pgAdmin.
#    La primera vez se ejecutan solos 01_esquema.sql y 02_vistas.sql.
docker compose up -d

# 4. Instalar dependencias de Python
pip install -r requirements.txt

# 5. Cargar los datos (se puede repetir sin duplicar)
python src/cargar_datos.py

# 6. Ejecutar las 12 consultas y exportarlas a resultados/
python src/exportar_resultados.py
```

Salida esperada de la carga:

```
Registros por tabla:
  turnos              3
  lineas              4
  procesos            3
  tallas              6
  causas_merma        7
  operadores         41
  lotes            1097
```

**Ver los datos en pgAdmin:** abrir <http://localhost:5050>, entrar con `PGADMIN_EMAIL` / `PGADMIN_PASSWORD` del `.env`. El servidor "Planta camarón" ya aparece registrado; pide la contraseña `POSTGRES_PASSWORD`.

**Notas:**

- PostgreSQL se publica en el puerto **5433** para no chocar con un PostgreSQL instalado localmente. Se cambia con `POSTGRES_PORT` en `.env`.
- Los scripts de `docker-entrypoint-initdb.d` solo se ejecutan cuando el volumen está vacío. Para recrear la base desde cero: `docker compose down -v` y luego `docker compose up -d`.
- Los CSV usan `;` como separador y coma decimal para abrirse directo en Excel en español.

---

## Estructura

```
Practica_2_Analisis-sql-produccion/
├── docker-compose.yml        PostgreSQL 16 + pgAdmin
├── pgadmin/servers.json      Registro automático del servidor en pgAdmin
├── datos/                    Reporte del proyecto 1
├── sql/
│   ├── 01_esquema.sql        Tablas, FK, CHECK e índices
│   ├── 02_vistas.sql         v_lotes y v_resumen_diario
│   └── 03_consultas_analisis.sql  12 consultas de análisis
├── src/
│   ├── conexion.py           Engine de SQLAlchemy desde .env
│   ├── cargar_datos.py       Excel → catálogos → lotes (transaccional)
│   └── exportar_resultados.py  Consultas → CSV
├── resultados/               Un CSV por consulta
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Tecnologías

- **PostgreSQL 16**: base de datos relacional (CHECK, FK, índices, vistas, CTE, funciones de ventana)
- **Docker Compose**: levanta la base y pgAdmin con un solo comando
- **pgAdmin 4**: interfaz gráfica para explorar la base
- **Python**: pandas y openpyxl (lectura del Excel), SQLAlchemy y psycopg2 (conexión y transacciones), python-dotenv (credenciales)
