# routers/plataforma.py
"""Operación del SaaS: planes, suscripciones y cobros manuales.

Este router es el bootstrap del futuro superadmin (funcionalidad 12). El
acceso se controla con `PLATFORM_ADMIN_USERNAMES`; si la variable está vacía,
nadie puede entrar.
"""

from datetime import date, datetime, timedelta
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.security import require_platform_admin
from services.suscripciones import (
    estado_efectivo,
    fin_de_periodo,
    obtener_suscripcion,
)

router = APIRouter(
    prefix="/plataforma",
    tags=["Plataforma"],
    dependencies=[Depends(require_platform_admin)],
)

EstadoSuscripcion = Literal[
    "trial", "activa", "vencida", "suspendida", "cancelada"
]
MetodoPago = Literal[
    "transferencia", "yape", "plin", "tarjeta", "efectivo", "otro"
]


class PlanResponse(BaseModel):
    id: int
    codigo: str
    nombre: str
    descripcion: str
    precio_mensual: float
    limite_usuarios: int | None
    limite_expedientes: int | None
    limite_almacenamiento_mb: int | None
    is_active: bool
    orden: int


class PlanCreate(BaseModel):
    codigo: str = Field(min_length=2, max_length=30, pattern=r"^[a-z0-9_-]+$")
    nombre: str = Field(min_length=2, max_length=80)
    descripcion: str = Field(default="", max_length=300)
    precio_mensual: float = Field(default=0, ge=0)
    limite_usuarios: int | None = Field(default=None, gt=0)
    limite_expedientes: int | None = Field(default=None, gt=0)
    limite_almacenamiento_mb: int | None = Field(default=None, gt=0)
    is_active: bool = True
    orden: int = 0


class PlanUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=80)
    descripcion: str | None = Field(default=None, max_length=300)
    precio_mensual: float | None = Field(default=None, ge=0)
    limite_usuarios: int | None = Field(default=None, gt=0)
    limite_expedientes: int | None = Field(default=None, gt=0)
    limite_almacenamiento_mb: int | None = Field(default=None, gt=0)
    is_active: bool | None = None
    orden: int | None = None


class SuscripcionUpdate(BaseModel):
    plan_id: int | None = None
    estado: EstadoSuscripcion | None = None
    trial_inicio: date | None = None
    trial_fin: date | None = None
    periodo_inicio: date | None = None
    periodo_fin: date | None = None
    notas: str | None = Field(default=None, max_length=500)


class PagoCreate(BaseModel):
    plan_id: int | None = None
    monto: float = Field(gt=0)
    meses: int = Field(default=1, ge=1, le=36)
    metodo: MetodoPago = "transferencia"
    referencia: str = Field(default="", max_length=100)
    notas: str = Field(default="", max_length=500)


class PagoResponse(BaseModel):
    id: int
    monto: float
    moneda: str
    meses: int
    metodo: str
    referencia: str
    periodo_inicio: date
    periodo_fin: date
    estado: str
    notas: str
    created_at: datetime


class EstudioSuscripcionResponse(BaseModel):
    estudio_id: int
    estudio_nombre: str
    estudio_activo: bool
    suscripcion_id: int | None
    plan_id: int | None
    plan_codigo: str | None
    plan_nombre: str | None
    estado: str | None
    estado_efectivo: str | None
    bloqueado: bool
    dias_restantes: int | None
    trial_fin: date | None
    periodo_fin: date | None
    usuarios: int
    expedientes: int
    almacenamiento_mb: float


def _plan_dict(row: asyncpg.Record) -> dict:
    return {
        **dict(row),
        "precio_mensual": float(row["precio_mensual"]),
    }


def _pago_dict(row: asyncpg.Record) -> dict:
    return {
        **dict(row),
        "monto": float(row["monto"]),
    }


def _actor(current_user: dict, estudio_id: int) -> dict:
    """La auditoría del cambio queda en el estudio afectado, no en el del
    operador de plataforma."""
    return {
        "estudio_id": estudio_id,
        "id": current_user["id"],
        "username": current_user["username"],
    }


