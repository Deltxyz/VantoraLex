# routers/suscripcion.py
"""Consulta del plan, uso y pagos de la suscripción del estudio."""

from datetime import date, datetime

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from database.database import get_db
from services.security import get_current_user, require_role
from services.suscripciones import obtener_suscripcion, obtener_uso

router = APIRouter(prefix="/suscripcion", tags=["Suscripción"])


class PlanResponse(BaseModel):
    id: int
    codigo: str
    nombre: str
    descripcion: str
    precio_mensual: float
    limite_usuarios: int | None
    limite_expedientes: int | None
    limite_almacenamiento_mb: int | None


class UsoResponse(BaseModel):
    usuarios: int
    usuarios_limite: int | None
    expedientes: int
    expedientes_limite: int | None
    almacenamiento_mb: float
    almacenamiento_limite_mb: int | None


class SuscripcionResponse(BaseModel):
    plan: PlanResponse
    estado: str
    estado_efectivo: str
    bloqueado: bool
    dias_restantes: int | None
    trial_inicio: date | None
    trial_fin: date | None
    periodo_inicio: date | None
    periodo_fin: date | None
    uso: UsoResponse


class PagoSuscripcionResponse(BaseModel):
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


def _plan_dict(suscripcion: dict) -> dict:
    return {
        "id": suscripcion["plan_id"],
        "codigo": suscripcion["plan_codigo"],
        "nombre": suscripcion["plan_nombre"],
        "descripcion": suscripcion["plan_descripcion"],
        "precio_mensual": float(suscripcion["precio_mensual"]),
        "limite_usuarios": suscripcion["limite_usuarios"],
        "limite_expedientes": suscripcion["limite_expedientes"],
        "limite_almacenamiento_mb": suscripcion["limite_almacenamiento_mb"],
    }


def _uso_dict(uso: dict, suscripcion: dict) -> dict:
    bytes_usados = int(uso["almacenamiento_bytes"] or 0)
    return {
        "usuarios": int(uso["usuarios"]),
        "usuarios_limite": suscripcion["limite_usuarios"],
        "expedientes": int(uso["expedientes"]),
        "expedientes_limite": suscripcion["limite_expedientes"],
        "almacenamiento_mb": round(bytes_usados / (1024 * 1024), 2),
        "almacenamiento_limite_mb": suscripcion["limite_almacenamiento_mb"],
    }


@router.get(
    "/",
    response_model=SuscripcionResponse,
    summary="Plan, estado y uso actual del estudio",
)
async def obtener_mi_suscripcion(
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    suscripcion = await obtener_suscripcion(db, estudio_id)
    if not suscripcion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El estudio no tiene una suscripción configurada",
        )

    uso = await obtener_uso(db, estudio_id)
    return {
        "plan": _plan_dict(suscripcion),
        "estado": suscripcion["estado"],
        "estado_efectivo": suscripcion["estado_efectivo"],
        "bloqueado": suscripcion["bloqueado"],
        "dias_restantes": suscripcion["dias_restantes"],
        "trial_inicio": suscripcion["trial_inicio"],
        "trial_fin": suscripcion["trial_fin"],
        "periodo_inicio": suscripcion["periodo_inicio"],
        "periodo_fin": suscripcion["periodo_fin"],
        "uso": _uso_dict(uso, suscripcion),
    }


@router.get(
    "/planes",
    response_model=list[PlanResponse],
    summary="Catálogo de planes disponibles",
)
async def listar_planes(
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    rows = await db.fetch(
        """
        SELECT id, codigo, nombre, descripcion, precio_mensual,
               limite_usuarios, limite_expedientes, limite_almacenamiento_mb
        FROM plan
        WHERE is_active
        ORDER BY orden, precio_mensual, id
        """
    )
    return [
        {
            "id": row["id"],
            "codigo": row["codigo"],
            "nombre": row["nombre"],
            "descripcion": row["descripcion"],
            "precio_mensual": float(row["precio_mensual"]),
            "limite_usuarios": row["limite_usuarios"],
            "limite_expedientes": row["limite_expedientes"],
            "limite_almacenamiento_mb": row["limite_almacenamiento_mb"],
        }
        for row in rows
    ]


@router.get(
    "/pagos",
    response_model=list[PagoSuscripcionResponse],
    summary="Historial de pagos de la suscripción (administrador)",
)
async def listar_pagos(
    current_user: dict = Depends(require_role("administrador")),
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
        current_user["estudio_id"],
    )
    return [
        {
            **dict(row),
            "monto": float(row["monto"]),
        }
        for row in rows
    ]
