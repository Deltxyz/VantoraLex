import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.security import get_current_user, hash_password, require_role
from services.suscripciones import verificar_limite_usuarios

router = APIRouter(prefix="/usuarios", tags=["Usuarios"])


# --- Schemas ---
class RoleResponse(BaseModel):
    id: int
    name: str
    is_active: bool = True


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50)


class UsuarioResponse(BaseModel):
    id: int
    username: str
    nombres: str = ""
    apellidos: str = ""
    role_id: int
    role: str | None = None
    is_active: bool = True
    estudio_id: int


class UsuarioCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=128)
    role_id: int


class UsuarioUpdate(BaseModel):
    nombres: str | None = Field(default=None, min_length=1, max_length=100)
    apellidos: str | None = Field(default=None, min_length=1, max_length=100)
    role_id: int | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


class ResponsableResponse(BaseModel):
    id: int
    nombres: str
    apellidos: str
    role: str


#### ENDPOINTS ####
# Las rutas estáticas (/roles, /responsables) deben declararse antes de
# /{usuario_id}; de lo contrario FastAPI intenta convertir el texto a int
# y responde 422.
@router.get(
    "/responsables",
    response_model=list[ResponsableResponse],
    summary="Usuarios activos del estudio para asignar plazos",
)
async def listar_responsables(
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    """Cualquier usuario autenticado puede ver el personal activo de su estudio.

    Se devuelve solo lo necesario para elegir un responsable; no expone
    contraseñas ni datos de otros estudios.
    """
    rows = await db.fetch(
        """
        SELECT u.id, u.nombres, u.apellidos, r.name AS role
        FROM "user" u
        JOIN rol r ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        WHERE u.estudio_id = $1 AND u.is_active
        ORDER BY u.nombres, u.apellidos, u.username
        """,
        current_user["estudio_id"],
    )
    return [dict(r) for r in rows]


@router.get(
    "/roles",
    response_model=list[RoleResponse],
    summary="Listar los roles del estudio",
)
async def listar_roles(
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    rows = await db.fetch(
        """
        SELECT id, name, is_active
        FROM rol
        WHERE estudio_id = $1
        ORDER BY id
        """,
        current_user["estudio_id"],
    )
    return [dict(r) for r in rows]


@router.post(
    "/roles",
    response_model=RoleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un rol propio del estudio",
)
async def crear_rol(
    data: RoleCreate,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    name = data.name.strip().lower()
    if len(name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre del rol debe tener al menos 2 caracteres",
        )

    try:
        row = await db.fetchrow(
            """
            INSERT INTO rol (estudio_id, name)
            VALUES ($1, $2)
            RETURNING id, name, is_active
            """,
            current_user["estudio_id"],
            name,
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un rol con ese nombre en el estudio",
        )

    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "rol",
        row["id"],
        f"Rol creado: {name}",
    )
    return dict(row)


@router.get(
    "/",
    response_model=list[UsuarioResponse],
    summary="Listar usuarios del estudio (administrador)",
)
async def listar_usuarios(
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id,
               r.name AS role, u.is_active, u.estudio_id
        FROM "user" u
        JOIN rol r ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        WHERE u.estudio_id = $1
        ORDER BY u.id
    """
    rows = await db.fetch(query, current_user["estudio_id"])
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear usuario y asignarle un rol del estudio (administrador)",
)
async def crear_usuario(
    data: UsuarioCreate,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    """El administrador crea usuarios solo dentro de su propio estudio."""

    estudio_id = current_user["estudio_id"]

    await verificar_limite_usuarios(db, estudio_id)

    role_name = await db.fetchval(
        "SELECT name FROM rol WHERE id = $1 AND estudio_id = $2",
        data.role_id,
        estudio_id,
    )
    if not role_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rol inválido para este estudio",
        )

    try:
        row = await db.fetchrow(
            """
            INSERT INTO "user"
                (estudio_id, username, nombres, apellidos, password, role_id)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id, username, nombres, apellidos, role_id, is_active, estudio_id
            """,
            estudio_id,
            data.username,
            data.nombres,
            data.apellidos,
            hash_password(data.password),
            data.role_id,
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre de usuario ya está registrado",
        )

    if row is None:
        raise ValueError("No se pudo registrar el usuario")

    user = dict(row)
    user["role"] = role_name

    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "usuario",
        user["id"],
        f"Usuario creado: {user['username']} ({role_name})",
    )
    return user


@router.patch(
    "/{usuario_id}",
    response_model=UsuarioResponse,
    summary="Editar datos, rol, estado o contraseña de un usuario (administrador)",
)
async def actualizar_usuario(
    usuario_id: int,
    data: UsuarioUpdate,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]

    user_row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id,
               u.is_active, r.name AS role
        FROM "user" u
        JOIN rol r ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        WHERE u.id = $1 AND u.estudio_id = $2
        """,
        usuario_id,
        estudio_id,
    )
    if not user_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )

    nombres = data.nombres if data.nombres is not None else user_row["nombres"]
    apellidos = (
        data.apellidos if data.apellidos is not None else user_row["apellidos"]
    )
    role_id = data.role_id if data.role_id is not None else user_row["role_id"]
    is_active = (
        data.is_active if data.is_active is not None else user_row["is_active"]
    )

    role_name = user_row["role"]
    if data.role_id is not None and data.role_id != user_row["role_id"]:
        role_name = await db.fetchval(
            "SELECT name FROM rol WHERE id = $1 AND estudio_id = $2",
            data.role_id,
            estudio_id,
        )
        if not role_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Rol inválido para este estudio",
            )

    es_mi_cuenta = usuario_id == int(current_user["id"])
    if es_mi_cuenta and data.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes desactivar tu propia cuenta",
        )
    if es_mi_cuenta and str(role_name).lower() != "administrador":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes quitarte el rol administrador",
        )

    # Reactivar una cuenta consume una plaza del plan.
    if data.is_active is True and not user_row["is_active"]:
        await verificar_limite_usuarios(db, estudio_id)

    password_hash = hash_password(data.password) if data.password else None

    updated_row = await db.fetchrow(
        """
        UPDATE "user"
        SET nombres = $1,
            apellidos = $2,
            role_id = $3,
            is_active = $4,
            password = COALESCE($5, password)
        WHERE id = $6 AND estudio_id = $7
        RETURNING id, username, nombres, apellidos, role_id, is_active, estudio_id
        """,
        nombres,
        apellidos,
        role_id,
        is_active,
        password_hash,
        usuario_id,
        estudio_id,
    )

    cambios: list[str] = []
    if data.nombres is not None and data.nombres != user_row["nombres"]:
        cambios.append("nombres")
    if data.apellidos is not None and data.apellidos != user_row["apellidos"]:
        cambios.append("apellidos")
    if data.role_id is not None and data.role_id != user_row["role_id"]:
        cambios.append(f"rol={role_name}")
    if data.is_active is not None and data.is_active != user_row["is_active"]:
        cambios.append("estado=" + ("activo" if is_active else "inactivo"))
    if data.password:
        cambios.append("contraseña")

    detalle = (
        "Campos actualizados: " + ", ".join(cambios)
        if cambios
        else "Sin cambios"
    )
    await registrar_auditoria(
        db, current_user, "actualizar", "usuario", usuario_id, detalle
    )

    result = dict(updated_row)
    result["role"] = role_name
    return result


@router.get(
    "/{usuario_id}",
    response_model=UsuarioResponse,
    summary="Obtener un usuario del estudio por ID",
)
async def get_usuario_by_id(
    usuario_id: int,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id,
               r.name AS role, u.is_active, u.estudio_id
        FROM "user" u
        JOIN rol r ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        WHERE u.id = $1 AND u.estudio_id = $2
    """
    row = await db.fetchrow(query, usuario_id, current_user["estudio_id"])
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )

    return dict(row)
