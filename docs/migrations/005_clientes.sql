-- Migración de `expediente.cliente` (texto libre) a la entidad `cliente`.
-- Ejecutar una sola vez sobre una base existente:
--   psql "$POSTGRES_URL" -f docs/migrations/005_clientes.sql
--
-- Los nombres existentes se agrupan por estudio y se normalizan (minúsculas,
-- sin tildes y sin espacios repetidos) para no crear duplicados.

BEGIN;

CREATE TABLE IF NOT EXISTS cliente (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    nombre VARCHAR(150) NOT NULL,
    nombre_normalizado VARCHAR(150) NOT NULL,
    tipo_documento VARCHAR(10) NOT NULL DEFAULT 'DNI'
        CHECK (tipo_documento IN ('DNI', 'RUC', 'CE', 'PASAPORTE', 'OTRO')),
    numero_documento VARCHAR(20),
    telefono VARCHAR(30) NOT NULL DEFAULT '',
    email VARCHAR(150) NOT NULL DEFAULT '',
    direccion VARCHAR(200) NOT NULL DEFAULT '',
    notas VARCHAR(500) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (id, estudio_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_cliente_nombre_estudio
    ON cliente (estudio_id, nombre_normalizado);
CREATE UNIQUE INDEX IF NOT EXISTS uq_cliente_documento_estudio
    ON cliente (estudio_id, numero_documento)
    WHERE numero_documento IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_cliente_estudio ON cliente (estudio_id);

-- 1) Convertir cada nombre libre en un cliente único por estudio.
INSERT INTO cliente (estudio_id, nombre, nombre_normalizado)
SELECT
    e.estudio_id,
    MIN(TRIM(e.cliente)) AS nombre,
    translate(
        lower(regexp_replace(TRIM(e.cliente), '\s+', ' ', 'g')),
        'áéíóúüñ',
        'aeiouun'
    ) AS clave
FROM expediente e
GROUP BY
    e.estudio_id,
    translate(
        lower(regexp_replace(TRIM(e.cliente), '\s+', ' ', 'g')),
        'áéíóúüñ',
        'aeiouun'
    )
ON CONFLICT (estudio_id, nombre_normalizado) DO NOTHING;

-- 2) Enlazar cada expediente con su cliente.
ALTER TABLE expediente ADD COLUMN IF NOT EXISTS cliente_id INT;

UPDATE expediente e
SET cliente_id = c.id
FROM cliente c
WHERE c.estudio_id = e.estudio_id
  AND c.nombre_normalizado = translate(
      lower(regexp_replace(TRIM(e.cliente), '\s+', ' ', 'g')),
      'áéíóúüñ',
      'aeiouun'
  )
  AND e.cliente_id IS NULL;

ALTER TABLE expediente ALTER COLUMN cliente_id SET NOT NULL;

ALTER TABLE expediente DROP CONSTRAINT IF EXISTS fk_expediente_cliente_estudio;
ALTER TABLE expediente
    ADD CONSTRAINT fk_expediente_cliente_estudio
    FOREIGN KEY (cliente_id, estudio_id)
    REFERENCES cliente(id, estudio_id);

CREATE INDEX IF NOT EXISTS idx_expediente_cliente ON expediente (cliente_id);
CREATE INDEX IF NOT EXISTS idx_expediente_estudio ON expediente (estudio_id);

-- 3) Eliminar el texto libre: la fuente de verdad es `cliente.nombre`.
ALTER TABLE expediente DROP COLUMN cliente;

COMMIT;
