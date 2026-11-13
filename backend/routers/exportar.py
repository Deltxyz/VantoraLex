from datetime import date, datetime
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, Query, Response

from database.database import get_db
from routers.honorarios import HONORARIO_SELECT
from services.exportacion import (
    Columna,
    construir_pdf,
    construir_xlsx,
    nombre_archivo,
)
from services.security import require_role

router = APIRouter(prefix="/exportar", tags=["Exportaciones"])

Formato = Literal["xlsx", "pdf"]
PlazoFiltro = Literal["pendiente", "cumplido", "vencido"]
HonorarioFiltro = Literal["pendiente", "parcial", "pagado", "vencido"]

LECTORES = ["administrador", "abogado", "asistente"]

MEDIA_TYPES = {
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ),
    "pdf": "application/pdf",
}


def _respuesta(
    recurso: str,
    formato: Formato,
    titulo: str,
    columnas: list[Columna],
    filas: list[dict],
    subtitulo: str,
) -> Response:
    contenido = (
        construir_xlsx(titulo, columnas, filas, subtitulo)
        if formato == "xlsx"
        else construir_pdf(titulo, columnas, filas, subtitulo)
    )
    archivo = nombre_archivo(recurso, formato)
    return Response(
        content=contenido,
        media_type=MEDIA_TYPES[formato],
        headers={"Content-Disposition": f'attachment; filename="{archivo}"'},
    )


def _subtitulo(estudio_nombre: str) -> str:
    generado = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"{estudio_nombre} · Generado el {generado}"


EXPEDIENTES_COLUMNAS: list[Columna] = [
    ("Código", "codigo", 18),
    ("Cliente", "cliente", 30),
    ("Documento", "cliente_documento", 16),
    ("Materia", "materia", 22),
    ("Juzgado", "juzgado", 28),
    ("Estado", "estado", 12),
    ("Plazos pendientes", "plazos_pendientes", 12),
    ("Próximo vencimiento", "proximo_vencimiento", 16),
]

CLIENTES_COLUMNAS: list[Columna] = [
    ("Cliente", "nombre", 30),
    ("Tipo doc.", "tipo_documento", 10),
    ("Documento", "numero_documento", 16),
    ("Teléfono", "telefono", 14),
    ("Correo", "email", 28),
    ("Dirección", "direccion", 34),
    ("Expedientes", "expedientes_count", 12),
    ("Activos", "expedientes_activos", 10),
]

PLAZOS_COLUMNAS: list[Columna] = [
    ("Expediente", "expediente_codigo", 18),
    ("Cliente", "expediente_cliente", 28),
    ("Descripción", "descripcion", 36),
    ("Tipo", "tipo", 14),
    ("Vencimiento", "fecha_vencimiento", 14),
    ("Estado", "estado", 12),
    ("Días restantes", "dias_restantes", 12),
    ("Responsable", "responsable", 24),
]

HONORARIOS_COLUMNAS: list[Columna] = [
    ("Cliente", "cliente", 26),
    ("Expediente", "expediente_codigo", 16),
    ("Concepto", "concepto", 32),
    ("Total", "monto_total", 12),
    ("Pagado", "monto_pagado", 12),
    ("Saldo", "saldo", 12),
    ("Emisión", "fecha_emision", 12),
    ("Vencimiento", "fecha_vencimiento", 12),
    ("Estado", "estado", 12),
    ("Comprobante", "comprobante", 20),
]


@router.get(
    "/expedientes",
    summary="Exportar el listado de expedientes a Excel o PDF",
)
async def exportar_expedientes(
    formato: Formato = Query(default="xlsx"),
    estado: Literal["activo", "archivado"] | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["e.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if estado:
        params.append(estado)
        conditions.append(f"e.estado = ${len(params)}")
    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                e.codigo ILIKE ${len(params)}
                OR e.materia ILIKE ${len(params)}
                OR e.juzgado ILIKE ${len(params)}
                OR c.nombre ILIKE ${len(params)}
                OR c.numero_documento ILIKE ${len(params)}
            )"""
        )

    rows = await db.fetch(
        f"""
        SELECT e.codigo, c.nombre AS cliente,
               c.numero_documento AS cliente_documento,
               e.materia, e.juzgado, e.estado,
               COUNT(p.id) FILTER (WHERE p.estado = 'pendiente')::int
                   AS plazos_pendientes,
               MIN(p.fecha_vencimiento) FILTER (WHERE p.estado = 'pendiente')
                   AS proximo_vencimiento
        FROM expediente e
        JOIN cliente c
            ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
        LEFT JOIN plazo p
            ON p.expediente_id = e.id AND p.estudio_id = e.estudio_id
        WHERE {' AND '.join(conditions)}
        GROUP BY e.id, c.id
        ORDER BY (e.estado = 'archivado'), e.codigo
        """,
        *params,
    )
    filas = [dict(row) for row in rows]
    for fila in filas:
        fila["estado"] = (
            "Activo" if fila["estado"] == "activo" else "Archivado"
        )

    return _respuesta(
        "expedientes",
        formato,
        "Expedientes",
        EXPEDIENTES_COLUMNAS,
        filas,
        _subtitulo(current_user["estudio_nombre"]),
    )


@router.get(
    "/clientes",
    summary="Exportar el listado de clientes a Excel o PDF",
)
async def exportar_clientes(
    formato: Formato = Query(default="xlsx"),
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
        SELECT c.nombre, c.tipo_documento, c.numero_documento, c.telefono,
               c.email, c.direccion,
               COUNT(e.id)::int AS expedientes_count,
               COUNT(e.id) FILTER (WHERE e.estado = 'activo')::int
                   AS expedientes_activos
        FROM cliente c
        LEFT JOIN expediente e
            ON e.cliente_id = c.id AND e.estudio_id = c.estudio_id
        WHERE {' AND '.join(conditions)}
        GROUP BY c.id
        ORDER BY c.nombre
        """,
        *params,
    )
    return _respuesta(
        "clientes",
        formato,
        "Clientes",
        CLIENTES_COLUMNAS,
        [dict(row) for row in rows],
        _subtitulo(current_user["estudio_nombre"]),
    )


