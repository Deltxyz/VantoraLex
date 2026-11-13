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

# Base existente sin expedientes/plazos:
psql "$POSTGRES_URL" -f ../docs/migrations/002_expedientes_plazos.sql

# Base existente sin historial de actuaciones:
psql "$POSTGRES_URL" -f ../docs/migrations/003_actuaciones.sql

# Base existente sin bitácora de auditoría:
psql "$POSTGRES_URL" -f ../docs/migrations/004_auditoria.sql

# Base existente con `expediente.cliente` como texto libre → entidad `cliente`:
psql "$POSTGRES_URL" -f ../docs/migrations/005_clientes.sql

# Base existente sin recordatorios in-app:
psql "$POSTGRES_URL" -f ../docs/migrations/006_recordatorios.sql

# Base existente sin honorarios ni pagos:
psql "$POSTGRES_URL" -f ../docs/migrations/007_honorarios.sql

# Base existente sin buzón SINOE/CEJ:
psql "$POSTGRES_URL" -f ../docs/migrations/008_buzon_sinoe.sql

# Base existente sin plantillas de escritos:
psql "$POSTGRES_URL" -f ../docs/migrations/009_productividad.sql

# Base existente sin planes, trial ni suscripciones:
psql "$POSTGRES_URL" -f ../docs/migrations/010_planes_suscripcion.sql
```

`docs/database.sql` crea:

- `estudio` (tenant).
- `rol` con `estudio_id` y los roles por defecto `administrador`, `abogado` y `asistente`.
- `"user"` con `estudio_id`, datos de usuario y una FK compuesta `(role_id, estudio_id)` hacia `rol`, que impide asignar roles de otro estudio.
- `cliente` con `estudio_id`, nombre normalizado (dedupe de tildes/espacios) y documento/contacto opcionales.
- `expediente` con `estudio_id`, `cliente_id` (FK a `cliente`), código único por estudio y estado `activo`/`archivado`.
- `plazo` fatal con FK compuesta `(expediente_id, estudio_id)`, tipo, fecha de vencimiento, estado y responsable opcional del mismo estudio.
- `actuacion` con fecha, tipo, descripción y responsable; es el historial cronológico del expediente.
- `auditoria` con el usuario, acción, entidad, detalle y fecha de cada movimiento del estudio.
- `notificacion` con los resúmenes diarios/semanales por usuario, su estado de lectura y el detalle de plazos en `meta` (JSONB).
- `honorario` como cuenta por cobrar del cliente o de un expediente, con monto, vencimiento, comprobante y notas.
- `pago` como abono parcial o total de un honorario, con método, referencia y comprobante.
- `notificacion_sinoe` como registro manual de una notificación del Poder Judicial, con PDF o texto, expediente asociado y vínculos a la actuación/plazo que generó.
- `plantilla_escrito` con las plantillas de escritos del estudio y sus variables (`{{cliente}}`, `{{expediente}}`, `{{juzgado}}`, etc.).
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
- `plan` con el catálogo de la plataforma (`trial`, `basico`, `profesional`, `estudio`); un límite `NULL` es ilimitado.
- `suscripcion` con una fila por estudio: plan, estado (`trial`/`activa`/`vencida`/`suspendida`/`cancelada`), fechas de trial y periodo pagado.
- `pago_suscripcion` con los pagos manuales que extienden el periodo contratado.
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
| `CRON_SECRET` | No | — | Token de `X-Cron-Token` para `/recordatorios/ejecutar`; sin él responde `503` |
| `UPLOADS_DIR` | No | `uploads` | Directorio local de los PDFs del buzón (relativo al CWD del backend) |
| `TRIAL_DIAS` | No | `14` | Días de prueba que recibe cada estudio nuevo |
| `PLATFORM_ADMIN_USERNAMES` | No | — | Usernames con acceso a `/api/v1/plataforma`, separados por coma; vacío = nadie |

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
- `administrador` / `abogado`: registran clientes, expedientes, plazos fatales y actuaciones; archivan, marcan cumplidos y editan el historial.
- `asistente`: consulta clientes, expedientes, plazos, actuaciones y personal del estudio, pero no modifica nada.
- `administrador`: además consulta la bitácora de auditoría del estudio.
- `/usuarios/responsables` devuelve el personal activo del estudio para asignar plazos; está disponible para cualquier usuario autenticado.
- `administrador` / `abogado`: registran honorarios y pagos; `asistente` solo consulta la cartera y los reportes.
- `administrador` / `abogado`: registran y convierten notificaciones del buzón SINOE/CEJ; `asistente` solo consulta.
- Cualquier usuario autenticado usa la búsqueda global, las exportaciones y las plantillas activas.
- `administrador` / `abogado`: crean, editan e importan expedientes desde CSV y gestionan las plantillas de escritos.
- Las rutas de cuentas y movimientos bancarios todavía no están implementadas en el backend.

## Endpoints

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| POST | `/api/v1/auth/register` | — | Crea un estudio, sus roles y el administrador; inicia sesión y devuelve `201` |
| POST | `/api/v1/auth/login` | — | Valida credenciales e inicia sesión |
| POST | `/api/v1/auth/logout` | — | Borra la cookie de sesión |
| GET | `/api/v1/auth/me` | Cookie | Devuelve perfil, rol, `estudio_id` y `estudio_nombre` |
| PATCH | `/api/v1/auth/me` | Cookie | Actualiza nombres, apellidos o la contraseña propia |
| GET | `/api/v1/usuarios/` | Cookie + admin | Lista los usuarios del estudio |
| POST | `/api/v1/usuarios/` | Cookie + admin | Crea un usuario en el estudio con un rol del estudio |
| PATCH | `/api/v1/usuarios/{id}` | Cookie + admin | Actualiza nombres, apellidos, rol, `is_active` o contraseña |
| GET | `/api/v1/usuarios/{id}` | Cookie + admin | Obtiene un usuario del estudio por ID |
| GET | `/api/v1/usuarios/roles` | Cookie + admin | Lista los roles del estudio |
| POST | `/api/v1/usuarios/roles` | Cookie + admin | Crea un rol propio del estudio |
| GET | `/api/v1/usuarios/responsables` | Cookie | Personal activo del estudio para asignar plazos |
| GET | `/api/v1/clientes/` | Cookie | Lista o busca clientes con sus contadores de expedientes |
| POST | `/api/v1/clientes/` | Cookie + admin/abogado | Registra un cliente (basta el nombre) |
| GET | `/api/v1/clientes/{id}` | Cookie | Obtiene la ficha de un cliente |
| PATCH | `/api/v1/clientes/{id}` | Cookie + admin/abogado | Actualiza los datos de un cliente |
| GET | `/api/v1/expedientes/` | Cookie | Lista expedientes con plazos pendientes y próximo vencimiento |
| POST | `/api/v1/expedientes/` | Cookie + admin/abogado | Registra un expediente |
| GET | `/api/v1/expedientes/{id}` | Cookie | Obtiene un expediente del estudio |
| PATCH | `/api/v1/expedientes/{id}` | Cookie + admin/abogado | Actualiza o archiva un expediente |
| POST | `/api/v1/expedientes/importar` | Cookie + admin/abogado | Importa expedientes desde un CSV (multipart) |
| GET | `/api/v1/plazos/` | Cookie | Lista plazos con `dias_restantes` y `prioridad` |
| POST | `/api/v1/plazos/` | Cookie + admin/abogado | Registra un plazo fatal |
| PATCH | `/api/v1/plazos/{id}` | Cookie + admin/abogado | Actualiza, marca cumplido o reabre un plazo |
| DELETE | `/api/v1/plazos/{id}` | Cookie + admin/abogado | Elimina un plazo |
| GET | `/api/v1/actuaciones/` | Cookie | Lista el historial con filtros por expediente, tipo y fecha |
| POST | `/api/v1/actuaciones/` | Cookie + admin/abogado | Registra una actuación |
| PATCH | `/api/v1/actuaciones/{id}` | Cookie + admin/abogado | Edita una actuación |
| DELETE | `/api/v1/actuaciones/{id}` | Cookie + admin/abogado | Elimina una actuación |
| GET | `/api/v1/honorarios/` | Cookie | Lista cuentas por cobrar con saldo, estado y comprobante |
| GET | `/api/v1/honorarios/resumen` | Cookie | Totales de cartera (facturado, cobrado, por cobrar, vencido) |
| GET | `/api/v1/honorarios/reportes/ingresos` | Cookie | Reporte de ingresos por periodo y método de pago |
| POST | `/api/v1/honorarios/` | Cookie + admin/abogado | Registra una cuenta por cobrar |
| GET | `/api/v1/honorarios/{id}` | Cookie | Obtiene una cuenta por cobrar |
| PATCH | `/api/v1/honorarios/{id}` | Cookie + admin/abogado | Actualiza monto, vencimiento, comprobante o notas |
| DELETE | `/api/v1/honorarios/{id}` | Cookie + admin/abogado | Elimina una cuenta sin pagos |
| GET | `/api/v1/honorarios/{id}/pagos` | Cookie | Lista los pagos de una cuenta |
| POST | `/api/v1/honorarios/{id}/pagos` | Cookie + admin/abogado | Registra un pago parcial o total |
| DELETE | `/api/v1/honorarios/{id}/pagos/{pago_id}` | Cookie + admin/abogado | Elimina un pago mal registrado |
| GET | `/api/v1/notificaciones/` | Cookie | Lista el buzón SINOE/CEJ con estado y conversiones |
| GET | `/api/v1/notificaciones/resumen` | Cookie | Totales de pendientes, procesadas, archivadas y con PDF |
| POST | `/api/v1/notificaciones/` | Cookie + admin/abogado | Registra una notificación (multipart: PDF y/o texto) |
| GET | `/api/v1/notificaciones/{id}` | Cookie | Obtiene una notificación del buzón |
| GET | `/api/v1/notificaciones/{id}/archivo` | Cookie | Ver o descargar el PDF adjunto |
| PATCH | `/api/v1/notificaciones/{id}` | Cookie + admin/abogado | Edita título, texto, expediente o la archiva |
| DELETE | `/api/v1/notificaciones/{id}` | Cookie + admin/abogado | Elimina una notificación sin conversiones |
| POST | `/api/v1/notificaciones/{id}/convertir` | Cookie + admin/abogado | Crea actuación y/o plazo y deja los vínculos |
| GET | `/api/v1/plantillas/` | Cookie | Lista las plantillas activas (o todas con `incluir_inactivas`) |
| GET | `/api/v1/plantillas/variables` | Cookie | Variables disponibles para las plantillas |
| POST | `/api/v1/plantillas/` | Cookie + admin/abogado | Crea una plantilla de escrito |
| GET | `/api/v1/plantillas/{id}` | Cookie | Obtiene una plantilla del estudio |
| PATCH | `/api/v1/plantillas/{id}` | Cookie + admin/abogado | Edita o activa/desactiva una plantilla |
| DELETE | `/api/v1/plantillas/{id}` | Cookie + admin/abogado | Elimina una plantilla |
| POST | `/api/v1/plantillas/{id}/generar` | Cookie | Genera el escrito con los datos de un expediente |
| GET | `/api/v1/busqueda/` | Cookie | Busca expedientes y clientes por código, nombre o DNI/RUC |
| GET | `/api/v1/exportar/expedientes` | Cookie | Exporta expedientes a XLSX o PDF (`formato`) |
| GET | `/api/v1/exportar/clientes` | Cookie | Exporta clientes a XLSX o PDF |
| GET | `/api/v1/exportar/plazos` | Cookie | Exporta plazos a XLSX o PDF |
| GET | `/api/v1/exportar/honorarios` | Cookie | Exporta la cartera a XLSX o PDF |
| GET | `/api/v1/recordatorios/` | Cookie | Lista los recordatorios del usuario autenticado |
| GET | `/api/v1/recordatorios/no-leidas` | Cookie | Cuenta los recordatorios no leídos |
| PATCH | `/api/v1/recordatorios/{id}/leer` | Cookie | Marca un recordatorio como leído |
| POST | `/api/v1/recordatorios/leer-todas` | Cookie | Marca todos los recordatorios como leídos |
| POST | `/api/v1/recordatorios/generar` | Cookie + admin | Genera los resúmenes del estudio (prueba manual) |
| POST | `/api/v1/recordatorios/ejecutar` | `X-Cron-Token` | Genera los resúmenes de todos los estudios (cron) |
| GET | `/api/v1/auditoria/` | Cookie + admin | Bitácora del estudio con filtros y paginación |
| GET | `/api/v1/suscripcion/` | Cookie | Plan, estado, vigencia y uso del estudio |
| GET | `/api/v1/suscripcion/planes` | Cookie | Catálogo de planes disponibles |
| GET | `/api/v1/suscripcion/pagos` | Cookie + admin | Historial de pagos del estudio |
| GET | `/api/v1/plataforma/estudios` | Cookie + operador | Estudios con plan, estado y uso |
| PATCH | `/api/v1/plataforma/estudios/{id}/suscripcion` | Cookie + operador | Cambia plan, estado o fechas |
| POST | `/api/v1/plataforma/estudios/{id}/pagos` | Cookie + operador | Registra un pago y extiende el periodo |
| GET | `/api/v1/plataforma/estudios/{id}/pagos` | Cookie + operador | Historial de pagos de un estudio |
| GET | `/api/v1/plataforma/planes` | Cookie + operador | Catálogo completo de planes |
| POST | `/api/v1/plataforma/planes` | Cookie + operador | Crea un plan |
| PATCH | `/api/v1/plataforma/planes/{id}` | Cookie + operador | Edita un plan |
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
routers/usuarios.py     # CRUD de usuarios y roles (admin) + responsables
routers/clientes.py     # Clientes del estudio (alta rápida y dedupe por nombre)
routers/expedientes.py  # Expedientes del estudio y su próximo vencimiento
routers/plazos.py       # Plazos fatales, prioridad y cumplimiento
routers/actuaciones.py  # Historial cronológico por expediente
routers/honorarios.py   # Cuentas por cobrar, pagos y reporte de ingresos
routers/notificaciones.py # Buzón SINOE/CEJ y conversión a actuación/plazo
routers/recordatorios.py # Resúmenes in-app y disparo del cron
routers/auditoria.py    # Consulta de la bitácora (admin)
services/auditoria.py   # Registro best-effort de movimientos
services/archivos.py    # Guarda y elimina PDFs locales (buzón)
services/clientes.py    # Normalización de nombres y alta/obtención de clientes
services/recordatorios.py # Cálculo de ventanas y generación de resúmenes
services/security.py    # bcrypt, JWT, cookie y require_role
database/database.py    # Pool de asyncpg y dependencia get_db
```

