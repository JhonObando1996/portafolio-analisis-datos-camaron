-- =====================================================================
-- 03_consultas_analisis.sql
-- 12 consultas de análisis de producción y merma.
--
-- Convenciones:
--   * Cada bloque empieza con "-- @archivo: NN_nombre". exportar_resultados.py
--     usa esa etiqueta para guardar el resultado en resultados/NN_nombre.csv.
--   * Los porcentajes son PONDERADOS por kg: SUM(merma) / SUM(recibido),
--     no el promedio de los % de cada lote.
--   * Siempre se compara dentro del mismo proceso: Pelado pierde más que
--     Entero por naturaleza (se le quita cabeza y caparazón), así que
--     mezclar procesos daría conclusiones falsas.
--   * Rendimiento = kg procesados / kg recibidos * 100.
-- =====================================================================


-- @archivo: 01_resumen_periodo
-- ---------------------------------------------------------------------
-- 1. ¿Cuánto produjimos en el periodo, cuánto se perdió y cuál fue el
--    rendimiento promedio?
--    Se muestra el rendimiento ponderado (el real de la planta) y el
--    promedio simple de los lotes, para ver si los lotes grandes rinden
--    distinto a los pequeños.
-- ---------------------------------------------------------------------
SELECT
    MIN(fecha)                                              AS fecha_inicio,
    MAX(fecha)                                              AS fecha_fin,
    COUNT(*)                                                AS total_lotes,
    SUM(peso_recibido_kg)                                   AS kg_recibidos,
    SUM(peso_procesado_kg)                                  AS kg_procesados,
    SUM(merma_kg)                                           AS kg_merma,
    ROUND(SUM(merma_kg)          / SUM(peso_recibido_kg) * 100, 2) AS pct_merma,
    ROUND(SUM(peso_procesado_kg) / SUM(peso_recibido_kg) * 100, 2) AS pct_rendimiento_ponderado,
    ROUND(AVG(pct_rendimiento), 2)                          AS pct_rendimiento_promedio_simple
FROM v_lotes;


-- @archivo: 02_rendimiento_por_proceso
-- ---------------------------------------------------------------------
-- 2. ¿Cuál es el rendimiento y el % de merma de cada proceso
--    (Entero, Cola, Pelado)? ¿Qué tan variable es cada uno?
--    Este resultado es la "línea base" de cada proceso: todas las demás
--    comparaciones deben hacerse contra estos valores.
-- ---------------------------------------------------------------------
SELECT
    proceso,
    COUNT(*)                                                AS lotes,
    SUM(peso_recibido_kg)                                   AS kg_recibidos,
    SUM(peso_procesado_kg)                                  AS kg_procesados,
    SUM(merma_kg)                                           AS kg_merma,
    ROUND(SUM(peso_procesado_kg) / SUM(peso_recibido_kg) * 100, 2) AS pct_rendimiento,
    ROUND(SUM(merma_kg)          / SUM(peso_recibido_kg) * 100, 2) AS pct_merma,
    ROUND(STDDEV_SAMP(pct_merma), 2)                        AS desv_est_pct_merma,
    MIN(pct_merma)                                          AS pct_merma_min,
    MAX(pct_merma)                                          AS pct_merma_max
FROM v_lotes
GROUP BY proceso
ORDER BY pct_merma;


-- @archivo: 03_merma_por_linea
-- ---------------------------------------------------------------------
-- 3. ¿Qué línea pierde más?
--    Se compara cada línea contra el promedio de SU proceso
--    ("diferencia_pp" = puntos porcentuales sobre/bajo el promedio).
--    Así una línea que procesa mucho Pelado no queda mal solo por eso.
--    "ranking_en_proceso" = 1 es la línea con más merma en ese proceso.
-- ---------------------------------------------------------------------
WITH linea_proceso AS (
    SELECT
        proceso,
        linea,
        COUNT(*)                                            AS lotes,
        SUM(merma_kg)                                       AS kg_merma,
        SUM(merma_kg) / SUM(peso_recibido_kg) * 100         AS pct_merma
    FROM v_lotes
    GROUP BY proceso, linea
),
promedio_proceso AS (
    SELECT
        proceso,
        SUM(merma_kg) / SUM(peso_recibido_kg) * 100         AS pct_merma_proceso
    FROM v_lotes
    GROUP BY proceso
)
SELECT
    lp.proceso,
    lp.linea,
    lp.lotes,
    lp.kg_merma,
    ROUND(lp.pct_merma, 2)                                  AS pct_merma,
    ROUND(pp.pct_merma_proceso, 2)                          AS pct_merma_proceso,
    ROUND(lp.pct_merma - pp.pct_merma_proceso, 2)           AS diferencia_pp,
    RANK() OVER (PARTITION BY lp.proceso ORDER BY lp.pct_merma DESC) AS ranking_en_proceso
