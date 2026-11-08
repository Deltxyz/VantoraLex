-- Recordatorios in-app: resúmenes diarios/semanales de plazos por usuario.
-- Ejecutar una sola vez sobre una base existente:
--   psql "$POSTGRES_URL" -f docs/migrations/006_recordatorios.sql

BEGIN;

CREATE TABLE IF NOT EXISTS notificacion (
    id BIGSERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    user_id INT NOT NULL,
    tipo VARCHAR(20) NOT NULL
        CHECK (tipo IN ('resumen_diario', 'resumen_semanal')),
    titulo VARCHAR(150) NOT NULL,
    detalle VARCHAR(500) NOT NULL DEFAULT '',
    fecha_referencia DATE NOT NULL,
    leida BOOLEAN NOT NULL DEFAULT FALSE,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_notificacion_user_estudio
        FOREIGN KEY (user_id, estudio_id)
        REFERENCES "user"(id, estudio_id) ON DELETE CASCADE
);

-- El índice único hace idempotente la ejecución del cron.
CREATE UNIQUE INDEX IF NOT EXISTS uq_notificacion_digest
    ON notificacion (user_id, tipo, fecha_referencia);
CREATE INDEX IF NOT EXISTS idx_notificacion_user
    ON notificacion (user_id, leida, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_notificacion_estudio
    ON notificacion (estudio_id, created_at DESC);

COMMIT;
