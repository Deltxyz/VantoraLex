-- Honorarios y pagos: cuentas por cobrar por cliente/expediente y pagos
-- parciales. El estado de la cuenta se calcula en la API a partir de los pagos
-- y de la fecha de vencimiento (pendiente/parcial/pagado/vencido).
-- Ejecutar una sola vez sobre una base existente:
--   psql "$POSTGRES_URL" -f docs/migrations/007_honorarios.sql

BEGIN;

CREATE TABLE IF NOT EXISTS honorario (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    cliente_id INT NOT NULL,
    expediente_id INT,
    concepto VARCHAR(200) NOT NULL,
    monto_total NUMERIC(12, 2) NOT NULL CHECK (monto_total > 0),
    fecha_emision DATE NOT NULL DEFAULT CURRENT_DATE,
    fecha_vencimiento DATE NOT NULL,
    comprobante_tipo VARCHAR(20) NOT NULL DEFAULT 'ninguno'
        CHECK (
            comprobante_tipo IN (
                'ninguno', 'boleta', 'factura', 'recibo_honorarios', 'otro'
            )
        ),
    comprobante_numero VARCHAR(50),
    notas VARCHAR(500) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_honorario_cliente_estudio
        FOREIGN KEY (cliente_id, estudio_id)
        REFERENCES cliente(id, estudio_id),
    CONSTRAINT fk_honorario_expediente_estudio
        FOREIGN KEY (expediente_id, estudio_id)
        REFERENCES expediente(id, estudio_id),
    UNIQUE (id, estudio_id)
);

CREATE INDEX IF NOT EXISTS idx_honorario_estudio_vencimiento
    ON honorario (estudio_id, fecha_vencimiento);
CREATE INDEX IF NOT EXISTS idx_honorario_cliente ON honorario (cliente_id);
CREATE INDEX IF NOT EXISTS idx_honorario_expediente ON honorario (expediente_id);

CREATE TABLE IF NOT EXISTS pago (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    honorario_id INT NOT NULL,
    fecha DATE NOT NULL DEFAULT CURRENT_DATE,
    monto NUMERIC(12, 2) NOT NULL CHECK (monto > 0),
    metodo VARCHAR(20) NOT NULL DEFAULT 'efectivo'
        CHECK (
            metodo IN (
                'efectivo', 'transferencia', 'yape', 'plin', 'tarjeta',
                'cheque', 'otro'
            )
        ),
    referencia VARCHAR(100) NOT NULL DEFAULT '',
    comprobante_tipo VARCHAR(20) NOT NULL DEFAULT 'ninguno'
        CHECK (
            comprobante_tipo IN (
                'ninguno', 'boleta', 'factura', 'recibo_honorarios', 'otro'
            )
        ),
    comprobante_numero VARCHAR(50),
    notas VARCHAR(500) NOT NULL DEFAULT '',
    registrado_por INT REFERENCES "user"(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_pago_honorario_estudio
        FOREIGN KEY (honorario_id, estudio_id)
        REFERENCES honorario(id, estudio_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_pago_estudio_fecha
    ON pago (estudio_id, fecha DESC);
CREATE INDEX IF NOT EXISTS idx_pago_honorario
    ON pago (honorario_id, fecha DESC);

COMMIT;