@router.get(
    "/estudios",
    response_model=list[EstudioSuscripcionResponse],
    summary="Estudios con su plan, estado y uso",
)
async def listar_estudios(db: asyncpg.Connection = Depends(get_db)):
    rows = await db.fetch(
        """
        SELECT e.id AS estudio_id, e.nombre AS estudio_nombre,
               e.is_active AS estudio_activo,
               s.id AS suscripcion_id, s.plan_id, s.estado,
               s.trial_fin, s.periodo_fin,
               p.codigo AS plan_codigo, p.nombre AS plan_nombre,
               (SELECT COUNT(*) FROM "user" u
                WHERE u.estudio_id = e.id AND u.is_active) AS usuarios,
               (SELECT COUNT(*) FROM expediente x
                WHERE x.estudio_id = e.id AND x.estado = 'activo') AS expedientes,
               (SELECT COALESCE(SUM(n.archivo_tamano), 0)
                FROM notificacion_sinoe n
                WHERE n.estudio_id = e.id) AS almacenamiento_bytes
        FROM estudio e
        LEFT JOIN suscripcion s ON s.estudio_id = e.id
        LEFT JOIN plan p ON p.id = s.plan_id
        ORDER BY e.id
        """
    )

    resultado = []
    for row in rows:
        data = dict(row)
        efectivo = estado_efectivo(data) if data["estado"] else None
        bloqueado = efectivo in {"vencida", "suspendida", "cancelada"}
        inicio = data["trial_fin"] if data["estado"] == "trial" else data["periodo_fin"]
        resultado.append(
            {
                "estudio_id": data["estudio_id"],
                "estudio_nombre": data["estudio_nombre"],
                "estudio_activo": data["estudio_activo"],
                "suscripcion_id": data["suscripcion_id"],
                "plan_id": data["plan_id"],
                "plan_codigo": data["plan_codigo"],
                "plan_nombre": data["plan_nombre"],
                "estado": data["estado"],
                "estado_efectivo": efectivo,
                "bloqueado": bloqueado,
                "dias_restantes": (
                    0 if bloqueado or not inicio
                    else max((inicio - date.today()).days, 0)
                ),
                "trial_fin": data["trial_fin"],
                "periodo_fin": data["periodo_fin"],
                "usuarios": int(data["usuarios"]),
                "expedientes": int(data["expedientes"]),
                "almacenamiento_mb": round(
                    int(data["almacenamiento_bytes"] or 0) / (1024 * 1024), 2
                ),
            }
        )
    return resultado


@router.get(
    "/planes",
    response_model=list[PlanResponse],
    summary="Catálogo completo de planes",
)
async def listar_planes(db: asyncpg.Connection = Depends(get_db)):
    rows = await db.fetch(
        """
        SELECT id, codigo, nombre, descripcion, precio_mensual,
               limite_usuarios, limite_expedientes, limite_almacenamiento_mb,
               is_active, orden
        FROM plan
        ORDER BY orden, precio_mensual, id
        """
    )
    return [_plan_dict(row) for row in rows]


@router.post(
    "/planes",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un plan",
)
async def crear_plan(
    data: PlanCreate,
    current_user: dict = Depends(require_platform_admin),
    db: asyncpg.Connection = Depends(get_db),
):
    try:
        row = await db.fetchrow(
            """
            INSERT INTO plan
                (codigo, nombre, descripcion, precio_mensual,
                 limite_usuarios, limite_expedientes, limite_almacenamiento_mb,
                 is_active, orden)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING id, codigo, nombre, descripcion, precio_mensual,
                      limite_usuarios, limite_expedientes,
                      limite_almacenamiento_mb, is_active, orden
            """,
            data.codigo,
            data.nombre,
            data.descripcion,
            data.precio_mensual,
            data.limite_usuarios,
            data.limite_expedientes,
            data.limite_almacenamiento_mb,
            data.is_active,
            data.orden,
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un plan con ese código",
        )

    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "plan",
        row["id"],
        f"Plan creado: {data.codigo}",
    )
    return _plan_dict(row)


@router.patch(
    "/planes/{plan_id}",
    response_model=PlanResponse,
    summary="Editar un plan",
)
async def actualizar_plan(
    plan_id: int,
    data: PlanUpdate,
    current_user: dict = Depends(require_platform_admin),
    db: asyncpg.Connection = Depends(get_db),
):
    fields: list[str] = []
    params: list[object] = []
    cambios: list[str] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")
        cambios.append(column)

    if data.nombre is not None:
        add("nombre", data.nombre)
    if data.descripcion is not None:
        add("descripcion", data.descripcion)
    if data.precio_mensual is not None:
        add("precio_mensual", data.precio_mensual)
    # Los límites se pueden enviar como null para dejarlos ilimitados.
    for campo in (
        "limite_usuarios",
        "limite_expedientes",
        "limite_almacenamiento_mb",
    ):
        if campo in data.model_fields_set:
            add(campo, getattr(data, campo))
    if data.is_active is not None:
        add("is_active", data.is_active)
    if data.orden is not None:
        add("orden", data.orden)

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No hay cambios para aplicar",
        )

    params.append(plan_id)
    row = await db.fetchrow(
        f"""
        UPDATE plan
        SET {', '.join(fields)}, updated_at = NOW()
        WHERE id = ${len(params)}
        RETURNING id, codigo, nombre, descripcion, precio_mensual,
                  limite_usuarios, limite_expedientes,
                  limite_almacenamiento_mb, is_active, orden
        """,
        *params,
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan no encontrado",
        )

    await registrar_auditoria(
        db,
        current_user,
        "actualizar",
        "plan",
        plan_id,
        "Campos actualizados: " + ", ".join(cambios),
    )
    return _plan_dict(row)


