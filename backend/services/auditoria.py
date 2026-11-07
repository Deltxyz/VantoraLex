import logging

import asyncpg

logger = logging.getLogger(__name__)

ACCIONES_VALIDAS = {
    "crear",
    "actualizar",
    "eliminar",
    "login",
    "login_fallido",
}


async def registrar_auditoria(
    db: asyncpg.Connection,
    actor: dict,
    accion: str,
    entidad: str,
    entidad_id: int | None = None,
    detalle: str = "",
) -> None:
    """Registra un movimiento en la bitácora del estudio.

    Es best-effort: un fallo al auditar no debe tumbar la operación principal.
    El `actor` debe incluir `estudio_id`, `id` y `username`; se guarda el
    username como snapshot para que el registro sobreviva a cambios de usuario.
    """
    if accion not in ACCIONES_VALIDAS:
        raise ValueError(f"Acción de auditoría inválida: {accion}")

    try:
        await db.execute(
            """
            INSERT INTO auditoria
                (estudio_id, user_id, username, accion, entidad,
                 entidad_id, detalle)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            actor["estudio_id"],
            actor["id"],
            actor["username"],
            accion,
            entidad,
            entidad_id,
            detalle[:500],
        )
    except Exception:
        logger.exception("No se pudo registrar la auditoría")
