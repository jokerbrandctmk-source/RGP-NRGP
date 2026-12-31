"""PyMuPDF-powered A4 PDF exporter for IMET Gate Pass Challans & ERP Reports.

Clean white Excel-style grid layout: pure white background, black text,
crisp thin border lines, exact left-aligned IMET logo above the full company
name, and a subtle centered IMET watermark.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pymupdf

STATIC_DIR = Path(__file__).resolve().parent / "static"
LOGO_PATH = STATIC_DIR / "imet-logo-trimmed.png"
LOGO_FALLBACK_PATH = STATIC_DIR / "imet-logo.png"
WATERMARK_PATH = STATIC_DIR / "imet-watermark.png"

FULL_COMPANY_NAME = "International Mechatronics Engineering & Technologies"

# Pure white + crisp black text + clean Excel-like thin grid lines
BLACK = (0.0, 0.0, 0.0)          # #000000
DARK = (0.12, 0.12, 0.12)        # #1F1F1F
GRAY_TEXT = (0.28, 0.28, 0.28)   # #474747
LINE = (0.22, 0.22, 0.22)        # crisp dark grid line
LINE_LIGHT = (0.55, 0.55, 0.55)  # subtle inner Excel line
WHITE = (1.0, 1.0, 1.0)


def _cur(settings: dict[str, Any]) -> str:
    sym = settings.get("currency_symbol") or "Rs."
    return "Rs." if sym == "₹" else sym


def _fmt_num(val: float | int) -> str:
    return f"{float(val):,.2f}"


def _fmt_qty(val: float | int) -> str:
    v = float(val)
    return f"{int(v)}" if abs(v - round(v)) < 1e-6 else f"{v:.2f}"


def _fmt_date(val: str | None) -> str:
    s = str(val or "").strip()
    if not s or s == "-":
        return "-"
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%d-%m-%Y")
    except ValueError:
        return s


def _fmt_now_ist() -> str:
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).strftime("%d-%m-%Y %I:%M %p")


def _trunc(text: str, max_chars: int) -> str:
    s = (text or "").replace("\n", " ").strip()
    return s if len(s) <= max_chars else s[: max_chars - 3] + "..."


def _active_logo_path() -> Path:
    if LOGO_PATH.is_file():
        return LOGO_PATH
    return LOGO_FALLBACK_PATH


def _draw_watermark(page: pymupdf.Page) -> None:
    """Draw a soft diagonal (tilted) centered IMET logo watermark behind page content."""
    if not WATERMARK_PATH.is_file():
        return
    pw, ph = page.rect.width, page.rect.height
    wm_w = min(pw * 0.78, 520.0)
    wm_h = min(ph * 0.72, 520.0)
    x0 = (pw - wm_w) / 2.0
    y0 = (ph - wm_h) / 2.0
    page.insert_image(
        pymupdf.Rect(x0, y0, x0 + wm_w, y0 + wm_h),
        filename=str(WATERMARK_PATH),
        keep_proportion=True,
        overlay=False,
    )


def generate_challan_pdf(pass_data: dict[str, Any], settings: dict[str, Any]) -> bytes:
    """Generate a clean white Excel-style Portrait A4 IMET Gate Pass Challan PDF."""
    doc = pymupdf.open()
    page_w, page_h = 595.0, 842.0
    margin = 30.0
    usable_w = page_w - 2 * margin
    cur = _cur(settings)
    ptype = pass_data["pass_type"]
    logo_file = _active_logo_path()

    page = doc.new_page(width=page_w, height=page_h)

    def draw_header(p: pymupdf.Page) -> float:
        # Native white PDF page + soft centered IMET watermark behind content
        _draw_watermark(p)

        y = margin
        hdr_h = 132.0
        split_x = page_w - margin - 226.0

        # Outer header border + vertical divider (Excel-style, NO fill colors)
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + hdr_h), color=LINE, width=0.9)
        p.draw_line((split_x, y), (split_x, y + hdr_h), color=LINE, width=0.7)

        # Left column: IMET logo tightly aligned straight above "International..."
        tx = margin + 10.0
        if logo_file.is_file():
            logo_rect = pymupdf.Rect(tx, y + 10, tx + 116.0, y + 46.0)
            p.insert_image(logo_rect, filename=str(logo_file), keep_proportion=True)
            name_y = y + 59.0
        else:
            p.insert_text((tx, y + 30), "IMET", fontsize=17, fontname="hebo", color=BLACK)
            name_y = y + 46.0

        # Full company name directly under logo with EXACT same left x coordinate
        p.insert_text((tx, name_y), FULL_COMPANY_NAME, fontsize=8.4, fontname="hebo", color=BLACK)

        p.insert_textbox(
            pymupdf.Rect(tx, name_y + 5, split_x - 10, name_y + 34),
            settings.get("company_address", ""),
            fontsize=7.3,
            fontname="helv",
            color=DARK,
        )
        p.insert_text(
            (tx, y + 103),
            f"GSTIN: {settings.get('company_gstin', '06BPUPM2794D1ZG')}   |   Ph: {settings.get('company_phone', '8802006482')}",
            fontsize=7.5,
            fontname="hebo",
            color=BLACK,
        )
        email_str = settings.get("company_email") or "info@imetfbd.com, imetfbd@gmail.com"
        p.insert_text((tx, y + 114), f"Email: {_trunc(email_str, 54)}", fontsize=7.1, fontname="helv", color=DARK)
        c_state = settings.get("company_state_name") or "Haryana"
        c_code = settings.get("company_state_code") or "06"
        p.insert_text((tx, y + 125.5), f"State Name: {_trunc(c_state, 28)}   |   State Code: {c_code}", fontsize=7.2, fontname="hebo", color=BLACK)

        # Right column (Image 3): ALL first-section form fields (Image 4)
        title_txt = "RETURNABLE GATE PASS" if ptype == "RGP" else "NON-RETURNABLE GATE PASS"
        p.draw_line((split_x, y + 22), (page_w - margin, y + 22), color=LINE, width=0.7)
        p.insert_textbox(
            pymupdf.Rect(split_x + 4, y + 5, page_w - margin - 4, y + 20),
            title_txt,
            fontsize=8.6,
            fontname="hebo",
            color=BLACK,
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
        rx = split_x + 8.0
        rows_info = [
            ("Gate Pass No", pass_data["pass_no"]),
            ("Issue Date", _fmt_date(pass_data.get("issue_date"))),
            ("Expected Return Date" if ptype == "RGP" else "Status", _fmt_date(pass_data.get("expected_return_date")) if ptype == "RGP" else pass_data.get("effective_status", "")),
            ("Department", _trunc(pass_data.get("department") or "-", 26)),
            ("Concern Person", _trunc(pass_data.get("consume_person") or "-", 24)),
            ("Ref No (PO/Ch.)", _trunc(pass_data.get("po_reference") or "-", 24)),
            ("Purpose", _trunc(pass_data.get("purpose") or "-", 26)),
        ]
        row_step = (hdr_h - 22.0) / len(rows_info)
        iy = y + 22.0
        for idx, (lbl, val) in enumerate(rows_info):
            if idx > 0:
                p.draw_line((split_x, iy), (page_w - margin, iy), color=LINE_LIGHT, width=0.4)
            ty_row = iy + row_step * 0.72
            p.insert_text((rx, ty_row), f"{lbl}:", fontsize=6.9, fontname="hebo", color=BLACK)
            p.insert_text((rx + 88, ty_row), str(val), fontsize=7.2, fontname="hebo" if idx == 0 else "helv", color=BLACK)
            iy += row_step

        return y + hdr_h

    y = draw_header(page)

    # Excel-style two-column metadata grid joined directly below header
    # Left = PARTNER DETAILS (wider), Right = TRANSPORT DETAILS
    # Same row height across BOTH columns!
    meta_h = 114.0
    mid_x = margin + usable_w * 0.58
    row_count = 5
    row_step_meta = (meta_h - 20.0) / row_count

    page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + meta_h), color=LINE, width=0.8)
    page.draw_line((mid_x, y), (mid_x, y + meta_h), color=LINE, width=0.7)
    page.draw_line((margin, y + 20), (page_w - margin, y + 20), color=LINE, width=0.7)

    # Section labels centered in their respective columns (bold black text, no fill)
    page.insert_textbox(
        pymupdf.Rect(margin + 2, y + 4, mid_x - 2, y + 19),
        "PARTNER DETAILS",
        fontsize=8.2,
        fontname="hebo",
        color=BLACK,
        align=pymupdf.TEXT_ALIGN_CENTER,
    )
    page.insert_textbox(
        pymupdf.Rect(mid_x + 2, y + 4, page_w - margin - 2, y + 19),
        "TRANSPORT DETAILS",
        fontsize=8.2,
        fontname="hebo",
        color=BLACK,
        align=pymupdf.TEXT_ALIGN_CENTER,
    )

    # Draw horizontal grid lines evenly across both columns
    for r_idx in range(1, row_count):
        ly = y + 20.0 + r_idx * row_step_meta
        page.draw_line((margin, ly), (page_w - margin, ly), color=LINE_LIGHT, width=0.4)

    # Left: PARTNER DETAILS (5 crisp rows with paired columns)
    py_p = y + 20.0
    p_mid = margin + (mid_x - margin) * 0.52

    # Row 1: Partner Name
    page.insert_text((margin + 10, py_p + row_step_meta * 0.68), "Partner Name:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((margin + 70, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_name") or "-", 44), fontsize=7.6, fontname="hebo", color=BLACK)
    py_p += row_step_meta

    # Row 2: Address
    page.insert_text((margin + 10, py_p + row_step_meta * 0.68), "Address:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((margin + 70, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_address") or "-", 48), fontsize=7.3, fontname="helv", color=BLACK)
    py_p += row_step_meta

    # Row 3: GST No. | E-mail
    page.draw_line((p_mid, py_p), (p_mid, y + meta_h), color=LINE_LIGHT, width=0.4)
    page.insert_text((margin + 10, py_p + row_step_meta * 0.68), "GST No.:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((margin + 50, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_gstin") or "-", 18), fontsize=7.3, fontname="helv", color=BLACK)
    page.insert_text((p_mid + 8, py_p + row_step_meta * 0.68), "E-mail:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((p_mid + 40, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_email") or "-", 22), fontsize=7.1, fontname="helv", color=BLACK)
    py_p += row_step_meta

    # Row 4: Kind Attend | Contact No. (same row)
    page.insert_text((margin + 10, py_p + row_step_meta * 0.68), "Kind Attend:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((margin + 60, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_kind_attend") or "-", 18), fontsize=7.3, fontname="helv", color=BLACK)
    page.insert_text((p_mid + 8, py_p + row_step_meta * 0.68), "Contact No.:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((p_mid + 58, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_phone") or "-", 16), fontsize=7.3, fontname="helv", color=BLACK)
    py_p += row_step_meta

    # Row 5: State Name | State Code (same row)
    page.insert_text((margin + 10, py_p + row_step_meta * 0.68), "State Name:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((margin + 60, py_p + row_step_meta * 0.68), _trunc(pass_data.get("party_state_name") or "-", 20), fontsize=7.3, fontname="helv", color=BLACK)
    page.insert_text((p_mid + 8, py_p + row_step_meta * 0.68), "State Code:", fontsize=7.2, fontname="hebo", color=BLACK)
    page.insert_text((p_mid + 58, py_p + row_step_meta * 0.68), str(pass_data.get("party_state_code") or "-"), fontsize=7.3, fontname="helv", color=BLACK)

    # Right: TRANSPORT DETAILS (exact order: Transport Name, Transport No., Vehicle No, E-Way No)
    transport_lines = [
        ("Transport Name", pass_data.get("driver_name") or "-"),
        ("Transport No.", pass_data.get("driver_phone") or "-"),
        ("Vehicle No", pass_data.get("vehicle_no") or "-"),
        ("E-Way No", pass_data.get("eway_bill_no") or "-"),
    ]
    ty_t = y + 20.0
    for lbl, val in transport_lines:
        page.insert_text((mid_x + 10, ty_t + row_step_meta * 0.68), f"{lbl}:", fontsize=7.3, fontname="hebo", color=BLACK)
        page.insert_text((mid_x + 78, ty_t + row_step_meta * 0.68), _trunc(val, 24), fontsize=7.5, fontname="helv", color=BLACK)
        ty_t += row_step_meta

    y += meta_h + 12.0

    # Items Table Columns (exact sum = 535pt = usable_w)
    cols = [
        ("Sr.", 24, "L"),
        ("Code", 50, "L"),
        ("Item Description", 172, "L"),
        ("HSN", 42, "L"),
        ("Qty", 40, "R"),
        ("Unit", 32, "L"),
        ("Rate", 52, "R"),
        ("Amount", 63, "R"),
        ("Ret.", 30, "R"),
        ("Pend.", 30, "R"),
    ]

    def draw_table_grid_lines(p: pymupdf.Page, top_y: float, bot_y: float, stroke_color: tuple[float, float, float], w_line: float = 0.5) -> None:
        cx = margin
        for _, w, _ in cols[:-1]:
            cx += w
            p.draw_line((cx, top_y), (cx, bot_y), color=stroke_color, width=w_line)

    def draw_table_header(p: pymupdf.Page, ty: float) -> float:
        hh = 24.0
        p.draw_rect(pymupdf.Rect(margin, ty, page_w - margin, ty + hh), color=LINE, width=0.8)
        draw_table_grid_lines(p, ty, ty + hh, LINE, 0.6)
        cx = margin
        for label, w, align in cols:
            rect = pymupdf.Rect(cx + 3, ty + 6, cx + w - 3, ty + hh - 3)
            p.insert_textbox(
                rect,
                label,
                fontsize=7.9,
                fontname="hebo",
                color=BLACK,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        return ty + hh

    y = draw_table_header(page, y)

    items = pass_data.get("items", [])
    for idx, it in enumerate(items, start=1):
        if y > page_h - 175:
            page = doc.new_page(width=page_w, height=page_h)
            y = draw_header(page) + 12.0
            y = draw_table_header(page, y)

        row_h = 22.0
        page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + row_h), color=LINE_LIGHT, width=0.5)
        draw_table_grid_lines(page, y, y + row_h, LINE_LIGHT, 0.45)

        pend = max(0.0, float(it["qty"]) - float(it["returned_qty"])) if ptype == "RGP" else 0.0
        vals = [
            (str(idx), "L"),
            (_trunc(it.get("item_code") or "-", 9), "L"),
            (_trunc(it["item_name"], 35), "L"),
            (_trunc(it.get("hsn_sac") or "-", 7), "L"),
            (_fmt_qty(it["qty"]), "R"),
            (it["unit"], "L"),
            (_fmt_num(it["rate"]), "R"),
            (_fmt_num(it["amount"]), "R"),
            (_fmt_qty(it["returned_qty"]) if ptype == "RGP" else "-", "R"),
            (_fmt_qty(pend) if ptype == "RGP" else "-", "R"),
        ]
        cx = margin
        for (val, align), (_, w, _) in zip(vals, cols):
            rect = pymupdf.Rect(cx + 3, y + 6, cx + w - 3, y + row_h - 2)
            page.insert_textbox(
                rect,
                val,
                fontsize=7.8,
                fontname="helv",
                color=BLACK,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        y += row_h

    # Totals Row (clean white Excel row with black border & bold black text)
    page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 24), color=LINE, width=0.8)
    page.insert_text(
        (margin + 10, y + 15.5),
        f"Total Items: {len(items)}    |    Total Qty: {_fmt_qty(pass_data.get('total_qty', 0))}",
        fontsize=8.3,
        fontname="hebo",
        color=BLACK,
    )
    page.insert_textbox(
        pymupdf.Rect(page_w - margin - 240, y + 5, page_w - margin - 10, y + 23),
        f"Total Value: {cur} {_fmt_num(pass_data.get('total_value', 0))}",
        fontsize=9.0,
        fontname="hebo",
        color=BLACK,
        align=pymupdf.TEXT_ALIGN_RIGHT,
    )
    y += 34

    # Status line (plain black bold text, no colored box)
    status_str = pass_data.get("effective_status", pass_data.get("status", ""))
    page.insert_text((margin, y + 10), f"Current Status: {status_str}", fontsize=8.4, fontname="hebo", color=BLACK)
    y += 18

    if pass_data.get("notes"):
        page.insert_text((margin, y + 10), f"Remarks: {_trunc(pass_data['notes'], 95)}", fontsize=7.9, fontname="helv", color=DARK)
        y += 18

    # Return History
    ret_logs = pass_data.get("return_logs") or []
    if ret_logs and y < page_h - 155:
        y += 8
        page.insert_text((margin, y + 10), "INWARD RETURN HISTORY", fontsize=8.2, fontname="hebo", color=BLACK)
        page.draw_line((margin, y + 13), (page_w - margin, y + 13), color=LINE, width=0.6)
        y += 17
        for rl in ret_logs[:5]:
            if y > page_h - 118:
                break
            line = f"- {rl['return_date']}  |  {rl['item_name']}  |  Qty: {_fmt_qty(rl['returned_qty'])} {rl['unit']}  |  Ref: {rl.get('return_challan_no') or '-'}  |  By: {rl.get('received_by') or '-'}"
            page.insert_text((margin + 4, y + 10), _trunc(line, 102), fontsize=7.6, fontname="helv", color=DARK)
            y += 13

    # Footer: Terms & Simple Line-Bordered Signature Boxes
    sig_y = page_h - 108
    terms = settings.get("terms_note") or ""
    if terms:
        page.draw_line((margin, sig_y - 28), (page_w - margin, sig_y - 28), color=LINE_LIGHT, width=0.6)
        page.insert_textbox(
            pymupdf.Rect(margin, sig_y - 24, page_w - margin, sig_y - 2),
            f"Terms: {terms}",
            fontsize=7.2,
            fontname="helv",
            color=GRAY_TEXT,
        )

    sig_w = usable_w / 3.0
    sigs = [
        ("Prepared By", pass_data.get("prepared_by") or ""),
        ("Authorized Signatory", pass_data.get("approved_by") or ""),
        ("Security Gate / Receiver", pass_data.get("security_out_by") or ""),
    ]
    for i, (title, name) in enumerate(sigs):
        sx = margin + i * sig_w
        box = pymupdf.Rect(sx, sig_y, sx + sig_w, sig_y + 62)
        page.draw_rect(box, color=LINE, width=0.7)
        page.insert_text((box.x0 + 8, box.y0 + 15), title, fontsize=8.0, fontname="hebo", color=BLACK)
        if name:
            page.insert_text((box.x0 + 8, box.y0 + 34), _trunc(name, 24), fontsize=7.9, fontname="helv", color=DARK)
        page.draw_line((box.x0 + 8, box.y1 - 15), (box.x1 - 8, box.y1 - 15), color=LINE_LIGHT, width=0.6)
        page.insert_text((box.x0 + 8, box.y1 - 5.5), "Signature & Stamp", fontsize=6.8, fontname="helv", color=GRAY_TEXT)

    page.draw_line((margin, page_h - 24), (page_w - margin, page_h - 24), color=LINE_LIGHT, width=0.5)
    page.insert_text(
        (margin, page_h - 11),
        f"{FULL_COMPANY_NAME}  |  Generated: {_fmt_now_ist()}",
        fontsize=7.2,
        fontname="helv",
        color=BLACK,
    )
    return doc.tobytes()


def generate_report_pdf(
    report_data: dict[str, Any],
    filters: dict[str, Any],
    settings: dict[str, Any],
    report_view: str = "register",
) -> bytes:
    """Generate a clean white Excel-style Landscape A4 IMET Report PDF."""
    doc = pymupdf.open()
    page_w, page_h = 842.0, 595.0
    margin = 30.0
    cur = _cur(settings)
    logo_file = _active_logo_path()

    summary = report_data.get("summary", {})
    filter_parts = [f"{k}: {v}" for k, v in filters.items() if v and v != "ALL"]
    filter_str = " | ".join(filter_parts) if filter_parts else "All Records"

    view_titles = {
        "register": "GATE PASS REGISTER REPORT (RGP / NRGP)",
        "items": "ITEM-WISE MATERIAL MOVEMENT REPORT",
        "parties": "PARTY-WISE GATE PASS SUMMARY REPORT",
    }
    report_title = view_titles.get(report_view, view_titles["register"])

    if report_view == "items":
        cols = [
            ("Pass No", 84, "L"),
            ("Type", 38, "L"),
            ("Date", 62, "L"),
            ("Partner Name", 132, "L"),
            ("Item Description", 148, "L"),
            ("Unit", 36, "L"),
            ("Qty", 52, "R"),
            ("Ret.", 48, "R"),
            ("Pend.", 48, "R"),
            (f"Rate ({cur})", 62, "R"),
            (f"Amount ({cur})", 72, "R"),
        ]
        raw_rows = report_data.get("items", [])
    elif report_view == "parties":
        cols = [
            ("Partner Name", 220, "L"),
            ("GSTIN", 118, "L"),
            ("Total Passes", 78, "R"),
            ("RGP Count", 72, "R"),
            ("NRGP Count", 74, "R"),
            ("Pending RGP", 78, "R"),
            (f"Total Value ({cur})", 72, "R"),
            (f"Pending Value ({cur})", 70, "R"),
        ]
        raw_rows = report_data.get("parties", [])
    else:
        cols = [
            ("Pass No", 84, "L"),
            ("Type", 36, "L"),
            ("Issue Date", 62, "L"),
            ("Exp. Return", 62, "L"),
            ("Partner Name", 136, "L"),
            ("Department", 74, "L"),
            ("Vehicle No", 74, "L"),
            ("Qty", 44, "R"),
            ("Pend.", 44, "R"),
            (f"Value ({cur})", 78, "R"),
            ("Status", 88, "L"),
        ]
        raw_rows = report_data.get("passes", [])

    def draw_rep_grid(p: pymupdf.Page, top_y: float, bot_y: float, col_line: tuple[float, float, float], w_line: float) -> None:
        cx = margin
        for _, w, _ in cols[:-1]:
            cx += w
            p.draw_line((cx, top_y), (cx, bot_y), color=col_line, width=w_line)

    def new_report_page() -> tuple[pymupdf.Page, float]:
        p = doc.new_page(width=page_w, height=page_h)
        _draw_watermark(p)

        y = 20.0
        tx = margin
        if logo_file.is_file():
            p.insert_image(pymupdf.Rect(tx, y, tx + 94.0, y + 29.0), filename=str(logo_file), keep_proportion=True)
            name_y = y + 40.0
        else:
            name_y = y + 18.0
        p.insert_text((tx, name_y), FULL_COMPANY_NAME, fontsize=10.5, fontname="hebo", color=BLACK)
        p.insert_text((tx, name_y + 12), report_title, fontsize=8.4, fontname="helv", color=DARK)
        p.insert_textbox(
            pymupdf.Rect(page_w - margin - 260, y + 8, page_w - margin, y + 42),
            f"Generated: {_fmt_now_ist()}\nFilters: {_trunc(filter_str, 55)}",
            fontsize=7.8,
            fontname="helv",
            color=DARK,
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )
        y = name_y + 20.0

        # Summary line (Excel-style thin bordered row, pure white)
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 22), color=LINE, width=0.7)
        kpi_line = (
            f"Passes: {summary.get('total_passes', 0)}    |    "
            f"Line Items: {summary.get('total_items', 0)}    |    "
            f"Overdue RGP: {summary.get('overdue_count', 0)}    |    "
            f"Total Value: {cur} {_fmt_num(summary.get('total_value', 0))}    |    "
            f"Pending RGP Value: {cur} {_fmt_num(summary.get('pending_value', 0))}"
        )
        p.insert_text((margin + 10, y + 14.5), kpi_line, fontsize=8.1, fontname="hebo", color=BLACK)
        y += 28.0

        # Table header (Excel-style white background, black text, thin grid lines)
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 22), color=LINE, width=0.8)
        draw_rep_grid(p, y, y + 22, LINE, 0.55)
        cx = margin
        for lbl, w, align in cols:
            p.insert_textbox(
                pymupdf.Rect(cx + 3, y + 5.5, cx + w - 3, y + 20),
                lbl,
                fontsize=7.7,
                fontname="hebo",
                color=BLACK,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        return p, y + 22

    page, y = new_report_page()
    for r in raw_rows:
        if y > page_h - 52:
            page, y = new_report_page()
        row_h = 19.5
        page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + row_h), color=LINE_LIGHT, width=0.45)
        draw_rep_grid(page, y, y + row_h, LINE_LIGHT, 0.4)

        if report_view == "items":
            cells = [
                r["pass_no"],
                r["pass_type"],
                r["issue_date"],
                _trunc(r["party_name"], 24),
                _trunc(r["item_name"], 28),
                r["unit"],
                _fmt_qty(r["qty"]),
                _fmt_qty(r["returned_qty"]),
                _fmt_qty(r["pending_qty"]),
                _fmt_num(r["rate"]),
                _fmt_num(r["amount"]),
            ]
        elif report_view == "parties":
            cells = [
                _trunc(r["party_name"], 40),
                r.get("party_gstin") or "-",
                str(r["total_passes"]),
                str(r["rgp_count"]),
                str(r["nrgp_count"]),
                str(r["pending_passes"]),
                _fmt_num(r["total_value"]),
                _fmt_num(r["pending_value"]),
            ]
        else:
            st = r.get("effective_status", r.get("status", ""))
            if st == "Overdue" and r.get("overdue_days"):
                st = f"Overdue ({r['overdue_days']}d)"
            cells = [
                r["pass_no"],
                r["pass_type"],
                r["issue_date"],
                r.get("expected_return_date") or "-",
                _trunc(r["party_name"], 25),
                _trunc(r.get("department") or "-", 14),
                _trunc(r.get("vehicle_no") or "-", 14),
                _fmt_qty(r.get("total_qty", 0)),
                _fmt_qty(r.get("pending_qty", 0)) if r["pass_type"] == "RGP" else "-",
                _fmt_num(r.get("total_value", 0)),
                st,
            ]

        cx = margin
        for val, (_, w, align) in zip(cells, cols):
            page.insert_textbox(
                pymupdf.Rect(cx + 3, y + 5, cx + w - 3, y + row_h - 1),
                val,
                fontsize=7.6,
                fontname="helv",
                color=BLACK,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        y += row_h

    total_pages = len(doc)
    for p_idx in range(total_pages):
        p = doc[p_idx]
        p.draw_line((margin, page_h - 22), (page_w - margin, page_h - 22), color=LINE_LIGHT, width=0.5)
        p.insert_text((margin, page_h - 9), f"{FULL_COMPANY_NAME}  -  Confidential Internal Register", fontsize=7.1, fontname="helv", color=BLACK)
        p.insert_textbox(
            pymupdf.Rect(page_w - margin - 120, page_h - 18, page_w - margin, page_h - 4),
            f"Page {p_idx + 1} of {total_pages}",
            fontsize=7.5,
            fontname="helv",
            color=BLACK,
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )

    return doc.tobytes()
