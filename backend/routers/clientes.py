from datetime import datetime
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.clientes import normalizar_nombre
from services.security import require_role

router = APIRouter(prefix="/clientes", tags=["Clientes"])

TipoDocumento = Literal["DNI", "RUC", "CE", "PASAPORTE", "OTRO"]
GESTORES = ("administrador", "abogado")
LECTORES = list(GESTORES) + ["asistente"]

CLIENTE_SELECT = """
    SELECT c.id, c.nombre, c.tipo_documento, c.numero_documento,
           c.telefono, c.email, c.direccion, c.notas,
           c.created_at, c.updated_at,
           COUNT(e.id)::int AS expedientes_count,
           COUNT(e.id) FILTER (WHERE e.estado = 'activo')::int
               AS expedientes_activos
    FROM cliente c
    LEFT JOIN expediente e
        ON e.cliente_id = c.id AND e.estudio_id = c.estudio_id
"""


# --- Schemas ---
class ClienteResponse(BaseModel):
    id: int
    nombre: str
    tipo_documento: str
    numero_documento: str | None = None
    telefono: str
    email: str
    direccion: str
    notas: str
    expedientes_count: int = 0
    expedientes_activos: int = 0
    created_at: datetime
    updated_at: datetime


class ClienteCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=150)
    tipo_documento: TipoDocumento = "DNI"
    numero_documento: str | None = Field(default=None, max_length=20)
    telefono: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=150)
    direccion: str = Field(default="", max_length=200)
    notas: str = Field(default="", max_length=500)


class ClienteUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    tipo_documento: TipoDocumento | None = None
    numero_documento: str | None = Field(default=None, max_length=20)
    telefono: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    direccion: str | None = Field(default=None, max_length=200)
    notas: str | None = Field(default=None, max_length=500)


async def _fetch_cliente(
    db: asyncpg.Connection, cliente_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"""
        {CLIENTE_SELECT}
        WHERE c.id = $1 AND c.estudio_id = $2
        GROUP BY c.id
        """,
        cliente_id,
        estudio_id,
    )
    return dict(row) if row else None


def _limpiar_documento(numero: str | None) -> str | None:
    return (numero or "").strip() or None


# --- Endpoints ---
@router.get(
    "/",
    response_model=list[ClienteResponse],
    summary="Listar o buscar clientes del estudio",
)
async def listar_clientes(
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["c.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                c.nombre ILIKE ${len(params)}
                OR c.numero_documento ILIKE ${len(params)}
                OR c.telefono ILIKE ${len(params)}
                OR c.email ILIKE ${len(params)}
            )"""
        )

    rows = await db.fetch(
        f"""
        {CLIENTE_SELECT}
        WHERE {' AND '.join(conditions)}
        GROUP BY c.id
        ORDER BY c.nombre
        """,
        *params,
    )
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=ClienteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un cliente (basta el nombre)",
)
async def crear_cliente(
    data: ClienteCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    nombre = " ".join(data.nombre.split()).strip()
    if not nombre:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre del cliente es obligatorio",
        )

    try:
        cliente_id = await db.fetchval(
            """
            INSERT INTO cliente
                (estudio_id, nombre, nombre_normalizado, tipo_documento,
                 numero_documento, telefono, email, direccion, notas)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING id
            """,
            estudio_id,
            nombre,
            normalizar_nombre(nombre),
            data.tipo_documento,
            _limpiar_documento(data.numero_documento),
            data.telefono.strip(),
            data.email.strip(),
            data.direccion.strip(),
            data.notas.strip(),
        )
    except asyncpg.UniqueViolationError as exc:
        if exc.constraint_name == "uq_cliente_documento_estudio":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe un cliente con ese documento en el estudio",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un cliente con ese nombre en el estudio",
        )

    cliente = await _fetch_cliente(db, cliente_id, estudio_id)
    await registrar_auditoria(
        db, current_user, "crear", "cliente", cliente_id, cliente["nombre"]
    )
    return cliente


@router.get(
    "/{cliente_id}",
    response_model=ClienteResponse,
    summary="Obtener la ficha de un cliente",
)
async def obtener_cliente(
    cliente_id: int,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    cliente = await _fetch_cliente(
        db, cliente_id, current_user["estudio_id"]
    )
    if not cliente:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado",
        )
    return cliente


@router.patch(
    "/{cliente_id}",
    response_model=ClienteResponse,
    summary="Actualizar los datos de un cliente",
)
async def actualizar_cliente(
    cliente_id: int,
    data: ClienteUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    existe = await db.fetchval(
        "SELECT 1 FROM cliente WHERE id = $1 AND estudio_id = $2",
        cliente_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado",
        )

    fields: list[str] = []
    params: list[object] = []
    cambios: list[str] = []

    def add(column: str, value: object, etiqueta: str) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")
        cambios.append(etiqueta)

    if data.nombre is not None:
        nombre = " ".join(data.nombre.split()).strip()
        if not nombre:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El nombre del cliente es obligatorio",
            )
        add("nombre", nombre, "nombre")
        add("nombre_normalizado", normalizar_nombre(nombre), "nombre")

    if data.tipo_documento is not None:
        add("tipo_documento", data.tipo_documento, "tipo de documento")
    if data.numero_documento is not None:
        add(
            "numero_documento",
            _limpiar_documento(data.numero_documento),
            "documento",
        )
    if data.telefono is not None:
        add("telefono", data.telefono.strip(), "teléfono")
    if data.email is not None:
        add("email", data.email.strip(), "correo")
    if data.direccion is not None:
        add("direccion", data.direccion.strip(), "dirección")
    if data.notas is not None:
        add("notas", data.notas.strip(), "notas")

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No hay cambios para aplicar",
        )

    params.append(cliente_id)
    params.append(estudio_id)
    try:
        await db.execute(
            f"""
            UPDATE cliente
            SET {', '.join(fields)}, updated_at = NOW()
            WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
            """,
            *params,
        )
    except asyncpg.UniqueViolationError as exc:
        if exc.constraint_name == "uq_cliente_documento_estudio":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe un cliente con ese documento en el estudio",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un cliente con ese nombre en el estudio",
        )

    # Evita duplicar "nombre" cuando se actualizó junto con su clave.
    etiquetas = list(dict.fromkeys(cambios))
    cliente = await _fetch_cliente(db, cliente_id, estudio_id)
    await registrar_auditoria(
        db,
        current_user,
        "actualizar",
        "cliente",
        cliente_id,
        "Campos actualizados: " + ", ".join(etiquetas),
    )
    return cliente
