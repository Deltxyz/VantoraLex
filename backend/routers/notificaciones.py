import asyncpg
from datetime import date, datetime
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from database.database import get_db
from services.archivos import eliminar_pdf, guardar_pdf, ruta_absoluta
from services.auditoria import registrar_auditoria
from services.security import require_role
from services.suscripciones import verificar_limite_almacenamiento

router = APIRouter(prefix="/notificaciones", tags=["Buzón SINOE/CEJ"])

NotificacionTipo = Literal[
    "cedula", "resolucion", "auto", "sentencia", "decreto", "otro"
]
NotificacionEstado = Literal["pendiente", "procesada", "archivada"]
ActuacionTipo = Literal[
    "demanda",
    "contestacion",
    "escrito",
    "resolucion",
    "audiencia",
    "notificacion",
    "otro",
]
PlazoTipo = Literal["apelacion", "contestacion", "demanda", "audiencia", "otro"]
GESTORES = ("administrador", "abogado")
LECTORES = list(GESTORES) + ["asistente"]

ESTADO_EXPR = """
    CASE
        WHEN n.archivada THEN 'archivada'
        WHEN n.actuacion_id IS NOT NULL OR n.plazo_id IS NOT NULL
            THEN 'procesada'
        ELSE 'pendiente'
    END
"""

NOTIFICACION_SELECT = f"""
    SELECT n.id, n.estudio_id, n.expediente_id, n.titulo, n.tipo,
           n.fecha_notificacion, n.texto,
           n.archivo_nombre, n.archivo_tamano, n.archivo_mime,
           (n.archivo_ruta IS NOT NULL) AS tiene_archivo,
           n.actuacion_id, n.plazo_id, n.archivada,
           {ESTADO_EXPR} AS estado,
           n.registrado_por,
           NULLIF(
               TRIM(CONCAT_WS(' ', u.nombres, u.apellidos)), ''
           ) AS registrado_por_nombre,
           n.created_at, n.updated_at,
           e.codigo AS expediente_codigo,
           c.nombre AS expediente_cliente
    FROM notificacion_sinoe n
    JOIN expediente e
        ON e.id = n.expediente_id AND e.estudio_id = n.estudio_id
    JOIN cliente c
        ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
    LEFT JOIN "user" u
        ON u.id = n.registrado_por AND u.estudio_id = n.estudio_id
"""


# --- Schemas ---
class NotificacionSinoeResponse(BaseModel):
    id: int
    estudio_id: int
    expediente_id: int
    expediente_codigo: str
    expediente_cliente: str
    titulo: str
    tipo: str
    fecha_notificacion: date
    texto: str
    archivo_nombre: str | None = None
    archivo_tamano: int | None = None
    archivo_mime: str | None = None
    tiene_archivo: bool
    actuacion_id: int | None = None
    plazo_id: int | None = None
    archivada: bool
    estado: str
    registrado_por: int | None = None
    registrado_por_nombre: str | None = None
    created_at: datetime
    updated_at: datetime


class NotificacionSinoeUpdate(BaseModel):
    expediente_id: int | None = None
    titulo: str | None = Field(default=None, min_length=3, max_length=200)
    tipo: NotificacionTipo | None = None
    fecha_notificacion: date | None = None
    texto: str | None = Field(default=None, max_length=50000)
    archivada: bool | None = None


class NotificacionSinoeResumen(BaseModel):
    total: int
    pendientes: int
    procesadas: int
    archivadas: int
    con_archivo: int


class ActuacionDesdeNotificacion(BaseModel):
    fecha: date | None = None
    tipo: ActuacionTipo = "notificacion"
    descripcion: str | None = Field(default=None, max_length=500)
    responsable_id: int | None = None


class PlazoDesdeNotificacion(BaseModel):
    descripcion: str | None = Field(default=None, max_length=200)
    tipo: PlazoTipo = "otro"
    fecha_vencimiento: date
    responsable_id: int | None = None


class ConvertirNotificacion(BaseModel):
    crear_actuacion: bool = True
    actuacion: ActuacionDesdeNotificacion | None = None
    crear_plazo: bool = False
    plazo: PlazoDesdeNotificacion | None = None


async def _fetch_notificacion(
    db: asyncpg.Connection, notificacion_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"""
        {NOTIFICACION_SELECT}
        WHERE n.id = $1 AND n.estudio_id = $2
        """,
        notificacion_id,
        estudio_id,
    )
    return dict(row) if row else None


