#!/usr/bin/env python3
"""Generate synthetic Vietnamese PDF + raster image and smoke-test Docling."""
from __future__ import annotations
import json, tempfile, shutil, subprocess, sys
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from docling.document_converter import DocumentConverter
from PIL import Image, ImageDraw, ImageFont

def make_pdf_fixture(path: Path) -> None:
    font = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    if font.exists():
        pdfmetrics.registerFont(TTFont('DejaVu', str(font)))
        styles = getSampleStyleSheet()
        for key in ('Title', 'BodyText', 'Heading2'):
            styles[key].fontName = 'DejaVu'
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
    story.extend([table, Spacer(1, 12), Paragraph('Chú thích hình giả lập 01: sơ đồ các vùng bụng.', styles['BodyText'])])
    doc.build(story)

def make_image_fixture(path: Path) -> None:
    image = Image.new('RGB', (2200, 1500), 'white')
    draw = ImageDraw.Draw(image)
    font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    font = ImageFont.truetype(font_path, 76) if Path(font_path).exists() else ImageFont.load_default()
    lines = [
        'SYN-CLS-IMG-001',
        'DE KIEM THU OCR ANH CHUP',
        'Cau 01. Chi so mau gia lap: 36,8 C',
        'Lua chon: A. 120/80 mmHg   B. 140/90 mmHg',
        'Du lieu tong hop, khong phai huong dan lam sang.'
    ]
    y = 140
    for line in lines:
        draw.text((120, y), line, fill='black', font=font)
        y += 230
    image.save(path, format='PNG', dpi=(300, 300))

def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pdf = root / 'synthetic_vietnamese.pdf'
        png = root / 'synthetic_exam.png'
        make_pdf_fixture(pdf)
        make_image_fixture(png)
        converter = DocumentConverter()
        pdf_doc = converter.convert(str(pdf)).document
        pdf_md = pdf_doc.export_to_markdown()
        pdf_raw = json.dumps(pdf_doc.export_to_dict(), ensure_ascii=False)
        pdf_checks = {
            'fixture_id': 'SYN-CLS-GI-001' in pdf_md or 'SYN-CLS-GI-001' in pdf_raw,
            'heading': 'KHÁM BỤNG' in pdf_md or 'KHÁM BỤNG' in pdf_raw,
            'decimal_36_8': '36,8' in pdf_md or '36,8' in pdf_raw,
            'decimal_37_1': '37,1' in pdf_md or '37,1' in pdf_raw,
            'unit_celsius': '°C' in pdf_md or '°C' in pdf_raw,
            'blood_pressure_string': '120/80' in pdf_md or '120/80' in pdf_raw,
            'unit_mmhg': 'mmHg' in pdf_md or 'mmHg' in pdf_raw,
            'table_detected': bool(pdf_doc.tables),
            'page_provenance_present': bool(pdf_doc.pages),
        }
        image_doc = converter.convert(str(png)).document
        image_md = image_doc.export_to_markdown()
        image_raw = json.dumps(image_doc.export_to_dict(), ensure_ascii=False)
        image_text = image_md + image_raw
        image_checks = {
            'image_fixture_id_ocr': 'SYN-CLS-IMG-001' in image_text,
            'image_question_ocr': 'Cau 01' in image_text or 'Câu 01' in image_text,
            'image_numeric_ocr': '36,8' in image_text,
            'image_page_provenance': bool(image_doc.pages),
        }
        print(json.dumps({'pdf_checks': pdf_checks, 'image_checks': image_checks,
                          'pdf_page_count': len(pdf_doc.pages), 'image_page_count': len(image_doc.pages)},
                         ensure_ascii=False, indent=2))
        failed = [f'pdf.{k}' for k,v in pdf_checks.items() if not v]
        failed += [f'image.{k}' for k,v in image_checks.items() if not v]
        if failed:
            raise SystemExit('Docling smoke test failed: ' + ', '.join(failed))

        # Exercise the real collection intake twice: one PDF and one raster image.
        source_dir = root / 'collection'
        source_dir.mkdir()
        shutil.copy2(pdf, source_dir / 'synthetic_vietnamese.pdf')
        shutil.copy2(png, source_dir / 'synthetic_exam.png')
        intake_dir = root / 'intake-output'
        runner = Path(__file__).with_name('ingest_collection.py')
        command = [sys.executable, str(runner), str(source_dir), '--out', str(intake_dir)]
        first = subprocess.run(command, check=True, capture_output=True, text=True)
        first_summary = json.loads((intake_dir / 'summary.json').read_text(encoding='utf-8'))
        second = subprocess.run(command, check=True, capture_output=True, text=True)
        second_summary = json.loads((intake_dir / 'summary.json').read_text(encoding='utf-8'))
        assert first_summary['counts']['processed'] == 2, first.stdout
        assert second_summary['counts']['cached'] == 2, second.stdout
        checkpoint = json.loads((intake_dir / 'checkpoint.json').read_text(encoding='utf-8'))
        records = [json.loads((intake_dir / item['record']).read_text(encoding='utf-8'))
                   for item in checkpoint['items'].values()]
        assert len(records) == 2
        assert all(record['review_status'] == 'pending-human-review' for record in records)
        assert all(record['indexed'] is False and record['published'] is False for record in records)
        assert any(record['source_media_type'] == 'image' for record in records)
        print('COLLECTION_INTAKE_PDF_AND_IMAGE_FIRST_RUN=PASS')
        print('COLLECTION_INTAKE_IDEMPOTENT_CACHE=PASS')
        print('DOCLING_SYNTHETIC_PDF_AND_IMAGE_OCR_SMOKE_TEST=PASS')

if __name__ == '__main__':
    main()
