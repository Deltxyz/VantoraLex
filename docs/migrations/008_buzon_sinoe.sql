-- Buzón manual de notificaciones SINOE/CEJ: PDF o texto asociado a un
-- expediente, con conversión trazable a actuación y/o plazo.
-- Ejecutar una sola vez sobre una base existente:
--   psql "$POSTGRES_URL" -f docs/migrations/008_buzon_sinoe.sql

BEGIN;

CREATE TABLE IF NOT EXISTS notificacion_sinoe (
    id BIGSERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    expediente_id INT NOT NULL,
    titulo VARCHAR(200) NOT NULL,
    tipo VARCHAR(30) NOT NULL DEFAULT 'cedula'
        CHECK (
            tipo IN (
                'cedula', 'resolucion', 'auto', 'sentencia', 'decreto', 'otro'
            )
        ),
    fecha_notificacion DATE NOT NULL DEFAULT CURRENT_DATE,
    texto TEXT NOT NULL DEFAULT '',
    archivo_nombre VARCHAR(255),
    archivo_ruta VARCHAR(500),
    archivo_tamano INT,
    archivo_mime VARCHAR(100),
    actuacion_id INT REFERENCES actuacion(id) ON DELETE SET NULL,
    plazo_id INT REFERENCES plazo(id) ON DELETE SET NULL,
    archivada BOOLEAN NOT NULL DEFAULT FALSE,
    registrado_por INT REFERENCES "user"(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_notificacion_sinoe_expediente_estudio
        FOREIGN KEY (expediente_id, estudio_id)
        REFERENCES expediente(id, estudio_id) ON DELETE CASCADE,
    CONSTRAINT chk_notificacion_sinoe_contenido
        CHECK (archivo_ruta IS NOT NULL OR BTRIM(texto) <> ''),
    UNIQUE (id, estudio_id)
);

CREATE INDEX IF NOT EXISTS idx_notificacion_sinoe_estudio_fecha
    ON notificacion_sinoe (estudio_id, fecha_notificacion DESC);
CREATE INDEX IF NOT EXISTS idx_notificacion_sinoe_expediente
    ON notificacion_sinoe (expediente_id, fecha_notificacion DESC);

COMMIT;
