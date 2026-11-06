# AGENTS.md

Plantilla full-stack: SPA Nuxt 4 + API FastAPI/PostgreSQL con JWT en cookie HttpOnly. Respeta estas reglas al generar código.

## Comandos

```bash
# Backend (Python 3.10, uv). Ejecuta siempre desde backend/ para que decouple encuentre .env.
cd backend
uv sync
uv run python main.py        # API en http://localhost:8000, Swagger en /docs
# alternativa con recarga:
uv run uvicorn main:app --reload --port 8000

# Frontend (usa bun; el README menciona pnpm pero el lock real es bun.lock)
cd frontend
bun install
bun run dev                  # :3000; proxya /api -> http://localhost:8000/api
bun run lint
bun run typecheck
bun run build
```

Antes de cerrar cambios ejecuta `bun run lint` y `bun run typecheck`. No hay baseline limpio: compara con el estado previo antes de atribuir errores existentes a tu cambio.

## Estado real del repo (verificado)

- El backend es **FastAPI + asyncpg + PostgreSQL**. El setup, las variables y los endpoints vigentes están en `backend/README.md`.
- El esquema actual está en `docs/database.sql` (tablas `rol` y `"user"`; roles `administrador` y `usuario`; admin seed con contraseña `admin`). `main.py` solo abre el pool de asyncpg: **no crea tablas, no migra y no siembra**. Aplica el SQL manualmente la primera vez.
- Solo existen los routers `auth` y `usuarios`: `/api/v1/auth/{register,login,logout,me}` y `/api/v1/usuarios/*`. Hay componentes de cuentas/movimientos y enlaces en la navegación, pero sus páginas y endpoints de backend aún no existen; no asumas que funcionan.
- No hay suite de tests ni scripts `_test_*.py`; verifica con `uv run python -c "import main"`, Swagger o los ejemplos `curl` del README.
- `backend/.env.example` no incluye `POSTGRES_URL`; agrégalo al crear el `.env`.

## Backend (`asyncpg` + Pydantic)

- Cero ORMs: SQL explícito con `asyncpg`. Obtén la conexión con `Depends(get_db)` y usa `fetchval` para valores únicos.
- Mapea registros con `dict(row)` a DTOs Pydantic específicos por endpoint; no reutilices un DTO gigante ni uses `from_attributes=True` para `asyncpg.Record`.
- En JOINs usa alias SQL (`u.id AS user_id`, `r.name AS role`) y arma el diccionario manualmente antes del DTO.
- La tabla de usuarios es `"user"` (palabra reservada de PostgreSQL): cita siempre el identificador.
- Los nombres de rol se comparan en minúsculas. Protege rutas con `Depends(require_role("administrador"))`; sin `Depends(...)` FastAPI no ejecuta la validación.
- La autenticación viaja en la cookie `access_token` (HttpOnly), nunca en `Authorization: Bearer`. `get_current_user` confía en el rol del JWT: un cambio de rol no aplica hasta el siguiente login.
- `/auth/me` devuelve solo `id`, `username` y `role`. No esperes de ahí `nombres`, `apellidos`, `role_id` ni `is_active`; esos vienen del listado de `/usuarios`.
- Usa los helpers de `services/security.py` para hashear/verificar contraseñas y crear/borrar la cookie; no dupliques esa lógica.
- Si agregas un router, inclúyelo en `main.py` con `prefix="/api/v1"` (los routers ya definen su subprefijo, p. ej. `/auth`).

## Frontend (Nuxt 4 / SPA)

- `ssr: false`; la app es client-side. `runtimeConfig.public.apiBase` ya vale `/api/v1`, así que pasa rutas relativas (`/auth/me`), sin repetir el prefijo.
- Usa `useApi()` para acciones y `useApiFetch()` para lecturas perezosas de página. No introduzcas `$fetch`/`useFetch` directos en componentes nuevos; hay usos heredados, pero no los copies.
- Toda la autenticación pasa por `useAuth()` (`user`, `isAuthenticated`, `fetchUser`, `login`, `logout`). No dupliques lógica de sesión en vistas.
- El middleware global `auth.global.ts` exige sesión salvo `/login` y `/register`, y valida `to.meta.roles`. Declara permisos de página con `definePageMeta({ roles: ['administrador'] })`.
- Los `roles` de `app/config/navigation.ts` no filtran los enlaces (hoy se muestran todos); no los uses como control de acceso.
- Formularios con Nuxt UI + Zod. En errores de API usa `apiErrorDetail(error, fallback)` y notifica con `useToast()`.
- En producción sirve SPA y `/api` bajo el mismo origen (o define `NUXT_PUBLIC_API_BASE`); las cookies requieren HTTPS y coherencia entre `CORS_ORIGINS`, `AUTH_COOKIE_SECURE` y `AUTH_COOKIE_SAMESITE`.

## Convenciones

- Componentes Vue: `PascalCase.vue`; composables: `useCamelCase.ts`; tipos en `app/types/`.
- TypeScript estricto: evita `any`; si es inevitable, acota el tipo.
- Mantén el estilo de ESLint: comillas simples, sin comas finales, llaves en la misma línea (`1tbs`), máximo 3 atributos por línea en templates.
- No inventes `axios` ni `fetch` nativo: usa los composables de `app/composables/`.
- `docs/composables.md` documenta el contrato de `useApi`/`useAuth`; úsalo como referencia del frontend.
