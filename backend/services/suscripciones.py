# services/suscripciones.py
"""Reglas de planes, trial y bloqueo por impago.

El estado que se guarda en `suscripcion` es la intención del operador; el
estado **efectivo** se calcula comparando las fechas con hoy. Así un trial o
un periodo pagado vencen solos, sin depender de un cron.
"""

import calendar
from datetime import date, timedelta

import asyncpg
from decouple import config
from fastapi import Depends, HTTPException, Request, status

from database.database import get_db
from services.security import get_current_user

TRIAL_DIAS = int(config("TRIAL_DIAS", default=14))

METODOS_ESCRITURA = {"POST", "PUT", "PATCH", "DELETE"}
ESTADOS_BLOQUEADOS = {"vencida", "suspendida", "cancelada"}

SUSCRIPCION_SELECT = """
    SELECT s.id, s.estudio_id, s.plan_id, s.estado,
           s.trial_inicio, s.trial_fin, s.periodo_inicio, s.periodo_fin,
           s.notas,
           p.codigo AS plan_codigo, p.nombre AS plan_nombre,
           p.descripcion AS plan_descripcion,
           p.precio_mensual, p.limite_usuarios, p.limite_expedientes,
           p.limite_almacenamiento_mb
    FROM suscripcion s
    JOIN plan p ON p.id = s.plan_id
    WHERE s.estudio_id = $1
"""


def estado_efectivo(suscripcion: dict) -> str:
    """Aplica el vencimiento por fecha sobre el estado almacenado."""
    hoy = date.today()
    estado = suscripcion["estado"]

    if estado == "trial":
        fin = suscripcion.get("trial_fin")
        if fin and fin < hoy:
            return "vencida"
    elif estado == "activa":
        fin = suscripcion.get("periodo_fin")
        if fin and fin < hoy:
            return "vencida"

    return estado


def _dias_restantes(suscripcion: dict, efectivo: str) -> int | None:
    if efectivo in ESTADOS_BLOQUEADOS:
        return 0

    fin = (
        suscripcion.get("trial_fin")
        if suscripcion.get("estado") == "trial"
        else suscripcion.get("periodo_fin")
    )
    if not fin:
        return None
    return max((fin - date.today()).days, 0)


async def obtener_suscripcion(
    db: asyncpg.Connection, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(SUSCRIPCION_SELECT, estudio_id)
    if not row:
        return None

    data = dict(row)
    data["estado_efectivo"] = estado_efectivo(data)
    data["dias_restantes"] = _dias_restantes(data, data["estado_efectivo"])
    data["bloqueado"] = data["estado_efectivo"] in ESTADOS_BLOQUEADOS
    return data


async def obtener_uso(db: asyncpg.Connection, estudio_id: int) -> dict:
    """Uso actual del estudio para compararlo con los límites del plan."""
    row = await db.fetchrow(
        """
        SELECT
            (SELECT COUNT(*) FROM "user"
             WHERE estudio_id = $1 AND is_active) AS usuarios,
            (SELECT COUNT(*) FROM expediente
             WHERE estudio_id = $1 AND estado = 'activo') AS expedientes,
            (SELECT COALESCE(SUM(archivo_tamano), 0)
             FROM notificacion_sinoe WHERE estudio_id = $1) AS almacenamiento_bytes
        """,
        estudio_id,
    )
    return dict(row)


def _mensaje_bloqueo(suscripcion: dict) -> str:
    if suscripcion["estado"] == "trial":
        return (
            "El periodo de prueba del estudio terminó. "
            "Activa un plan para volver a editar."
        )
    return (
        "La suscripción del estudio está vencida o suspendida. "
        "El acceso es de solo lectura hasta regularizar el pago."
    )


async def require_suscripcion_activa(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
) -> dict:
    """Dependencia de router: bloquea escrituras si la suscripción venció.

    Las lecturas se mantienen siempre disponibles para que el estudio pueda
    consultar sus datos y regularizar el pago.
    """
    if request.method not in METODOS_ESCRITURA:
        return current_user

    suscripcion = await obtener_suscripcion(db, current_user["estudio_id"])
    if suscripcion and suscripcion["bloqueado"]:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=_mensaje_bloqueo(suscripcion),
        )
    return current_user


