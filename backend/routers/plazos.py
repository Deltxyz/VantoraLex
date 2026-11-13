from datetime import date, datetime
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.security import require_role

router = APIRouter(prefix="/plazos", tags=["Plazos fatales"])

PlazoEstado = Literal["pendiente", "cumplido"]
PlazoTipo = Literal["apelacion", "contestacion", "demanda", "audiencia", "otro"]
GESTORES = ("administrador", "abogado")
LECTORES = list(GESTORES) + ["asistente"]

PLAZO_SELECT = """
    SELECT p.id, p.estudio_id, p.expediente_id, p.descripcion, p.tipo,
           p.fecha_vencimiento, p.estado, p.responsable_id, p.created_at,
           p.updated_at,
           e.codigo AS expediente_codigo,
           c.nombre AS expediente_cliente,
           NULLIF(TRIM(CONCAT_WS(' ', u.nombres, u.apellidos)), '') AS responsable
    FROM plazo p
    JOIN expediente e
        ON e.id = p.expediente_id AND e.estudio_id = p.estudio_id
    JOIN cliente c
        ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
    LEFT JOIN "user" u
        ON u.id = p.responsable_id AND u.estudio_id = p.estudio_id
"""


# --- Schemas ---
class PlazoResponse(BaseModel):
    id: int
    estudio_id: int
    expediente_id: int
    expediente_codigo: str
    expediente_cliente: str
    descripcion: str
    tipo: str
    fecha_vencimiento: date
    estado: str
    responsable_id: int | None = None
    responsable: str | None = None
    dias_restantes: int
    prioridad: str
    created_at: datetime
    updated_at: datetime


class PlazoCreate(BaseModel):
    expediente_id: int
    descripcion: str = Field(min_length=3, max_length=200)
    tipo: PlazoTipo = "otro"
    fecha_vencimiento: date
    responsable_id: int | None = None


class PlazoUpdate(BaseModel):
    expediente_id: int | None = None
    descripcion: str | None = Field(default=None, min_length=3, max_length=200)
    tipo: PlazoTipo | None = None
    fecha_vencimiento: date | None = None
    estado: PlazoEstado | None = None
    responsable_id: int | None = None


def _prioridad(estado: str, dias_restantes: int) -> str:
    if estado == "cumplido":
        return "cumplido"
    if dias_restantes < 0:
        return "vencido"
    if dias_restantes <= 2:
        return "critico"
    if dias_restantes <= 7:
        return "proximo"
    return "normal"


def _serialize(row: asyncpg.Record) -> dict:
    data = dict(row)
    dias = (data["fecha_vencimiento"] - date.today()).days
    data["dias_restantes"] = dias
    data["prioridad"] = _prioridad(data["estado"], dias)
    return data


async def _fetch_plazo(
    db: asyncpg.Connection, plazo_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"{PLAZO_SELECT} WHERE p.id = $1 AND p.estudio_id = $2",
        plazo_id,
        estudio_id,
    )
    return _serialize(row) if row else None