## Plazos fatales

`GET /api/v1/plazos/` calcula en cada respuesta:

- `dias_restantes`: días desde hoy hasta `fecha_vencimiento` (negativo si venció).
- `prioridad`: `vencido` (< 0), `critico` (0–2 días), `proximo` (3–7), `normal` (> 7) o `cumplido`.

Parámetros útiles: `estado=pendiente|cumplido`, `vencidos=true`, `expediente_id`, `desde` y `hasta` (fechas ISO).

Reglas de negocio:

- Un plazo solo puede apuntar a un expediente del mismo estudio (FK compuesta).
- No se registran plazos en expedientes archivados.
- El responsable, si se indica, debe ser un usuario activo del mismo estudio.
- Archivar un expediente conserva sus plazos e historial.

## Actuaciones

`GET /api/v1/actuaciones/` devuelve el historial cronológico del estudio y acepta:

- `expediente_id`: limita el historial a un expediente (lo usa la página de detalle).
- `tipo`: `demanda`, `contestacion`, `escrito`, `resolucion`, `audiencia`, `notificacion` u `otro`.
- `desde` / `hasta`: rango de fechas ISO.
- `q`: búsqueda textual en la descripción.
- `limit`: máximo de actuaciones a devolver (1–200); sin límite, devuelve todo el historial.

