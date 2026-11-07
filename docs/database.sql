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
        FOREIGN KEY (role_id, estudio_id) REFERENCES rol(id, estudio_id)
);

CREATE INDEX idx_user_estudio ON "user" (estudio_id);
CREATE INDEX idx_rol_estudio ON rol (estudio_id);

-- Estudio de desarrollo con su administrador (usuario: admin / contraseña: admin).
DO $$
DECLARE
    v_estudio_id INT;
    v_rol_id INT;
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
END $$;
