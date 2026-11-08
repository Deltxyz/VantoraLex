import json
from datetime import date, datetime
from hmac import compare_digest
from typing import Literal

import asyncpg
from decouple import config
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.recordatorios import generar_resumenes
from services.security import get_current_user, require_role

router = APIRouter(prefix="/recordatorios", tags=["Recordatorios"])

RecordatorioTipo = Literal["diario", "semanal"]


# --- Schemas ---
class PlazoResumen(BaseModel):
    id: int
    descripcion: str
    fecha_vencimiento: date
    prioridad: str
    dias_restantes: int
    expediente_id: int
    expediente_codigo: str
    expediente_cliente: str


class NotificacionResponse(BaseModel):
    id: int
    tipo: str
    titulo: str
    detalle: str
    fecha_referencia: date
    leida: bool
    plazos: list[PlazoResumen] = []
    created_at: datetime


def _map_notificacion(row: asyncpg.Record) -> dict:
    data = dict(row)
    meta = data.pop("meta", None) or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except json.JSONDecodeError:
            meta = {}
    data["plazos"] = meta.get("plazos", []) if isinstance(meta, dict) else []
    return data


def _validar_cron(token: str | None) -> None:
    secreto = config("CRON_SECRET", default="")
    if not secreto:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CRON_SECRET no está configurado en el backend",
        )
    if not token or not compare_digest(token, secreto):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de cron inválido",
        )


# --- Endpoints del usuario ---
@router.get(
    "/",
    response_model=list[NotificacionResponse],
    summary="Listar los recordatorios del usuario autenticado",
)
async def listar_notificaciones(
    solo_no_leidas: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["estudio_id = $1", "user_id = $2"]
    params: list[object] = [current_user["estudio_id"], current_user["id"]]
    if solo_no_leidas:
        conditions.append("NOT leida")

    params.append(limit)
    rows = await db.fetch(
        f"""
        SELECT id, tipo, titulo, detalle, fecha_referencia, leida,
               meta, created_at
        FROM notificacion
        WHERE {' AND '.join(conditions)}
        ORDER BY created_at DESC
        LIMIT ${len(params)}
        """,
        *params,
    )
    return [_map_notificacion(r) for r in rows]


@router.get(
    "/no-leidas",
    summary="Contar los recordatorios no leídos del usuario",
)
async def contar_no_leidas(
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    total = await db.fetchval(
        """
        SELECT COUNT(*) FROM notificacion
        WHERE estudio_id = $1 AND user_id = $2 AND NOT leida
        """,
        current_user["estudio_id"],
        current_user["id"],
    )
    return {"total": int(total or 0)}


@router.patch(
    "/{notificacion_id}/leer",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Marcar un recordatorio como leído",
)
async def marcar_leida(
    notificacion_id: int,
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    actualizada = await db.fetchval(
        """
        UPDATE notificacion
        SET leida = TRUE
        WHERE id = $1 AND estudio_id = $2 AND user_id = $3
        RETURNING id
        """,
        notificacion_id,
        current_user["estudio_id"],
        current_user["id"],
    )
    if not actualizada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recordatorio no encontrado",
        )
    return None


@router.post(
    "/leer-todas",
    summary="Marcar todos los recordatorios como leídos",
)
async def marcar_todas_leidas(
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    rows = await db.fetch(
        """
        UPDATE notificacion
        SET leida = TRUE
        WHERE estudio_id = $1 AND user_id = $2 AND NOT leida
        RETURNING id
        """,
        current_user["estudio_id"],
        current_user["id"],
    )
    return {"actualizadas": len(rows)}


# --- Generación de resúmenes ---
@router.post(
    "/generar",
    summary="Generar los resúmenes del estudio (administrador)",
)
async def generar_recordatorios_estudio(
    tipo: RecordatorioTipo = Query(default="diario"),
    fecha: date | None = Query(default=None),
    current_user: dict = Depends(require_role("administrador")),
    db: asyncpg.Connection = Depends(get_db),
):
    resultado = await generar_resumenes(
        db, tipo, fecha, current_user["estudio_id"]
    )
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "notificacion",
        None,
        f"Recordatorios {tipo}: {resultado['creadas']} creada(s)",
    )
    return resultado


@router.post(
    "/ejecutar",
    summary="Generar los resúmenes de todos los estudios (cron)",
)
async def ejecutar_recordatorios(
    tipo: RecordatorioTipo = Query(default="diario"),
    fecha: date | None = Query(default=None),
    x_cron_token: str | None = Header(default=None),
    db: asyncpg.Connection = Depends(get_db),
):
    _validar_cron(x_cron_token)
    return await generar_resumenes(db, tipo, fecha, None)
