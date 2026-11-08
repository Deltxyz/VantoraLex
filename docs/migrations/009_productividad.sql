-- Plantillas de escritos por estudio (feature de productividad).
-- Ejecutar una sola vez sobre una base existente:
--   psql "$POSTGRES_URL" -f docs/migrations/009_productividad.sql

BEGIN;

CREATE TABLE IF NOT EXISTS plantilla_escrito (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    nombre VARCHAR(150) NOT NULL,
    tipo VARCHAR(30) NOT NULL DEFAULT 'escrito'
        CHECK (
            tipo IN (
                'demanda', 'contestacion', 'escrito', 'resolucion', 'carta',
                'otro'
            )
        ),
    contenido TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by INT REFERENCES "user"(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (estudio_id, nombre),
    UNIQUE (id, estudio_id)
);

CREATE INDEX IF NOT EXISTS idx_plantilla_escrito_estudio
    ON plantilla_escrito (estudio_id, tipo);

COMMIT;
