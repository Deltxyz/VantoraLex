"""Almacenamiento local de archivos del estudio.

Por ahora se usa para los PDFs del buzón SINOE/CEJ. La ruta guardada en la
base de datos es relativa a `UPLOADS_DIR`; así el directorio puede cambiar
entre entornos sin romper los registros.
"""

from pathlib import Path
from uuid import uuid4

from decouple import config
from fastapi import HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

UPLOADS_DIR = Path(config("UPLOADS_DIR", default="uploads")).resolve()
MAX_PDF_BYTES = 15 * 1024 * 1024


def _nombre_archivo(nombre: str | None) -> str:
    limpio = Path(nombre or "").name.strip()
    return limpio[:255] or "notificacion.pdf"


def ruta_absoluta(ruta_relativa: str) -> Path:
    """Resuelve una ruta guardada y evita salir del directorio de subidas."""
    ruta = (UPLOADS_DIR / ruta_relativa).resolve()
    if not ruta.is_relative_to(UPLOADS_DIR):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ruta de archivo inválida",
        )
    return ruta


async def guardar_pdf(archivo: UploadFile, estudio_id: int) -> dict:
    """Valida y guarda un PDF. Devuelve los metadatos para la base de datos."""
    contenido = await archivo.read(MAX_PDF_BYTES + 1)
    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo PDF está vacío",
        )
    if len(contenido) > MAX_PDF_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="El PDF supera el máximo de 15 MB",
        )
    if not contenido.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo no es un PDF válido",
        )

    nombre_original = _nombre_archivo(archivo.filename)
    relativa = Path("sinoe", str(estudio_id), f"{uuid4().hex}.pdf")
    destino = UPLOADS_DIR / relativa
    await run_in_threadpool(destino.parent.mkdir, parents=True, exist_ok=True)
    await run_in_threadpool(destino.write_bytes, contenido)

    return {
        "archivo_nombre": nombre_original,
        "archivo_ruta": relativa.as_posix(),
        "archivo_tamano": len(contenido),
        "archivo_mime": "application/pdf",
    }


async def eliminar_pdf(ruta_relativa: str | None) -> None:
    if not ruta_relativa:
        return
    try:
        ruta = ruta_absoluta(ruta_relativa)
    except HTTPException:
        return
    await run_in_threadpool(ruta.unlink, missing_ok=True)
