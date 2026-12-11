"""Real PDF, Excel (.xlsx), and CSV export generators using installed Python libraries."""

from __future__ import annotations

import csv
import io
from typing import Any, Dict, List, Sequence

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = False):
    candidates = (
        [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "C:/Windows/Fonts/seguisb.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
        ]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def _safe_currency_text(symbol: str, value: float | str) -> str:
    # Default Windows TrueType Arial/Calibri may render Rs. reliably even if rupee glyph is absent
    num = f"{float(value):,.2f}"
    prefix = "INR " if symbol == "₹" else f"{symbol} "
    return f"{prefix}{num}"


def generate_receipt_pdf(receipt: Dict[str, Any]) -> bytes:
    """Render an authentic school fee receipt as a crisp A4-proportioned PDF."""
    width, height = 1240, 1754  # 150 DPI A4
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    navy = (15, 41, 74)
    sky = (2, 132, 199)
    slate = (71, 85, 105)
    dark = (15, 23, 42)
    border = (203, 213, 225)
    light_bg = (241, 245, 249)
    emerald = (22, 163, 74)
    red = (220, 38, 38)

    f_title = _load_font(36, bold=True)
    f_h2 = _load_font(24, bold=True)
    f_bold = _load_font(20, bold=True)
    f_reg = _load_font(20, bold=False)
    f_small = _load_font(17, bold=False)

    # Outer border
    draw.rectangle([45, 45, width - 45, height - 45], outline=navy, width=3)

    # Header banner
    draw.rectangle([45, 45, width - 45, 220], fill=navy)
    school = receipt.get("school", {})
    currency = school.get("currency_symbol", "₹")

    # Emblem circle
    draw.ellipse([85, 82, 175, 172], fill=sky, outline="white", width=3)
    draw.text((106, 106), "EP", fill="white", font=f_title)

    draw.text((205, 82), school.get("school_name", "EduPay Academy"), fill="white", font=f_title)
    draw.text((205, 132), school.get("school_address", ""), fill=(203, 213, 225), font=f_small)
    draw.text(
        (205, 162),
        f"Phone: {school.get('school_phone', '')}   |   Email: {school.get('school_email', '')}",
        fill=(203, 213, 225),
        font=f_small,
    )

    # Receipt title ribbon
    draw.rectangle([45, 220, width - 45, 285], fill=(224, 242, 254))
    draw.text((85, 238), "OFFICIAL FEE PAYMENT RECEIPT", fill=navy, font=f_h2)
    status_label = receipt.get("status", "Completed")
    badge_color = emerald if status_label == "Completed" else red
    draw.text((width - 310, 240), f"STATUS: {status_label.upper()}", fill=badge_color, font=f_bold)

    # Receipt meta & Student details grid
    y = 315
    draw.rectangle([80, y, width - 80, y + 215], fill=light_bg, outline=border, width=2)
    left_x = 105
    right_x = 640

    draw.text((left_x, y + 22), f"Receipt No: {receipt['receipt_no']}", fill=navy, font=f_bold)
    draw.text((left_x, y + 58), f"Student Name: {receipt['student_name']}", fill=dark, font=f_reg)
    draw.text((left_x, y + 94), f"Admission No: {receipt['admission_no']}", fill=dark, font=f_reg)
    draw.text(
        (left_x, y + 130),
        f"Class & Section: {receipt['class_name']} - {receipt['section_name']}",
        fill=dark,
        font=f_reg,
    )
    draw.text((left_x, y + 166), f"Father's Name: {receipt.get('father_name', '-')}", fill=slate, font=f_small)

    draw.text((right_x, y + 22), f"Payment Date: {receipt['payment_date']}", fill=dark, font=f_bold)
    draw.text((right_x, y + 58), f"Payment Method: {receipt['payment_method']}", fill=dark, font=f_reg)
    draw.text(
        (right_x, y + 94),
        f"Reference No: {receipt.get('transaction_reference') or 'N/A'}",
        fill=dark,
        font=f_reg,
    )
    draw.text((right_x, y + 130), f"Academic Year: {school.get('academic_year', '2026-27')}", fill=dark, font=f_reg)
    draw.text((right_x, y + 166), f"Received By: {receipt.get('received_by_name', 'Admin')}", fill=slate, font=f_small)

    # Fee breakdown table
    y = 570
    draw.text((80, y), "Fee Category Breakdown", fill=navy, font=f_h2)
    y += 45

    col_x = [80, 150, 560, 760, 960, width - 80]
    draw.rectangle([col_x[0], y, col_x[-1], y + 48], fill=navy)
    headers = ["#", "Fee Category", "Due Date", "Assigned Fee", "Paid Now"]
    positions = [95, 165, 575, 775, 975]
    for h_txt, px in zip(headers, positions):
        draw.text((px, y + 13), h_txt, fill="white", font=f_bold)
    y += 48

    allocations = receipt.get("allocations", [])
    for idx, item in enumerate(allocations, start=1):
        row_fill = "white" if idx % 2 == 1 else (248, 250, 252)
        draw.rectangle([col_x[0], y, col_x[-1], y + 46], fill=row_fill, outline=border, width=1)
        draw.text((95, y + 12), str(idx), fill=dark, font=f_reg)
        draw.text((165, y + 12), str(item.get("category_name", "Fee"))[:32], fill=dark, font=f_reg)
        draw.text((575, y + 12), str(item.get("due_date", "")), fill=slate, font=f_reg)
        draw.text((775, y + 12), _safe_currency_text(currency, item.get("assignment_total", 0)), fill=dark, font=f_reg)
        draw.text((975, y + 12), _safe_currency_text(currency, item.get("amount_allocated", 0)), fill=navy, font=f_bold)
        y += 46

    # Summary totals box
    y += 36
    summary_left = 540
    draw.rectangle([summary_left, y, width - 80, y + 230], fill=light_bg, outline=navy, width=2)

    summary_rows = [
        ("Total Assigned Fees:", _safe_currency_text(currency, receipt.get("student_total_fees", 0)), dark),
        ("Previously Paid Amount:", _safe_currency_text(currency, receipt.get("previously_paid", 0)), slate),
        ("Current Payment Amount:", _safe_currency_text(currency, receipt.get("total_amount", 0)), emerald),
        ("Remaining Balance:", _safe_currency_text(currency, receipt.get("remaining_balance", 0)), red if float(receipt.get("remaining_balance", 0)) > 0 else emerald),
    ]
    sy = y + 22
    for label, val_str, col in summary_rows:
        draw.text((summary_left + 25, sy), label, fill=dark, font=f_bold)
        draw.text((summary_left + 335, sy), val_str, fill=col, font=f_bold)
        sy += 50

    if receipt.get("remarks"):
        draw.text((80, y + 25), f"Remarks: {receipt['remarks'][:65]}", fill=slate, font=f_small)

    # Signature section
    sig_y = height - 240
    draw.line([100, sig_y, 430, sig_y], fill=slate, width=2)
    draw.text((135, sig_y + 12), "Parent / Student Signature", fill=slate, font=f_small)

    draw.line([width - 440, sig_y, width - 100, sig_y], fill=navy, width=2)
    draw.text((width - 405, sig_y + 12), "Authorized Signatory (EduPay)", fill=navy, font=f_bold)

    # Footer
    draw.line([80, height - 115, width - 80, height - 115], fill=border, width=1)
    draw.text(
        (80, height - 95),
        "This is a computer-generated official receipt from EduPay Billing Management System.",
        fill=slate,
        font=f_small,
    )

    out = io.BytesIO()
    img.save(out, format="PDF", resolution=150.0)
    return out.getvalue()


def generate_report_pdf(title: str, subtitle: str, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    """Render a tabular report as a clean multi-page-safe or fitted PDF document."""
    width, height = 1654, 1169  # Landscape A4 at 150 DPI
    margin = 55
    row_h = 38
    header_h = 155
    footer_h = 65
    max_rows_per_page = max(1, (height - header_h - footer_h - 60) // row_h)

    f_title = _load_font(30, bold=True)
    f_sub = _load_font(18, bold=False)
    f_head = _load_font(16, bold=True)
    f_cell = _load_font(15, bold=False)

    navy = (15, 41, 74)
    border = (203, 213, 225)
    dark = (15, 23, 42)
    slate = (71, 85, 105)

    pages: List[Image.Image] = []
    chunks = [rows[i : i + max_rows_per_page] for i in range(0, max(1, len(rows)), max_rows_per_page)]
    if not rows:
        chunks = [[]]

    col_count = max(1, len(columns))
    table_w = width - (2 * margin)
    col_w = table_w // col_count

    for page_idx, chunk in enumerate(chunks, start=1):
        img = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(img)

        draw.rectangle([margin, margin, width - margin, 130], fill=navy)
        draw.text((margin + 24, margin + 16), f"EduPay Billing - {title}", fill="white", font=f_title)
        draw.text((margin + 24, margin + 56), subtitle, fill=(203, 213, 225), font=f_sub)

        y = header_h
        draw.rectangle([margin, y, width - margin, y + row_h], fill=(2, 132, 199))
        for ci, col_name in enumerate(columns):
            cx = margin + ci * col_w + 10
            draw.text((cx, y + 9), str(col_name)[:24], fill="white", font=f_head)
        y += row_h

        if not chunk:
            draw.rectangle([margin, y, width - margin, y + row_h], outline=border, width=1)
            draw.text((margin + 15, y + 9), "No matching records found.", fill=slate, font=f_cell)
        else:
            for ri, row in enumerate(chunk):
                fill_col = "white" if ri % 2 == 0 else (248, 250, 252)
                draw.rectangle([margin, y, width - margin, y + row_h], fill=fill_col, outline=border, width=1)
                for ci, val in enumerate(row):
                    cx = margin + ci * col_w + 10
                    txt = str(val if val is not None else "-").replace("₹", "INR ")
                    draw.text((cx, y + 9), txt[:26], fill=dark, font=f_cell)
                y += row_h

        draw.text(
            (margin, height - 45),
            f"Generated by EduPay Billing   |   Page {page_idx} of {len(chunks)}",
            fill=slate,
            font=f_sub,
        )
        pages.append(img)

    out = io.BytesIO()
    pages[0].save(
        out,
        format="PDF",
        resolution=150.0,
        save_all=True,
        append_images=pages[1:],
    )
    return out.getvalue()


def generate_excel_bytes(sheet_name: str, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    """Create a styled .xlsx workbook using openpyxl."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    header_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    ws.append(list(columns))
    for col_idx in range(1, len(columns) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for row in rows:
        ws.append([("" if v is None else v) for v in row])

    for col in ws.columns:
        max_len = 12
        col_letter = col[0].column_letter
        for cell in col:
            val_len = len(str(cell.value or ""))
            if val_len > max_len:
                max_len = min(val_len + 4, 42)
        ws.column_dimensions[col_letter].width = max_len

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def generate_csv_bytes(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    """Create UTF-8 BOM CSV bytes for clean Excel opening."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([("" if v is None else v) for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