@router.patch(
    "/estudios/{estudio_id}/suscripcion",
    summary="Cambiar plan, estado o fechas de la suscripción",
)
async def actualizar_suscripcion(
    estudio_id: int,
    data: SuscripcionUpdate,
    current_user: dict = Depends(require_platform_admin),
    db: asyncpg.Connection = Depends(get_db),
):
    row = await db.fetchrow(
        "SELECT id FROM suscripcion WHERE estudio_id = $1", estudio_id
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El estudio no tiene una suscripción configurada",
        )
    suscripcion_id = row["id"]

    if data.plan_id is not None:
        existe = await db.fetchval("SELECT 1 FROM plan WHERE id = $1", data.plan_id)
        if not existe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Plan inválido",
            )

    fields: list[str] = []
    params: list[object] = []
    cambios: list[str] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")
        cambios.append(column)

    if data.plan_id is not None:
        add("plan_id", data.plan_id)
    if data.estado is not None:
        add("estado", data.estado)
    if data.trial_inicio is not None:
        add("trial_inicio", data.trial_inicio)
    if data.trial_fin is not None:
        add("trial_fin", data.trial_fin)
    if data.periodo_inicio is not None:
        add("periodo_inicio", data.periodo_inicio)
    if data.periodo_fin is not None:
        add("periodo_fin", data.periodo_fin)
    if data.notas is not None:
        add("notas", data.notas)

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No hay cambios para aplicar",
        )

    params.append(suscripcion_id)
    await db.execute(
        f"""
        UPDATE suscripcion
        SET {', '.join(fields)}, updated_at = NOW()
        WHERE id = ${len(params)}
        """,
        *params,
    )

    await registrar_auditoria(
        db,
        _actor(current_user, estudio_id),
        "actualizar",
        "suscripcion",
        suscripcion_id,
        "Campos actualizados: " + ", ".join(cambios),
    )

    actualizada = await obtener_suscripcion(db, estudio_id)
    return actualizada


@router.post(
    "/estudios/{estudio_id}/pagos",
    response_model=PagoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un pago y extender el periodo contratado",
)
async def registrar_pago(
    estudio_id: int,
    data: PagoCreate,
    current_user: dict = Depends(require_platform_admin),
    db: asyncpg.Connection = Depends(get_db),
):
    hoy = date.today()

    if data.plan_id is not None:
        existe = await db.fetchval("SELECT 1 FROM plan WHERE id = $1", data.plan_id)
        if not existe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Plan inválido",
            )

    async with db.transaction():
        row = await db.fetchrow(
            """
            SELECT s.id, s.plan_id, s.estado, s.periodo_inicio, s.periodo_fin,
                   s.trial_fin
            FROM suscripcion s
            WHERE s.estudio_id = $1
            FOR UPDATE
            """,
            estudio_id,
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El estudio no tiene una suscripción configurada",
            )

        suscripcion = dict(row)
        efectivo = estado_efectivo(suscripcion)

        if (
            efectivo == "activa"
            and suscripcion["periodo_fin"]
            and suscripcion["periodo_fin"] >= hoy
        ):
            inicio = suscripcion["periodo_fin"] + timedelta(days=1)
            periodo_inicio = suscripcion["periodo_inicio"] or inicio
        else:
            inicio = hoy
            periodo_inicio = hoy

        fin = fin_de_periodo(inicio, data.meses)

        pago = await db.fetchrow(
            """
            INSERT INTO pago_suscripcion
                (estudio_id, suscripcion_id, monto, meses, metodo,
                 referencia, periodo_inicio, periodo_fin, estado,
                 registrado_por, notas)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'confirmado', $9, $10)
            RETURNING id, monto, moneda, meses, metodo, referencia,
                      periodo_inicio, periodo_fin, estado, notas, created_at
            """,
            estudio_id,
            suscripcion["id"],
            data.monto,
            data.meses,
            data.metodo,
            data.referencia,
            inicio,
            fin,
            current_user["id"],
            data.notas,
        )

        await db.execute(
            """
            UPDATE suscripcion
            SET estado = 'activa', plan_id = $2, periodo_inicio = $3,
                periodo_fin = $4, updated_at = NOW()
            WHERE id = $1
            """,
            suscripcion["id"],
            data.plan_id or suscripcion["plan_id"],
            periodo_inicio,
            fin,
        )

    await registrar_auditoria(
        db,
        _actor(current_user, estudio_id),
        "actualizar",
        "suscripcion",
        suscripcion["id"],
        f"Pago registrado: S/ {data.monto:.2f} por {data.meses} mes(es)",
    )
    return _pago_dict(pago)


@router.get(
    "/estudios/{estudio_id}/pagos",
    response_model=list[PagoResponse],
    summary="Historial de pagos de un estudio",
)
async def listar_pagos_estudio(
    estudio_id: int,
    db: asyncpg.Connection = Depends(get_db),
):
    rows = await db.fetch(
        """
        SELECT id, monto, moneda, meses, metodo, referencia,
               periodo_inicio, periodo_fin, estado, notas, created_at
        FROM pago_suscripcion
        WHERE estudio_id = $1
        ORDER BY created_at DESC
        """,
        estudio_id,
    )
    return [_pago_dict(row) for row in rows]
