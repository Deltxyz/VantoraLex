"""Sustitución de variables en las plantillas de escritos."""

import re
from datetime import date
from typing import Any

VARIABLES: dict[str, str] = {
    "estudio": "Nombre del estudio",
    "usuario": "Usuario que genera el escrito",
    "fecha": "Fecha de hoy (dd/mm/aaaa)",
    "cliente": "Nombre del cliente del expediente",
    "cliente_documento": "Tipo y número de documento del cliente",
    "expediente": "Código del expediente",
    "materia": "Materia del expediente",
    "juzgado": "Juzgado del expediente",
}

_PATRON = re.compile(r"\{\{\s*([a-zA-Z_]+)\s*\}\}")


def variables_disponibles() -> list[dict[str, str]]:
    return [
        {"clave": clave, "descripcion": descripcion}
        for clave, descripcion in VARIABLES.items()
    ]


def construir_contexto(
    actor: dict,
    expediente: dict | None = None,
) -> dict[str, str]:
    usuario = " ".join(
        parte for parte in (actor.get("nombres"), actor.get("apellidos")) if parte
    ).strip() or actor.get("username", "")

    contexto = {
        "estudio": actor.get("estudio_nombre", ""),
        "usuario": usuario,
        "fecha": date.today().strftime("%d/%m/%Y"),
        "cliente": "",
        "cliente_documento": "",
        "expediente": "",
        "materia": "",
        "juzgado": "",
    }

    if expediente:
        documento = expediente.get("cliente_documento") or ""
        tipo = expediente.get("cliente_tipo_documento") or ""
        contexto.update(
            {
                "cliente": expediente.get("cliente", ""),
                "cliente_documento": (
                    f"{tipo} {documento}".strip() if documento else ""
                ),
                "expediente": expediente.get("codigo", ""),
                "materia": expediente.get("materia", ""),
                "juzgado": expediente.get("juzgado", ""),
            }
        )

    return contexto


def renderizar(contenido: str, contexto: dict[str, Any]) -> str:
    """Reemplaza las variables conocidas y deja intactas las desconocidas."""

    def reemplazar(coincidencia: re.Match[str]) -> str:
        clave = coincidencia.group(1)
        if clave not in contexto:
            return coincidencia.group(0)
        return str(contexto[clave] or "")

    return _PATRON.sub(reemplazar, contenido)
