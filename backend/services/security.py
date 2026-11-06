# services/security.py
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from decouple import config
from fastapi import Depends, HTTPException, Request, Response, status


SECRET_KEY = config("SECRET_KEY")
ALGORITHM = config("ALGORITHM", default="HS256")

# Sesión de 1 semana para MVP
ACCESS_TOKEN_EXPIRE_DAYS = int(config("ACCESS_TOKEN_EXPIRE_DAYS", default=7))

# --- Configuración de la cookie que transporta el JWT ---
AUTH_COOKIE_NAME = config("AUTH_COOKIE_NAME", default="access_token")
AUTH_COOKIE_PATH = config("AUTH_COOKIE_PATH", default="/")
AUTH_COOKIE_SECURE = config("AUTH_COOKIE_SECURE", default=False, cast=bool)
AUTH_COOKIE_SAMESITE = config("AUTH_COOKIE_SAMESITE", default="lax")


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
def get_current_user(request: Request) -> dict:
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
    except jwt.PyJWTError:
        raise credentials_exception

    user_id = payload.get("sub")
    role = payload.get("role")  # Debe venir embebido al hacer el login

    if user_id is None or role is None:
        raise credentials_exception

    return {
        "id": int(user_id),
        "username": payload.get("username"),
        "role": role,
    }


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
