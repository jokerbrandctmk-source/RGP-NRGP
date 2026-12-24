"""PyMuPDF-powered A4 PDF exporter for IMET Gate Pass Challans & ERP Reports."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pymupdf

STATIC_DIR = Path(__file__).resolve().parent / "static"
LOGO_PATH = STATIC_DIR / "imet-logo.png"
WATERMARK_PATH = STATIC_DIR / "imet-watermark.png"

FULL_COMPANY_NAME = "International Mechatronics Engineering & Technologies"

# Website-matched vibrant ERP color palette (RGB 0..1)
NAVY = (0.06, 0.24, 0.48)        # #0F3D7A — IMET Brand Navy
BLUE = (0.15, 0.39, 0.92)        # #2563EB — Website Primary Blue
BLUE_SOFT = (0.94, 0.96, 1.00)   # #EFF6FF — Soft Blue Tint
RED = (0.86, 0.15, 0.15)         # #DC2626 — Website Red Accent
RED_SOFT = (0.99, 0.95, 0.95)    # #FEF2F2
GREEN = (0.09, 0.64, 0.29)       # #16A34A — Website Green Accent
GREEN_DARK = (0.08, 0.50, 0.24)  # #15803D
GREEN_SOFT = (0.94, 0.99, 0.96)  # #F0FDF4
AMBER = (0.85, 0.47, 0.02)       # #D97706
INK = (0.06, 0.09, 0.16)         # #0F172A
MUTED = (0.39, 0.45, 0.55)       # #64748B
BORDER = (0.80, 0.84, 0.89)      # #CBD5E1
SOFT_BG = (0.96, 0.98, 1.00)     # #F5F9FF
ROW_ALT = (0.97, 0.98, 1.00)     # #F8FAFF
WHITE = (1.0, 1.0, 1.0)


def _cur(settings: dict[str, Any]) -> str:
    sym = settings.get("currency_symbol") or "Rs."
    return "Rs." if sym == "₹" else sym


def _fmt_num(val: float | int) -> str:
    return f"{float(val):,.2f}"


def _fmt_qty(val: float | int) -> str:
    v = float(val)
    return f"{int(v)}" if abs(v - round(v)) < 1e-6 else f"{v:.2f}"


def _trunc(text: str, max_chars: int) -> str:
    s = (text or "").replace("\n", " ").strip()
    return s if len(s) <= max_chars else s[: max_chars - 3] + "..."


def _status_color(status: str) -> tuple[float, float, float]:
    if status == "Overdue":
        return RED
    if status in ("Partial Return", "Open"):
        return AMBER
    if status == "Returned":
        return GREEN_DARK
    if status == "Dispatched":
        return BLUE
    return INK


def _draw_watermark(page: pymupdf.Page) -> None:
    """Draw a soft centered IMET logo watermark behind page content."""
    if not WATERMARK_PATH.is_file():
        return
    pw, ph = page.rect.width, page.rect.height
    wm_w = min(pw * 0.62, 420.0)
    wm_h = wm_w * (292.0 / 855.0)
    x0 = (pw - wm_w) / 2.0
    y0 = (ph - wm_h) / 2.0 + 18.0
    page.insert_image(
        pymupdf.Rect(x0, y0, x0 + wm_w, y0 + wm_h),
        filename=str(WATERMARK_PATH),
        keep_proportion=True,
        overlay=False,
    )


def _draw_top_brand_bar(page: pymupdf.Page) -> None:
    """Draw a sleek tri-color top accent strip matching the website (Red / Blue / Green)."""
    pw = page.rect.width
    seg = pw / 3.0
    page.draw_rect(pymupdf.Rect(0, 0, seg, 6), color=None, fill=RED)
    page.draw_rect(pymupdf.Rect(seg, 0, seg * 2, 6), color=None, fill=BLUE)
    page.draw_rect(pymupdf.Rect(seg * 2, 0, pw, 6), color=None, fill=GREEN)


def generate_challan_pdf(pass_data: dict[str, Any], settings: dict[str, Any]) -> bytes:
    """Generate a vibrant Portrait A4 Official IMET Gate Pass Challan PDF."""
    doc = pymupdf.open()
    page_w, page_h = 595.0, 842.0
    margin = 32.0
    usable_w = page_w - 2 * margin
    cur = _cur(settings)

    ptype = pass_data["pass_type"]
    accent = GREEN_DARK if ptype == "RGP" else BLUE
    accent_soft = GREEN_SOFT if ptype == "RGP" else BLUE_SOFT

    page = doc.new_page(width=page_w, height=page_h)

    def draw_header(p: pymupdf.Page) -> float:
        _draw_top_brand_bar(p)
        _draw_watermark(p)

        y = 24.0
        hdr_h = 114.0
        # Soft tinted card header with navy left edge accent
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + hdr_h), color=BORDER, fill=BLUE_SOFT, width=0.8)
        p.draw_rect(pymupdf.Rect(margin, y, margin + 4.5, y + hdr_h), color=None, fill=NAVY)

        # Left: IMET Logo + Full Company Name + Address/GST/Email/Phone
        text_x = margin + 14
        if LOGO_PATH.is_file():
            logo_rect = pymupdf.Rect(text_x, y + 8, text_x + 122, y + 44)
            p.insert_image(logo_rect, filename=str(LOGO_PATH), keep_proportion=True)
            name_y = y + 54
        else:
            p.insert_text((text_x, y + 26), "IMET", fontsize=17, fontname="hebo", color=NAVY)
            name_y = y + 42

        # Full company name directly below the logo
        p.insert_text(
            (text_x, name_y),
            FULL_COMPANY_NAME,
            fontsize=8.6,
            fontname="hebo",
            color=NAVY,
        )

        # Address wrapped neatly
        p.insert_textbox(
            pymupdf.Rect(text_x, name_y + 5, page_w - margin - 210, name_y + 30),
            settings.get("company_address", ""),
            fontsize=7.3,
            fontname="helv",
            color=MUTED,
        )

        # GSTIN, Phone, Email
        p.insert_text(
            (text_x, y + 90),
            f"GSTIN: {settings.get('company_gstin', '06BPUPM2794D1ZG')}   |   Ph: {settings.get('company_phone', '8802006482')}",
            fontsize=7.7,
            fontname="hebo",
            color=INK,
        )
        email_str = settings.get("company_email") or "info@imetfbd.com, imetfbd@gmail.com"
        p.insert_text((text_x, y + 102), f"Email: {_trunc(email_str, 58)}", fontsize=7.4, fontname="helv", color=BLUE)

        # Right: Document Type Banner Box
        badge_w = 192.0
        bx = page_w - margin - badge_w - 10
        p.draw_rect(pymupdf.Rect(bx, y + 12, bx + badge_w, y + hdr_h - 12), color=BORDER, fill=WHITE, width=0.8)
        p.draw_rect(pymupdf.Rect(bx, y + 12, bx + badge_w, y + 36), color=None, fill=accent)
        title_txt = "RETURNABLE GATE PASS" if ptype == "RGP" else "NON-RETURNABLE GATE PASS"
        p.insert_textbox(
            pymupdf.Rect(bx + 4, y + 16, bx + badge_w - 4, y + 36),
            title_txt,
            fontsize=8.6,
            fontname="hebo",
            color=WHITE,
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
        p.insert_text((bx + 10, y + 54), f"Pass No : {pass_data['pass_no']}", fontsize=9.2, fontname="hebo", color=NAVY)
        p.insert_text((bx + 10, y + 69), f"Date    : {pass_data['issue_date']}", fontsize=8.4, fontname="helv", color=INK)
        if ptype == "RGP":
            exp = pass_data.get("expected_return_date") or "-"
            p.insert_text((bx + 10, y + 83), f"Exp.Ret : {exp}", fontsize=8.4, fontname="hebo", color=RED)
        else:
            p.insert_text((bx + 10, y + 83), f"Status  : {pass_data.get('effective_status', '')}", fontsize=8.4, fontname="hebo", color=BLUE)

        p.insert_text((bx + 10, y + 96), f"Type    : {ptype} Official Copy", fontsize=7.3, fontname="helv", color=MUTED)

        return y + hdr_h + 14

    y = draw_header(page)

    # Two-column metadata cards: Partner Details & Transport Details
    box_h = 108.0
    col_gap = 12.0
    col_w = (usable_w - col_gap) / 2.0

    # Left card: Partner Details
    r_left = pymupdf.Rect(margin, y, margin + col_w, y + box_h)
    page.draw_rect(r_left, color=BORDER, fill=WHITE, width=0.8)
    page.draw_rect(pymupdf.Rect(margin, y, margin + col_w, y + 20), color=None, fill=NAVY)
    page.insert_text((margin + 10, y + 13.5), "PARTNER DETAILS", fontsize=7.8, fontname="hebo", color=WHITE)
    page.insert_text((margin + 10, y + 34), _trunc(pass_data.get("party_name", ""), 38), fontsize=9.8, fontname="hebo", color=INK)
    page.insert_textbox(
        pymupdf.Rect(margin + 10, y + 39, margin + col_w - 10, y + 66),
        pass_data.get("party_address") or "-",
        fontsize=7.7,
        fontname="helv",
        color=MUTED,
    )
    page.insert_text((margin + 10, y + 73), f"GST No.: {pass_data.get('party_gstin') or '-'}  |  Ph: {pass_data.get('party_phone') or '-'}", fontsize=7.6, fontname="hebo", color=INK)
    page.insert_text((margin + 10, y + 86), f"Kind Attend: {_trunc(pass_data.get('party_kind_attend') or '-', 30)}", fontsize=7.5, fontname="helv", color=MUTED)
    state_str = f"{pass_data.get('party_state_name') or '-'}" + (f" ({pass_data['party_state_code']})" if pass_data.get("party_state_code") else "")
    page.insert_text((margin + 10, y + 99), f"State: {state_str}  |  Email: {_trunc(pass_data.get('party_email') or '-', 25)}", fontsize=7.3, fontname="helv", color=BLUE)

    # Right card: Transport & Dispatch Details
    rx = margin + col_w + col_gap
    r_right = pymupdf.Rect(rx, y, rx + col_w, y + box_h)
    page.draw_rect(r_right, color=BORDER, fill=WHITE, width=0.8)
    page.draw_rect(pymupdf.Rect(rx, y, rx + col_w, y + 20), color=None, fill=accent)
    page.insert_text((rx + 10, y + 13.5), "TRANSPORT & DISPATCH DETAILS", fontsize=7.8, fontname="hebo", color=WHITE)
    meta_lines = [
        ("Department", pass_data.get("department") or "-"),
        ("Consume Person", pass_data.get("consume_person") or "-"),
        ("Purpose", _trunc(pass_data.get("purpose") or "-", 28)),
        ("Ref / PO No", pass_data.get("po_reference") or "-"),
        ("Vehicle No", pass_data.get("vehicle_no") or "-"),
        ("E-Way / Driver", f"{pass_data.get('eway_bill_no') or '-'}  |  {pass_data.get('driver_name') or '-'}"),
    ]
    my = y + 34
    for lbl, val in meta_lines:
        page.insert_text((rx + 10, my), f"{lbl}:", fontsize=7.5, fontname="hebo", color=NAVY)
        page.insert_text((rx + 80, my), _trunc(val, 30), fontsize=7.7, fontname="helv", color=INK)
        my += 12.6

    y += box_h + 16

    # Items Table Columns (exact sum = 531pt = usable_w)
    cols = [
        ("#", 22, "L"),
        ("Code", 52, "L"),
        ("Item Description", 168, "L"),
        ("HSN", 42, "L"),
        ("Qty", 40, "R"),
        ("Unit", 32, "L"),
        ("Rate", 52, "R"),
        ("Amount", 63, "R"),
        ("Ret.", 30, "R"),
        ("Pend.", 30, "R"),
    ]

    def draw_table_header(p: pymupdf.Page, ty: float) -> float:
        hdr_bar_h = 24.0
        p.draw_rect(pymupdf.Rect(margin, ty, page_w - margin, ty + hdr_bar_h), color=None, fill=NAVY)
        cx = margin
        for label, w, align in cols:
            rect = pymupdf.Rect(cx + 3, ty + 6, cx + w - 3, ty + hdr_bar_h - 3)
            p.insert_textbox(
                rect,
                label,
                fontsize=7.8,
                fontname="hebo",
                color=WHITE,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        return ty + hdr_bar_h

    y = draw_table_header(page, y)

    items = pass_data.get("items", [])
    for idx, it in enumerate(items, start=1):
        if y > page_h - 175:
            page = doc.new_page(width=page_w, height=page_h)
            y = draw_header(page)
            y = draw_table_header(page, y)

        row_h = 24.0
        fill = ROW_ALT if idx % 2 == 0 else WHITE
        page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + row_h), color=BORDER, fill=fill, width=0.5)

        pend = max(0.0, float(it["qty"]) - float(it["returned_qty"])) if ptype == "RGP" else 0.0
        vals = [
            (str(idx), "L"),
            (_trunc(it.get("item_code") or "-", 9), "L"),
            (_trunc(it["item_name"], 34), "L"),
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
            rect = pymupdf.Rect(cx + 3, y + 7, cx + w - 3, y + row_h - 2)
            page.insert_textbox(
                rect,
                val,
                fontsize=7.8,
                fontname="helv",
                color=INK,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        y += row_h

    # Totals Row (soft accent tint)
    page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 26), color=BORDER, fill=accent_soft, width=0.8)
    page.insert_text(
        (margin + 10, y + 16.5),
        f"Total Items: {len(items)}    |    Total Qty: {_fmt_qty(pass_data.get('total_qty', 0))}",
        fontsize=8.4,
        fontname="hebo",
        color=NAVY,
    )
    page.insert_textbox(
        pymupdf.Rect(page_w - margin - 240, y + 5, page_w - margin - 10, y + 25),
        f"Total Value: {cur} {_fmt_num(pass_data.get('total_value', 0))}",
        fontsize=9.2,
        fontname="hebo",
        color=accent,
        align=pymupdf.TEXT_ALIGN_RIGHT,
    )
    y += 36

    # Status Pill
    status_str = pass_data.get("effective_status", pass_data.get("status", ""))
    st_color = _status_color(status_str)
    pill_w = max(130.0, len(f"Current Status: {status_str}") * 5.2 + 20)
    page.draw_rect(pymupdf.Rect(margin, y, margin + pill_w, y + 20), color=st_color, fill=WHITE, width=0.9)
    page.insert_text((margin + 10, y + 13.5), f"Current Status: {status_str}", fontsize=8.3, fontname="hebo", color=st_color)
    y += 28

    if pass_data.get("notes"):
        page.insert_text((margin, y + 10), f"Remarks: {_trunc(pass_data['notes'], 95)}", fontsize=8, fontname="helv", color=MUTED)
        y += 20

    # Return History
    ret_logs = pass_data.get("return_logs") or []
    if ret_logs and y < page_h - 155:
        y += 6
        page.insert_text((margin, y + 10), "INWARD RETURN HISTORY", fontsize=8.4, fontname="hebo", color=NAVY)
        y += 14
        for rl in ret_logs[:5]:
            if y > page_h - 118:
                break
            line = f"- {rl['return_date']}  |  {rl['item_name']}  |  Qty: {_fmt_qty(rl['returned_qty'])} {rl['unit']}  |  Ref: {rl.get('return_challan_no') or '-'}  |  By: {rl.get('received_by') or '-'}"
            page.insert_text((margin + 6, y + 10), _trunc(line, 102), fontsize=7.6, fontname="helv", color=MUTED)
            y += 13

    # Footer: Terms & Color-Accented Signature Boxes
    sig_y = page_h - 110
    terms = settings.get("terms_note") or ""
    if terms:
        page.draw_line((margin, sig_y - 28), (page_w - margin, sig_y - 28), color=BORDER, width=0.7)
        page.insert_textbox(
            pymupdf.Rect(margin, sig_y - 24, page_w - margin, sig_y - 2),
            f"Terms: {terms}",
            fontsize=7.2,
            fontname="helv",
            color=MUTED,
        )

    sig_w = usable_w / 3.0
    sigs = [
        ("Prepared By", pass_data.get("prepared_by") or "", BLUE),
        ("Authorized Signatory", pass_data.get("approved_by") or "", NAVY),
        ("Security Gate / Receiver", pass_data.get("security_out_by") or "", GREEN_DARK),
    ]
    for i, (title, name, bar_col) in enumerate(sigs):
        sx = margin + i * sig_w
        box = pymupdf.Rect(sx + (4 if i > 0 else 0), sig_y, sx + sig_w - (4 if i < 2 else 0), sig_y + 64)
        page.draw_rect(box, color=BORDER, fill=WHITE, width=0.7)
        page.draw_rect(pymupdf.Rect(box.x0, box.y0, box.x1, box.y0 + 3.5), color=None, fill=bar_col)
        page.insert_text((box.x0 + 8, box.y0 + 16), title, fontsize=8, fontname="hebo", color=NAVY)
        if name:
            page.insert_text((box.x0 + 8, box.y0 + 35), _trunc(name, 24), fontsize=8, fontname="helv", color=MUTED)
        page.draw_line((box.x0 + 8, box.y1 - 15), (box.x1 - 8, box.y1 - 15), color=BORDER, width=0.6)
        page.insert_text((box.x0 + 8, box.y1 - 5.5), "Signature & Stamp", fontsize=6.8, fontname="helv", color=MUTED)

    # Bottom footer strip
    page.draw_rect(pymupdf.Rect(0, page_h - 24, page_w, page_h), color=None, fill=BLUE_SOFT)
    page.insert_text(
        (margin, page_h - 9.5),
        f"{FULL_COMPANY_NAME}  |  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        fontsize=7.2,
        fontname="hebo",
        color=NAVY,
    )
    return doc.tobytes()


def generate_report_pdf(
    report_data: dict[str, Any],
    filters: dict[str, Any],
    settings: dict[str, Any],
    report_view: str = "register",
) -> bytes:
    """Generate a Landscape A4 IMET Gate Pass ERP Report PDF with logo, watermark & website colors."""
    doc = pymupdf.open()
    page_w, page_h = 842.0, 595.0
    margin = 30.0
    cur = _cur(settings)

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

    def new_report_page() -> tuple[pymupdf.Page, float]:
        p = doc.new_page(width=page_w, height=page_h)
        _draw_top_brand_bar(p)
        _draw_watermark(p)

        y = 22.0
        tx = margin
        if LOGO_PATH.is_file():
            p.insert_image(pymupdf.Rect(margin, y, margin + 96, y + 32), filename=str(LOGO_PATH), keep_proportion=True)
            tx = margin + 106
        p.insert_text((tx, y + 14), FULL_COMPANY_NAME, fontsize=11.5, fontname="hebo", color=NAVY)
        p.insert_text((tx, y + 27), report_title, fontsize=9, fontname="hebo", color=BLUE)
        p.insert_textbox(
            pymupdf.Rect(page_w - margin - 260, y + 2, page_w - margin, y + 34),
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\nFilters: {_trunc(filter_str, 55)}",
            fontsize=7.8,
            fontname="helv",
            color=MUTED,
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )
        y += 40

        # KPI summary strip
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 24), color=BORDER, fill=BLUE_SOFT, width=0.8)
        kpi_line = (
            f"Passes: {summary.get('total_passes', 0)}    |    "
            f"Line Items: {summary.get('total_items', 0)}    |    "
            f"Overdue RGP: {summary.get('overdue_count', 0)}    |    "
            f"Total Value: {cur} {_fmt_num(summary.get('total_value', 0))}    |    "
            f"Pending RGP Value: {cur} {_fmt_num(summary.get('pending_value', 0))}"
        )
        p.insert_text((margin + 12, y + 15.5), kpi_line, fontsize=8.4, fontname="hebo", color=NAVY)
        y += 32

        # Table header
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 24), color=None, fill=NAVY)
        cx = margin
        for lbl, w, align in cols:
            p.insert_textbox(
                pymupdf.Rect(cx + 3, y + 6.5, cx + w - 3, y + 21),
                lbl,
                fontsize=7.7,
                fontname="hebo",
                color=WHITE,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        return p, y + 24

    page, y = new_report_page()
    for idx, r in enumerate(raw_rows):
        if y > page_h - 54:
            page, y = new_report_page()
        row_h = 20.0
        fill = ROW_ALT if idx % 2 == 1 else WHITE
        page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + row_h), color=BORDER, fill=fill, width=0.45)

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
            color = _status_color(r.get("effective_status", "")) if (report_view == "register" and val.startswith(("Overdue", "Returned", "Partial", "Dispatched"))) else INK
            page.insert_textbox(
                pymupdf.Rect(cx + 3, y + 5.5, cx + w - 3, y + row_h - 1),
                val,
                fontsize=7.6,
                fontname="helv",
                color=color,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        y += row_h

    total_pages = len(doc)
    for p_idx in range(total_pages):
        p = doc[p_idx]
        p.draw_rect(pymupdf.Rect(0, page_h - 22, page_w, page_h), color=None, fill=BLUE_SOFT)
        p.insert_text((margin, page_h - 8), f"{FULL_COMPANY_NAME}  -  Confidential Internal Register", fontsize=7.2, fontname="hebo", color=NAVY)
        p.insert_textbox(
            pymupdf.Rect(page_w - margin - 120, page_h - 18, page_w - margin, page_h - 4),
            f"Page {p_idx + 1} of {total_pages}",
            fontsize=7.5,
            fontname="hebo",
            color=NAVY,
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )

    return doc.tobytes()
