import asyncpg
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from database.database import get_db
from services.security import require_role

router = APIRouter(prefix="/auditoria", tags=["Auditoría"])

AuditoriaAccion = Literal["crear", "actualizar", "eliminar", "login", "login_fallido"]


# --- Schemas ---
class AuditoriaResponse(BaseModel):
    id: int
    user_id: int | None = None
    username: str
    accion: str
    entidad: str
    entidad_id: int | None = None
    detalle: str
    created_at: datetime


#### ENDPOINTS ####
@router.get(
    "/",
    response_model=list[AuditoriaResponse],
    summary="Listar la bitácora del estudio (administrador)",
)
async def listar_auditoria(
    accion: AuditoriaAccion | None = Query(default=None),
    entidad: str | None = Query(default=None, max_length=40),
    user_id: int | None = Query(default=None),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if accion:
        params.append(accion)
        conditions.append(f"accion = ${len(params)}")

    if entidad:
        params.append(entidad.strip().lower())
        conditions.append(f"entidad = ${len(params)}")

    if user_id is not None:
        params.append(user_id)
        conditions.append(f"user_id = ${len(params)}")

    if desde is not None:
        params.append(desde)
        conditions.append(f"created_at::date >= ${len(params)}")

    if hasta is not None:
        params.append(hasta)
        conditions.append(f"created_at::date <= ${len(params)}")

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"(username ILIKE ${len(params)} OR detalle ILIKE ${len(params)})"
        )

    params.append(limit)
    params.append(offset)

    rows = await db.fetch(
        f"""
        SELECT id, user_id, username, accion, entidad, entidad_id,
               detalle, created_at
        FROM auditoria
        WHERE {' AND '.join(conditions)}
        ORDER BY created_at DESC, id DESC
        LIMIT ${len(params) - 1} OFFSET ${len(params)}
        """,
        *params,
    )
    return [dict(r) for r in rows]
