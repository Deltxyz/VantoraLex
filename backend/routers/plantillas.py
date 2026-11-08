import asyncpg
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.plantillas import (
    construir_contexto,
    renderizar,
    variables_disponibles,
)
from services.security import require_role

router = APIRouter(prefix="/plantillas", tags=["Plantillas de escritos"])

PlantillaTipo = Literal[
    "demanda", "contestacion", "escrito", "resolucion", "carta", "otro"
]
GESTORES = ("administrador", "abogado")
LECTORES = list(GESTORES) + ["asistente"]

PLANTILLA_SELECT = """
    SELECT p.id, p.estudio_id, p.nombre, p.tipo, p.contenido, p.is_active,
           p.created_by,
           NULLIF(
               TRIM(CONCAT_WS(' ', u.nombres, u.apellidos)), ''
           ) AS created_by_nombre,
           p.created_at, p.updated_at
    FROM plantilla_escrito p
    LEFT JOIN "user" u
        ON u.id = p.created_by AND u.estudio_id = p.estudio_id
"""


# --- Schemas ---
class PlantillaResponse(BaseModel):
    id: int
    estudio_id: int
    nombre: str
    tipo: str
    contenido: str
    is_active: bool
    created_by: int | None = None
    created_by_nombre: str | None = None
    created_at: datetime
    updated_at: datetime


class PlantillaCreate(BaseModel):
    nombre: str = Field(min_length=3, max_length=150)
    tipo: PlantillaTipo = "escrito"
    contenido: str = Field(min_length=10, max_length=100000)
    is_active: bool = True


class PlantillaUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=150)
    tipo: PlantillaTipo | None = None
    contenido: str | None = Field(default=None, min_length=10, max_length=100000)
    is_active: bool | None = None


class GenerarPlantilla(BaseModel):
    expediente_id: int | None = None


class PlantillaGenerada(BaseModel):
    plantilla_id: int
    nombre: str
    expediente_id: int | None = None
    contenido: str


async def _fetch_plantilla(
    db: asyncpg.Connection, plantilla_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"""
        {PLANTILLA_SELECT}
        WHERE p.id = $1 AND p.estudio_id = $2
        """,
        plantilla_id,
        estudio_id,
    )
    return dict(row) if row else None


async def _contexto_de_expediente(
    db: asyncpg.Connection, expediente_id: int | None, actor: dict
) -> dict | None:
    if expediente_id is None:
        return None
    row = await db.fetchrow(
        """
        SELECT e.codigo, e.materia, e.juzgado,
               c.nombre AS cliente,
               c.tipo_documento AS cliente_tipo_documento,
               c.numero_documento AS cliente_documento
        FROM expediente e
        JOIN cliente c
            ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
        WHERE e.id = $1 AND e.estudio_id = $2
        """,
        expediente_id,
        actor["estudio_id"],
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expediente inválido para este estudio",
        )
    return dict(row)


#### ENDPOINTS ####
# Las rutas estáticas van antes de /{plantilla_id}.
@router.get(
    "/variables",
    summary="Variables disponibles para las plantillas",
)
async def listar_variables(
    current_user: dict = Depends(require_role(LECTORES)),
):
    return variables_disponibles()


