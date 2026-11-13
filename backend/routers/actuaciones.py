from datetime import date, datetime
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.security import require_role

router = APIRouter(prefix="/actuaciones", tags=["Actuaciones"])

ActuacionTipo = Literal[
    "demanda",
    "contestacion",
    "escrito",
    "resolucion",
    "audiencia",
    "notificacion",
    "otro",
]
GESTORES = ("administrador", "abogado")
LECTORES = list(GESTORES) + ["asistente"]

ACTUACION_SELECT = """
    SELECT a.id, a.estudio_id, a.expediente_id, a.fecha, a.tipo,
           a.descripcion, a.responsable_id, a.created_at, a.updated_at,
           e.codigo AS expediente_codigo,
           c.nombre AS expediente_cliente,
           NULLIF(TRIM(CONCAT_WS(' ', u.nombres, u.apellidos)), '') AS responsable
    FROM actuacion a
    JOIN expediente e
        ON e.id = a.expediente_id AND e.estudio_id = a.estudio_id
    JOIN cliente c
        ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
    LEFT JOIN "user" u
        ON u.id = a.responsable_id AND u.estudio_id = a.estudio_id
"""


# --- Schemas ---
class ActuacionResponse(BaseModel):
    id: int
    estudio_id: int
    expediente_id: int
    expediente_codigo: str
    expediente_cliente: str
    fecha: date
    tipo: str
    descripcion: str
    responsable_id: int | None = None
    responsable: str | None = None
    created_at: datetime
    updated_at: datetime


class ActuacionCreate(BaseModel):
    expediente_id: int
    fecha: date
    tipo: ActuacionTipo = "otro"
    descripcion: str = Field(min_length=3, max_length=500)
    responsable_id: int | None = None


class ActuacionUpdate(BaseModel):
    fecha: date | None = None
    tipo: ActuacionTipo | None = None
    descripcion: str | None = Field(default=None, min_length=3, max_length=500)
    responsable_id: int | None = None


async def _fetch_actuacion(
    db: asyncpg.Connection, actuacion_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"{ACTUACION_SELECT} WHERE a.id = $1 AND a.estudio_id = $2",
        actuacion_id,
        estudio_id,
    )
    return dict(row) if row else None


async def _validar_expediente(
    db: asyncpg.Connection, expediente_id: int, estudio_id: int
) -> None:
    existe = await db.fetchval(
        "SELECT 1 FROM expediente WHERE id = $1 AND estudio_id = $2",
        expediente_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expediente inválido para este estudio",
        )


async def _validar_responsable(
    db: asyncpg.Connection, responsable_id: int | None, estudio_id: int
) -> None:
    if responsable_id is None:
        return
    existe = await db.fetchval(
        'SELECT 1 FROM "user" WHERE id = $1 AND estudio_id = $2 AND is_active',
        responsable_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Responsable inválido para este estudio",
        )


#### ENDPOINTS ####
@router.get(
    "/",
    response_model=list[ActuacionResponse],
    summary="Listar actuaciones del estudio",
)
async def listar_actuaciones(
    expediente_id: int | None = Query(default=None),
    tipo: ActuacionTipo | None = Query(default=None),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    limit: int | None = Query(
        default=None, ge=1, le=200, description="Máximo de actuaciones a devolver"
    ),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["a.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if expediente_id is not None:
        params.append(expediente_id)
        conditions.append(f"a.expediente_id = ${len(params)}")

    if tipo:
        params.append(tipo)
        conditions.append(f"a.tipo = ${len(params)}")

    if desde is not None:
        params.append(desde)
        conditions.append(f"a.fecha >= ${len(params)}")

    if hasta is not None:
        params.append(hasta)
        conditions.append(f"a.fecha <= ${len(params)}")

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(f"a.descripcion ILIKE ${len(params)}")

    sql_limit = ""
    if limit is not None:
        params.append(limit)
        sql_limit = f" LIMIT ${len(params)}"

    rows = await db.fetch(
        f"""
        {ACTUACION_SELECT}
        WHERE {' AND '.join(conditions)}
        ORDER BY a.fecha DESC, a.id DESC{sql_limit}
        """,
        *params,
    )
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=ActuacionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una actuación (administrador o abogado)",
)
async def crear_actuacion(
    data: ActuacionCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    await _validar_expediente(db, data.expediente_id, estudio_id)
    await _validar_responsable(db, data.responsable_id, estudio_id)

    actuacion_id = await db.fetchval(
        """
        INSERT INTO actuacion
            (estudio_id, expediente_id, fecha, tipo, descripcion, responsable_id)
        VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
        """,
        estudio_id,
        data.expediente_id,
        data.fecha,
        data.tipo,
        data.descripcion.strip(),
        data.responsable_id,
    )
    actuacion = await _fetch_actuacion(db, actuacion_id, estudio_id)
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "actuacion",
        actuacion_id,
        f"{data.fecha} · {data.tipo} · {data.descripcion.strip()}",
    )
    return actuacion


@router.patch(
    "/{actuacion_id}",
    response_model=ActuacionResponse,
    summary="Editar una actuación (administrador o abogado)",
)
async def actualizar_actuacion(
    actuacion_id: int,
    data: ActuacionUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    existe = await db.fetchval(
        "SELECT 1 FROM actuacion WHERE id = $1 AND estudio_id = $2",
        actuacion_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Actuación no encontrada",
        )

    if "responsable_id" in data.model_fields_set:
        await _validar_responsable(db, data.responsable_id, estudio_id)

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    if data.fecha is not None:
        add("fecha", data.fecha)
    if data.tipo is not None:
        add("tipo", data.tipo)
    if data.descripcion is not None:
        add("descripcion", data.descripcion.strip())
    if "responsable_id" in data.model_fields_set:
        add("responsable_id", data.responsable_id)

    if fields:
        params.append(actuacion_id)
        params.append(estudio_id)
        await db.execute(
            f"""
            UPDATE actuacion
            SET {', '.join(fields)}, updated_at = NOW()
            WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
            """,
            *params,
        )

    campos = sorted(
        campo
        for campo in data.model_fields_set
        if campo != "responsable_id" and getattr(data, campo) is not None
    )
    if "responsable_id" in data.model_fields_set:
        campos.append("responsable_id")

    detalle = (
        "Campos actualizados: " + ", ".join(campos)
        if campos
        else "Sin cambios"
    )
    actuacion = await _fetch_actuacion(db, actuacion_id, estudio_id)
    await registrar_auditoria(
        db, current_user, "actualizar", "actuacion", actuacion_id, detalle
    )
    return actuacion


@router.delete(
    "/{actuacion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una actuación (administrador o abogado)",
)
async def eliminar_actuacion(
    actuacion_id: int,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    eliminada = await db.fetchrow(
        """
        DELETE FROM actuacion
        WHERE id = $1 AND estudio_id = $2
        RETURNING id, fecha, tipo, descripcion
        """,
        actuacion_id,
        current_user["estudio_id"],
    )
    if not eliminada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Actuación no encontrada",
        )

    await registrar_auditoria(
        db,
        current_user,
        "eliminar",
        "actuacion",
        actuacion_id,
        f"Actuación eliminada: {eliminada['fecha']} · {eliminada['tipo']} · "
        f"{eliminada['descripcion']}",
    )
    return None
