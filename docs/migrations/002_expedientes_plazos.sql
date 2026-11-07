-- Módulo de expedientes y plazos fatales.
-- Aplicar sobre una base que ya tiene el esquema multi-tenant:
--   psql "$POSTGRES_URL" -f docs/migrations/002_expedientes_plazos.sql

BEGIN;

-- Necesario para validar que un responsable pertenece al mismo estudio.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'user_id_estudio_key'
    ) THEN
        ALTER TABLE "user" ADD CONSTRAINT user_id_estudio_key UNIQUE (id, estudio_id);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS expediente (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    codigo VARCHAR(50) NOT NULL,
    cliente VARCHAR(150) NOT NULL,
    materia VARCHAR(100) NOT NULL,
    juzgado VARCHAR(150) NOT NULL DEFAULT '',
    estado VARCHAR(20) NOT NULL DEFAULT 'activo'
        CHECK (estado IN ('activo', 'archivado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (estudio_id, codigo),
    UNIQUE (id, estudio_id)
);

CREATE INDEX IF NOT EXISTS idx_expediente_estudio ON expediente (estudio_id);

CREATE TABLE IF NOT EXISTS plazo (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    expediente_id INT NOT NULL,
    descripcion VARCHAR(200) NOT NULL,
    tipo VARCHAR(30) NOT NULL DEFAULT 'otro'
        CHECK (tipo IN ('apelacion', 'contestacion', 'demanda', 'audiencia', 'otro')),
    fecha_vencimiento DATE NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'cumplido')),
    responsable_id INT REFERENCES "user"(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_plazo_expediente_estudio
        FOREIGN KEY (expediente_id, estudio_id)
        REFERENCES expediente(id, estudio_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_plazo_estudio_vencimiento
    ON plazo (estudio_id, fecha_vencimiento);
CREATE INDEX IF NOT EXISTS idx_plazo_expediente ON plazo (expediente_id);

COMMIT;