@router.get(
    "/",
    response_model=list[PlantillaResponse],
    summary="Listar las plantillas de escritos del estudio",
)
async def listar_plantillas(
    tipo: PlantillaTipo | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    incluir_inactivas: bool = Query(default=False),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["p.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if tipo:
        params.append(tipo)
        conditions.append(f"p.tipo = ${len(params)}")
    if not incluir_inactivas:
        conditions.append("p.is_active")
    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"(p.nombre ILIKE ${len(params)} OR p.contenido ILIKE ${len(params)})"
        )

    rows = await db.fetch(
        f"""
        {PLANTILLA_SELECT}
        WHERE {' AND '.join(conditions)}
        ORDER BY p.is_active DESC, p.nombre
        """,
        *params,
    )
    return [dict(row) for row in rows]


@router.post(
    "/",
    response_model=PlantillaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear una plantilla de escrito (administrador o abogado)",
)
async def crear_plantilla(
    data: PlantillaCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    try:
        plantilla_id = await db.fetchval(
            """
            INSERT INTO plantilla_escrito
                (estudio_id, nombre, tipo, contenido, is_active, created_by)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
            """,
            current_user["estudio_id"],
            data.nombre.strip(),
            data.tipo,
            data.contenido.strip(),
            data.is_active,
            current_user["id"],
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe una plantilla con ese nombre en el estudio",
        )

    plantilla = await _fetch_plantilla(
        db, plantilla_id, current_user["estudio_id"]
    )
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "plantilla_escrito",
        plantilla_id,
        f"Plantilla: {plantilla['nombre']}",
    )
    return plantilla


@router.get(
    "/{plantilla_id}",
    response_model=PlantillaResponse,
    summary="Obtener una plantilla de escrito",
)
async def obtener_plantilla(
    plantilla_id: int,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    plantilla = await _fetch_plantilla(
        db, plantilla_id, current_user["estudio_id"]
    )
    if not plantilla:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plantilla no encontrada",
        )
    return plantilla


@router.patch(
    "/{plantilla_id}",
    response_model=PlantillaResponse,
    summary="Editar una plantilla (administrador o abogado)",
)
async def actualizar_plantilla(
    plantilla_id: int,
    data: PlantillaUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    existe = await db.fetchval(
        "SELECT 1 FROM plantilla_escrito WHERE id = $1 AND estudio_id = $2",
        plantilla_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plantilla no encontrada",
        )

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    if data.nombre is not None:
        add("nombre", data.nombre.strip())
    if data.tipo is not None:
        add("tipo", data.tipo)
    if data.contenido is not None:
        add("contenido", data.contenido.strip())
    if data.is_active is not None:
        add("is_active", data.is_active)

    if fields:
        params.append(plantilla_id)
        params.append(estudio_id)
        try:
            await db.execute(
                f"""
                UPDATE plantilla_escrito
                SET {', '.join(fields)}, updated_at = NOW()
                WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
                """,
                *params,
            )
        except asyncpg.UniqueViolationError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe una plantilla con ese nombre en el estudio",
            )

    plantilla = await _fetch_plantilla(db, plantilla_id, estudio_id)
    detalle = (
        "Campos actualizados: " + ", ".join(sorted(data.model_fields_set))
        if data.model_fields_set
        else "Sin cambios"
    )
    await registrar_auditoria(
        db,
        current_user,
        "actualizar",
        "plantilla_escrito",
        plantilla_id,
        detalle,
    )
    return plantilla


@router.delete(
    "/{plantilla_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una plantilla (administrador o abogado)",
)
async def eliminar_plantilla(
    plantilla_id: int,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    plantilla = await db.fetchrow(
        """
        SELECT nombre FROM plantilla_escrito
        WHERE id = $1 AND estudio_id = $2
        """,
        plantilla_id,
        estudio_id,
    )
    if not plantilla:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plantilla no encontrada",
        )

    await db.execute(
        "DELETE FROM plantilla_escrito WHERE id = $1 AND estudio_id = $2",
        plantilla_id,
        estudio_id,
    )
    await registrar_auditoria(
        db,
        current_user,
        "eliminar",
        "plantilla_escrito",
        plantilla_id,
        f"Plantilla eliminada: {plantilla['nombre']}",
    )
    return None


@router.post(
    "/{plantilla_id}/generar",
    response_model=PlantillaGenerada,
    summary="Generar un escrito con los datos de un expediente",
)
async def generar_plantilla(
    plantilla_id: int,
    data: GenerarPlantilla,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    plantilla = await _fetch_plantilla(
        db, plantilla_id, current_user["estudio_id"]
    )
    if not plantilla:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plantilla no encontrada",
        )
    if not plantilla["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La plantilla está desactivada",
        )

    expediente = await _contexto_de_expediente(
        db, data.expediente_id, current_user
    )
    contexto = construir_contexto(current_user, expediente)

    return {
        "plantilla_id": plantilla["id"],
        "nombre": plantilla["nombre"],
        "expediente_id": data.expediente_id,
        "contenido": renderizar(plantilla["contenido"], contexto),
    }
