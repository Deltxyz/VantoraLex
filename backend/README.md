# Backend — FastAPI + PostgreSQL (`asyncpg`)

API multi-tenant: cada **estudio** (tenant) tiene sus propios roles y usuarios. La autenticación viaja en una cookie JWT **HttpOnly**. Usa SQL explícito con `asyncpg` y DTOs de Pydantic; no hay ORM en uso.

## Requisitos

- Python 3.10
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL accesible desde el backend

## Puesta en marcha

```bash
cd backend
uv sync

# Crea el .env y completa POSTGRES_URL y SECRET_KEY
cp .env.example .env
```

Variables mínimas para arrancar:

```env
POSTGRES_URL=postgresql://usuario:password@localhost:5432/templateweb
SECRET_KEY=cambia-esta-clave-por-una-segura
```

Crea las tablas y los datos iniciales **una sola vez**:

```bash
# Carga las variables del .env en la shell actual
set -a && . ./.env && set +a

# Base nueva:
psql "$POSTGRES_URL" -f ../docs/database.sql

# Base existente con el esquema anterior (un solo estudio):
psql "$POSTGRES_URL" -f ../docs/migrations/001_multi_tenant.sql
```

`docs/database.sql` crea:

- `estudio` (tenant).
- `rol` con `estudio_id` y los roles por defecto `administrador`, `abogado` y `asistente`.
- `"user"` con `estudio_id`, datos de usuario y una FK compuesta `(role_id, estudio_id)` hacia `rol`, que impide asignar roles de otro estudio.
- Un estudio de desarrollo con un administrador: usuario `admin`, contraseña `admin`.

> Cambia esa contraseña fuera de desarrollo. El `username` es único global porque el login solo pide usuario.

Arranca la API:

```bash
uv run python main.py
# Alternativa con recarga en caliente:
uv run uvicorn main:app --reload --port 8000
```

- API: <http://localhost:8000>
- Swagger: <http://localhost:8000/docs>

## Base de datos y esquema

- La fuente de esquema actual es `docs/database.sql`; la migración desde el esquema de un solo estudio está en `docs/migrations/001_multi_tenant.sql`.
- `main.py` solo abre el pool de `asyncpg` al arrancar (`lifespan`). **No crea tablas, no ejecuta migraciones y no siembra datos.**
- Si cambias el esquema, aplica el DDL manualmente y actualiza `docs/database.sql`.
- `database.db` es un archivo SQLite heredado; ya no se usa.
- `passlib` sigue en `pyproject.toml` como dependencia heredada, pero el código usa `bcrypt` directo.

## Variables de entorno

| Variable | Obligatoria | Default | Uso |
|---|---:|---|---|
| `POSTGRES_URL` | Sí | — | Cadena de conexión de PostgreSQL |
| `SECRET_KEY` | Sí | — | Firma de los JWT |
| `ALGORITHM` | No | `HS256` | Algoritmo del JWT |
| `ACCESS_TOKEN_EXPIRE_DAYS` | No | `7` | Duración de la sesión |
| `AUTH_COOKIE_NAME` | No | `access_token` | Nombre de la cookie |
| `AUTH_COOKIE_PATH` | No | `/` | Path de la cookie |
| `AUTH_COOKIE_SECURE` | No | `False` | `True` solo detrás de HTTPS |
| `AUTH_COOKIE_SAMESITE` | No | `lax` | `lax`, `strict` o `none` |
| `CORS_ORIGINS` | No | `http://localhost:5173,http://localhost:3000` | Orígenes permitidos, separados por coma |

## Autenticación y multi-tenant

El JWT **no** viaja en `Authorization: Bearer`; se guarda en la cookie `access_token`:

1. `POST /api/v1/auth/register` crea un **estudio nuevo**, sus roles por defecto y el usuario administrador. `POST /api/v1/auth/login` valida las credenciales.
2. La respuesta incluye `Set-Cookie: access_token=<jwt>; HttpOnly; SameSite=lax; Path=/` y los datos del `estudio`.
3. El navegador envía la cookie automáticamente. En llamadas cross-origin usa `credentials: 'include'`.
4. `get_current_user` lee la cookie, valida el JWT y **recarga el usuario desde la BD** para obtener rol, `estudio_id` e `is_active`.
5. `POST /api/v1/auth/logout` borra la cookie.