Reglas de negocio:

- Cada actuación pertenece a un expediente del mismo estudio (FK compuesta).
- El responsable, si se indica, debe ser un usuario activo del mismo estudio.
- Se permite registrar actuaciones en expedientes archivados para completar el historial; los plazos nuevos sí se bloquean en expedientes archivados.

## Honorarios y pagos

Cada **honorario** es una cuenta por cobrar de un cliente y, opcionalmente, de
un expediente. El `estado` no se almacena: se calcula en cada consulta.

- `pagado`: los pagos cubren el `monto_total`.
- `vencido`: no está pagado por completo y pasó `fecha_vencimiento`.
- `parcial`: tiene al menos un pago y aún no vence.
- `pendiente`: no tiene pagos y aún no vence.

Reglas de negocio:

- Si se indica un expediente, el cliente se deriva de él; si también se envía
  `cliente_id`, ambos deben coincidir.
- Un pago no puede superar el saldo pendiente y se registra en una transacción
  con bloqueo del honorario para evitar sobrepagos concurrentes.
- No se puede reducir el monto total por debajo de lo ya pagado.
- Un honorario con pagos no se puede eliminar: primero se eliminan los pagos.
- Los comprobantes son opcionales y se guardan como tipo + número, tanto en el
  honorario como en cada pago. No se integra SUNAT todavía.
