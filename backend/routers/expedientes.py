import asyncpg
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.clientes import obtener_o_crear_cliente
from services.security import require_role

router = APIRouter(prefix="/expedientes", tags=["Expedientes"])

ExpedienteEstado = Literal["activo", "archivado"]
GESTORES = ("administrador", "abogado")

EXPEDIENTE_SELECT = """
    SELECT e.id, e.codigo, e.cliente_id, c.nombre AS cliente,
           c.numero_documento AS cliente_documento,
           e.materia, e.juzgado, e.estado,
           e.created_at, e.updated_at,
           COUNT(p.id) FILTER (WHERE p.estado = 'pendiente')::int
               AS plazos_pendientes,
           MIN(p.fecha_vencimiento) FILTER (WHERE p.estado = 'pendiente')
               AS proximo_vencimiento
    FROM expediente e
    JOIN cliente c
        ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
    LEFT JOIN plazo p
        ON p.expediente_id = e.id AND p.estudio_id = e.estudio_id
"""


# --- Schemas ---
class ExpedienteResponse(BaseModel):
    id: int
    codigo: str
    cliente_id: int
    cliente: str
    cliente_documento: str | None = None
    materia: str
    juzgado: str
    estado: str
    plazos_pendientes: int = 0
    proximo_vencimiento: date | None = None
    created_at: datetime
    updated_at: datetime


class ExpedienteCreate(BaseModel):
    codigo: str = Field(min_length=2, max_length=50)
    # Se acepta un cliente existente o un nombre para el alta rápida (dedupe).
    cliente_id: int | None = None
    cliente_nombre: str | None = Field(default=None, min_length=2, max_length=150)
    materia: str = Field(min_length=2, max_length=100)
    juzgado: str = Field(default="", max_length=150)
    estado: ExpedienteEstado = "activo"


class ExpedienteUpdate(BaseModel):
    codigo: str | None = Field(default=None, min_length=2, max_length=50)
    cliente_id: int | None = None
    cliente_nombre: str | None = Field(default=None, min_length=2, max_length=150)
    materia: str | None = Field(default=None, min_length=2, max_length=100)
    juzgado: str | None = Field(default=None, max_length=150)
    estado: ExpedienteEstado | None = None


async def _resolver_cliente(
    db: asyncpg.Connection,
    estudio_id: int,
    cliente_id: int | None,
    cliente_nombre: str | None,
) -> tuple[int, bool]:
    """Valida el cliente existente o lo crea al vuelo. Devuelve (id, creado)."""
    if cliente_id is not None:
        existe = await db.fetchval(
            "SELECT 1 FROM cliente WHERE id = $1 AND estudio_id = $2",
            cliente_id,
            estudio_id,
        )
        if not existe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cliente no pertenece al estudio",
            )
        return cliente_id, False

    nombre = (cliente_nombre or "").strip()
    if not nombre:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecciona un cliente o registra su nombre",
        )
    return await obtener_o_crear_cliente(db, estudio_id, nombre)


async def _fetch_expediente(
    db: asyncpg.Connection, expediente_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"""
        {EXPEDIENTE_SELECT}
        WHERE e.id = $1 AND e.estudio_id = $2
        GROUP BY e.id, c.id
        """,
        expediente_id,
        estudio_id,
    )
    return dict(row) if row else None


