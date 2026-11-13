-- Planes, trial y cobro (SaaS).
-- Ejecutar una sola vez sobre una base existente:
--   psql "$POSTGRES_URL" -f docs/migrations/010_planes_suscripcion.sql

BEGIN;

-- Catálogo de planes de la plataforma (no pertenece a ningún estudio).
CREATE TABLE IF NOT EXISTS plan (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(30) NOT NULL UNIQUE,
    nombre VARCHAR(80) NOT NULL,
    descripcion VARCHAR(300) NOT NULL DEFAULT '',
    precio_mensual NUMERIC(10, 2) NOT NULL DEFAULT 0
        CHECK (precio_mensual >= 0),
    limite_usuarios INT
        CHECK (limite_usuarios IS NULL OR limite_usuarios > 0),
    limite_expedientes INT
        CHECK (limite_expedientes IS NULL OR limite_expedientes > 0),
    limite_almacenamiento_mb INT
        CHECK (limite_almacenamiento_mb IS NULL OR limite_almacenamiento_mb > 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    orden INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Suscripción vigente de cada estudio. Un estudio tiene una sola suscripción.
CREATE TABLE IF NOT EXISTS suscripcion (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL UNIQUE REFERENCES estudio(id) ON DELETE CASCADE,
    plan_id INT NOT NULL REFERENCES plan(id),
    estado VARCHAR(20) NOT NULL DEFAULT 'trial'
        CHECK (
            estado IN ('trial', 'activa', 'vencida', 'suspendida', 'cancelada')
        ),
    trial_inicio DATE,
    trial_fin DATE,
    periodo_inicio DATE,
    periodo_fin DATE,
    notas VARCHAR(500) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (id, estudio_id)
);

CREATE INDEX IF NOT EXISTS idx_suscripcion_estado
    ON suscripcion (estado, periodo_fin);

-- Pagos registrados por el operador de plataforma. Cada pago extiende el
-- periodo contratado; no hay pasarela externa todavía.
CREATE TABLE IF NOT EXISTS pago_suscripcion (
    id BIGSERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    suscripcion_id INT NOT NULL,
    monto NUMERIC(10, 2) NOT NULL CHECK (monto > 0),
    moneda VARCHAR(3) NOT NULL DEFAULT 'PEN',
    meses INT NOT NULL DEFAULT 1 CHECK (meses BETWEEN 1 AND 36),
    metodo VARCHAR(20) NOT NULL DEFAULT 'transferencia'
        CHECK (
            metodo IN (
                'transferencia', 'yape', 'plin', 'tarjeta', 'efectivo', 'otro'
            )
        ),
    referencia VARCHAR(100) NOT NULL DEFAULT '',
    periodo_inicio DATE NOT NULL,
    periodo_fin DATE NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'confirmado'
        CHECK (estado IN ('confirmado', 'anulado')),
    registrado_por INT REFERENCES "user"(id) ON DELETE SET NULL,
    notas VARCHAR(500) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_pago_suscripcion_estudio
        FOREIGN KEY (suscripcion_id, estudio_id)
        REFERENCES suscripcion(id, estudio_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_pago_suscripcion_estudio
    ON pago_suscripcion (estudio_id, created_at DESC);

-- Catálogo inicial. NULL significa ilimitado.
INSERT INTO plan
    (codigo, nombre, descripcion, precio_mensual, limite_usuarios,
     limite_expedientes, limite_almacenamiento_mb, orden)
VALUES
    (
        'trial', 'Prueba', 'Periodo de prueba con las funciones esenciales.',
        0, 3, 10, 200, 0
    ),
    (
        'basico', 'Básico', 'Para un abogado que empieza a digitalizarse.',
        49, 3, 100, 1024, 1
    ),
    (
        'profesional', 'Profesional', 'Para estudios pequeños con equipo.',
        99, 8, 500, 5120, 2
    ),
    (
        'estudio', 'Estudio', 'Para estudios consolidados, sin límite de expedientes.',
        199, 20, NULL, 20480, 3
    )
ON CONFLICT (codigo) DO NOTHING;

-- Los estudios que ya existían se dejan activos 12 meses para no cortar el
-- servicio durante la migración. Revisa y ajusta cada caso manualmente.
INSERT INTO suscripcion
    (estudio_id, plan_id, estado, periodo_inicio, periodo_fin, notas)
SELECT
    e.id,
    p.id,
    'activa',
    CURRENT_DATE,
    (CURRENT_DATE + INTERVAL '12 months')::date,
    'Migración 010: activo heredado por 12 meses'
FROM estudio e
CROSS JOIN plan p
WHERE p.codigo = 'estudio'
  AND NOT EXISTS (
      SELECT 1 FROM suscripcion s WHERE s.estudio_id = e.id
  );

COMMIT;