FROM linea_proceso    AS lp
JOIN promedio_proceso AS pp ON pp.proceso = lp.proceso
ORDER BY lp.proceso, ranking_en_proceso;


-- @archivo: 04_comparacion_turnos
-- ---------------------------------------------------------------------
-- 4. ¿Hay diferencias de merma y rendimiento entre turnos?
--    Igual que con las líneas, cada turno se compara contra el promedio
--    de su proceso.
-- ---------------------------------------------------------------------
WITH turno_proceso AS (
    SELECT
        proceso,
        turno,
        COUNT(*)                                            AS lotes,
        SUM(peso_recibido_kg)                               AS kg_recibidos,
        SUM(merma_kg) / SUM(peso_recibido_kg) * 100         AS pct_merma,
        SUM(peso_procesado_kg) / SUM(peso_recibido_kg) * 100 AS pct_rendimiento
    FROM v_lotes
    GROUP BY proceso, turno
)
SELECT
    proceso,
    turno,
    lotes,
    kg_recibidos,
    ROUND(pct_rendimiento, 2)                               AS pct_rendimiento,
    ROUND(pct_merma, 2)                                     AS pct_merma,
    ROUND(pct_merma - AVG(pct_merma) OVER (PARTITION BY proceso), 2) AS diferencia_pp_vs_turnos
FROM turno_proceso
ORDER BY proceso, pct_merma DESC;


