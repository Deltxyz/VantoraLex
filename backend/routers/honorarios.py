from datetime import date, datetime
from decimal import Decimal
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.security import require_role

router = APIRouter(prefix="/honorarios", tags=["Honorarios"])

HonorarioEstado = Literal["pendiente", "parcial", "pagado", "vencido"]
ComprobanteTipo = Literal[
    "ninguno", "boleta", "factura", "recibo_honorarios", "otro"
]
PagoMetodo = Literal[
    "efectivo", "transferencia", "yape", "plin", "tarjeta", "cheque", "otro"
]
Agrupacion = Literal["dia", "mes"]

GESTORES = ("administrador", "abogado")
LECTORES = list(GESTORES) + ["asistente"]

HONORARIO_SELECT = """
    SELECT h.id, h.estudio_id, h.cliente_id, c.nombre AS cliente,
           h.expediente_id, e.codigo AS expediente_codigo,
           h.concepto,
           ROUND(h.monto_total, 2)::float8 AS monto_total,
           ROUND(COALESCE(SUM(p.monto), 0), 2)::float8 AS monto_pagado,
           ROUND(
               h.monto_total - COALESCE(SUM(p.monto), 0), 2
           )::float8 AS saldo,
           h.fecha_emision, h.fecha_vencimiento,
           (h.fecha_vencimiento - CURRENT_DATE) AS dias_restantes,
           GREATEST(CURRENT_DATE - h.fecha_vencimiento, 0) AS dias_vencido,
           CASE
               WHEN COALESCE(SUM(p.monto), 0) >= h.monto_total THEN 'pagado'
               WHEN h.fecha_vencimiento < CURRENT_DATE THEN 'vencido'
               WHEN COALESCE(SUM(p.monto), 0) > 0 THEN 'parcial'
               ELSE 'pendiente'
           END AS estado,
           COUNT(p.id)::int AS pagos_count,
           h.comprobante_tipo, h.comprobante_numero, h.notas,
           h.created_at, h.updated_at
    FROM honorario h
    JOIN cliente c
        ON c.id = h.cliente_id AND c.estudio_id = h.estudio_id
    LEFT JOIN expediente e
        ON e.id = h.expediente_id AND e.estudio_id = h.estudio_id
    LEFT JOIN pago p
        ON p.honorario_id = h.id AND p.estudio_id = h.estudio_id
"""

PAGO_SELECT = """
    SELECT p.id, p.estudio_id, p.honorario_id, p.fecha,
           ROUND(p.monto, 2)::float8 AS monto,
           p.metodo, p.referencia, p.comprobante_tipo, p.comprobante_numero,
           p.notas, p.registrado_por,
           NULLIF(
               TRIM(CONCAT_WS(' ', u.nombres, u.apellidos)), ''
           ) AS registrado_por_nombre,
           p.created_at
    FROM pago p
    LEFT JOIN "user" u
        ON u.id = p.registrado_por AND u.estudio_id = p.estudio_id
"""


# --- Schemas ---
class HonorarioResponse(BaseModel):
    id: int
    estudio_id: int
    cliente_id: int
    cliente: str
    expediente_id: int | None = None
    expediente_codigo: str | None = None
    concepto: str
    monto_total: float
    monto_pagado: float
    saldo: float
    fecha_emision: date
    fecha_vencimiento: date
    dias_restantes: int
    dias_vencido: int
    estado: str
    pagos_count: int
    comprobante_tipo: str
    comprobante_numero: str | None = None
    notas: str
    created_at: datetime
    updated_at: datetime


class HonorarioCreate(BaseModel):
    cliente_id: int | None = None
    expediente_id: int | None = None
    concepto: str = Field(min_length=3, max_length=200)
    monto_total: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    fecha_emision: date = Field(default_factory=date.today)
    fecha_vencimiento: date
    comprobante_tipo: ComprobanteTipo = "ninguno"
    comprobante_numero: str | None = Field(default=None, max_length=50)
    notas: str = Field(default="", max_length=500)


