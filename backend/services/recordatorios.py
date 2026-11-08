"""Generación de recordatorios in-app de plazos fatales.

Un mismo resumen se calcula para dos tipos de destinatarios:

- cada responsable con plazos asignados dentro de la ventana;
- cada administrador activo del estudio (ve todos los plazos del estudio).

La ejecución es idempotente por ``(usuario, tipo, fecha_referencia)``: si el
cron corre dos veces el mismo día (o la misma semana) no duplica el resumen.
"""

import json
from datetime import date, datetime, timedelta

import asyncpg

try:
    from zoneinfo import ZoneInfo

    TZ_LIMA = ZoneInfo("America/Lima")
except Exception:  # pragma: no cover - contenedor sin tzdata
    TZ_LIMA = None

# tipo -> (valor en BD, días de ventana, título)
TIPOS = {
    "diario": ("resumen_diario", 7, "Resumen diario de plazos"),
    "semanal": ("resumen_semanal", 30, "Resumen semanal de plazos"),
}


def _hoy() -> date:
    """Fecha actual en hora de Perú; cae a la del servidor si falta tzdata."""
    if TZ_LIMA is not None:
        return datetime.now(TZ_LIMA).date()
    return date.today()


def _prioridad(dias_restantes: int) -> str:
    if dias_restantes < 0:
        return "vencido"
    if dias_restantes <= 2:
        return "critico"
    if dias_restantes <= 7:
        return "proximo"
    return "normal"


def _fecha_referencia(tipo: str, hoy: date) -> date:
    """Clave de periodo: el día para el diario y el lunes para el semanal."""
    if tipo == "semanal":
        return hoy - timedelta(days=hoy.weekday())
    return hoy


def _detalle(plazos: list[dict]) -> str:
    vencidos = sum(1 for p in plazos if p["dias_restantes"] < 0)
    criticos = sum(1 for p in plazos if 0 <= p["dias_restantes"] <= 2)
    texto = f"{len(plazos)} plazo(s) por atender"
    if vencidos:
        texto += f" · {vencidos} vencido(s)"
    if criticos:
        texto += f" · {criticos} crítico(s)"
    return texto


async def generar_resumenes(
    db: asyncpg.Connection,
    tipo: str,
    fecha: date | None = None,
    estudio_id: int | None = None,
) -> dict:
    """Crea los resúmenes pendientes y devuelve un conteo de la ejecución.

    ``estudio_id`` limita el proceso a un estudio (disparo manual del admin);
    sin él se procesan todos los estudios (cron global).
    """
    if tipo not in TIPOS:
        raise ValueError(f"Tipo de recordatorio inválido: {tipo}")

    tipo_db, ventana, titulo = TIPOS[tipo]
    hoy = fecha or _hoy()
    limite = hoy + timedelta(days=ventana)
    referencia = _fecha_referencia(tipo, hoy)

    condiciones = ["p.estado = 'pendiente'", "p.fecha_vencimiento <= $1"]
    params: list[object] = [limite]
    if estudio_id is not None:
        params.append(estudio_id)
        condiciones.append(f"p.estudio_id = ${len(params)}")

    rows = await db.fetch(
        f"""
        SELECT p.id, p.estudio_id, p.expediente_id, p.descripcion,
               p.fecha_vencimiento, p.responsable_id,
               e.codigo AS expediente_codigo,
               c.nombre AS expediente_cliente
        FROM plazo p
        JOIN expediente e
            ON e.id = p.expediente_id AND e.estudio_id = p.estudio_id
        JOIN cliente c
            ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
        WHERE {' AND '.join(condiciones)}
        ORDER BY p.fecha_vencimiento ASC, p.id ASC
        """,
        *params,
    )

    por_estudio: dict[int, list[dict]] = {}
    por_responsable: dict[tuple[int, int], list[dict]] = {}

    for row in rows:
        item = dict(row)
        dias = (item["fecha_vencimiento"] - hoy).days
        item["dias_restantes"] = dias
        item["prioridad"] = _prioridad(dias)
        item["fecha_vencimiento"] = item["fecha_vencimiento"].isoformat()
        por_estudio.setdefault(item["estudio_id"], []).append(item)
        if item["responsable_id"] is not None:
            por_responsable.setdefault(
                (item["estudio_id"], item["responsable_id"]), []
            ).append(item)

    condiciones_activos = ["is_active"]
    params_activos: list[object] = []
    if estudio_id is not None:
        params_activos.append(estudio_id)
        condiciones_activos.append(f"estudio_id = ${len(params_activos)}")

    activos_rows = await db.fetch(
        f'SELECT id FROM "user" WHERE {" AND ".join(condiciones_activos)}',
        *params_activos,
    )
    activos = {r["id"] for r in activos_rows}

    condiciones_admin = ["u.is_active", "lower(r.name) = 'administrador'"]
    params_admin: list[object] = []
    if estudio_id is not None:
        params_admin.append(estudio_id)
        condiciones_admin.append(f"u.estudio_id = ${len(params_admin)}")

    admin_rows = await db.fetch(
        f"""
        SELECT u.id AS user_id, u.estudio_id
        FROM "user" u
        JOIN rol r
            ON r.id = u.role_id AND r.estudio_id = u.estudio_id
        WHERE {' AND '.join(condiciones_admin)}
        """,
        *params_admin,
    )
    administradores = {(r["estudio_id"], r["user_id"]) for r in admin_rows}

    destinatarios: dict[tuple[int, int], list[dict]] = {}
    for estudio, user_id in administradores:
        destinatarios[(estudio, user_id)] = por_estudio.get(estudio, [])
    for clave, lista in por_responsable.items():
        if clave[1] in activos:
            destinatarios.setdefault(clave, lista)

    creadas = 0
    for (estudio, user_id), lista in destinatarios.items():
        if not lista:
            continue
        fila = await db.fetchval(
            """
            INSERT INTO notificacion
                (estudio_id, user_id, tipo, titulo, detalle,
                 fecha_referencia, meta)
            VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
            ON CONFLICT (user_id, tipo, fecha_referencia) DO NOTHING
            RETURNING id
            """,
            estudio,
            user_id,
            tipo_db,
            titulo,
            _detalle(lista),
            referencia,
            json.dumps({"plazos": lista, "total": len(lista)}),
        )
        if fila is not None:
            creadas += 1

    con_plazos = sum(1 for lista in destinatarios.values() if lista)
    return {
        "tipo": tipo,
        "fecha_referencia": referencia.isoformat(),
        "destinatarios": con_plazos,
        "creadas": creadas,
        "plazos": len(rows),
    }
