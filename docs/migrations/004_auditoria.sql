-- Bitácora de auditoría por estudio.
-- Aplicar sobre una base que ya tiene usuarios, expedientes y plazos:
--   psql "$POSTGRES_URL" -f docs/migrations/004_auditoria.sql

BEGIN;

CREATE TABLE IF NOT EXISTS auditoria (
    id BIGSERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    user_id INT REFERENCES "user"(id) ON DELETE SET NULL,
    username VARCHAR(50) NOT NULL,
    accion VARCHAR(20) NOT NULL
        CHECK (
            accion IN ('crear', 'actualizar', 'eliminar', 'login', 'login_fallido')
        ),
    entidad VARCHAR(40) NOT NULL,
    entidad_id INT,
    detalle VARCHAR(500) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_auditoria_estudio_fecha
    ON auditoria (estudio_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_auditoria_estudio_entidad
    ON auditoria (estudio_id, entidad);

COMMIT;