class HonorarioUpdate(BaseModel):
    cliente_id: int | None = None
    expediente_id: int | None = None
    concepto: str | None = Field(default=None, min_length=3, max_length=200)
    monto_total: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=2
    )
    fecha_emision: date | None = None
    fecha_vencimiento: date | None = None
    comprobante_tipo: ComprobanteTipo | None = None
    comprobante_numero: str | None = Field(default=None, max_length=50)
    notas: str | None = Field(default=None, max_length=500)


class PagoResponse(BaseModel):
    id: int
    estudio_id: int
    honorario_id: int
    fecha: date
    monto: float
    metodo: str
    referencia: str
    comprobante_tipo: str
    comprobante_numero: str | None = None
    notas: str
    registrado_por: int | None = None
    registrado_por_nombre: str | None = None
    created_at: datetime


class PagoCreate(BaseModel):
    fecha: date = Field(default_factory=date.today)
    monto: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    metodo: PagoMetodo = "efectivo"
    referencia: str = Field(default="", max_length=100)
    comprobante_tipo: ComprobanteTipo = "ninguno"
    comprobante_numero: str | None = Field(default=None, max_length=50)
    notas: str = Field(default="", max_length=500)


class HonorarioResumen(BaseModel):
    total_facturado: float
    total_cobrado: float
    total_por_cobrar: float
    total_vencido: float
    cuentas_pendientes: int
    cuentas_vencidas: int
    cuentas_pagadas: int


class IngresoPeriodo(BaseModel):
    periodo: str
    monto: float
    pagos: int


class IngresoMetodo(BaseModel):
    metodo: str
    monto: float
    pagos: int


class ReporteIngresosResponse(BaseModel):
    desde: date | None = None
    hasta: date | None = None
    agrupacion: str
    total_cobrado: float
    total_pagos: int
    por_periodo: list[IngresoPeriodo]
    por_metodo: list[IngresoMetodo]
    total_facturado: float
    total_por_cobrar: float
    total_vencido: float
    cuentas_pendientes: int
    cuentas_vencidas: int


def _limpiar_comprobante(tipo: str, numero: str | None) -> str | None:
    if tipo == "ninguno":
        return None
    limpio = (numero or "").strip()
    return limpio or None


async def _validar_cliente(
    db: asyncpg.Connection, cliente_id: int, estudio_id: int
) -> None:
    existe = await db.fetchval(
        "SELECT 1 FROM cliente WHERE id = $1 AND estudio_id = $2",
        cliente_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cliente inválido para este estudio",
        )


async def _cliente_de_expediente(
    db: asyncpg.Connection, expediente_id: int, estudio_id: int
) -> int:
    cliente_id = await db.fetchval(
        "SELECT cliente_id FROM expediente WHERE id = $1 AND estudio_id = $2",
        expediente_id,
        estudio_id,
    )
    if cliente_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expediente inválido para este estudio",
        )
    return cliente_id


async def _fetch_honorario(
    db: asyncpg.Connection, honorario_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"""
        {HONORARIO_SELECT}
        WHERE h.id = $1 AND h.estudio_id = $2
        GROUP BY h.id, c.id, e.id
        """,
        honorario_id,
        estudio_id,
    )
    return dict(row) if row else None


async def _fetch_pago(
    db: asyncpg.Connection, pago_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"{PAGO_SELECT} WHERE p.id = $1 AND p.estudio_id = $2",
        pago_id,
        estudio_id,
    )
    return dict(row) if row else None


