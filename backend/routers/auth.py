import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.security import (
    clear_auth_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    set_auth_cookie,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Auth & Cuentas"])


# --- Schemas ---
class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str
    password: str


class CuentaCreate(BaseModel):
    nro_cuenta: str
    tipo_cuenta_id: int
    usuario_id: int


# --- REGISTRO DE CUENTA DE USUARIO ---
@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Crear cuenta de usuario"
)
async def register(data: UserCreate, response: Response, db: asyncpg.Connection = Depends(get_db)):
    # 1. El username debe ser único
    existing_user = await db.fetchval('SELECT id FROM "user" WHERE username = $1', data.username)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre de usuario ya está registrado",
        )

    # 2. Obtener ID del rol por defecto ('usuario')
    role_id = await db.fetchval("SELECT id FROM rol WHERE name = $1", "usuario")
    if role_id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No existe el rol por defecto 'usuario'. Ejecuta el seed inicial.",
        )

    # 3. Insertar el usuario con la contraseña hasheada
    insert_query = """
        INSERT INTO "user" (username, nombres, apellidos, password, role_id)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING id, username, nombres, apellidos, is_active
    """
    row = await db.fetchrow(
        insert_query,
        data.username,
        data.nombres,
        data.apellidos,
        hash_password(data.password),
        role_id,
    )
    user_data = dict(row)
    role_name = "usuario"

    # 4. Generar token y asignar cookie
    token = create_access_token({
        "sub": str(user_data["id"]),
        "username": user_data["username"],
        "role": role_name,
    })
    set_auth_cookie(response, token)

    return {
        "message": "Cuenta creada exitosamente",
        "user": {
            "id": user_data["id"],
            "username": user_data["username"],
            "nombres": user_data["nombres"],
            "apellidos": user_data["apellidos"],
            "role": role_name,
        }
    }


# --- LOGIN ---
@router.post("/login", summary="Iniciar sesión (JWT en cookie)")
async def login(
    data: LoginRequest, response: Response, db: asyncpg.Connection = Depends(get_db)
):
    # Consulta uniendo la tabla "user" y "rol" para traer el nombre del rol directamente
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.password, u.is_active, r.name as role_name
        FROM "user" u
        JOIN rol r ON u.role_id = r.id
        WHERE u.username = $1
    """
    row = await db.fetchrow(query, data.username)

    if not row or not verify_password(data.password, row["password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
        )

    if not row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cuenta desactivada"
        )

    token = create_access_token({
        "sub": str(row["id"]),
        "username": row["username"],
        "role": row["role_name"]
    })
    set_auth_cookie(response, token)

    return {
        "message": "Login exitoso",
        "user": {
            "id": row["id"],
            "username": row["username"],
            "nombres": row["nombres"],
            "apellidos": row["apellidos"],
            "role": row["role_name"],
        }
    }


# --- LOGOUT ---
@router.post("/logout", summary="Cerrar sesión (borra la cookie)")
async def logout(response: Response):
    clear_auth_cookie(response)
    return {"message": "Sesión cerrada"}


# --- USUARIO ACTUAL ---
@router.get("/me", summary="Usuario autenticado desde la cookie")
async def me(current_user: dict = Depends(get_current_user)):
    return current_user