- `asistente` consulta la cartera y los reportes; solo `administrador` y
  `abogado` crean, editan, cobran o eliminan.

Filtros de `GET /honorarios/`: `estado`, `cliente_id`, `expediente_id`,
`desde`/`hasta` (fecha de vencimiento) y `q` (concepto, cliente, expediente o
comprobante).

`GET /honorarios/reportes/ingresos` acepta `desde`, `hasta` y
`agrupacion=mes|dia`. Devuelve el cobrado en el periodo, el desglose por periodo
y por método, y el estado actual de la cartera (facturado, por cobrar y vencido).

## Buzón SINOE/CEJ

El Poder Judicial no expone una API para SINOE/CEJ, así que el flujo es manual
pero trazable:

- Cada **notificación** se asocia a un expediente y se registra con un PDF
  (máximo 15 MB, se valida la firma `%PDF-`) o con texto pegado. Al menos uno
  de los dos es obligatorio.
- Los PDFs se guardan fuera de la base de datos, en `UPLOADS_DIR`
  (`uploads/` por defecto) bajo `sinoe/{estudio_id}/`. La descarga pasa por la
  API y valida el estudio: no se sirve el directorio como estático.
- El estado no se almacena: es `archivada` si se archivó manualmente,
  `procesada` si ya generó una actuación o un plazo y `pendiente` en caso
  contrario. Convertir una notificación la desarchiva.
