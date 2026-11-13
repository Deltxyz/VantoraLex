import csv
import unicodedata
from datetime import date, datetime
from io import StringIO
from typing import Literal

import asyncpg
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field

from database.database import get_db
from services.auditoria import registrar_auditoria
from services.clientes import normalizar_nombre, obtener_o_crear_cliente
from services.security import require_role
from services.suscripciones import (
    capacidad_expedientes,
    verificar_limite_expedientes,
)

router = APIRouter(prefix="/expedientes", tags=["Expedientes"])

ExpedienteEstado = Literal["activo", "archivado"]
GESTORES = ("administrador", "abogado")

EXPEDIENTE_SELECT = """
    SELECT e.id, e.codigo, e.cliente_id, c.nombre AS cliente,
           c.numero_documento AS cliente_documento,
           e.materia, e.juzgado, e.estado,
           e.created_at, e.updated_at,
           COUNT(p.id) FILTER (WHERE p.estado = 'pendiente')::int
               AS plazos_pendientes,
           MIN(p.fecha_vencimiento) FILTER (WHERE p.estado = 'pendiente')
               AS proximo_vencimiento
    FROM expediente e
    JOIN cliente c
        ON c.id = e.cliente_id AND c.estudio_id = e.estudio_id
    LEFT JOIN plazo p
        ON p.expediente_id = e.id AND p.estudio_id = e.estudio_id
"""


# --- Schemas ---
class ExpedienteResponse(BaseModel):
    id: int
    codigo: str
    cliente_id: int
    cliente: str
    cliente_documento: str | None = None
    materia: str
    juzgado: str
    estado: str
    plazos_pendientes: int = 0
    proximo_vencimiento: date | None = None
    created_at: datetime
    updated_at: datetime


class ExpedienteCreate(BaseModel):
    codigo: str = Field(min_length=2, max_length=50)
    # Se acepta un cliente existente o un nombre para el alta rápida (dedupe).
    cliente_id: int | None = None
    cliente_nombre: str | None = Field(default=None, min_length=2, max_length=150)
    materia: str = Field(min_length=2, max_length=100)
    juzgado: str = Field(default="", max_length=150)
    estado: ExpedienteEstado = "activo"


class ExpedienteUpdate(BaseModel):
    codigo: str | None = Field(default=None, min_length=2, max_length=50)
    cliente_id: int | None = None
    cliente_nombre: str | None = Field(default=None, min_length=2, max_length=150)
    materia: str | None = Field(default=None, min_length=2, max_length=100)
    juzgado: str | None = Field(default=None, max_length=150)
    estado: ExpedienteEstado | None = None


class ImportacionError(BaseModel):
    fila: int
    mensaje: str


class ImportacionResultado(BaseModel):
    total: int
    creados: int
    omitidos: int
    errores: list[ImportacionError] = []


async def _resolver_cliente(
    db: asyncpg.Connection,
    estudio_id: int,
    cliente_id: int | None,
    cliente_nombre: str | None,
) -> tuple[int, bool]:
    """Valida el cliente existente o lo crea al vuelo. Devuelve (id, creado)."""
    if cliente_id is not None:
        existe = await db.fetchval(
            "SELECT 1 FROM cliente WHERE id = $1 AND estudio_id = $2",
            cliente_id,
            estudio_id,
        )
        if not existe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cliente no pertenece al estudio",
            )
        return cliente_id, False

    nombre = (cliente_nombre or "").strip()
    if not nombre:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecciona un cliente o registra su nombre",
        )
    return await obtener_o_crear_cliente(db, estudio_id, nombre)


async def _fetch_expediente(
    db: asyncpg.Connection, expediente_id: int, estudio_id: int
) -> dict | None:
    row = await db.fetchrow(
        f"""
        {EXPEDIENTE_SELECT}
        WHERE e.id = $1 AND e.estudio_id = $2
        GROUP BY e.id, c.id
        """,
        expediente_id,
        estudio_id,
    )
    return dict(row) if row else None


# --- Importación CSV ---
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_CSV_FILAS = 1000
TIPOS_DOCUMENTO = {"DNI", "RUC", "CE", "PASAPORTE", "OTRO"}
ALIAS_COLUMNAS: dict[str, tuple[str, ...]] = {
    "codigo": (
        "codigo",
        "expediente",
        "nro_expediente",
        "numero_expediente",
        "nro_carpeta",
    ),
    "cliente": (
        "cliente",
        "cliente_nombre",
        "nombre_cliente",
        "demandante",
        "demandado",
    ),
    "documento": (
        "documento",
        "numero_documento",
        "nro_documento",
        "dni",
        "ruc",
    ),
    "tipo_documento": ("tipo_documento", "tipo_doc", "tipo"),
    "materia": ("materia", "especialidad"),
    "juzgado": ("juzgado", "sede", "juzgado_sede"),
    "estado": ("estado",),
    "cliente_id": ("cliente_id", "id_cliente"),
}


