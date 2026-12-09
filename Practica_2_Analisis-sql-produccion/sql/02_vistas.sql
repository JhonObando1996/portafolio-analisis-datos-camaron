-- =====================================================================
-- 02_vistas.sql
-- Vistas de apoyo para el análisis.
-- Una vista es una consulta guardada con nombre: se usa como si fuera
-- una tabla, pero siempre muestra los datos actuales.
-- =====================================================================


-- ---------------------------------------------------------------------
-- v_lotes
-- Une la tabla de hechos con todos los catálogos para leer los lotes
-- con nombres en lugar de ids, y agrega los indicadores calculados:
--   % merma       = merma / recibido * 100
--   % rendimiento = procesado / recibido * 100
-- NULLIF evita la división por cero si algún lote tuviera 0 kg recibidos.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_lotes AS
SELECT
    l.lote_id,
    l.fecha,
    t.nombre  AS turno,
    li.nombre AS linea,
    p.nombre  AS proceso,
    ta.nombre AS talla,
    c.nombre  AS causa_merma,
    o.nombre  AS operador,
    l.peso_recibido_kg,
    l.peso_procesado_kg,
    l.merma_kg,
    ROUND(l.merma_kg          / NULLIF(l.peso_recibido_kg, 0) * 100, 2) AS pct_merma,
    ROUND(l.peso_procesado_kg / NULLIF(l.peso_recibido_kg, 0) * 100, 2) AS pct_rendimiento
FROM lotes             AS l
JOIN turnos            AS t  ON t.turno_id     = l.turno_id
JOIN lineas            AS li ON li.linea_id    = l.linea_id
JOIN procesos          AS p  ON p.proceso_id   = l.proceso_id
JOIN tallas            AS ta ON ta.talla_id    = l.talla_id
JOIN causas_merma      AS c  ON c.causa_id     = l.causa_id
JOIN operadores        AS o  ON o.operador_id  = l.operador_id;

COMMENT ON VIEW v_lotes IS
    'Lotes con nombres de catálogo y % de merma / % de rendimiento calculados.';


-- ---------------------------------------------------------------------
-- v_resumen_diario
-- Totales de planta por día. Los porcentajes son PONDERADOS:
-- se suman los kg y luego se divide (no se promedian los % de cada
-- lote), para que un lote de 2.000 kg pese más que uno de 300 kg.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_resumen_diario AS
SELECT
    l.fecha,
    COUNT(*)                                                         AS lotes,
    SUM(l.peso_recibido_kg)                                          AS kg_recibidos,
    SUM(l.peso_procesado_kg)                                         AS kg_procesados,
    SUM(l.merma_kg)                                                  AS kg_merma,
    ROUND(SUM(l.merma_kg)          / NULLIF(SUM(l.peso_recibido_kg), 0) * 100, 2) AS pct_merma,
    ROUND(SUM(l.peso_procesado_kg) / NULLIF(SUM(l.peso_recibido_kg), 0) * 100, 2) AS pct_rendimiento
FROM lotes AS l
GROUP BY l.fecha;

COMMENT ON VIEW v_resumen_diario IS
    'Resumen de producción por día: kg recibidos, procesados, merma y rendimiento ponderado.';
