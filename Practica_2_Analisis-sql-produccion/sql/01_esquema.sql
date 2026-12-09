-- =====================================================================
-- 01_esquema.sql
-- Modelo normalizado de producción de la planta procesadora de camarón
-- Base de datos: planta_camaron (PostgreSQL 16)
--
-- ¿Por qué normalizado?
--   En el Excel original cada fila repite textos como "Pelado", "Mañana"
--   o "Cabeza rota". Si alguien escribe "pelado" o "Pelado " se crean
--   categorías falsas. Separando cada categoría en su propia tabla
--   (catálogo) se consigue:
--     1. Cada valor se escribe UNA sola vez (sin duplicados ni errores
--        de digitación).
--     2. La tabla de hechos guarda solo números (ids y pesos): ocupa
--        menos espacio y es más rápida de agrupar.
--     3. Cambiar un nombre (por ejemplo "L1" -> "Línea 1") se hace en
--        una sola fila y se refleja en todos los lotes.
--     4. Las claves foráneas impiden registrar un lote con un proceso,
--        línea o turno que no existe.
--   Esto corresponde a la 3.ª forma normal (3FN): cada dato depende
--   solo de la clave de su tabla. El modelo es un "esquema estrella":
--   una tabla de hechos (lotes) rodeada de catálogos (dimensiones).
-- =====================================================================

-- Se borra en orden inverso a las dependencias para poder re-ejecutar
-- el script desde cero (primero hechos, luego catálogos).
DROP VIEW  IF EXISTS v_resumen_diario;
DROP VIEW  IF EXISTS v_lotes;
DROP TABLE IF EXISTS lotes;
DROP TABLE IF EXISTS turnos;
DROP TABLE IF EXISTS lineas;
DROP TABLE IF EXISTS procesos;
DROP TABLE IF EXISTS tallas;
DROP TABLE IF EXISTS causas_merma;
DROP TABLE IF EXISTS operadores;


-- ---------------------------------------------------------------------
-- TABLAS CATÁLOGO
-- Todas siguen el mismo patrón: id autonumérico + nombre único.
-- El UNIQUE en "nombre" es lo que evita duplicados al cargar datos.
-- ---------------------------------------------------------------------

CREATE TABLE turnos (
    turno_id  SMALLINT    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre    VARCHAR(20) NOT NULL UNIQUE
);
COMMENT ON TABLE turnos IS
    'Catálogo de turnos de trabajo (Mañana, Tarde, Noche).';

CREATE TABLE lineas (
    linea_id  SMALLINT    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre    VARCHAR(20) NOT NULL UNIQUE
);
COMMENT ON TABLE lineas IS
    'Catálogo de líneas de producción de la planta (L1 a L4).';

CREATE TABLE procesos (
    proceso_id SMALLINT    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre     VARCHAR(30) NOT NULL UNIQUE
);
COMMENT ON TABLE procesos IS
    'Catálogo de tipos de proceso (Entero, Cola, Pelado). '
    'Cada proceso tiene una merma natural distinta: siempre comparar dentro del mismo proceso.';

CREATE TABLE tallas (
    talla_id  SMALLINT    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre    VARCHAR(10) NOT NULL UNIQUE
);
COMMENT ON TABLE tallas IS
    'Catálogo de tallas comerciales del camarón (piezas por libra, p. ej. 16-20).';

CREATE TABLE causas_merma (
    causa_id  SMALLINT    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre    VARCHAR(50) NOT NULL UNIQUE
);
COMMENT ON TABLE causas_merma IS
    'Catálogo de causas principales de merma. "SIN DATO" = el operador no registró la causa.';

CREATE TABLE operadores (
    operador_id SMALLINT    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre      VARCHAR(20) NOT NULL UNIQUE
);
COMMENT ON TABLE operadores IS
    'Catálogo de operadores. "nombre" guarda el código del operador (OP-001...), '
    'así no se exponen datos personales.';


-- ---------------------------------------------------------------------
-- TABLA DE HECHOS: lotes
-- Una fila = un lote procesado. Solo guarda la fecha, las referencias
-- (FK) a los catálogos y las medidas numéricas (pesos).
-- No se guardan % de merma ni rendimiento: se calculan en las vistas,
-- así nunca quedan desactualizados respecto de los pesos.
-- ---------------------------------------------------------------------

CREATE TABLE lotes (
    lote_id           VARCHAR(20)   PRIMARY KEY,
    fecha             DATE          NOT NULL,
    turno_id          SMALLINT      NOT NULL REFERENCES turnos (turno_id),
    linea_id          SMALLINT      NOT NULL REFERENCES lineas (linea_id),
    proceso_id        SMALLINT      NOT NULL REFERENCES procesos (proceso_id),
    talla_id          SMALLINT      NOT NULL REFERENCES tallas (talla_id),
    causa_id          SMALLINT      NOT NULL REFERENCES causas_merma (causa_id),
    operador_id       SMALLINT      NOT NULL REFERENCES operadores (operador_id),
    peso_recibido_kg  NUMERIC(10,2) NOT NULL,
    peso_procesado_kg NUMERIC(10,2) NOT NULL,
    merma_kg          NUMERIC(10,2) NOT NULL,

    -- Reglas de calidad: la base rechaza cualquier fila que las incumpla,
    -- sin importar si el dato viene de Python, de pgAdmin o de otro sistema.

    -- Regla 1: no existen pesos negativos.
    CONSTRAINT chk_pesos_no_negativos CHECK (
        peso_recibido_kg  >= 0
        AND peso_procesado_kg >= 0
        AND merma_kg      >= 0
    ),

    -- Regla 2: no se puede obtener más producto del que se recibió.
    CONSTRAINT chk_procesado_menor_igual_recibido CHECK (
        peso_procesado_kg <= peso_recibido_kg
    ),

    -- Regla 3: la merma debe cuadrar con la diferencia de pesos.
    -- Se permite 0,5 kg de tolerancia por redondeo de las balanzas.
    CONSTRAINT chk_balance_de_masa CHECK (
        ABS(merma_kg - (peso_recibido_kg - peso_procesado_kg)) <= 0.5
    )
);
COMMENT ON TABLE lotes IS
    'Tabla de hechos: un registro por lote procesado, con sus pesos y referencias a los catálogos. '
    'Los CHECK garantizan balance de masa: recibido = procesado + merma (±0,5 kg).';


-- ---------------------------------------------------------------------
-- ÍNDICES
-- Un índice es como el índice de un libro: permite encontrar filas sin
-- leer toda la tabla. Se crean en las columnas por las que más se
-- filtra y agrupa en el análisis.
-- (La PK lote_id ya tiene índice automático.)
-- ---------------------------------------------------------------------

CREATE INDEX idx_lotes_fecha    ON lotes (fecha);     -- filtros por rango de fechas, tendencias
CREATE INDEX idx_lotes_linea    ON lotes (linea_id);  -- análisis por línea
CREATE INDEX idx_lotes_turno    ON lotes (turno_id);  -- comparación entre turnos
CREATE INDEX idx_lotes_proceso  ON lotes (proceso_id); -- casi todas las consultas agrupan por proceso
