-- Migración de una base existente (esquema de un solo estudio) a multi-tenant.
-- Ejecutar una sola vez:
--   psql "$POSTGRES_URL" -f docs/migrations/001_multi_tenant.sql
--
-- Los datos existentes se asignan a un estudio "Estudio Demo". Los roles
-- existentes (administrador, usuario) pasan a ser roles de ese estudio.

BEGIN;

CREATE TABLE IF NOT EXISTS estudio (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO estudio (nombre)
SELECT 'Estudio Demo'
WHERE NOT EXISTS (SELECT 1 FROM estudio);

-- --- Roles: agregar estudio_id y cambiar la unicidad a (estudio_id, name) ---
ALTER TABLE rol ADD COLUMN IF NOT EXISTS estudio_id INT;

UPDATE rol
SET estudio_id = (SELECT id FROM estudio ORDER BY id LIMIT 1)
WHERE estudio_id IS NULL;

ALTER TABLE rol ALTER COLUMN estudio_id SET NOT NULL;

ALTER TABLE rol DROP CONSTRAINT IF EXISTS rol_name_key;
ALTER TABLE rol DROP CONSTRAINT IF EXISTS uq_rol_estudio_name;
ALTER TABLE rol DROP CONSTRAINT IF EXISTS uq_rol_id_estudio;
ALTER TABLE rol DROP CONSTRAINT IF EXISTS fk_rol_estudio;

ALTER TABLE rol
    ADD CONSTRAINT fk_rol_estudio FOREIGN KEY (estudio_id) REFERENCES estudio(id) ON DELETE CASCADE;
ALTER TABLE rol
    ADD CONSTRAINT uq_rol_estudio_name UNIQUE (estudio_id, name);
ALTER TABLE rol
    ADD CONSTRAINT uq_rol_id_estudio UNIQUE (id, estudio_id);

-- --- Usuarios: agregar estudio_id y FK compuesta con el rol ---
ALTER TABLE "user" ADD COLUMN IF NOT EXISTS estudio_id INT;
ALTER TABLE "user" ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

UPDATE "user"
SET estudio_id = (SELECT id FROM estudio ORDER BY id LIMIT 1)
WHERE estudio_id IS NULL;

ALTER TABLE "user" ALTER COLUMN estudio_id SET NOT NULL;

ALTER TABLE "user" DROP CONSTRAINT IF EXISTS fk_user_estudio;
ALTER TABLE "user" DROP CONSTRAINT IF EXISTS fk_user_rol_estudio;

ALTER TABLE "user"
    ADD CONSTRAINT fk_user_estudio FOREIGN KEY (estudio_id) REFERENCES estudio(id) ON DELETE CASCADE;
ALTER TABLE "user"
    ADD CONSTRAINT fk_user_rol_estudio
        FOREIGN KEY (role_id, estudio_id) REFERENCES rol(id, estudio_id);

-- Roles operativos que ahora se siembran por estudio.
INSERT INTO rol (estudio_id, name)
SELECT e.id, r.name
FROM estudio e
CROSS JOIN (VALUES ('abogado'), ('asistente')) AS r(name)
WHERE e.id = (SELECT id FROM estudio ORDER BY id LIMIT 1)
ON CONFLICT (estudio_id, name) DO NOTHING;

CREATE INDEX IF NOT EXISTS idx_user_estudio ON "user" (estudio_id);
CREATE INDEX IF NOT EXISTS idx_rol_estudio ON rol (estudio_id);

COMMIT;