async def _validar_expediente(
    db: asyncpg.Connection, expediente_id: int, estudio_id: int
) -> str:
    estado = await db.fetchval(
        "SELECT estado FROM expediente WHERE id = $1 AND estudio_id = $2",
        expediente_id,
        estudio_id,
    )
    if not estado:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expediente inválido para este estudio",
        )
    if estado == "archivado":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pueden registrar plazos en un expediente archivado",
        )
    return estado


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
    response_model=list[PlazoResponse],
    summary="Listar plazos fatales del estudio",
)
async def listar_plazos(
    estado: PlazoEstado | None = Query(default=None),
    vencidos: bool = Query(
        default=False, description="Solo plazos pendientes ya vencidos"
    ),
    expediente_id: int | None = Query(default=None),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["p.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if estado:
        params.append(estado)
        conditions.append(f"p.estado = ${len(params)}")

    if vencidos:
        conditions.append("p.estado = 'pendiente' AND p.fecha_vencimiento < CURRENT_DATE")

    if expediente_id is not None:
        params.append(expediente_id)
        conditions.append(f"p.expediente_id = ${len(params)}")

    if desde is not None:
        params.append(desde)
        conditions.append(f"p.fecha_vencimiento >= ${len(params)}")

    if hasta is not None:
        params.append(hasta)
        conditions.append(f"p.fecha_vencimiento <= ${len(params)}")

    rows = await db.fetch(
        f"""
        {PLAZO_SELECT}
        WHERE {' AND '.join(conditions)}
        ORDER BY (p.estado = 'cumplido'), p.fecha_vencimiento ASC, p.id DESC
        """,
        *params,
    )
    return [_serialize(r) for r in rows]


@router.post(
    "/",
    response_model=PlazoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un plazo fatal (administrador o abogado)",
)
async def crear_plazo(
    data: PlazoCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    await _validar_expediente(db, data.expediente_id, estudio_id)
    await _validar_responsable(db, data.responsable_id, estudio_id)

    plazo_id = await db.fetchval(
        """
        INSERT INTO plazo
            (estudio_id, expediente_id, descripcion, tipo,
             fecha_vencimiento, responsable_id)
        VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
        """,
        estudio_id,
        data.expediente_id,
        data.descripcion.strip(),
        data.tipo,
        data.fecha_vencimiento,
        data.responsable_id,
    )
    plazo = await _fetch_plazo(db, plazo_id, estudio_id)
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "plazo",
        plazo_id,
        f"{data.descripcion.strip()} · vence {data.fecha_vencimiento}",
    )
    return plazo


@router.patch(
    "/{plazo_id}",
    response_model=PlazoResponse,
    summary="Actualizar, marcar cumplido o reabrir un plazo (administrador o abogado)",
)
async def actualizar_plazo(
    plazo_id: int,
    data: PlazoUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    actual = await db.fetchrow(
        "SELECT id, expediente_id FROM plazo WHERE id = $1 AND estudio_id = $2",
        plazo_id,
        estudio_id,
    )
    if not actual:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plazo no encontrado",
        )

    if (
        data.expediente_id is not None
        and data.expediente_id != actual["expediente_id"]
    ):
        await _validar_expediente(db, data.expediente_id, estudio_id)

    if "responsable_id" in data.model_fields_set:
        await _validar_responsable(db, data.responsable_id, estudio_id)

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    if data.expediente_id is not None:
        add("expediente_id", data.expediente_id)
    if data.descripcion is not None:
        add("descripcion", data.descripcion.strip())
    if data.tipo is not None:
        add("tipo", data.tipo)
    if data.fecha_vencimiento is not None:
        add("fecha_vencimiento", data.fecha_vencimiento)
    if data.estado is not None:
        add("estado", data.estado)
    if "responsable_id" in data.model_fields_set:
        add("responsable_id", data.responsable_id)

    if fields:
        params.append(plazo_id)
        params.append(estudio_id)
        await db.execute(
            f"""
            UPDATE plazo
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
    if data.estado is not None:
        detalle += f" (estado={data.estado})"

    plazo = await _fetch_plazo(db, plazo_id, estudio_id)
    await registrar_auditoria(
        db, current_user, "actualizar", "plazo", plazo_id, detalle
    )
    return plazo


@router.delete(
    "/{plazo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar un plazo (administrador o abogado)",
)
async def eliminar_plazo(
    plazo_id: int,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    deleted = await db.fetchrow(
        """
        DELETE FROM plazo
        WHERE id = $1 AND estudio_id = $2
        RETURNING id, descripcion
        """,
        plazo_id,
        current_user["estudio_id"],
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plazo no encontrado",
        )

    await registrar_auditoria(
        db,
        current_user,
        "eliminar",
        "plazo",
        plazo_id,
        f"Plazo eliminado: {deleted['descripcion']}",
    )
    return None
