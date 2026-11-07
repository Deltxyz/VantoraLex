-- Historial de actuaciones por expediente.
-- Aplicar sobre una base que ya tiene expedientes y plazos:
--   psql "$POSTGRES_URL" -f docs/migrations/003_actuaciones.sql

BEGIN;

CREATE TABLE IF NOT EXISTS actuacion (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    expediente_id INT NOT NULL,
    fecha DATE NOT NULL,
    tipo VARCHAR(30) NOT NULL DEFAULT 'otro'
        CHECK (
            tipo IN (
                'demanda', 'contestacion', 'escrito', 'resolucion',
                'audiencia', 'notificacion', 'otro'
            )
        ),
    descripcion VARCHAR(500) NOT NULL,
    responsable_id INT REFERENCES "user"(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_actuacion_expediente_estudio
        FOREIGN KEY (expediente_id, estudio_id)
        REFERENCES expediente(id, estudio_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_actuacion_estudio_fecha
    ON actuacion (estudio_id, fecha DESC);
CREATE INDEX IF NOT EXISTS idx_actuacion_expediente
    ON actuacion (expediente_id, fecha DESC);

COMMIT;
