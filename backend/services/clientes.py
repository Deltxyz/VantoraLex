"""Utilidades compartidas para clientes.

El alta de clientes debe ser inmediata: basta el nombre. Para evitar
duplicados por tildes o espacios ("Juan Perez" / "Juan Pérez") guardamos una
clave normalizada por estudio.
"""

import re
import unicodedata

import asyncpg


def normalizar_nombre(nombre: str) -> str:
    """Devuelve la clave de búsqueda: sin tildes, minúsculas y sin espacios extra."""
    limpio = " ".join(nombre.split())
    sin_acentos = "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", limpio)
        if unicodedata.category(caracter) != "Mn"
    )
    return sin_acentos.lower()


async def obtener_o_crear_cliente(
    db: asyncpg.Connection, estudio_id: int, nombre: str
) -> tuple[int, bool]:
    """Busca un cliente por nombre normalizado y lo crea si no existe.

    Devuelve ``(cliente_id, creado)``. Pensado para el registro rápido desde
    el formulario de expedientes: una sola campo, sin duplicar clientes.
    """
    nombre = " ".join(nombre.split()).strip()
    clave = normalizar_nombre(nombre)

    existente = await db.fetchval(
        """
        SELECT id FROM cliente
        WHERE estudio_id = $1 AND nombre_normalizado = $2
        """,
        estudio_id,
        clave,
    )
    if existente:
        return existente, False

    try:
        cliente_id = await db.fetchval(
            """
            INSERT INTO cliente (estudio_id, nombre, nombre_normalizado)
            VALUES ($1, $2, $3)
            RETURNING id
            """,
            estudio_id,
            nombre,
            clave,
        )
        return cliente_id, True
    except asyncpg.UniqueViolationError:
        # Otra petición lo creó entre la búsqueda y el insert.
        cliente_id = await db.fetchval(
            """
            SELECT id FROM cliente
            WHERE estudio_id = $1 AND nombre_normalizado = $2
            """,
            estudio_id,
            clave,
        )
        return cliente_id, False