Propiedades configurables: `HttpOnly` (mitiga XSS), `SameSite` (mitiga CSRF) y `Secure`.

> La BD es la fuente de verdad: un cambio de rol o una desactivación aplican en la siguiente petición, sin esperar a que expire el JWT. El `estudio_id` del usuario autenticado debe usarse para filtrar **todas** las consultas del estudio.

### Roles

Los roles son propios de cada estudio y se comparan en minúsculas. `require_role(...)` debe usarse siempre dentro de `Depends(...)`.

- Cada estudio nuevo recibe `administrador`, `abogado` y `asistente`; el administrador puede crear más con `POST /api/v1/usuarios/roles`.
- `administrador`: gestiona usuarios, roles, activación y contraseñas **solo de su estudio**.
- `abogado` / `asistente`: roles operativos; hoy solo pueden consultar `/auth/me` hasta que se implementen expedientes.
- Las rutas de cuentas, movimientos y expedientes todavía no están implementadas en el backend.

## Endpoints

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| POST | `/api/v1/auth/register` | — | Crea un estudio, sus roles y el administrador; inicia sesión y devuelve `201` |
| POST | `/api/v1/auth/login` | — | Valida credenciales e inicia sesión |
| POST | `/api/v1/auth/logout` | — | Borra la cookie de sesión |
| GET | `/api/v1/auth/me` | Cookie | Devuelve perfil, rol, `estudio_id` y `estudio_nombre` |
| GET | `/api/v1/usuarios/` | Cookie + admin | Lista los usuarios del estudio |
| POST | `/api/v1/usuarios/` | Cookie + admin | Crea un usuario en el estudio con un rol del estudio |
| PATCH | `/api/v1/usuarios/{id}` | Cookie + admin | Actualiza nombres, apellidos, rol, `is_active` o contraseña |
| GET | `/api/v1/usuarios/{id}` | Cookie + admin | Obtiene un usuario del estudio por ID |
| GET | `/api/v1/usuarios/roles` | Cookie + admin | Lista los roles del estudio |
| POST | `/api/v1/usuarios/roles` | Cookie + admin | Crea un rol propio del estudio |
| GET | `/admin-test` | Cookie + admin | Smoke test de autenticación con rol |
| GET | `/` | — | Health check básico |

Ejemplo de alta de estudio:

```bash
curl -i -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{
    "nombre_estudio": "Estudio Jurídico Pérez",
    "username": "aperez",
    "nombres": "Ana",
    "apellidos": "Pérez",
    "password": "secreto123"
  }'
```

## Integración con el frontend

- En desarrollo, Nuxt proxya `/api` hacia `http://localhost:8000/api`; el frontend usa `runtimeConfig.public.apiBase = '/api/v1'`.
- Usa `credentials: 'include'` en llamadas cross-origin para enviar/recibir la cookie.
- En producción, frontend y API deben servirse bajo el mismo origen o configurar correctamente `CORS_ORIGINS` y la cookie.
- Con HTTPS: `AUTH_COOKIE_SECURE=True`. Si frontend y API están en sitios distintos, `AUTH_COOKIE_SAMESITE=none` (requiere `Secure=True`).

## Estructura

```text
main.py                 # FastAPI, CORS, lifespan del pool y routers
routers/auth.py         # Registro, login, logout y /me
routers/usuarios.py     # CRUD de usuarios y roles (admin)
services/security.py    # bcrypt, JWT, cookie y require_role
database/database.py    # Pool de asyncpg y dependencia get_db
```

## Tests

No hay suite automatizada de tests en el repositorio. Para verificar cambios:

```bash
cd backend
uv run python -c "import main"
```

Y prueba los endpoints manualmente con Swagger o los ejemplos de `curl`.