@router.get(
    "/plazos",
    summary="Exportar el listado de plazos a Excel o PDF",
)
async def exportar_plazos(
    formato: Formato = Query(default="xlsx"),
    estado: PlazoFiltro | None = Query(default=None),
    expediente_id: int | None = Query(default=None),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["p.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if estado == "vencido":
        conditions.append(
            "p.estado = 'pendiente' AND p.fecha_vencimiento < CURRENT_DATE"
        )
    elif estado:
        params.append(estado)
        conditions.append(f"p.estado = ${len(params)}")
    if expediente_id is not None:
        params.append(expediente_id)
        conditions.append(f"p.expediente_id = ${len(params)}")
    if desde is not None:
        params.append(desde)
        conditions.append(f"p.fecha_vencimiento >= ${len(params)}")
    if hasta is not None:
        params.append(hasta)
        conditions.append(f"p.fecha_vencimiento <= ${len(params)}")
    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                p.descripcion ILIKE ${len(params)}
                OR e.codigo ILIKE ${len(params)}
                OR c.nombre ILIKE ${len(params)}
            )"""
        )

    rows = await db.fetch(
        f"""
        SELECT e.codigo AS expediente_codigo,
               c.nombre AS expediente_cliente,
               p.descripcion, p.tipo, p.fecha_vencimiento, p.estado,
               (p.fecha_vencimiento - CURRENT_DATE) AS dias_restantes,
               NULLIF(
                   TRIM(CONCAT_WS(' ', u.nombres, u.apellidos)), ''
               ) AS responsable
        FROM plazo p
        JOIN expediente e
            ON e.id = p.expediente_id AND e.estudio_id = p.estudio_id
        JOIN cliente c
            ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
        LEFT JOIN "user" u
            ON u.id = p.responsable_id AND u.estudio_id = p.estudio_id
        WHERE {' AND '.join(conditions)}
        ORDER BY
            (p.estado = 'cumplido'),
            p.fecha_vencimiento ASC,
            p.id DESC
        """,
        *params,
    )
    filas = [dict(row) for row in rows]
    for fila in filas:
        fila["estado"] = (
            "Pendiente" if fila["estado"] == "pendiente" else "Cumplido"
        )

    return _respuesta(
        "plazos",
        formato,
        "Plazos fatales",
        PLAZOS_COLUMNAS,
        filas,
        _subtitulo(current_user["estudio_nombre"]),
    )


@router.get(
    "/honorarios",
    summary="Exportar la cartera de honorarios a Excel o PDF",
)
async def exportar_honorarios(
    formato: Formato = Query(default="xlsx"),
    estado: HonorarioFiltro | None = Query(default=None),
    cliente_id: int | None = Query(default=None),
    expediente_id: int | None = Query(default=None),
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
        having.append("COALESCE(SUM(p.monto), 0) >= h.monto_total")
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
        ORDER BY h.fecha_vencimiento ASC, h.id DESC
        """,
        *params,
    )

    filas = []
    for row in rows:
        fila = dict(row)
        comprobante = fila.get("comprobante_numero") or ""
        tipo = fila.get("comprobante_tipo") or "ninguno"
        fila["comprobante"] = (
            f"{tipo.replace('_', ' ').title()} {comprobante}".strip()
            if tipo != "ninguno"
            else "Sin comprobante"
        )
        filas.append(fila)

    return _respuesta(
        "honorarios",
        formato,
        "Honorarios y pagos",
        HONORARIOS_COLUMNAS,
        filas,
        _subtitulo(current_user["estudio_nombre"]),
    )
