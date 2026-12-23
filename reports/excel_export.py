from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

def export(path, sheets):
    """sheets: {title: (headers, rows)}"""
    wb = Workbook()
    wb.remove(wb.active)
    for title, (headers, data) in sheets.items():
        ws = wb.create_sheet(title)
        ws.append(headers)
        for row in data:
            ws.append(list(row))
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="FF7A1A")
        for col in "ABCDEF":
            ws.column_dimensions[col].width = 22
    wb.save(path)