async def _resumen_cartera(
    db: asyncpg.Connection, estudio_id: int
) -> dict:
    row = await db.fetchrow(
        """
        SELECT
            ROUND(COALESCE(SUM(h.monto_total), 0), 2)::float8
                AS total_facturado,
            ROUND(COALESCE(SUM(cobrado.pagado), 0), 2)::float8
                AS total_cobrado,
            ROUND(
                COALESCE(SUM(h.monto_total - cobrado.pagado), 0), 2
            )::float8 AS total_por_cobrar,
            ROUND(
                COALESCE(SUM(
                    CASE
                        WHEN h.monto_total - cobrado.pagado > 0
                             AND h.fecha_vencimiento < CURRENT_DATE
                        THEN h.monto_total - cobrado.pagado
                        ELSE 0
                    END
                ), 0), 2
            )::float8 AS total_vencido,
            COUNT(*) FILTER (
                WHERE h.monto_total - cobrado.pagado > 0
            )::int AS cuentas_pendientes,
            COUNT(*) FILTER (
                WHERE h.monto_total - cobrado.pagado > 0
                  AND h.fecha_vencimiento < CURRENT_DATE
            )::int AS cuentas_vencidas,
            COUNT(*) FILTER (
                WHERE cobrado.pagado >= h.monto_total
            )::int AS cuentas_pagadas
        FROM honorario h
        JOIN LATERAL (
            SELECT COALESCE(SUM(p.monto), 0) AS pagado
            FROM pago p
            WHERE p.honorario_id = h.id AND p.estudio_id = h.estudio_id
        ) cobrado ON TRUE
        WHERE h.estudio_id = $1
        """,
        estudio_id,
    )
    return dict(row)