async def verificar_limite_usuarios(
    db: asyncpg.Connection, estudio_id: int
) -> None:
    suscripcion = await obtener_suscripcion(db, estudio_id)
    limite = suscripcion["limite_usuarios"] if suscripcion else None
    if limite is None:
        return

    uso = await db.fetchval(
        'SELECT COUNT(*) FROM "user" WHERE estudio_id = $1 AND is_active',
        estudio_id,
    )
    if uso >= limite:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El plan {suscripcion['plan_nombre']} permite {limite} "
                "usuarios activos. Desactiva un usuario o cambia de plan."
            ),
        )


async def capacidad_expedientes(
    db: asyncpg.Connection, estudio_id: int
) -> int | None:
    """Expedientes activos que aún se pueden crear (`None` = ilimitado)."""
    suscripcion = await obtener_suscripcion(db, estudio_id)
    limite = suscripcion["limite_expedientes"] if suscripcion else None
    if limite is None:
        return None

    uso = await db.fetchval(
        """
        SELECT COUNT(*) FROM expediente
        WHERE estudio_id = $1 AND estado = 'activo'
        """,
        estudio_id,
    )
    return max(limite - uso, 0)


async def verificar_limite_expedientes(
    db: asyncpg.Connection, estudio_id: int
) -> None:
    disponibles = await capacidad_expedientes(db, estudio_id)
    if disponibles is not None and disponibles <= 0:
        suscripcion = await obtener_suscripcion(db, estudio_id)
        limite = suscripcion["limite_expedientes"] if suscripcion else 0
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El plan {suscripcion['plan_nombre']} permite {limite} "
                "expedientes activos. Archiva uno o cambia de plan."
            ),
        )


async def verificar_limite_almacenamiento(
    db: asyncpg.Connection, estudio_id: int, bytes_nuevos: int
) -> None:
    suscripcion = await obtener_suscripcion(db, estudio_id)
    limite_mb = suscripcion["limite_almacenamiento_mb"] if suscripcion else None
    if not limite_mb:
        return

    usado = await db.fetchval(
        """
        SELECT COALESCE(SUM(archivo_tamano), 0)
        FROM notificacion_sinoe WHERE estudio_id = $1
        """,
        estudio_id,
    )
    if usado + bytes_nuevos > limite_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"El plan {suscripcion['plan_nombre']} incluye "
                f"{limite_mb} MB de almacenamiento. "
                "Elimina archivos o cambia de plan."
            ),
        )


async def crear_suscripcion_trial(
    db: asyncpg.Connection, estudio_id: int
) -> None:
    """Asigna el plan de prueba a un estudio recién creado."""
    await db.execute(
        """
        INSERT INTO suscripcion
            (estudio_id, plan_id, estado, trial_inicio, trial_fin)
        SELECT $1, p.id, 'trial', CURRENT_DATE,
               (CURRENT_DATE + ($2::int * INTERVAL '1 day'))::date
        FROM plan p
        WHERE p.codigo = 'trial' AND p.is_active
        ON CONFLICT (estudio_id) DO NOTHING
        """,
        estudio_id,
        TRIAL_DIAS,
    )


def sumar_meses(fecha: date, meses: int) -> date:
    """Suma meses calendario ajustando el día al último del mes destino."""
    anio = fecha.year + (fecha.month - 1 + meses) // 12
    mes = (fecha.month - 1 + meses) % 12 + 1
    dia = min(fecha.day, calendar.monthrange(anio, mes)[1])
    return date(anio, mes, dia)


def fin_de_periodo(inicio: date, meses: int) -> date:
    return sumar_meses(inicio, meses) - timedelta(days=1)