-- @archivo: 05_pareto_causas
-- ---------------------------------------------------------------------
-- 5. ¿Qué causas explican la mayor parte de la merma? (base del Pareto)
--    Se ordenan las causas por kg perdidos y se calcula el % de cada una
--    y el % acumulado. Las causas hasta ~80 % acumulado son las "pocas
--    vitales" donde conviene enfocar el plan de mejora.
--    "SIN DATO" se deja visible: es un problema de registro a corregir.
-- ---------------------------------------------------------------------
WITH merma_por_causa AS (
    SELECT
        causa_merma,
        COUNT(*)        AS lotes,
        SUM(merma_kg)   AS kg_merma
    FROM v_lotes
    GROUP BY causa_merma
)
SELECT
    causa_merma,
    lotes,
    kg_merma,
    ROUND(kg_merma / SUM(kg_merma) OVER () * 100, 2)        AS pct_merma,
    ROUND(
        SUM(kg_merma) OVER (ORDER BY kg_merma DESC
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
        / SUM(kg_merma) OVER () * 100
    , 2)                                                    AS pct_acumulado
FROM merma_por_causa
ORDER BY kg_merma DESC;


-- @archivo: 06_tendencia_semanal
-- ---------------------------------------------------------------------
-- 6. ¿Cómo evolucionan la producción y la merma semana a semana?
--    DATE_TRUNC('week') lleva cada fecha al lunes de su semana.
--    Se separa por proceso para que un cambio en la mezcla de productos
--    no se confunda con un cambio de desempeño.
-- ---------------------------------------------------------------------
SELECT
    DATE_TRUNC('week', fecha)::DATE                         AS semana_inicio,
    proceso,
    COUNT(*)                                                AS lotes,
    SUM(peso_recibido_kg)                                   AS kg_recibidos,
    SUM(peso_procesado_kg)                                  AS kg_procesados,
    SUM(merma_kg)                                           AS kg_merma,
    ROUND(SUM(merma_kg) / SUM(peso_recibido_kg) * 100, 2)   AS pct_merma
FROM v_lotes
GROUP BY semana_inicio, proceso
ORDER BY semana_inicio, proceso;


-- @archivo: 07_variacion_semanal
-- ---------------------------------------------------------------------
-- 7. ¿La merma de esta semana subió o bajó respecto a la anterior?
--    LAG() trae el valor de la fila anterior dentro del mismo proceso
--    (PARTITION BY proceso, ORDER BY semana). La primera semana queda
--    en NULL porque no tiene semana previa.
--    Nota: las semanas de inicio y fin pueden estar incompletas
--    (comparar con cuidado sus kg).
-- ---------------------------------------------------------------------
WITH semanal AS (
    SELECT
        DATE_TRUNC('week', fecha)::DATE                     AS semana_inicio,
        proceso,
        SUM(peso_procesado_kg)                              AS kg_procesados,
        SUM(merma_kg) / SUM(peso_recibido_kg) * 100         AS pct_merma
    FROM v_lotes
    GROUP BY semana_inicio, proceso
),
con_semana_previa AS (
    SELECT
        semana_inicio,
        proceso,
        kg_procesados,
        pct_merma,
        LAG(kg_procesados) OVER (PARTITION BY proceso ORDER BY semana_inicio) AS kg_procesados_sem_anterior,
        LAG(pct_merma)     OVER (PARTITION BY proceso ORDER BY semana_inicio) AS pct_merma_sem_anterior
    FROM semanal
)
SELECT
    semana_inicio,
    proceso,
    kg_procesados,
    ROUND((kg_procesados - kg_procesados_sem_anterior)
          / NULLIF(kg_procesados_sem_anterior, 0) * 100, 1) AS var_pct_produccion,
    ROUND(pct_merma, 2)                                     AS pct_merma,
    ROUND(pct_merma_sem_anterior, 2)                        AS pct_merma_sem_anterior,
    ROUND(pct_merma - pct_merma_sem_anterior, 2)            AS var_merma_pp
FROM con_semana_previa
ORDER BY proceso, semana_inicio;


-- @archivo: 08_ranking_operadores
-- ---------------------------------------------------------------------
-- 8. Dentro de cada proceso, ¿qué operadores tienen más merma?
--    RANK() numera a los operadores de mayor a menor % de merma,
--    reiniciando la numeración en cada proceso (PARTITION BY proceso).
--    Solo se consideran operadores con al menos 5 lotes en ese proceso,
--    para que un solo lote malo no defina el ranking.
--    Uso correcto: identificar a quién reforzar con capacitación, no
--    para sancionar (la merma también depende de la materia prima).
-- ---------------------------------------------------------------------
WITH operador_proceso AS (
    SELECT
        proceso,
        operador,
        COUNT(*)                                            AS lotes,
        SUM(merma_kg)                                       AS kg_merma,
        SUM(merma_kg) / SUM(peso_recibido_kg) * 100         AS pct_merma
    FROM v_lotes
    GROUP BY proceso, operador
    HAVING COUNT(*) >= 5
)
SELECT
    proceso,
    RANK() OVER (PARTITION BY proceso ORDER BY pct_merma DESC) AS ranking,
    operador,
    lotes,
    kg_merma,
    ROUND(pct_merma, 2)                                     AS pct_merma,
    ROUND(pct_merma - AVG(pct_merma) OVER (PARTITION BY proceso), 2) AS diferencia_pp_vs_promedio
FROM operador_proceso
ORDER BY proceso, ranking;


-- @archivo: 09_lotes_merma_anormal
-- ---------------------------------------------------------------------
-- 9. ¿Qué lotes tuvieron una merma anormal?
--    Criterio: % de merma mayor que (promedio + 2 desviaciones estándar)
--    de SU proceso. En una distribución normal solo ~2,3 % de los lotes
--    supera ese límite por azar, así que estos lotes merecen revisión.
--    "z_score" indica a cuántas desviaciones está el lote del promedio.
-- ---------------------------------------------------------------------
WITH estadisticas_proceso AS (
    SELECT
        proceso,
        AVG(pct_merma)          AS promedio,
        STDDEV_SAMP(pct_merma)  AS desv_est
    FROM v_lotes
    GROUP BY proceso
)
SELECT
    l.lote_id,
    l.fecha,
    l.proceso,
    l.linea,
    l.turno,
    l.operador,
    l.causa_merma,
    l.peso_recibido_kg,
    l.merma_kg,
    l.pct_merma,
    ROUND(e.promedio, 2)                                    AS promedio_proceso,
    ROUND(e.promedio + 2 * e.desv_est, 2)                   AS limite_superior,
    ROUND((l.pct_merma - e.promedio) / e.desv_est, 2)       AS z_score
FROM v_lotes              AS l
JOIN estadisticas_proceso AS e ON e.proceso = l.proceso
WHERE l.pct_merma > e.promedio + 2 * e.desv_est
ORDER BY z_score DESC;


-- @archivo: 10_promedio_movil_7d
-- ---------------------------------------------------------------------
-- 10. ¿Cuál es la tendencia de la merma sin el "ruido" diario?
--     Promedio móvil de 7 días por proceso: para cada día se promedia
--     el % de merma de ese día y los 6 anteriores.
--     Se usa RANGE con INTERVAL (y no ROWS 6 PRECEDING) para que, si
--     falta un día sin producción, la ventana siga siendo de 7 días
--     de calendario y no de 7 filas.
-- ---------------------------------------------------------------------
WITH diario AS (
    SELECT
        fecha,
        proceso,
        SUM(merma_kg)                                       AS kg_merma,
        SUM(merma_kg) / SUM(peso_recibido_kg) * 100         AS pct_merma
    FROM v_lotes
    GROUP BY fecha, proceso
)
SELECT
    fecha,
    proceso,
    kg_merma,
    ROUND(pct_merma, 2)                                     AS pct_merma_dia,
    ROUND(AVG(pct_merma) OVER (
        PARTITION BY proceso
        ORDER BY fecha
        RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW
    ), 2)                                                   AS pct_merma_movil_7d,
    COUNT(*) OVER (
        PARTITION BY proceso
        ORDER BY fecha
        RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW
    )                                                       AS dias_en_ventana
FROM diario
ORDER BY proceso, fecha;


-- @archivo: 11_matriz_linea_turno
-- ---------------------------------------------------------------------
-- 11. ¿Qué combinaciones línea × turno son problemáticas?
--     Para no mezclar procesos, a cada lote se le resta el % de merma
--     promedio de su proceso ("desvío"). Luego se promedia ese desvío
--     en cada celda línea × turno. Valores positivos = esa combinación
--     pierde más de lo esperado para lo que procesa.
--     FILTER (WHERE ...) convierte filas en columnas (tabla pivote).
-- ---------------------------------------------------------------------
WITH desvio_lote AS (
    SELECT
        linea,
        turno,
        pct_merma - AVG(pct_merma) OVER (PARTITION BY proceso) AS desvio_pp
    FROM v_lotes
)
SELECT
    linea,
    ROUND(AVG(desvio_pp) FILTER (WHERE turno = 'Mañana'), 2) AS "Mañana",
    ROUND(AVG(desvio_pp) FILTER (WHERE turno = 'Tarde'),  2) AS "Tarde",
    ROUND(AVG(desvio_pp) FILTER (WHERE turno = 'Noche'),  2) AS "Noche",
    ROUND(AVG(desvio_pp), 2)                                 AS total_linea,
    COUNT(*)                                                 AS lotes
FROM desvio_lote
GROUP BY linea
ORDER BY linea;


-- @archivo: 12_dias_bajo_meta
-- ---------------------------------------------------------------------
-- 12. ¿Qué días el rendimiento estuvo por debajo de la meta?
--     La meta se define como PARÁMETRO en la CTE "metas": para cambiarla
--     se edita un solo lugar. Hay una meta por proceso porque el
--     rendimiento esperado de Pelado es menor que el de Entero.
--     (Metas de ejemplo; en la planta se tomarían del estándar técnico.)
-- ---------------------------------------------------------------------
WITH metas (proceso, meta_rendimiento) AS (
    VALUES
        ('Entero', 95.5),
        ('Cola',   64.0),
        ('Pelado', 54.0)
),
diario AS (
    SELECT
        fecha,
        proceso,
        COUNT(*)                                            AS lotes,
        SUM(peso_recibido_kg)                               AS kg_recibidos,
        SUM(peso_procesado_kg) / SUM(peso_recibido_kg) * 100 AS pct_rendimiento
    FROM v_lotes
    GROUP BY fecha, proceso
)
SELECT
    d.fecha,
    (ARRAY['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'])
        [EXTRACT(ISODOW FROM d.fecha)]                      AS dia_semana,
    d.proceso,
    d.lotes,
    d.kg_recibidos,
    ROUND(d.pct_rendimiento, 2)                             AS pct_rendimiento,
    m.meta_rendimiento,
    ROUND(d.pct_rendimiento - m.meta_rendimiento, 2)        AS brecha_pp,
    -- kg que se habrían obtenido de más si se cumplía la meta
    ROUND((m.meta_rendimiento - d.pct_rendimiento) / 100 * d.kg_recibidos, 1) AS kg_no_obtenidos
FROM diario AS d
JOIN metas  AS m ON m.proceso = d.proceso
-- Se compara el valor redondeado (el mismo que se muestra), para que un
-- día con 95,4996 % no aparezca "bajo la meta" mostrando 95,50 %.
WHERE ROUND(d.pct_rendimiento, 2) < m.meta_rendimiento
ORDER BY d.proceso, brecha_pp;
