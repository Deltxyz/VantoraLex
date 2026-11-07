# Contexto de Negocio

- SaaS de gestión para estudios jurídicos independientes y medianos en Perú (provincia).
- El núcleo es el control de **plazos fatales** (apelaciones, contestaciones): un vencimiento perdido implica perder el juicio. Prioriza alertas visuales de vencimiento y acceso rápido al expediente.
- Módulos previstos: clientes/expedientes, plazos fatales, honorarios y pagos, historial de actuaciones y buzón de notificaciones SINOE/CEJ (registro **manual**; el Poder Judicial no expone API).
- Multi-tenant: cada estudio (tenant) tiene sus propios roles y usuarios; el administrador gestiona **solo su estudio**. El `username` es único global porque el login solo pide usuario.

## Comandos

```bash
# Backend (Python 3.10 + uv). Ejecuta siempre desde backend/:
# python-decouple busca .env en el CWD y database.py falla al importar sin POSTGRES_URL.
cd backend
uv sync
cp .env.example .env          # completar POSTGRES_URL y SECRET_KEY
set -a && . ./.env && set +a
psql "$POSTGRES_URL" -f ../docs/database.sql   # base nueva, solo la primera vez
# base existente con el esquema anterior: ../docs/migrations/001_multi_tenant.sql
uv run python main.py         # API :8000, Swagger en /docs
uv run uvicorn main:app --reload --port 8000   # alternativa con recarga

# Frontend (bun; ignora el README del template, que menciona pnpm)
cd frontend
bun install                   # postinstall ejecuta `nuxt prepare` (genera .nuxt)
bun run dev                   # :3000; proxya /api -> http://localhost:8000/api
bun run lint
bun run typecheck
bun run build
```

Antes de cerrar cambios ejecuta `bun run lint` y `bun run typecheck`; ambos deben pasar. Si aparece un error en código que no tocaste, verifica si es preexistente antes de atribuirlo a tu cambio.

## Estado real del repo (verificado)

- Backend **FastAPI + asyncpg + PostgreSQL**, sin ORM. El setup y los endpoints vigentes están en `backend/README.md`.
- Routers: `auth` (`/api/v1/auth/{register,login,logout,me}`, con `PATCH /auth/me` para autoservicio), `usuarios` (`/api/v1/usuarios/*` incluido `/responsables`), `expedientes` (`/api/v1/expedientes/*`), `plazos` (`/api/v1/plazos/*`), `actuaciones` (`/api/v1/actuaciones/*`) y `auditoria` (`/api/v1/auditoria/*`), más el smoke test `/admin-test`.
- Módulos implementados: **plazos fatales** con semáforo (`vencido`/`critico`/`proximo`/`normal`/`cumplido`), expedientes como soporte, **historial de actuaciones** por expediente y **bitácora de auditoría** por estudio. Aislamiento por estudio en las cuatro tablas de datos.
- El esquema es `docs/database.sql`: `estudio` (tenant), `rol` con `estudio_id` (roles por defecto `administrador`/`abogado`/`asistente`) y `"user"` con `estudio_id` + FK compuesta `(role_id, estudio_id)`. Admin seed `admin`/`admin` en "Estudio Demo". `main.py` solo abre el pool: **no crea tablas, no migra y no siembra**.
- Multi-tenancy implementada: **toda** consulta de usuarios/roles se filtra por `current_user["estudio_id"]`. No aceptes `estudio_id` desde el cliente.
- `/auth/register` crea un estudio nuevo + sus roles + el administrador. La página `register.vue` ya existe y el middleware la exceptúa.
- El frontend ya no conserva pantallas mock: se eliminaron `pages/{customers,inbox,settings}`, `NotificationsSlideover`, `useDashboard`, `server/api/*` y `components/{customers,inbox,cuenta,movimiento,settings}`. `/` es un **dashboard real** conectado al backend (KPIs de plazos vencidos/críticos/próximos, expedientes activos, agenda personal y actuaciones recientes) y `/perfil` permite editar nombres, apellidos y la contraseña propia. `UserMenu` usa `useAuth()` y `navigation.ts` enlaza `/expedientes`, `/plazos` y `/admin/auditoria`; `/expedientes/[id]` muestra el detalle: datos del expediente, historial de actuaciones y sus plazos.
- No hay tests, CI ni pre-commit. Verifica con `uv run python -c "import main"`, Swagger o `curl`.
- Dependencias heredadas sin uso: `passlib` en `pyproject.toml`, `backend/database/models.py` y `backend/database/schema.txt`. La fuente de verdad es `docs/database.sql` + los DTOs de cada router.