- `POST /notificaciones/{id}/convertir` acepta `crear_actuacion` y/o
  `crear_plazo`. La fecha y la descripción se heredan de la notificación, pero
  el cliente puede ajustarlas. La conversión se hace en una transacción con
  bloqueo para evitar duplicados.
- El plazo exige fecha de vencimiento y no se permite en expedientes
  archivados. La actuación sí se permite en archivados, igual que el endpoint
  de actuaciones.
- Una notificación convertida no se puede borrar ni cambiar de expediente hasta
  que se eliminen la actuación/plazo vinculados. Así se conserva la
  trazabilidad del documento.
- Filtros de `GET /notificaciones/`: `estado`, `expediente_id`,
  `desde`/`hasta` (fecha de notificación), `q` y `limit`.

## Productividad

- **Búsqueda global**: `GET /busqueda/?q=` busca en expedientes (código,
  materia, juzgado, cliente y documento) y clientes (nombre, DNI/RUC, teléfono
  y correo). Devuelve hasta 8 resultados por grupo; con menos de 2 caracteres
  responde vacío. La UI la expone en el buscador del sidebar (`Ctrl/Cmd + K`).
- **Exportaciones**: `GET /exportar/{expedientes|clientes|plazos|honorarios}`
  con `formato=xlsx|pdf` y los mismos filtros del listado (`q`, `estado`,
  `cliente_id`, `expediente_id`, fechas). Se generan en memoria con `openpyxl`
  y `fpdf2`; nunca se escriben archivos en disco.
- **Importación CSV de expedientes**: `POST /expedientes/importar` acepta
  `codigo`, `cliente`, `materia` (obligatorias) y `documento`,
  `tipo_documento`, `juzgado`, `estado` (opcionales). Reutiliza clientes por
  documento o nombre normalizado, informa fila por fila los errores y limita a
  1 000 filas / 2 MB. La plantilla se descarga desde la UI.
- **Plantillas de escritos**: CRUD por estudio y `POST /plantillas/{id}/generar`
  con `expediente_id` opcional. Sustituye `{{cliente}}`,
  `{{cliente_documento}}`, `{{expediente}}`, `{{materia}}`, `{{juzgado}}`,
  `{{estudio}}`, `{{usuario}}` y `{{fecha}}`; las variables desconocidas se
  dejan intactas para que el abogado las complete.

## Planes, trial y cobro

Cada estudio nace con una suscripción `trial` al plan `trial` (14 días por
defecto, configurable con `TRIAL_DIAS`). El estado **efectivo** se calcula en la
API comparando `trial_fin` o `periodo_fin` con la fecha actual; no depende de un
cron. Los estados `vencida`, `suspendida` y `cancelada` bloquean las escrituras
de los routers de datos con `402 Payment Required`; las lecturas y exportaciones
siguen disponibles para que el estudio consulte su información.

