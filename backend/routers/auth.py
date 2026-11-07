import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.security import (
    clear_auth_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    set_auth_cookie,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Auth & Cuentas"])

# Roles que recibe cada estudio nuevo. El administrador puede crear más.
ROLES_POR_DEFECTO = ("administrador", "abogado", "asistente")


# --- Schemas ---
class RegisterRequest(BaseModel):
    nombre_estudio: str = Field(min_length=2, max_length=150)
    username: str = Field(min_length=3, max_length=50)
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthUserResponse(BaseModel):
    id: int
    username: str
    nombres: str
    apellidos: str
    role_id: int
    role: str
    is_active: bool
    estudio_id: int
    estudio_nombre: str


# --- REGISTRO DE ESTUDIO + ADMINISTRADOR ---
@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un estudio y su administrador",
)
async def register(
    data: RegisterRequest,
    response: Response,
    db: asyncpg.Connection = Depends(get_db),
):
    """Crea un estudio nuevo, sus roles por defecto y el usuario administrador.

    El username es único a nivel global (el login solo pide username), así que
    no puede repetirse entre estudios.
    """
    nombre_estudio = data.nombre_estudio.strip()
    if len(nombre_estudio) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre del estudio no puede estar vacío",
        )

    existing_user = await db.fetchval(
        'SELECT id FROM "user" WHERE username = $1', data.username
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre de usuario ya está registrado",
        )

    try:
        async with db.transaction():
            estudio_id = await db.fetchval(
                "INSERT INTO estudio (nombre) VALUES ($1) RETURNING id",
                nombre_estudio,
            )

            role_ids: dict[str, int] = {}
            for role_name in ROLES_POR_DEFECTO:
                role_ids[role_name] = await db.fetchval(
                    "INSERT INTO rol (estudio_id, name) VALUES ($1, $2) RETURNING id",
                    estudio_id,
                    role_name,
                )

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
                role_ids["administrador"],
            )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre de usuario ya está registrado",
        )

    user = dict(row)
    token = create_access_token(
        {
            "sub": str(user["id"]),
            "username": user["username"],
            "role": "administrador",
            "estudio_id": estudio_id,
        }
    )
    set_auth_cookie(response, token)

    await registrar_auditoria(
        db,
        {
            "estudio_id": estudio_id,
            "id": user["id"],
            "username": user["username"],
        },
        "crear",
        "estudio",
        estudio_id,
        f"Estudio creado: {nombre_estudio}",
    )

    return {
        "message": "Estudio creado exitosamente",
        "estudio": {"id": estudio_id, "nombre": nombre_estudio},
        "user": {
            "id": user["id"],
            "username": user["username"],
            "nombres": user["nombres"],
            "apellidos": user["apellidos"],
            "role_id": user["role_id"],
            "role": "administrador",
            "is_active": user["is_active"],
            "estudio_id": estudio_id,
            "estudio_nombre": nombre_estudio,
        },
    }


# --- LOGIN ---
@router.post("/login", summary="Iniciar sesión (JWT en cookie)")
async def login(
    data: LoginRequest,
    response: Response,
    db: asyncpg.Connection = Depends(get_db),
):
    query = """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.password,
               u.is_active, u.role_id, u.estudio_id,
               r.name AS role_name,
               e.nombre AS estudio_nombre,
               e.is_active AS estudio_activo
        FROM "user" u
        JOIN rol r ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        JOIN estudio e ON e.id = u.estudio_id
        WHERE u.username = $1
    """
    row = await db.fetchrow(query, data.username)

    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
        )

    actor = {
        "estudio_id": row["estudio_id"],
        "id": row["id"],
        "username": row["username"],
    }

    if not verify_password(data.password, row["password"]):
        await registrar_auditoria(
            db, actor, "login_fallido", "sesion", row["id"], "Contraseña incorrecta"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
        )

    if not row["is_active"]:
        await registrar_auditoria(
            db, actor, "login_fallido", "sesion", row["id"], "Cuenta desactivada"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cuenta desactivada"
        )

    if not row["estudio_activo"]:
        await registrar_auditoria(
            db, actor, "login_fallido", "sesion", row["id"], "Estudio desactivado"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Estudio desactivado"
        )

    await registrar_auditoria(
        db, actor, "login", "sesion", row["id"], "Inicio de sesión"
    )

    token = create_access_token(
        {
            "sub": str(row["id"]),
            "username": row["username"],
            "role": row["role_name"],
            "estudio_id": row["estudio_id"],
        }
    )
    set_auth_cookie(response, token)

    return {
        "message": "Login exitoso",
        "estudio": {
            "id": row["estudio_id"],
            "nombre": row["estudio_nombre"],
        },
        "user": {
            "id": row["id"],
            "username": row["username"],
            "nombres": row["nombres"],
            "apellidos": row["apellidos"],
            "role_id": row["role_id"],
            "role": row["role_name"],
            "is_active": row["is_active"],
            "estudio_id": row["estudio_id"],
            "estudio_nombre": row["estudio_nombre"],
        },
    }


# --- LOGOUT ---
@router.post("/logout", summary="Cerrar sesión (borra la cookie)")
async def logout(response: Response):
    clear_auth_cookie(response)
    return {"message": "Sesión cerrada"}


# --- USUARIO ACTUAL ---
@router.get(
    "/me",
    response_model=AuthUserResponse,
    summary="Usuario autenticado desde la cookie",
)
async def me(current_user: dict = Depends(get_current_user)):
    return current_user
