CREATE TABLE rol (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE "user" (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    nombres VARCHAR(100) NOT NULL DEFAULT '',
    apellidos VARCHAR(100) NOT NULL DEFAULT '',
    password VARCHAR(128) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    role_id INT NOT NULL REFERENCES rol(id)
);

INSERT INTO rol (name, is_active) 
VALUES 
    ('administrador', TRUE),
    ('usuario', TRUE)
ON CONFLICT (name) DO NOTHING;

INSERT INTO "user" (username, nombres, apellidos, password, is_active, role_id)
VALUES (
    'admin', 
    'JuanAdmin', 
    'PerezAdmin', 
    '$2b$12$CMEZdUSxhBgRz7K3Of556.Qh/zVSfOdrzpdXK.7s0GZm3PkGu.rgS', -- admin
    TRUE, 
    (SELECT id FROM rol WHERE name = 'administrador')
)
ON CONFLICT (username) DO NOTHING;