Límites aplicados:

- **Usuarios activos**: `POST /usuarios/` y la reactivación de un usuario
  (`PATCH /usuarios/{id}` con `is_active=true`) fallan con `409` al alcanzar el
  límite. Desactivar un usuario libera una plaza.
- **Expedientes activos**: `POST /expedientes/` falla con `409`. La importación
  CSV crea hasta el cupo disponible y reporta el resto como omitidas. Archivar
  un expediente libera un cupo.
- **Almacenamiento**: `POST /notificaciones/` rechaza el PDF con `413` si supera
  el espacio del plan.

El **operador de plataforma** se define con `PLATFORM_ADMIN_USERNAMES` y gestiona
el catálogo y los cobros desde `/admin/plataforma` (o Swagger). El pago es
manual: registra monto, meses, método y referencia, activa la suscripción y
extiende el periodo desde el fin vigente (o desde hoy si venció). La pasarela
real (Culqi/Niubiz/MercadoPago) queda pendiente; el modelo ya separa pago,
periodo y estado para conectarla después.

## Recordatorios

El resumen de plazos es **in-app**: se guarda en `notificacion` y cada usuario lo
consulta desde la campanita del panel lateral (`GET /recordatorios/`).

- **Diario**: plazos pendientes vencidos o que vencen en los próximos 7 días.
- **Semanal**: plazos pendientes vencidos o que vencen en los próximos 30 días.

Los destinatarios son los **responsables** con plazos dentro de la ventana y los
**administradores activos** del estudio (estos reciben el resumen de todo el
estudio). La ejecución es idempotente por `(usuario, tipo, fecha_referencia)`:
si el cron corre dos veces el mismo día o la misma semana, no duplica el
resumen.

### Cron externo

Configura `CRON_SECRET` en `.env` y programa el endpoint con un cron del
servidor:

```bash
# Resumen diario (todos los estudios) a las 07:00
0 7 * * * curl -fsS -X POST \
  -H "X-Cron-Token: $CRON_SECRET" \
  "http://localhost:8000/api/v1/recordatorios/ejecutar?tipo=diario"

# Resumen semanal (lunes) a las 07:00
0 7 * * 1 curl -fsS -X POST \
  -H "X-Cron-Token: $CRON_SECRET" \
  "http://localhost:8000/api/v1/recordatorios/ejecutar?tipo=semanal"
```

Sin `CRON_SECRET` el endpoint responde `503`; con un token distinto, `401`. Un
administrador puede forzar la generación de su estudio (útil para probar):

```bash
curl -X POST "http://localhost:8000/api/v1/recordatorios/generar?tipo=diario" \
  --cookie "access_token=<jwt>"
```

El parámetro opcional `fecha=YYYY-MM-DD` permite generar un periodo concreto.

## Auditoría

Cada acción de escritura sobre usuarios, roles, clientes, expedientes, plazos,
actuaciones, honorarios, pagos, notificaciones del buzón, plantillas de escritos
y la generación manual de recordatorios registra una fila en `auditoria` con el
`estudio_id` del actor, su `username` (snapshot), la acción, la entidad afectada
y un detalle legible. La importación CSV audita cada expediente creado y deja un
resumen del lote. La conversión de una notificación audita también la actuación
y el plazo creados. También se auditan los inicios de sesión y los intentos
fallidos de usuarios existentes.

- `GET /api/v1/auditoria/` es **solo para administradores** y filtra por
  `accion`, `entidad`, `user_id`, `desde`, `hasta` y `q`.
- `limit` (1–200) y `offset` permiten paginar; ordena de más reciente a más antiguo.
- La bitácora es inmutable desde la API: no existen endpoints de edición ni borrado.
- El registro es best-effort: si fallara la inserción de auditoría, la operación
  principal no se revierte, pero el error queda en el log del servidor.
- No se registran contraseñas ni el cuerpo completo de las peticiones.

## Tests

No hay suite automatizada de tests en el repositorio. Para verificar cambios:

```bash
cd backend
uv run python -c "import main"
```

Y prueba los endpoints manualmente con Swagger o los ejemplos de `curl`.
