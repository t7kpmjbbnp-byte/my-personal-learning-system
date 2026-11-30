#!/usr/bin/env python3
"""Generate a synthetic Vietnamese PDF and smoke-test Docling locally/inside CI."""
from __future__ import annotations
import json, tempfile
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from docling.document_converter import DocumentConverter

def make_fixture(path: Path) -> None:
    font = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    if font.exists():
        pdfmetrics.registerFont(TTFont('DejaVu', str(font)))
        styles = getSampleStyleSheet()
        styles['Title'].fontName = 'DejaVu'
        styles['BodyText'].fontName = 'DejaVu'
        styles['Heading2'].fontName = 'DejaVu'
        normal = 'DejaVu'
    else:
        styles = getSampleStyleSheet()
        normal = 'Helvetica'
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    story = [Paragraph('SYN-CLS-GI-001 — TÀI LIỆU KIỂM THỬ TỔNG HỢP', styles['Title']),
             Paragraph('CHƯƠNG 1. KHÁM BỤNG', styles['Heading2']),
             Paragraph('1.1. Quan sát: dữ liệu giả lập, không phải hướng dẫn lâm sàng.', styles['BodyText']),
             Paragraph('1.2. Sờ: mẫu số liệu kiểm tra OCR và khả năng giữ đơn vị.', styles['BodyText']), Spacer(1, 10)]
    data = [['Mã vùng', 'Giá trị giả lập', 'Đơn vị', 'Ghi chú'],
            ['A', '36,8', '°C', 'Dấu phẩy thập phân'],
            ['B', '37,1', '°C', 'Dấu phẩy thập phân'],
            ['C', '120/80', 'mmHg', 'Chuỗi có dấu gạch chéo']]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.5,colors.black),
        ('BACKGROUND',(0,0),(-1,0),colors.lightgrey),('FONTNAME',(0,0),(-1,-1),normal),
        ('PADDING',(0,0),(-1,-1),6)]))
    story.extend([table, Spacer(1, 12),
        Paragraph('Chú thích hình giả lập 01: sơ đồ các vùng bụng.', styles['BodyText'])])
    doc.build(story)

def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / 'synthetic_vietnamese.pdf'
        make_fixture(pdf)
        result = DocumentConverter().convert(str(pdf))
        document = result.document
        md = document.export_to_markdown()
        raw = json.dumps(document.export_to_dict(), ensure_ascii=False)
        checks = {
            'fixture_id': 'SYN-CLS-GI-001' in md or 'SYN-CLS-GI-001' in raw,
            'heading': 'KHÁM BỤNG' in md or 'KHÁM BỤNG' in raw,
            'decimal_36_8': '36,8' in md or '36,8' in raw,
            'decimal_37_1': '37,1' in md or '37,1' in raw,
            'unit_celsius': '°C' in md or '°C' in raw,
            'blood_pressure_string': '120/80' in md or '120/80' in raw,
            'unit_mmhg': 'mmHg' in md or 'mmHg' in raw,
            'table_detected': bool(document.tables),
            'page_provenance_present': bool(document.pages),
        }
        print(json.dumps({'checks': checks, 'page_count': len(document.pages),
                          'table_count': len(document.tables)}, ensure_ascii=False, indent=2))
        failed = [key for key, passed in checks.items() if not passed]
        if failed:
            raise SystemExit('Docling smoke test failed: ' + ', '.join(failed))
        print('DOCLING_SYNTHETIC_PDF_SMOKE_TEST=PASS')

if __name__ == '__main__':
    main()