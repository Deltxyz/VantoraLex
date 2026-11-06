import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from database.database import get_db
from services.security import hash_password, require_role

router = APIRouter(prefix="/usuarios", tags=["Usuarios"])


# --- Schemas ---
class RoleResponse(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class UsuarioResponse(BaseModel):
    id: int
    username: str
    nombres: str = ""
    apellidos: str = ""
    role_id: int
    role: str | None = None
    is_active: bool = True

    model_config = ConfigDict(from_attributes=True)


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


#### ENDPOINTS ####
@router.get("/roles", response_model=list[RoleResponse], summary="Listar roles disponibles")
async def listar_roles(
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db)
):
    rows = await db.fetch("SELECT id, name FROM rol ORDER BY id")
    return [dict(r) for r in rows]


@router.get("/", response_model=list[UsuarioResponse], summary="Listar usuarios (administrador)")
async def listar_usuarios(
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db)
):
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id, r.name as role, u.is_active
        FROM "user" u
        JOIN rol r ON u.role_id = r.id
        ORDER BY u.id
    """
    rows = await db.fetch(query)
    return [dict(r) for r in rows]


@router.post("/", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED,
             summary="Crear usuario y asignarle rol (administrador)")
async def crear_usuario(
    data: UsuarioCreate,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db)
):
    """El administrador crea usuarios con el rol que él elija."""

    # 1. Verificar si el username ya existe
    existing = await db.fetchval('SELECT id FROM "user" WHERE username = $1', data.username)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="El nombre de usuario ya está registrado")

    # 2. Verificar que el rol exista
    role_name = await db.fetchval("SELECT name FROM rol WHERE id = $1", data.role_id)
    if not role_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Rol inválido")

    # 3. Insertar usuario y retornar sus datos con el rol unido
    insert_query = """
        INSERT INTO "user" (username, nombres, apellidos, password, role_id)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING id, username, nombres, apellidos, role_id, is_active
    """
    row = await db.fetchrow(
        insert_query,
        data.username,
        data.nombres,
        data.apellidos,
        hash_password(data.password),
        data.role_id
    )

    user_dict = dict(row)
    user_dict["role"] = role_name
    return user_dict


@router.patch("/{usuario_id}", response_model=UsuarioResponse,
              summary="Cambiar rol o activación de un usuario (administrador)")
async def actualizar_usuario(
    usuario_id: int,
    data: UsuarioUpdate,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db)
):
    # 1. Obtener usuario actual y su rol
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id, u.is_active, r.name as role
        FROM "user" u
        JOIN rol r ON u.role_id = r.id
        WHERE u.id = $1
    """
    user_row = await db.fetchrow(query, usuario_id)
    if not user_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    # Preparar valores actuales para actualizar condicionalmente
    nombres = data.nombres if data.nombres is not None else user_row["nombres"]
    apellidos = data.apellidos if data.apellidos is not None else user_row["apellidos"]
    role_id = data.role_id if data.role_id is not None else user_row["role_id"]
    is_active = data.is_active if data.is_active is not None else user_row["is_active"]

    # Validar cambio de rol si viene en el payload
    role_name = user_row["role"]
    if data.role_id is not None and data.role_id != user_row["role_id"]:
        role_name = await db.fetchval("SELECT name FROM rol WHERE id = $1", data.role_id)
        if not role_name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Rol inválido")

    # Validar autorestringido de desactivación
    print(current_user)
    if data.is_active is False and usuario_id == int(current_user["id"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="No puedes desactivar tu propia cuenta")

    # Ejecutar actualización en BD
    update_query = """
        UPDATE "user"
        SET nombres = $1, apellidos = $2, role_id = $3, is_active = $4
        WHERE id = $5
        RETURNING id, username, nombres, apellidos, role_id, is_active
    """
    updated_row = await db.fetchrow(update_query, nombres, apellidos, role_id, is_active, usuario_id)

    result = dict(updated_row)
    result["role"] = role_name
    return result


@router.get("/{usuario_id}", response_model=UsuarioResponse, summary="Obtener usuario por ID")
async def get_usuario_by_id(
    usuario_id: int,
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db)
):
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id, r.name as role, u.is_active
        FROM "user" u
        JOIN rol r ON u.role_id = r.id
        WHERE u.id = $1
    """
    row = await db.fetchrow(query, usuario_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
        
    return dict(row)