from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from openpyxl.styles import Font, PatternFill


def write_transactions(main_report, reports):
    frames = []
    for report in reports.values():
        details = report.getTransactionsDetailed()
        if not details.empty:
            frames.append(details)
    if not frames:
        return

    transactions = pd.concat(frames, ignore_index=True)
    transactions['Datum'] = pd.to_datetime(
        transactions['Datum'], format='%d.%m.%Y', errors='coerce').dt.date

    prefix = ''
    if main_report.multikonto:
        account = str(main_report.aktivesKonto)
        if any(character in account for character in '/\\:*?"<>|'):
            raise ValueError('cuserr: Ungültiges Kontokürzel für den Excel-Export.')
        prefix = f'{account}_'

    report_dir = Path(main_report.data.reportPath)
    filename = f'{prefix}ExcelReport_{main_report.data.timestamp}.xlsx'
    with TemporaryDirectory(dir=report_dir) as temporary_dir:
        temporary_file = Path(temporary_dir) / filename
        with pd.ExcelWriter(temporary_file, engine='openpyxl') as writer:
            data = transactions.drop(columns=['Flag', 'subsymbol'])
            data.to_excel(writer, sheet_name='Transaktionen', index=False)
            style_transactions(writer.sheets['Transaktionen'], transactions)
        temporary_file.replace(report_dir / filename)


def style_transactions(sheet, transactions):
    sheet.freeze_panes = 'A2'
    header_fill = PatternFill('solid', fgColor='AEAAAA')
    group_fill = PatternFill('solid', fgColor='F2F2F2')
    flag_fill = PatternFill('solid', fgColor='FFFF00')
    header_font = Font(bold=True)
    symbols = transactions['subsymbol'].replace('', None).fillna(transactions['Symbol'])
    flags = transactions['Flag'].fillna(0)
    previous_symbol = None
    shaded_group = False
    for row_index, row in enumerate(sheet.iter_rows(min_row=2)):
        symbol = symbols.iat[row_index]
        if symbol != previous_symbol:
            shaded_group = not shaded_group
            previous_symbol = symbol
        for cell in row:
            if cell.data_type == 'f':
                cell.data_type = 's'
            if flags.iat[row_index] == 1:
                cell.fill = flag_fill
            elif shaded_group:
                cell.fill = group_fill

    for column in sheet.columns:
        header = column[0]
        header.fill = header_fill
        header.font = header_font
        number_format = None
        if '(EUR)' in header.value:
            number_format = '"€" #,##0.00;[Red]-"€" #,##0.00'
        elif header.value == 'E/A':
            number_format = '#,##0.00;[Red]-#,##0.00'
        elif header.value == 'EUR Rate':
            number_format = '0.##0'
        if number_format is not None:
            for cell in column[1:]:
                cell.number_format = number_format
        width = max(len(str(cell.value)) for cell in column if cell.value is not None)
        sheet.column_dimensions[header.column_letter].width = min(width + 3, 255)
