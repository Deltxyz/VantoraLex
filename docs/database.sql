-- Esquema multi-tenant: cada estudio (tenant) tiene sus propios roles y usuarios.
-- Ejecutar una sola vez sobre una base vacía:
--   psql "$POSTGRES_URL" -f docs/database.sql
-- Para migrar una base existente usa docs/migrations/001_multi_tenant.sql.

CREATE TABLE estudio (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Los roles son propios de cada estudio. La única (id, estudio_id) permite
-- que "user" referencie rol y estudio con una FK compuesta y así impedir
-- que un usuario quede con un rol de otro estudio.
CREATE TABLE rol (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    name VARCHAR(50) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (estudio_id, name),
    UNIQUE (id, estudio_id)
);

CREATE TABLE "user" (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    username VARCHAR(50) UNIQUE NOT NULL,
    nombres VARCHAR(100) NOT NULL DEFAULT '',
    apellidos VARCHAR(100) NOT NULL DEFAULT '',
    password VARCHAR(128) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    role_id INT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_user_rol_estudio
        FOREIGN KEY (role_id, estudio_id) REFERENCES rol(id, estudio_id),
    -- Permite que otras tablas del estudio referencien (usuario, estudio) y
    -- así impedir asignar un responsable de otro estudio.
    UNIQUE (id, estudio_id)
);

CREATE INDEX idx_user_estudio ON "user" (estudio_id);
CREATE INDEX idx_rol_estudio ON rol (estudio_id);

-- Cliente del estudio. El alta rápida solo exige el nombre; el documento y
-- el contacto son opcionales. `nombre_normalizado` evita duplicados por
-- tildes o espacios ("Juan Perez" / "Juan Pérez").
CREATE TABLE cliente (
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

CREATE UNIQUE INDEX uq_cliente_nombre_estudio ON cliente (estudio_id, nombre_normalizado);
CREATE UNIQUE INDEX uq_cliente_documento_estudio ON cliente (estudio_id, numero_documento)
    WHERE numero_documento IS NOT NULL;
CREATE INDEX idx_cliente_estudio ON cliente (estudio_id);

-- Expediente judicial del estudio. Es el soporte de los plazos fatales.
CREATE TABLE expediente (
    id SERIAL PRIMARY KEY,
    estudio_id INT NOT NULL REFERENCES estudio(id) ON DELETE CASCADE,
    codigo VARCHAR(50) NOT NULL,
    cliente_id INT NOT NULL,
    materia VARCHAR(100) NOT NULL,
    juzgado VARCHAR(150) NOT NULL DEFAULT '',
    estado VARCHAR(20) NOT NULL DEFAULT 'activo'
        CHECK (estado IN ('activo', 'archivado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_expediente_cliente_estudio
        FOREIGN KEY (cliente_id, estudio_id)
        REFERENCES cliente(id, estudio_id),
    UNIQUE (estudio_id, codigo),
    UNIQUE (id, estudio_id)
);

CREATE INDEX idx_expediente_estudio ON expediente (estudio_id);
CREATE INDEX idx_expediente_cliente ON expediente (cliente_id);

-- Plazo fatal: el núcleo del producto. La FK compuesta impide que un plazo
-- apunte a un expediente de otro estudio; el responsable se valida en la API.
CREATE TABLE plazo (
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

CREATE INDEX idx_plazo_estudio_vencimiento ON plazo (estudio_id, fecha_vencimiento);
CREATE INDEX idx_plazo_expediente ON plazo (expediente_id);

-- Historial de actuaciones: memoria cronológica del expediente.
CREATE TABLE actuacion (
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

CREATE INDEX idx_actuacion_estudio_fecha ON actuacion (estudio_id, fecha DESC);
CREATE INDEX idx_actuacion_expediente ON actuacion (expediente_id, fecha DESC);

-- Bitácora de auditoría: quién hizo qué dentro de cada estudio.
-- Es inmutable desde la API: solo se inserta y se consulta (admin).
CREATE TABLE auditoria (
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

CREATE INDEX idx_auditoria_estudio_fecha ON auditoria (estudio_id, created_at DESC);
CREATE INDEX idx_auditoria_estudio_entidad ON auditoria (estudio_id, entidad);

-- Recordatorios in-app: resúmenes diarios/semanales de plazos por usuario.
-- El índice único evita duplicar el resumen si el cron corre dos veces.
CREATE TABLE notificacion (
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

CREATE UNIQUE INDEX uq_notificacion_digest
    ON notificacion (user_id, tipo, fecha_referencia);
CREATE INDEX idx_notificacion_user
    ON notificacion (user_id, leida, created_at DESC);
CREATE INDEX idx_notificacion_estudio
    ON notificacion (estudio_id, created_at DESC);

-- Cuenta por cobrar del estudio. Puede colgar de un expediente o ser una
-- cuenta directa del cliente. El estado (pendiente/parcial/pagado/vencido)
-- se calcula con los pagos y la fecha de vencimiento, no se almacena.
CREATE TABLE honorario (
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

CREATE INDEX idx_honorario_estudio_vencimiento
    ON honorario (estudio_id, fecha_vencimiento);
CREATE INDEX idx_honorario_cliente ON honorario (cliente_id);
CREATE INDEX idx_honorario_expediente ON honorario (expediente_id);

-- Pagos parciales o totales de un honorario. La FK compuesta evita mezclar
-- pagos con honorarios de otro estudio.
CREATE TABLE pago (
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

CREATE INDEX idx_pago_estudio_fecha ON pago (estudio_id, fecha DESC);
CREATE INDEX idx_pago_honorario ON pago (honorario_id, fecha DESC);

-- Plantillas de escritos del estudio. El contenido admite variables como
-- {{cliente}}, {{expediente}} o {{juzgado}}, que la API sustituye al generar
-- el escrito con los datos reales del expediente.
CREATE TABLE plantilla_escrito (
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

CREATE INDEX idx_plantilla_escrito_estudio
    ON plantilla_escrito (estudio_id, tipo);

-- Buzón manual de notificaciones SINOE/CEJ. El Poder Judicial no expone API,
-- así que el estudio sube el PDF o pega el texto y desde aquí lo convierte en
-- actuación y/o plazo. `actuacion_id` y `plazo_id` dejan la trazabilidad del
-- documento con los registros que generó. El estado se calcula en la API.
CREATE TABLE notificacion_sinoe (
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

CREATE INDEX idx_notificacion_sinoe_estudio_fecha
    ON notificacion_sinoe (estudio_id, fecha_notificacion DESC);
CREATE INDEX idx_notificacion_sinoe_expediente
    ON notificacion_sinoe (expediente_id, fecha_notificacion DESC);

-- Catálogo de planes de la plataforma. No pertenece a ningún estudio.
-- `NULL` en un límite significa ilimitado.
CREATE TABLE plan (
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

-- Suscripción vigente de cada estudio. El estado efectivo (trial vencido o
-- periodo pagado vencido) se calcula en la API comparándolo con la fecha.
CREATE TABLE suscripcion (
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

CREATE INDEX idx_suscripcion_estado ON suscripcion (estado, periodo_fin);

-- Pagos registrados manualmente por el operador de plataforma. Cada pago
-- extiende el periodo contratado; aún no hay pasarela externa.
CREATE TABLE pago_suscripcion (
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

CREATE INDEX idx_pago_suscripcion_estudio
    ON pago_suscripcion (estudio_id, created_at DESC);

-- Catálogo inicial de planes.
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
    );

-- Estudio de desarrollo con su administrador (usuario: admin / contraseña: admin).
DO $$
DECLARE
    v_estudio_id INT;
    v_rol_id INT;
    v_plan_id INT;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM estudio) THEN
        INSERT INTO estudio (nombre) VALUES ('Estudio Demo') RETURNING id INTO v_estudio_id;

        INSERT INTO rol (estudio_id, name)
        VALUES
            (v_estudio_id, 'administrador'),
            (v_estudio_id, 'abogado'),
            (v_estudio_id, 'asistente');
    ELSE
        SELECT id INTO v_estudio_id FROM estudio ORDER BY id LIMIT 1;
    END IF;

    SELECT id INTO v_rol_id
    FROM rol
    WHERE estudio_id = v_estudio_id AND name = 'administrador';

    INSERT INTO "user" (estudio_id, username, nombres, apellidos, password, is_active, role_id)
    VALUES (
        v_estudio_id,
        'admin',
        'JuanAdmin',
        'PerezAdmin',
        '$2b$12$CMEZdUSxhBgRz7K3Of556.Qh/zVSfOdrzpdXK.7s0GZm3PkGu.rgS', -- admin
        TRUE,
        v_rol_id
    )
    ON CONFLICT (username) DO NOTHING;

    IF NOT EXISTS (
        SELECT 1 FROM suscripcion WHERE estudio_id = v_estudio_id
    ) THEN
        SELECT id INTO v_plan_id FROM plan WHERE codigo = 'estudio';
        IF v_plan_id IS NOT NULL THEN
            INSERT INTO suscripcion
                (estudio_id, plan_id, estado, periodo_inicio, periodo_fin)
            VALUES (
                v_estudio_id,
                v_plan_id,
                'activa',
                CURRENT_DATE,
                (CURRENT_DATE + INTERVAL '1 year')::date
            );
        END IF;
    END IF;
END $$;
