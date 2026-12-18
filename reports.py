"""Desktop report formats. The command-line demo has no third-party imports."""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from PySide6.QtGui import QFont, QPdfWriter, QTextDocument, QPageSize
from PySide6.QtCore import QMarginsF
from allocation import STRATEGIES
from demo import euros, export


def workbook(rows, path, strategy="area"):
    book = Workbook()
    sheet = book.active
    sheet.title = "Allocation"
    sheet.freeze_panes = "B2"
    sheet.append(["Unit", "Area (m²)", "Energy (kWh)", "Fixed (€)", "Usage (€)", "Total (€)"])
    for unit, area, used, fixed, energy, total in rows:
        sheet.append([unit, area, used, fixed / 100, energy / 100, total / 100])
    sheet.auto_filter.ref = sheet.dimensions
    sums = [sum(column) for column in list(zip(*rows))[1:]]
    sheet.append(["Building", *sums[:2], *(n / 100 for n in sums[2:])])
    for col in range(1, 7):
        sheet.column_dimensions[get_column_letter(col)].width = 18
    for row in sheet.iter_rows(min_row=2, min_col=4):
        for cell in row:
            cell.number_format = '#,##0.00" €"'
    for index in (1, sheet.max_row):
        for cell in sheet[index]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="145864")
    sheet.append(["Fixed split", STRATEGIES[strategy]])
    sheet.merge_cells(start_row=sheet.max_row, start_column=2, end_row=sheet.max_row, end_column=6)
    book.save(path)


def pdf(rows, path, strategy="area"):
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(96)
    writer.setPageMargins(QMarginsF(14, 14, 14, 14))
    writer.setTitle("Building energy statement")
    doc = QTextDocument()
    doc.setDefaultFont(QFont('Arial', 10))
    lines = ["<h1>Building energy statement</h1>",
             "<p>Synthetic example &nbsp; / &nbsp; Amounts in EUR</p>",
             '<table width="100%" cellspacing="0" cellpadding="6"><thead><tr bgcolor="#145864">']
    for label in ["Unit", "Area (m²)", "kWh", "Fixed", "Usage", "Total"]:
        lines.append(f'<th><font color="white">{label}</font></th>')
    lines.append("</tr></thead>")
    totals = [sum(column) for column in list(zip(*rows))[1:]]
    for i, (unit, area, used, fixed, energy, total) in enumerate([*rows, ("Building", *totals)]):
        color = "#cdebe5" if i == len(rows) else ("#eef4f7" if i % 2 else "#ffffff")
        lines.append(f'<tr bgcolor="{color}">')
        for value in (unit, area, used, euros(fixed), euros(energy), euros(total)):
            lines.append(f'<td align="center">{value}</td>')
        lines.append("</tr>")
    doc.setHtml("".join(lines) + f"</table><p>Fixed split · {STRATEGIES[strategy]}. Usage charges follow meter differences.</p>")
    doc.print_(writer)
    del writer
    if not path.is_file() or path.stat().st_size == 0:
        raise OSError("PDF export failed")


def bundle(rows, folder, strategy="area"):
    export(rows, folder, strategy)
    workbook(rows, folder / "allocation.xlsx", strategy)
    pdf(rows, folder / "statement.pdf", strategy)