def _sin_acentos(texto: str) -> str:
    return "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto)
        if unicodedata.category(caracter) != "Mn"
    )


def _normalizar_encabezado(encabezado: str) -> str:
    limpio = _sin_acentos(encabezado or "").strip().lower()
    return "_".join(limpio.replace("-", " ").split())


def _valor(fila: dict[str, str], columna: str) -> str:
    for alias in ALIAS_COLUMNAS[columna]:
        valor = fila.get(alias)
        if valor and str(valor).strip():
            return str(valor).strip()
    return ""


def _tipo_documento(valor: str, numero: str) -> str:
    tipo = _sin_acentos(valor).strip().upper()
    if tipo in TIPOS_DOCUMENTO:
        return tipo
    if numero.isdigit() and len(numero) == 11:
        return "RUC"
    if numero.isdigit() and len(numero) == 8:
        return "DNI"
    return "DNI" if not numero else "OTRO"


async def _cliente_para_importacion(
    db: asyncpg.Connection,
    estudio_id: int,
    nombre: str,
    tipo_documento: str,
    numero_documento: str,
) -> tuple[int, bool]:
    """Busca por documento, luego por nombre y, si no existe, lo crea."""
    if numero_documento:
        existente = await db.fetchval(
            """
            SELECT id FROM cliente
            WHERE estudio_id = $1 AND numero_documento = $2
            """,
            estudio_id,
            numero_documento,
        )
        if existente:
            return existente, False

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
            INSERT INTO cliente
                (estudio_id, nombre, nombre_normalizado, tipo_documento,
                 numero_documento)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id
            """,
            estudio_id,
            nombre,
            clave,
            tipo_documento,
            numero_documento or None,
        )
        return cliente_id, True
    except asyncpg.UniqueViolationError:
        # Otra fila o petición creó el cliente entre la búsqueda y el insert.
        existente = await db.fetchval(
            """
            SELECT id FROM cliente
            WHERE estudio_id = $1
              AND (
                  numero_documento = $2
                  OR nombre_normalizado = $3
              )
            ORDER BY (numero_documento = $2) DESC
            LIMIT 1
            """,
            estudio_id,
            numero_documento or None,
            clave,
        )
        if existente:
            return existente, False
        raise


def _leer_csv(contenido: bytes) -> list[dict[str, str]]:
    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo CSV está vacío",
        )
    if len(contenido) > MAX_CSV_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="El CSV supera el máximo de 2 MB",
        )

    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = contenido.decode("latin-1")

    muestra = texto[:4096]
    try:
        dialecto = csv.Sniffer().sniff(muestra, delimiters=",;")
        delimitador = dialecto.delimiter
    except csv.Error:
        delimitador = ","

    lector = csv.DictReader(StringIO(texto), delimiter=delimitador)
    if not lector.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El CSV no tiene encabezados",
        )

    columnas = {_normalizar_encabezado(nombre) for nombre in lector.fieldnames}
    requeridas = {"codigo", "cliente", "materia"}
    faltantes = [
        columna
        for columna in sorted(requeridas)
        if not any(alias in columnas for alias in ALIAS_COLUMNAS[columna])
    ]
    if faltantes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Faltan columnas obligatorias: "
                + ", ".join(faltantes)
                + ". Descarga la plantilla para ver el formato."
            ),
        )

    filas: list[dict[str, str]] = []
    for original in lector:
        fila = {
            _normalizar_encabezado(clave): (valor or "")
            for clave, valor in original.items()
            if clave is not None
        }
        if not any(str(valor).strip() for valor in fila.values()):
            continue
        filas.append(fila)
        if len(filas) > MAX_CSV_FILAS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El CSV supera el máximo de {MAX_CSV_FILAS} filas",
            )

    return filas


#### ENDPOINTS ####
@router.get(
    "/",
    response_model=list[ExpedienteResponse],
    summary="Listar los expedientes del estudio",
)
async def listar_expedientes(
    estado: ExpedienteEstado | None = Query(default=None),
    cliente_id: int | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(require_role(list(GESTORES) + ["asistente"])),
    db: asyncpg.Connection = Depends(get_db),
):
    conditions = ["e.estudio_id = $1"]
    params: list[object] = [current_user["estudio_id"]]

    if estado:
        params.append(estado)
        conditions.append(f"e.estado = ${len(params)}")

    if cliente_id is not None:
        params.append(cliente_id)
        conditions.append(f"e.cliente_id = ${len(params)}")

    if q and q.strip():
        params.append(f"%{q.strip()}%")
        conditions.append(
            f"""(
                e.codigo ILIKE ${len(params)}
                OR c.nombre ILIKE ${len(params)}
                OR c.numero_documento ILIKE ${len(params)}
            )"""
        )

    rows = await db.fetch(
        f"""
        {EXPEDIENTE_SELECT}
        WHERE {' AND '.join(conditions)}
        GROUP BY e.id, c.id
        ORDER BY (e.estado = 'archivado'), e.created_at DESC
        """,
        *params,
    )
    return [dict(r) for r in rows]


@router.post(
    "/",
    response_model=ExpedienteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un expediente (administrador o abogado)",
)
async def crear_expediente(
    data: ExpedienteCreate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    await verificar_limite_expedientes(db, estudio_id)
    cliente_id, cliente_creado = await _resolver_cliente(
        db, estudio_id, data.cliente_id, data.cliente_nombre
    )

    try:
        expediente_id = await db.fetchval(
            """
            INSERT INTO expediente
                (estudio_id, codigo, cliente_id, materia, juzgado, estado)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
            """,
            estudio_id,
            data.codigo.strip().upper(),
            cliente_id,
            data.materia.strip(),
            data.juzgado.strip(),
            data.estado,
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un expediente con ese código en el estudio",
        )

    expediente = await _fetch_expediente(db, expediente_id, estudio_id)
    if cliente_creado:
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "cliente",
            cliente_id,
            f"Alta rápida: {expediente['cliente']}",
        )
    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "expediente",
        expediente_id,
        f"{expediente['codigo']} · {expediente['cliente']}",
    )
    return expediente


@router.post(
    "/importar",
    response_model=ImportacionResultado,
    summary="Importar expedientes desde un CSV (administrador o abogado)",
)
async def importar_expedientes(
    archivo: UploadFile = File(...),
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    contenido = await archivo.read(MAX_CSV_BYTES + 1)
    filas = _leer_csv(contenido)
    disponibles = await capacidad_expedientes(db, estudio_id)

    creados = 0
    omitidos = 0
    errores: list[dict] = []

    for indice, fila in enumerate(filas, start=2):
        if disponibles is not None and creados >= disponibles:
            omitidos += len(filas) - (indice - 2)
            errores.append(
                {
                    "fila": indice,
                    "mensaje": (
                        "Se alcanzó el límite de expedientes activos del plan; "
                        "se omitieron las filas restantes"
                    ),
                }
            )
            break

        codigo = _valor(fila, "codigo").upper()[:50]
        materia = _valor(fila, "materia")[:100]
        juzgado = _valor(fila, "juzgado")[:150]
        estado = _valor(fila, "estado").lower() or "activo"
        cliente_id_csv = _valor(fila, "cliente_id")

        if len(codigo) < 2:
            omitidos += 1
            errores.append({"fila": indice, "mensaje": "Falta el código"})
            continue
        if len(materia) < 2:
            omitidos += 1
            errores.append({"fila": indice, "mensaje": "Falta la materia"})
            continue
        if estado not in ("activo", "archivado"):
            omitidos += 1
            errores.append(
                {
                    "fila": indice,
                    "mensaje": "Estado inválido: usa activo o archivado",
                }
            )
            continue

        cliente_id: int | None = None
        cliente_creado = False

        if cliente_id_csv:
            try:
                cliente_id = int(cliente_id_csv)
            except ValueError:
                cliente_id = None
            if cliente_id is None or not await db.fetchval(
                "SELECT 1 FROM cliente WHERE id = $1 AND estudio_id = $2",
                cliente_id,
                estudio_id,
            ):
                omitidos += 1
                errores.append(
                    {
                        "fila": indice,
                        "mensaje": f"cliente_id inválido: {cliente_id_csv}",
                    }
                )
                continue
        else:
            nombre = _valor(fila, "cliente")[:150]
            if len(nombre) < 2:
                omitidos += 1
                errores.append(
                    {"fila": indice, "mensaje": "Falta el nombre del cliente"}
                )
                continue
            documento = _valor(fila, "documento")[:20]
            tipo_documento = _tipo_documento(
                _valor(fila, "tipo_documento"), documento
            )
            cliente_id, cliente_creado = await _cliente_para_importacion(
                db, estudio_id, nombre, tipo_documento, documento
            )

        try:
            expediente_id = await db.fetchval(
                """
                INSERT INTO expediente
                    (estudio_id, codigo, cliente_id, materia, juzgado, estado)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id
                """,
                estudio_id,
                codigo,
                cliente_id,
                materia,
                juzgado,
                estado,
            )
        except asyncpg.UniqueViolationError:
            omitidos += 1
            errores.append(
                {
                    "fila": indice,
                    "mensaje": f"El expediente {codigo} ya existe",
                }
            )
            continue

        creados += 1
        if cliente_creado:
            await registrar_auditoria(
                db,
                current_user,
                "crear",
                "cliente",
                cliente_id,
                f"Alta por importación CSV (fila {indice})",
            )
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "expediente",
            expediente_id,
            f"{codigo} · importado por CSV (fila {indice})",
        )

    await registrar_auditoria(
        db,
        current_user,
        "crear",
        "expediente_importacion",
        None,
        (
            f"Importación CSV «{archivo.filename or 'sin nombre'}»: "
            f"{creados} creados, {omitidos} omitidos de {len(filas)}"
        ),
    )

    return {
        "total": len(filas),
        "creados": creados,
        "omitidos": omitidos,
        "errores": errores,
    }


@router.get(
    "/{expediente_id}",
    response_model=ExpedienteResponse,
    summary="Obtener un expediente del estudio",
)
async def obtener_expediente(
    expediente_id: int,
    current_user: dict = Depends(require_role(list(GESTORES) + ["asistente"])),
    db: asyncpg.Connection = Depends(get_db),
):
    expediente = await _fetch_expediente(
        db, expediente_id, current_user["estudio_id"]
    )
    if not expediente:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expediente no encontrado",
        )
    return expediente


@router.patch(
    "/{expediente_id}",
    response_model=ExpedienteResponse,
    summary="Actualizar o archivar un expediente (administrador o abogado)",
)
async def actualizar_expediente(
    expediente_id: int,
    data: ExpedienteUpdate,
    current_user: dict = Depends(require_role(GESTORES)),
    db: asyncpg.Connection = Depends(get_db),
):
    estudio_id = current_user["estudio_id"]
    actual = await db.fetchval(
        "SELECT id FROM expediente WHERE id = $1 AND estudio_id = $2",
        expediente_id,
        estudio_id,
    )
    if not actual:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expediente no encontrado",
        )

    fields: list[str] = []
    params: list[object] = []

    def add(column: str, value: object) -> None:
        params.append(value)
        fields.append(f"{column} = ${len(params)}")

    cliente_nuevo_id: int | None = None
    if data.codigo is not None:
        add("codigo", data.codigo.strip().upper())
    if data.cliente_id is not None or data.cliente_nombre is not None:
        cliente_id, cliente_creado = await _resolver_cliente(
            db, estudio_id, data.cliente_id, data.cliente_nombre
        )
        add("cliente_id", cliente_id)
        if cliente_creado:
            cliente_nuevo_id = cliente_id
    if data.materia is not None:
        add("materia", data.materia.strip())
    if data.juzgado is not None:
        add("juzgado", data.juzgado.strip())
    if data.estado is not None:
        add("estado", data.estado)

    if fields:
        params.append(expediente_id)
        params.append(estudio_id)
        try:
            await db.execute(
                f"""
                UPDATE expediente
                SET {', '.join(fields)}, updated_at = NOW()
                WHERE id = ${len(params) - 1} AND estudio_id = ${len(params)}
                """,
                *params,
            )
        except asyncpg.UniqueViolationError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe un expediente con ese código en el estudio",
            )

    campos = {
        "cliente" if campo.startswith("cliente_") else campo
        for campo in data.model_fields_set
        if getattr(data, campo) is not None
    }
    detalle = (
        "Campos actualizados: " + ", ".join(sorted(campos))
        if campos
        else "Sin cambios"
    )
    if data.estado is not None:
        detalle += f" (estado={data.estado})"

    expediente = await _fetch_expediente(db, expediente_id, estudio_id)
    if cliente_nuevo_id is not None:
        await registrar_auditoria(
            db,
            current_user,
            "crear",
            "cliente",
            cliente_nuevo_id,
            f"Alta rápida: {expediente['cliente']}",
        )
    await registrar_auditoria(
        db, current_user, "actualizar", "expediente", expediente_id, detalle
    )
    return expediente
