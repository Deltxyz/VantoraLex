# services/security.py
from datetime import datetime, timedelta, timezone

import asyncpg
import bcrypt
import jwt
from decouple import config
from fastapi import Depends, HTTPException, Request, Response, status

from database.database import get_db


SECRET_KEY = config("SECRET_KEY")
ALGORITHM = config("ALGORITHM", default="HS256")

# Sesión de 1 semana para MVP
ACCESS_TOKEN_EXPIRE_DAYS = int(config("ACCESS_TOKEN_EXPIRE_DAYS", default=7))

# --- Configuración de la cookie que transporta el JWT ---
AUTH_COOKIE_NAME = config("AUTH_COOKIE_NAME", default="access_token")
AUTH_COOKIE_PATH = config("AUTH_COOKIE_PATH", default="/")
AUTH_COOKIE_SECURE = config("AUTH_COOKIE_SECURE", default=False, cast=bool)
AUTH_COOKIE_SAMESITE = config("AUTH_COOKIE_SAMESITE", default="lax")

# Usuarios con acceso al panel de plataforma (operación del SaaS). El
# superadmin completo llega con la funcionalidad 12; esto es el bootstrap.
PLATFORM_ADMIN_USERNAMES = frozenset(
    username.strip().lower()
    for username in config("PLATFORM_ADMIN_USERNAMES", default="").split(",")
    if username.strip()
)


def is_platform_admin(username: str | None) -> bool:
    return bool(username) and username.lower() in PLATFORM_ADMIN_USERNAMES


# --- Contraseñas ---
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"), hashed_password.encode("utf-8")
    )


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# --- Token JWT ---
def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    to_encode.update(
        {"exp": now + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS), "iat": now}
    )
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def set_auth_cookie(response: Response, token: str) -> None:
    """Guarda el JWT en una cookie httpOnly: el navegador la envía sola,
    el JS nunca la lee y no viaja en la cabecera Authorization."""
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=ACCESS_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        httponly=True,              # No accesible desde JavaScript (mitiga XSS)
        secure=AUTH_COOKIE_SECURE,  # Poner en True detrás de HTTPS
        samesite=AUTH_COOKIE_SAMESITE,  # "lax" | "strict" | "none"
        path=AUTH_COOKIE_PATH,
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path=AUTH_COOKIE_PATH,
        httponly=True,
        secure=AUTH_COOKIE_SECURE,
        samesite=AUTH_COOKIE_SAMESITE,
    )


def decode_token(token: str) -> dict:
    """Decodifica y valida el JWT. Lanza jwt.PyJWTError si es inválido/expiró."""
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])


# --- Dependencias de FastAPI ---
async def get_current_user(
    request: Request, db: asyncpg.Connection = Depends(get_db)
) -> dict:
    """Valida la cookie y recarga el usuario desde la BD.

    La BD es la fuente de verdad del rol, el estudio y `is_active`: así un
    cambio de rol o una desactivación aplican de inmediato, sin esperar a que
    expire el JWT. El `estudio_id` devuelto debe usarse para filtrar TODAS las
    consultas de datos del estudio.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No autenticado",
        headers={"WWW-Authenticate": "Cookie"},
    )

    token = request.cookies.get(AUTH_COOKIE_NAME)
    if not token:
        raise credentials_exception

    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise credentials_exception

    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.nombres, u.apellidos, u.role_id,
               u.is_active, u.estudio_id,
               r.name AS role,
               e.nombre AS estudio_nombre,
               e.is_active AS estudio_activo
        FROM "user" u
        JOIN rol r ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        JOIN estudio e ON e.id = u.estudio_id
        WHERE u.id = $1
        """,
        user_id,
    )
    if row is None:
        raise credentials_exception

    if not row["is_active"] or not row["estudio_activo"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta o estudio desactivado",
        )

    user = dict(row)
    user.pop("estudio_activo", None)
    return user


def require_platform_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Solo el operador de plataforma configura planes y cobros."""
    if not is_platform_admin(current_user.get("username")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el operador de plataforma puede gestionar suscripciones",
        )
    return current_user


def require_role(allowed_roles: list[str] | str | None = None):
    """Dependencia: valida que el usuario autenticado tenga al menos uno de los roles permitidos.

    La comparación NO distingue mayúsculas para que no dependa de cómo se
    sembraron los roles en la BD. Se acepta una cadena o una lista de cadenas.
    """
    if isinstance(allowed_roles, str):
        allowed_roles = [allowed_roles]
    normalized = [r.lower() for r in allowed_roles] if allowed_roles else None

    def role_dependency(current_user=Depends(get_current_user)):
        if not normalized:
            return current_user

        if str(current_user.get("role", "")).lower() not in normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para acceder a esta ruta",
            )
        return current_user

    return role_dependency