#### ENDPOINTS ####
@router.get(
    "/",
    response_model=list[ExpedienteResponse],
    summary="Listar los expedientes del estudio",
)
async def listar_expedientes(
    estado: ExpedienteEstado | None = Query(default=None),
    cliente_id: int | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(require_role(list(GESTORES) + ["asistente"])),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["e.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if estado:
        params.append(estado)
        conditions.append(f"e.estado = ${len(params)}")

    if cliente_id is not None:
        params.append(cliente_id)
        conditions.append(f"e.cliente_id = ${len(params)}")

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                e.codigo ILIKE ${len(params)}
                OR c.nombre ILIKE ${len(params)}
                OR c.numero_documento ILIKE ${len(params)}
            )"""
        )

    rows = await db.fetch(
        f"""
        {EXPEDIENTE_SELECT}
        WHERE {' AND '.join(conditions)}
        GROUP BY e.id, c.id
        ORDER BY (e.estado = 'archivado'), e.created_at DESC
        """,
        *params,
    )
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=ExpedienteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un expediente (administrador o abogado)",
)
async def crear_expediente(
    data: ExpedienteCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    cliente_id, cliente_creado = await _resolver_cliente(
        db, estudio_id, data.cliente_id, data.cliente_nombre
    )

    try:
        expediente_id = await db.fetchval(
            """
            INSERT INTO expediente
                (estudio_id, codigo, cliente_id, materia, juzgado, estado)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
            """,
            estudio_id,
            data.codigo.strip().upper(),
            cliente_id,
            data.materia.strip(),
            data.juzgado.strip(),
            data.estado,
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un expediente con ese código en el estudio",
        )

    expediente = await _fetch_expediente(db, expediente_id, estudio_id)
    if cliente_creado:
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "cliente",
            cliente_id,
            f"Alta rápida: {expediente['cliente']}",
        )
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "expediente",
        expediente_id,
        f"{expediente['codigo']} · {expediente['cliente']}",
    )
    return expediente


@router.get(
    "/{expediente_id}",
    response_model=ExpedienteResponse,
    summary="Obtener un expediente del estudio",
)
async def obtener_expediente(
    expediente_id: int,
    current_user: dict = Depends(require_role(list(GESTORES) + ["asistente"])),
    db: asyncpg.Connection = Depends(get_db),
):
    expediente = await _fetch_expediente(
        db, expediente_id, current_user["estudio_id"]
    )
    if not expediente:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expediente no encontrado",
        )
    return expediente


@router.patch(
    "/{expediente_id}",
    response_model=ExpedienteResponse,
    summary="Actualizar o archivar un expediente (administrador o abogado)",
)
async def actualizar_expediente(
    expediente_id: int,
    data: ExpedienteUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    actual = await db.fetchval(
        "SELECT id FROM expediente WHERE id = $1 AND estudio_id = $2",
        expediente_id,
        estudio_id,
    )
    if not actual:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expediente no encontrado",
        )

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    cliente_nuevo_id: int | None = None
    if data.codigo is not None:
        add("codigo", data.codigo.strip().upper())
    if data.cliente_id is not None or data.cliente_nombre is not None:
        cliente_id, cliente_creado = await _resolver_cliente(
            db, estudio_id, data.cliente_id, data.cliente_nombre
        )
        add("cliente_id", cliente_id)
        if cliente_creado:
            cliente_nuevo_id = cliente_id
    if data.materia is not None:
        add("materia", data.materia.strip())
    if data.juzgado is not None:
        add("juzgado", data.juzgado.strip())
    if data.estado is not None:
        add("estado", data.estado)

    if fields:
        params.append(expediente_id)
        params.append(estudio_id)
        try:
            await db.execute(
                f"""
                UPDATE expediente
                SET {', '.join(fields)}, updated_at = NOW()
                WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
                """,
                *params,
            )
        except asyncpg.UniqueViolationError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe un expediente con ese código en el estudio",
            )

    campos = {
        "cliente" if campo.startswith("cliente_") else campo
        for campo in data.model_fields_set
        if getattr(data, campo) is not None
    }
    detalle = (
        "Campos actualizados: " + ", ".join(sorted(campos))
        if campos
        else "Sin cambios"
    )
    if data.estado is not None:
        detalle += f" (estado={data.estado})"

    expediente = await _fetch_expediente(db, expediente_id, estudio_id)
    if cliente_nuevo_id is not None:
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "cliente",
            cliente_nuevo_id,
            f"Alta rápida: {expediente['cliente']}",
        )
    await registrar_auditoria(
        db, current_user, "actualizar", "expediente", expediente_id, detalle
    )
    return expediente