## Backend (`asyncpg` + Pydantic)

- Cero ORMs: SQL explícito con `asyncpg`. Obtén la conexión con `Depends(get_db)` y usa `fetchval` para valores únicos.
- Mapea registros con `dict(row)` a DTOs Pydantic específicos por endpoint; no reutilices un DTO gigante ni uses `from_attributes=True` para `asyncpg.Record`.
- En JOINs usa alias SQL (`u.id AS user_id`, `r.name AS role`) y arma el diccionario manualmente antes del DTO.
- La tabla de usuarios es `"user"` (palabra reservada de PostgreSQL): cita siempre el identificador.
- Los nombres de rol se comparan en minúsculas. Protege rutas con `Depends(require_role("administrador"))`; sin `Depends(...)` FastAPI no ejecuta la validación.
- En `usuarios.py`, las rutas estáticas van antes de `/{usuario_id}` (`/roles` primero); si no, `roles` se parsea como `int` y devuelve 422.
- La autenticación viaja en la cookie `access_token` (HttpOnly), nunca en `Authorization: Bearer`. `get_current_user` recarga el usuario desde la BD en cada request: rol, `is_active` y estudio aplican de inmediato. El JWT incluye `estudio_id`, pero la BD manda.
- `/auth/me` devuelve el perfil completo: `id`, `username`, `nombres`, `apellidos`, `role_id`, `role`, `is_active`, `estudio_id` y `estudio_nombre`.
- Aísla por estudio: `WHERE estudio_id = $1` con `current_user["estudio_id"]` en usuarios, roles y cualquier tabla nueva. Valida que un `role_id` pertenezca al estudio antes de asignarlo.
- Usa los helpers de `services/security.py` (`bcrypt` directo, JWT, cookie, `require_role`); no dupliques esa lógica ni uses passlib.
- Si agregas un router, inclúyelo en `main.py` con `prefix="/api/v1"` (los routers ya definen su subprefijo, p. ej. `/auth`).
- Toda acción de escritura (crear/actualizar/eliminar) debe registrar auditoría con `services/auditoria.py`; **no** registres contraseñas ni cuerpos completos.
- Si cambias el esquema, actualiza `docs/database.sql`; no hay migraciones automáticas.

## Frontend (Nuxt 4 / SPA)

- `ssr: false`; la app es client-side. `runtimeConfig.public.apiBase` ya vale `/api/v1`, así que pasa rutas relativas (`/auth/me`), sin repetir el prefijo.
- Usa `useApi()` para acciones y `useApiFetch()` para lecturas de página. No introduzcas `$fetch`/`useFetch` directos en componentes nuevos; quedan usos heredados en los modales de cuentas/movimientos (sin backend aún) y en páginas mock, pero no los copies.
- Toda la autenticación pasa por `useAuth()` (`user`, `isAuthenticated`, `fetchUser`, `login`, `register`, `logout`). No dupliques lógica de sesión en vistas.
- El middleware global `auth.global.ts` exige sesión salvo `/login` y `/register`, y valida `to.meta.roles`. Declara permisos con `definePageMeta({ roles: ['administrador'] })`.
- Los `roles` de `app/config/navigation.ts` **no filtran** los enlaces (hoy se muestran todos); no los uses como control de acceso.
- Formularios con Nuxt UI + Zod. En errores de API usa `apiErrorDetail(error, fallback)` y notifica con `useToast()`.
- En producción sirve SPA y `/api` bajo el mismo origen (o define `NUXT_PUBLIC_API_BASE`); las cookies requieren HTTPS y coherencia entre `CORS_ORIGINS`, `AUTH_COOKIE_SECURE` y `AUTH_COOKIE_SAMESITE`.

## Convenciones

- Componentes Vue: `PascalCase.vue`; composables: `useCamelCase.ts`; tipos en `app/types/`.
- TypeScript estricto: evita `any`; si es inevitable, acota el tipo.
- ESLint: comillas simples, sin comas finales, llaves en la misma línea (`1tbs`), máximo 3 atributos por línea en templates.
- No uses `axios` ni `fetch` nativo: usa los composables de `app/composables/`.
- `docs/composables.md` documenta el contrato de `useApi`/`useAuth`.
