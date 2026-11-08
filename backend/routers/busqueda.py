import asyncpg

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from database.database import get_db
from services.security import require_role

router = APIRouter(prefix="/busqueda", tags=["Búsqueda global"])

LECTORES = ["administrador", "abogado", "asistente"]
MINIMO_CARACTERES = 2


class BusquedaExpediente(BaseModel):
    id: int
    codigo: str
    cliente: str
    cliente_documento: str | None = None
    materia: str
    juzgado: str
    estado: str


class BusquedaCliente(BaseModel):
    id: int
    nombre: str
    tipo_documento: str
    numero_documento: str | None = None
    telefono: str
    email: str
    expedientes_count: int


class BusquedaResponse(BaseModel):
    termino: str
    expedientes: list[BusquedaExpediente]
    clientes: list[BusquedaCliente]


@router.get(
    "/",
    response_model=BusquedaResponse,
    summary="Buscar expedientes y clientes por código, nombre o documento",
)
async def busqueda_global(
    q: str = Query(min_length=1, max_length=100),
    limite: int = Query(default=8, ge=1, le=25),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    termino = q.strip()
    if len(termino) < MINIMO_CARACTERES:
        return {"termino": termino, "expedientes": [], "clientes": []}

    estudio_id = current_user["estudio_id"]
    patron = f"%{termino}%"
    prefijo = f"{termino}%"

    expedientes = await db.fetch(
        """
        SELECT e.id, e.codigo, c.nombre AS cliente,
               c.numero_documento AS cliente_documento,
               e.materia, e.juzgado, e.estado
        FROM expediente e
        JOIN cliente c
            ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
        WHERE e.estudio_id = $1
          AND (
              e.codigo ILIKE $2
              OR e.materia ILIKE $2
              OR e.juzgado ILIKE $2
              OR c.nombre ILIKE $2
              OR c.numero_documento ILIKE $2
          )
        ORDER BY
            (e.codigo ILIKE $3) DESC,
            (c.numero_documento = $4) DESC,
            (e.estado = 'archivado'),
            e.updated_at DESC
        LIMIT $5
        """,
        estudio_id,
        patron,
        prefijo,
        termino,
        limite,
    )

    clientes = await db.fetch(
        """
        SELECT c.id, c.nombre, c.tipo_documento, c.numero_documento,
               c.telefono, c.email,
               COUNT(e.id)::int AS expedientes_count
        FROM cliente c
        LEFT JOIN expediente e
            ON e.cliente_id = c.id AND e.estudio_id = c.estudio_id
        WHERE c.estudio_id = $1
          AND (
              c.nombre ILIKE $2
              OR c.numero_documento ILIKE $2
              OR c.telefono ILIKE $2
              OR c.email ILIKE $2
          )
        GROUP BY c.id
        ORDER BY
            (c.numero_documento = $4) DESC,
            (c.nombre ILIKE $3) DESC,
            c.nombre
        LIMIT $5
        """,
        estudio_id,
        patron,
        prefijo,
        termino,
        limite,
    )

    return {
        "termino": termino,
        "expedientes": [dict(row) for row in expedientes],
        "clientes": [dict(row) for row in clientes],
    }