async def _validar_expediente(
    db: asyncpg.Connection, expediente_id: int, estudio_id: int
) -> str:
    estado = await db.fetchval(
        "SELECT estado FROM expediente WHERE id = $1 AND estudio_id = $2",
        expediente_id,
        estudio_id,
    )
    if not estado:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expediente inválido para este estudio",
        )
    return estado


async def _validar_responsable(
    db: asyncpg.Connection, responsable_id: int | None, estudio_id: int
) -> None:
    if responsable_id is None:
        return
    existe = await db.fetchval(
        'SELECT 1 FROM "user" WHERE id = $1 AND estudio_id = $2 AND is_active',
        responsable_id,
        estudio_id,
    )
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Responsable inválido para este estudio",
        )


def _descripcion(valor: str | None, respaldo: str, maximo: int) -> str:
    return (valor or respaldo).strip()[:maximo]


#### ENDPOINTS ####
# Las rutas estáticas (/resumen) van antes de /{notificacion_id}.
@router.get(
    "/resumen",
    response_model=NotificacionSinoeResumen,
    summary="Resumen del buzón del estudio",
)
async def resumen_buzon(
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    row = await db.fetchrow(
        f"""
        SELECT COUNT(*)::int AS total,
               COUNT(*) FILTER (WHERE {ESTADO_EXPR} = 'pendiente')::int
                   AS pendientes,
               COUNT(*) FILTER (WHERE {ESTADO_EXPR} = 'procesada')::int
                   AS procesadas,
               COUNT(*) FILTER (WHERE {ESTADO_EXPR} = 'archivada')::int
                   AS archivadas,
               COUNT(*) FILTER (WHERE n.archivo_ruta IS NOT NULL)::int
                   AS con_archivo
        FROM notificacion_sinoe n
        WHERE n.estudio_id = $1
        """,
        current_user["estudio_id"],
    )
    return dict(row)


@router.get(
    "/",
    response_model=list[NotificacionSinoeResponse],
    summary="Listar las notificaciones del buzón",
)
async def listar_notificaciones(
    estado: NotificacionEstado | None = Query(default=None),
    expediente_id: int | None = Query(default=None),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, ge=1, le=500),
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["n.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if estado:
        params.append(estado)
        conditions.append(f"({ESTADO_EXPR}) = ${len(params)}")

    if expediente_id is not None:
        params.append(expediente_id)
        conditions.append(f"n.expediente_id = ${len(params)}")

    if desde is not None:
        params.append(desde)
        conditions.append(f"n.fecha_notificacion >= ${len(params)}")

    if hasta is not None:
        params.append(hasta)
        conditions.append(f"n.fecha_notificacion <= ${len(params)}")

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                n.titulo ILIKE ${len(params)}
                OR n.texto ILIKE ${len(params)}
                OR n.archivo_nombre ILIKE ${len(params)}
                OR e.codigo ILIKE ${len(params)}
                OR c.nombre ILIKE ${len(params)}
            )"""
        )

    params.append(limit)
    rows = await db.fetch(
        f"""
        {NOTIFICACION_SELECT}
        WHERE {' AND '.join(conditions)}
        ORDER BY
            ({ESTADO_EXPR} = 'pendiente') DESC,
            n.fecha_notificacion DESC,
            n.id DESC
        LIMIT ${len(params)}
        """,
        *params,
    )
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=NotificacionSinoeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una notificación (PDF o texto)",
)
async def crear_notificacion(
    expediente_id: int = Form(...),
    titulo: str = Form(..., min_length=3, max_length=200),
    tipo: NotificacionTipo = Form(default="cedula"),
    fecha_notificacion: date | None = Form(default=None),
    texto: str = Form(default="", max_length=50000),
    archivo: UploadFile | None = File(default=None),
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    await _validar_expediente(db, expediente_id, estudio_id)

    texto_limpio = texto.strip()
    tiene_archivo = bool(archivo and archivo.filename)
    if not tiene_archivo and not texto_limpio:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sube un PDF o pega el texto de la notificación",
        )

    metadatos: dict = {
        "archivo_nombre": None,
        "archivo_ruta": None,
        "archivo_tamano": None,
        "archivo_mime": None,
    }
    if tiene_archivo and archivo is not None:
        if archivo.size:
            await verificar_limite_almacenamiento(db, estudio_id, archivo.size)
        metadatos = await guardar_pdf(archivo, estudio_id)

    try:
        notificacion_id = await db.fetchval(
            """
            INSERT INTO notificacion_sinoe
                (estudio_id, expediente_id, titulo, tipo, fecha_notificacion,
                 texto, archivo_nombre, archivo_ruta, archivo_tamano,
                 archivo_mime, registrado_por)
            VALUES ($1, $2, $3, $4, COALESCE($5, CURRENT_DATE), $6, $7, $8,
                    $9, $10, $11)
            RETURNING id
            """,
            estudio_id,
            expediente_id,
            titulo.strip(),
            tipo,
            fecha_notificacion,
            texto_limpio,
            metadatos["archivo_nombre"],
            metadatos["archivo_ruta"],
            metadatos["archivo_tamano"],
            metadatos["archivo_mime"],
            current_user["id"],
        )
    except Exception:
        await eliminar_pdf(metadatos["archivo_ruta"])
        raise

    notificacion = await _fetch_notificacion(db, notificacion_id, estudio_id)
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "notificacion_sinoe",
        notificacion_id,
        f"{notificacion['expediente_codigo']} · {titulo.strip()}",
    )
    return notificacion


@router.get(
    "/{notificacion_id}",
    response_model=NotificacionSinoeResponse,
    summary="Obtener una notificación del buzón",
)
async def obtener_notificacion(
    notificacion_id: int,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    notificacion = await _fetch_notificacion(
        db, notificacion_id, current_user["estudio_id"]
    )
    if not notificacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notificación no encontrada",
        )
    return notificacion


@router.get(
    "/{notificacion_id}/archivo",
    summary="Ver o descargar el PDF de la notificación",
)
async def descargar_archivo(
    notificacion_id: int,
    current_user: dict = Depends(require_role(LECTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    row = await db.fetchrow(
        """
        SELECT archivo_nombre, archivo_ruta
        FROM notificacion_sinoe
        WHERE id = $1 AND estudio_id = $2
        """,
        notificacion_id,
        current_user["estudio_id"],
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notificación no encontrada",
        )
    if not row["archivo_ruta"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La notificación no tiene un archivo adjunto",
        )

    ruta = ruta_absoluta(row["archivo_ruta"])
    if not ruta.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El archivo ya no está disponible en el servidor",
        )

    return FileResponse(
        ruta,
        media_type="application/pdf",
        filename=row["archivo_nombre"] or "notificacion.pdf",
        content_disposition_type="inline",
    )


@router.patch(
    "/{notificacion_id}",
    response_model=NotificacionSinoeResponse,
    summary="Editar o archivar una notificación (administrador o abogado)",
)
async def actualizar_notificacion(
    notificacion_id: int,
    data: NotificacionSinoeUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    actual = await db.fetchrow(
        """
        SELECT expediente_id, texto, archivo_ruta, actuacion_id, plazo_id
        FROM notificacion_sinoe
        WHERE id = $1 AND estudio_id = $2
        """,
        notificacion_id,
        estudio_id,
    )
    if not actual:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notificación no encontrada",
        )

    if (
        data.expediente_id is not None
        and data.expediente_id != actual["expediente_id"]
    ):
        if actual["actuacion_id"] or actual["plazo_id"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "No puedes cambiar el expediente de una notificación "
                    "que ya generó una actuación o un plazo"
                ),
            )
        await _validar_expediente(db, data.expediente_id, estudio_id)

    texto = actual["texto"]
    if data.texto is not None:
        texto = data.texto.strip()
    if not texto and not actual["archivo_ruta"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La notificación necesita un PDF o un texto",
        )

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    if data.expediente_id is not None:
        add("expediente_id", data.expediente_id)
    if data.titulo is not None:
        add("titulo", data.titulo.strip())
    if data.tipo is not None:
        add("tipo", data.tipo)
    if data.fecha_notificacion is not None:
        add("fecha_notificacion", data.fecha_notificacion)
    if data.texto is not None:
        add("texto", texto)
    if data.archivada is not None:
        add("archivada", data.archivada)

    if fields:
        params.append(notificacion_id)
        params.append(estudio_id)
        await db.execute(
            f"""
            UPDATE notificacion_sinoe
            SET {', '.join(fields)}, updated_at = NOW()
            WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
            """,
            *params,
        )

    notificacion = await _fetch_notificacion(db, notificacion_id, estudio_id)
    detalle = (
        "Campos actualizados: " + ", ".join(sorted(data.model_fields_set))
        if data.model_fields_set
        else "Sin cambios"
    )
    await registrar_auditoria(
        db,
        current_user,
        "actualizar",
        "notificacion_sinoe",
        notificacion_id,
        detalle,
    )
    return notificacion


@router.delete(
    "/{notificacion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una notificación sin conversiones (administrador o abogado)",
)
async def eliminar_notificacion(
    notificacion_id: int,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    row = await db.fetchrow(
        """
        SELECT expediente_id, titulo, archivo_ruta, actuacion_id, plazo_id
        FROM notificacion_sinoe
        WHERE id = $1 AND estudio_id = $2
        """,
        notificacion_id,
        estudio_id,
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notificación no encontrada",
        )
    if row["actuacion_id"] or row["plazo_id"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "La notificación ya generó una actuación o un plazo. "
                "Elimina esos registros para poder borrar el documento"
            ),
        )

    await db.execute(
        "DELETE FROM notificacion_sinoe WHERE id = $1 AND estudio_id = $2",
        notificacion_id,
        estudio_id,
    )
    await eliminar_pdf(row["archivo_ruta"])
    await registrar_auditoria(
        db,
        current_user,
        "eliminar",
        "notificacion_sinoe",
        notificacion_id,
        f"Notificación eliminada: {row['titulo']}",
    )
    return None


@router.post(
    "/{notificacion_id}/convertir",
    response_model=NotificacionSinoeResponse,
    summary="Convertir la notificación en actuación y/o plazo",
)
async def convertir_notificacion(
    notificacion_id: int,
    data: ConvertirNotificacion,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    if not data.crear_actuacion and not data.crear_plazo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecciona al menos una conversión: actuación o plazo",
        )

    actuacion_creada: int | None = None
    plazo_creado: int | None = None

    async with db.transaction():
        actual = await db.fetchrow(
            """
            SELECT id, expediente_id, titulo, fecha_notificacion, actuacion_id,
                   plazo_id
            FROM notificacion_sinoe
            WHERE id = $1 AND estudio_id = $2
            FOR UPDATE
            """,
            notificacion_id,
            estudio_id,
        )
        if not actual:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notificación no encontrada",
            )
        if data.crear_actuacion and actual["actuacion_id"] is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La notificación ya generó una actuación",
            )
        if data.crear_plazo and actual["plazo_id"] is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La notificación ya generó un plazo",
            )

        estado_expediente = await _validar_expediente(
            db, actual["expediente_id"], estudio_id
        )

        if data.crear_actuacion:
            config = data.actuacion or ActuacionDesdeNotificacion()
            await _validar_responsable(db, config.responsable_id, estudio_id)
            actuacion_creada = await db.fetchval(
                """
                INSERT INTO actuacion
                    (estudio_id, expediente_id, fecha, tipo, descripcion,
                     responsable_id)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id
                """,
                estudio_id,
                actual["expediente_id"],
                config.fecha or actual["fecha_notificacion"],
                config.tipo,
                _descripcion(config.descripcion, actual["titulo"], 500),
                config.responsable_id,
            )

        if data.crear_plazo:
            if data.plazo is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Indica la fecha de vencimiento del plazo",
                )
            if estado_expediente == "archivado":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "No se pueden registrar plazos en un expediente "
                        "archivado"
                    ),
                )
            await _validar_responsable(
                db, data.plazo.responsable_id, estudio_id
            )
            plazo_creado = await db.fetchval(
                """
                INSERT INTO plazo
                    (estudio_id, expediente_id, descripcion, tipo,
                     fecha_vencimiento, responsable_id)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id
                """,
                estudio_id,
                actual["expediente_id"],
                _descripcion(data.plazo.descripcion, actual["titulo"], 200),
                data.plazo.tipo,
                data.plazo.fecha_vencimiento,
                data.plazo.responsable_id,
            )

        await db.execute(
            """
            UPDATE notificacion_sinoe
            SET actuacion_id = COALESCE($1, actuacion_id),
                plazo_id = COALESCE($2, plazo_id),
                archivada = FALSE,
                updated_at = NOW()
            WHERE id = $3 AND estudio_id = $4
            """,
            actuacion_creada,
            plazo_creado,
            notificacion_id,
            estudio_id,
        )

    if actuacion_creada is not None:
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "actuacion",
            actuacion_creada,
            f"Desde buzón SINOE #{notificacion_id}: {actual['titulo']}",
        )
    if plazo_creado is not None:
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "plazo",
            plazo_creado,
            f"Desde buzón SINOE #{notificacion_id}: {actual['titulo']}",
        )

    await registrar_auditoria(
        db,
        current_user,
        "actualizar",
        "notificacion_sinoe",
        notificacion_id,
        (
            "Conversión: "
            + ", ".join(
                parte
                for parte in (
                    f"actuación #{actuacion_creada}"
                    if actuacion_creada is not None
                    else "",
                    f"plazo #{plazo_creado}" if plazo_creado is not None else "",
                )
                if parte
            )
        ),
    )
    return await _fetch_notificacion(db, notificacion_id, estudio_id)
