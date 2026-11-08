"""Generación de exportaciones de los listados del estudio.

Los reportes se arman en memoria (XLSX con openpyxl y PDF con fpdf2) y se
devuelven como descarga. No se guardan archivos en disco: cada descarga se
genera al momento con los filtros que pida el usuario.
"""

from datetime import date, datetime
from io import BytesIO
from typing import Any, Sequence

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# (encabezado, clave del registro, ancho en caracteres)
Columna = tuple[str, str, int]
Registro = dict[str, Any]

MONEY_KEYS = {"monto", "monto_total", "monto_pagado", "saldo"}
DATE_KEYS = {
    "fecha",
    "fecha_emision",
    "fecha_notificacion",
    "fecha_vencimiento",
    "proximo_vencimiento",
    "created_at",
}

AZUL = (30, 41, 59)
GRIS = (226, 232, 240)
GRIS_TEXTO = (100, 116, 139)


def _texto(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, float):
        return f"{valor:,.2f}"
    return str(valor)


def _fecha_archivo() -> str:
    return datetime.now().strftime("%Y%m%d")


def nombre_archivo(recurso: str, formato: str) -> str:
    return f"{recurso}-{_fecha_archivo()}.{formato}"


def _celdas(columnas: Sequence[Columna], registro: Registro) -> list[str]:
    return [_texto(registro.get(clave)) for _, clave, _ in columnas]


# --- XLSX ---
def construir_xlsx(
    titulo: str,
    columnas: Sequence[Columna],
    filas: Sequence[Registro],
    subtitulo: str = "",
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:31] or "Reporte"

    total_columnas = len(columnas)
    ultima_letra = get_column_letter(total_columnas)

    ws.merge_cells(f"A1:{ultima_letra}1")
    celda_titulo = ws["A1"]
    celda_titulo.value = titulo
    celda_titulo.font = Font(bold=True, size=14, color="FFFFFF")
    celda_titulo.fill = PatternFill("solid", fgColor="1E293B")
    celda_titulo.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 24

    if subtitulo:
        ws.merge_cells(f"A2:{ultima_letra}2")
        celda_sub = ws["A2"]
        celda_sub.value = subtitulo
        celda_sub.font = Font(size=9, color="64748B")
        celda_sub.alignment = Alignment(vertical="center")

    fila_encabezado = 4
    borde = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )
    for indice, (encabezado, _, ancho) in enumerate(columnas, start=1):
        celda = ws.cell(row=fila_encabezado, column=indice, value=encabezado)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="334155")
        celda.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        celda.border = borde
        ws.column_dimensions[get_column_letter(indice)].width = ancho

    for numero, registro in enumerate(filas, start=fila_encabezado + 1):
        valores = _celdas(columnas, registro)
        for indice, valor in enumerate(valores, start=1):
            celda = ws.cell(row=numero, column=indice, value=valor)
            celda.border = borde
            celda.alignment = Alignment(vertical="top", wrap_text=True)
            if numero % 2 == 0:
                celda.fill = PatternFill("solid", fgColor="F8FAFC")

    ws.freeze_panes = ws.cell(row=fila_encabezado + 1, column=1)
    ws.auto_filter.ref = (
        f"A{fila_encabezado}:{ultima_letra}{fila_encabezado + len(filas)}"
    )
    ws.print_title_rows = f"{fila_encabezado}:{fila_encabezado}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1

    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


# --- PDF ---
def _sanear(texto: str) -> str:
    """Las fuentes base de PDF solo cubren latin-1: evitamos romper la descarga."""
    limpio = " ".join(texto.replace("\r", " ").replace("\n", " ").split())
    return limpio.encode("latin-1", "replace").decode("latin-1")


class _ReportePDF(FPDF):
    def footer(self) -> None:
        self.set_y(-10)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(*GRIS_TEXTO)
        self.cell(
            0,
            5,
            f"Página {self.page_no()}/{{nb}}",
            align="C",
            new_x=XPos.LMARGIN,
            new_y=YPos.TOP,
        )


def _anchos_pdf(pdf: _ReportePDF, columnas: Sequence[Columna]) -> list[float]:
    util = pdf.w - pdf.l_margin - pdf.r_margin
    pesos = [max(ancho, 8) for _, _, ancho in columnas]
    total = sum(pesos)
    return [util * peso / total for peso in pesos]


def _encabezado_tabla(
    pdf: _ReportePDF, columnas: Sequence[Columna], anchos: Sequence[float]
) -> None:
    pdf.set_font("Helvetica", "B", 7.5)
    pdf.set_fill_color(*AZUL)
    pdf.set_text_color(255, 255, 255)
    for (encabezado, _, _), ancho in zip(columnas, anchos):
        pdf.cell(
            ancho,
            7,
            _sanear(encabezado),
            border=1,
            align="C",
            fill=True,
            new_x=XPos.RIGHT,
            new_y=YPos.TOP,
        )
    pdf.ln(7)
    pdf.set_text_color(30, 41, 59)


def _tabla_pdf(
    pdf: _ReportePDF, columnas: Sequence[Columna], filas: Sequence[Registro]
) -> None:
    anchos = _anchos_pdf(pdf, columnas)
    _encabezado_tabla(pdf, columnas, anchos)

    pdf.set_font("Helvetica", "", 7.2)
    altura_linea = 4.0
    margen_inferior = 14

    for registro in filas:
        valores = [_sanear(valor) for valor in _celdas(columnas, registro)]
        lineas = []
        for valor, ancho in zip(valores, anchos):
            try:
                lineas.append(
                    len(
                        pdf.multi_cell(
                            ancho,
                            altura_linea,
                            valor,
                            dry_run=True,
                            output="LINES",
                        )
                    )
                )
            except Exception:
                lineas.append(1)
        alto = max(max(lineas, default=1), 1) * altura_linea + 1.5

        if pdf.get_y() + alto > pdf.h - margen_inferior:
            pdf.add_page()
            _encabezado_tabla(pdf, columnas, anchos)
            pdf.set_font("Helvetica", "", 7.2)

        x_inicial = pdf.l_margin
        y_inicial = pdf.get_y()
        x = x_inicial
        for valor, ancho in zip(valores, anchos):
            pdf.set_xy(x, y_inicial)
            pdf.multi_cell(ancho, altura_linea, valor, border=0, align="L")
            x += ancho

        pdf.set_draw_color(*GRIS)
        pdf.rect(x_inicial, y_inicial, sum(anchos), alto)
        x = x_inicial
        for ancho in anchos[:-1]:
            x += ancho
            pdf.line(x, y_inicial, x, y_inicial + alto)
        pdf.set_xy(x_inicial, y_inicial + alto)


def construir_pdf(
    titulo: str,
    columnas: Sequence[Columna],
    filas: Sequence[Registro],
    subtitulo: str = "",
) -> bytes:
    pdf = _ReportePDF(orientation="L", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(10, 10, 10)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(*AZUL)
    pdf.cell(
        0,
        8,
        _sanear(titulo),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    if subtitulo:
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*GRIS_TEXTO)
        pdf.cell(
            0,
            5,
            _sanear(subtitulo),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    pdf.ln(3)
    pdf.set_text_color(30, 41, 59)

    if filas:
        _tabla_pdf(pdf, columnas, filas)
    else:
        pdf.set_font("Helvetica", "I", 9)
        pdf.cell(0, 6, "Sin registros para los filtros seleccionados.")

    return bytes(pdf.output())