#### ENDPOINTS ####
# Las rutas estáticas (/resumen, /reportes/ingresos) van antes de
# /{honorario_id}; de lo contrario FastAPI intenta convertir "resumen" a int.
@router.get(
    "/resumen",
    response_model=HonorarioResumen,
    summary="Resumen de cartera del estudio",
)
async def resumen_cartera(
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    return await _resumen_cartera(db, current_user["estudio_id"])


@router.get(
    "/reportes/ingresos",
    response_model=ReporteIngresosResponse,
    summary="Reporte de ingresos y cartera del estudio",
)
async def reporte_ingresos(
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    agrupacion: Agrupacion = Query(default="mes"),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    conditions = ["p.estudio_id = $1"]
    params: list[object] = [estudio_id]

    if desde is not None:
        params.append(desde)
        conditions.append(f"p.fecha >= ${len(params)}")
    if hasta is not None:
        params.append(hasta)
        conditions.append(f"p.fecha <= ${len(params)}")

    where = " AND ".join(conditions)

    total = await db.fetchrow(
        f"""
        SELECT ROUND(COALESCE(SUM(p.monto), 0), 2)::float8 AS total_cobrado,
               COUNT(*)::int AS total_pagos
        FROM pago p
        WHERE {where}
        """,
        *params,
    )

    if agrupacion == "dia":
        periodo_expr = "TO_CHAR(p.fecha, 'YYYY-MM-DD')"
    else:
        periodo_expr = "TO_CHAR(DATE_TRUNC('month', p.fecha), 'YYYY-MM')"

    periodos = await db.fetch(
        f"""
        SELECT {periodo_expr} AS periodo,
               ROUND(SUM(p.monto), 2)::float8 AS monto,
               COUNT(*)::int AS pagos
        FROM pago p
        WHERE {where}
        GROUP BY 1
        ORDER BY 1
        """,
        *params,
    )

    metodos = await db.fetch(
        f"""
        SELECT p.metodo,
               ROUND(SUM(p.monto), 2)::float8 AS monto,
               COUNT(*)::int AS pagos
        FROM pago p
        WHERE {where}
        GROUP BY p.metodo
        ORDER BY monto DESC, p.metodo
        """,
        *params,
    )

    cartera = await _resumen_cartera(db, estudio_id)
    return {
        "desde": desde,
        "hasta": hasta,
        "agrupacion": agrupacion,
        "total_cobrado": total["total_cobrado"],
        "total_pagos": total["total_pagos"],
        "por_periodo": [dict(r) for r in periodos],
        "por_metodo": [dict(r) for r in metodos],
        "total_facturado": cartera["total_facturado"],
        "total_por_cobrar": cartera["total_por_cobrar"],
        "total_vencido": cartera["total_vencido"],
        "cuentas_pendientes": cartera["cuentas_pendientes"],
        "cuentas_vencidas": cartera["cuentas_vencidas"],
    }


@router.get(
    "/",
    response_model=list[HonorarioResponse],
    summary="Listar cuentas por cobrar del estudio",
)
async def listar_honorarios(
    estado: HonorarioEstado | None = Query(default=None),
    cliente_id: int | None = Query(default=None),
    expediente_id: int | None = Query(default=None),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["h.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]
    having: list[str] = []

    if cliente_id is not None:
        params.append(cliente_id)
        conditions.append(f"h.cliente_id = ${len(params)}")

    if expediente_id is not None:
        params.append(expediente_id)
        conditions.append(f"h.expediente_id = ${len(params)}")

    if desde is not None:
        params.append(desde)
        conditions.append(f"h.fecha_vencimiento >= ${len(params)}")

    if hasta is not None:
        params.append(hasta)
        conditions.append(f"h.fecha_vencimiento <= ${len(params)}")

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                h.concepto ILIKE ${len(params)}
                OR c.nombre ILIKE ${len(params)}
                OR e.codigo ILIKE ${len(params)}
                OR h.comprobante_numero ILIKE ${len(params)}
            )"""
        )

    if estado == "pagado":
        having.append(
            "COALESCE(SUM(p.monto), 0) >= h.monto_total"
        )
    elif estado == "vencido":
        having.append(
            "h.fecha_vencimiento < CURRENT_DATE "
            "AND COALESCE(SUM(p.monto), 0) < h.monto_total"
        )
    elif estado == "parcial":
        having.append(
            "COALESCE(SUM(p.monto), 0) > 0 "
            "AND COALESCE(SUM(p.monto), 0) < h.monto_total "
            "AND h.fecha_vencimiento >= CURRENT_DATE"
        )
    elif estado == "pendiente":
        having.append(
            "COALESCE(SUM(p.monto), 0) = 0 "
            "AND h.fecha_vencimiento >= CURRENT_DATE"
        )

    sql_having = f" HAVING {' AND '.join(having)}" if having else ""
    rows = await db.fetch(
        f"""
        {HONORARIO_SELECT}
        WHERE {' AND '.join(conditions)}
        GROUP BY h.id, c.id, e.id
        {sql_having}
        ORDER BY
            (COALESCE(SUM(p.monto), 0) >= h.monto_total),
            (
                h.fecha_vencimiento < CURRENT_DATE
                AND COALESCE(SUM(p.monto), 0) < h.monto_total
            ) DESC,
            h.fecha_vencimiento ASC,
            h.id DESC
        """,
        *params,
    )
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=HonorarioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una cuenta por cobrar (administrador o abogado)",
)
async def crear_honorario(
    data: HonorarioCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    cliente_id = data.cliente_id

    if data.expediente_id is not None:
        cliente_expediente = await _cliente_de_expediente(
            db, data.expediente_id, estudio_id
        )
        if cliente_id is not None and cliente_id != cliente_expediente:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El expediente no pertenece al cliente indicado",
            )
        cliente_id = cliente_expediente

    if cliente_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecciona un cliente o un expediente",
        )

    await _validar_cliente(db, cliente_id, estudio_id)

    honorario_id = await db.fetchval(
        """
        INSERT INTO honorario
            (estudio_id, cliente_id, expediente_id, concepto, monto_total,
             fecha_emision, fecha_vencimiento, comprobante_tipo,
             comprobante_numero, notas)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        RETURNING id
        """,
        estudio_id,
        cliente_id,
        data.expediente_id,
        data.concepto.strip(),
        data.monto_total,
        data.fecha_emision,
        data.fecha_vencimiento,
        data.comprobante_tipo,
        _limpiar_comprobante(
            data.comprobante_tipo, data.comprobante_numero
        ),
        data.notas.strip(),
    )

    honorario = await _fetch_honorario(db, honorario_id, estudio_id)
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "honorario",
        honorario_id,
        f"{honorario['cliente']} · {data.concepto.strip()} · "
        f"S/ {data.monto_total:.2f}",
    )
    return honorario


@router.get(
    "/{honorario_id}",
    response_model=HonorarioResponse,
    summary="Obtener una cuenta por cobrar del estudio",
)
async def obtener_honorario(
    honorario_id: int,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    honorario = await _fetch_honorario(
        db, honorario_id, current_user["estudio_id"]
    )
    if not honorario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Honorario no encontrado",
        )
    return honorario


@router.patch(
    "/{honorario_id}",
    response_model=HonorarioResponse,
    summary="Actualizar una cuenta por cobrar (administrador o abogado)",
)
async def actualizar_honorario(
    honorario_id: int,
    data: HonorarioUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    actual = await db.fetchrow(
        """
        SELECT cliente_id, expediente_id, monto_total, comprobante_tipo,
               comprobante_numero
        FROM honorario
        WHERE id = $1 AND estudio_id = $2
        """,
        honorario_id,
        estudio_id,
    )
    if not actual:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Honorario no encontrado",
        )

    pagado = await db.fetchval(
        """
        SELECT COALESCE(SUM(monto), 0)
        FROM pago
        WHERE honorario_id = $1 AND estudio_id = $2
        """,
        honorario_id,
        estudio_id,
    )
    if data.monto_total is not None and data.monto_total < pagado:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "El monto total no puede ser menor a los pagos ya "
                f"registrados (S/ {pagado:.2f})"
            ),
        )

    cliente_id = actual["cliente_id"]
    expediente_id = actual["expediente_id"]
    toca_vinculos = (
        "cliente_id" in data.model_fields_set
        or "expediente_id" in data.model_fields_set
    )

    if "expediente_id" in data.model_fields_set:
        if data.expediente_id is None:
            expediente_id = None
            if data.cliente_id is not None:
                await _validar_cliente(db, data.cliente_id, estudio_id)
                cliente_id = data.cliente_id
        else:
            cliente_expediente = await _cliente_de_expediente(
                db, data.expediente_id, estudio_id
            )
            if (
                data.cliente_id is not None
                and data.cliente_id != cliente_expediente
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El expediente no pertenece al cliente indicado",
                )
            cliente_id = cliente_expediente
            expediente_id = data.expediente_id
    elif "cliente_id" in data.model_fields_set:
        if data.cliente_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cliente es obligatorio",
            )
        await _validar_cliente(db, data.cliente_id, estudio_id)
        if expediente_id is not None:
            cliente_expediente = await _cliente_de_expediente(
                db, expediente_id, estudio_id
            )
            if cliente_expediente != data.cliente_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "El expediente actual pertenece a otro cliente; "
                        "quítalo antes de cambiarlo"
                    ),
                )
        cliente_id = data.cliente_id

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    if toca_vinculos:
        add("cliente_id", cliente_id)
        add("expediente_id", expediente_id)

    if data.concepto is not None:
        add("concepto", data.concepto.strip())
    if data.monto_total is not None:
        add("monto_total", data.monto_total)
    if data.fecha_emision is not None:
        add("fecha_emision", data.fecha_emision)
    if data.fecha_vencimiento is not None:
        add("fecha_vencimiento", data.fecha_vencimiento)

    toca_comprobante = (
        "comprobante_tipo" in data.model_fields_set
        or "comprobante_numero" in data.model_fields_set
    )
    if toca_comprobante:
        tipo = (
            data.comprobante_tipo
            if data.comprobante_tipo is not None
            else actual["comprobante_tipo"]
        )
        numero = (
            data.comprobante_numero
            if "comprobante_numero" in data.model_fields_set
            else actual["comprobante_numero"]
        )
        add("comprobante_tipo", tipo)
        add("comprobante_numero", _limpiar_comprobante(tipo, numero))

    if data.notas is not None:
        add("notas", data.notas.strip())

    if fields:
        params.append(honorario_id)
        params.append(estudio_id)
        await db.execute(
            f"""
            UPDATE honorario
            SET {', '.join(fields)}, updated_at = NOW()
            WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
            """,
            *params,
        )

    campos = sorted(
        campo
        for campo in data.model_fields_set
        if campo != "comprobante_numero"
        and getattr(data, campo) is not None
    )
    if "comprobante_numero" in data.model_fields_set:
        campos.append("comprobante_numero")

    detalle = (
        "Campos actualizados: " + ", ".join(campos)
        if campos
        else "Sin cambios"
    )
    honorario = await _fetch_honorario(db, honorario_id, estudio_id)
    await registrar_auditoria(
        db, current_user, "actualizar", "honorario", honorario_id, detalle
    )
    return honorario


@router.delete(
    "/{honorario_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una cuenta por cobrar sin pagos (administrador o abogado)",
)
async def eliminar_honorario(
    honorario_id: int,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    pagos = await db.fetchval(
        "SELECT COUNT(*) FROM pago WHERE honorario_id = $1 AND estudio_id = $2",
        honorario_id,
        estudio_id,
    )
    if pagos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "El honorario tiene pagos registrados. Elimina primero "
                "los pagos para poder borrarlo"
            ),
        )

    eliminado = await db.fetchrow(
        """
        DELETE FROM honorario
        WHERE id = $1 AND estudio_id = $2
        RETURNING id, concepto
        """,
        honorario_id,
        estudio_id,
    )
    if not eliminado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Honorario no encontrado",
        )

    await registrar_auditoria(
        db,
        current_user,
        "eliminar",
        "honorario",
        honorario_id,
        f"Honorario eliminado: {eliminado['concepto']}",
    )
    return None


@router.get(
    "/{honorario_id}/pagos",
    response_model=list[PagoResponse],
    summary="Listar los pagos de una cuenta por cobrar",
)
async def listar_pagos(
    honorario_id: int,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    existe = await db.fetchval(
        "SELECT 1 FROM honorario WHERE id = $1 AND estudio_id = $2",
        honorario_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Honorario no encontrado",
        )

    rows = await db.fetch(
        f"""
        {PAGO_SELECT}
        WHERE p.honorario_id = $1 AND p.estudio_id = $2
        ORDER BY p.fecha DESC, p.id DESC
        """,
        honorario_id,
        estudio_id,
    )
    return [dict(r) for r in rows]


@router.post(
    "/{honorario_id}/pagos",
    response_model=PagoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un pago parcial o total (administrador o abogado)",
)
async def crear_pago(
    honorario_id: int,
    data: PagoCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]

    async with db.transaction():
        honorario = await db.fetchrow(
            """
            SELECT id, concepto, monto_total
            FROM honorario
            WHERE id = $1 AND estudio_id = $2
            FOR UPDATE
            """,
            honorario_id,
            estudio_id,
        )
        if not honorario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Honorario no encontrado",
            )

        pagado = await db.fetchval(
            """
            SELECT COALESCE(SUM(monto), 0)
            FROM pago
            WHERE honorario_id = $1 AND estudio_id = $2
            """,
            honorario_id,
            estudio_id,
        )
        saldo = honorario["monto_total"] - pagado
        if saldo <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El honorario ya está pagado por completo",
            )
        if data.monto > saldo:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "El pago supera el saldo pendiente "
                    f"(S/ {saldo:.2f})"
                ),
            )

        pago_id = await db.fetchval(
            """
            INSERT INTO pago
                (estudio_id, honorario_id, fecha, monto, metodo, referencia,
                 comprobante_tipo, comprobante_numero, notas, registrado_por)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            RETURNING id
            """,
            estudio_id,
            honorario_id,
            data.fecha,
            data.monto,
            data.metodo,
            data.referencia.strip(),
            data.comprobante_tipo,
            _limpiar_comprobante(
                data.comprobante_tipo, data.comprobante_numero
            ),
            data.notas.strip(),
            current_user["id"],
        )

    pago = await _fetch_pago(db, pago_id, estudio_id)
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "pago",
        pago_id,
        f"Pago de S/ {data.monto:.2f} para {honorario['concepto']}",
    )
    return pago


@router.delete(
    "/{honorario_id}/pagos/{pago_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar un pago mal registrado (administrador o abogado)",
)
async def eliminar_pago(
    honorario_id: int,
    pago_id: int,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    eliminado = await db.fetchrow(
        """
        DELETE FROM pago
        WHERE id = $1 AND honorario_id = $2 AND estudio_id = $3
        RETURNING id, monto, fecha
        """,
        pago_id,
        honorario_id,
        current_user["estudio_id"],
    )
    if not eliminado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pago no encontrado",
        )

    await registrar_auditoria(
        db,
        current_user,
        "eliminar",
        "pago",
        pago_id,
        f"Pago eliminado: S/ {eliminado['monto']:.2f} "
        f"del {eliminado['fecha']}",
    )
    return None
