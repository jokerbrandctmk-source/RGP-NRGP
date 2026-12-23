"""PyMuPDF-powered A4 PDF exporter for Gate Pass Challans & ERP Reports."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pymupdf

LOGO_PATH = Path(__file__).resolve().parent / "static" / "imet-logo.png"

# Monochrome minimal ERP palette (RGB 0..1)
INK = (0.09, 0.09, 0.11)       # #18181B
MUTED = (0.44, 0.44, 0.48)     # #71717A
BORDER = (0.85, 0.85, 0.88)    # #D9D9E0
SOFT_BG = (0.97, 0.97, 0.98)   # #F7F7FA
HEADER_BG = (0.09, 0.09, 0.11) # #18181B
WHITE = (1.0, 1.0, 1.0)
ACCENT_AMBER = (0.71, 0.33, 0.04)
ACCENT_RED = (0.72, 0.11, 0.11)
ACCENT_GREEN = (0.08, 0.50, 0.24)


def _cur(settings: dict[str, Any]) -> str:
    sym = settings.get("currency_symbol") or "Rs."
    # Base14 Helvetica in PDF supports ASCII/Latin-1 cleanly; fallback ₹ -> Rs. for Helvetica safety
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
        return ACCENT_RED
    if status in ("Partial Return", "Open"):
        return ACCENT_AMBER
    if status == "Returned":
        return ACCENT_GREEN
    return INK


def generate_challan_pdf(pass_data: dict[str, Any], settings: dict[str, Any]) -> bytes:
    """Generate a crisp Portrait A4 Official Gate Pass Challan PDF."""
    doc = pymupdf.open()
    page_w, page_h = 595.0, 842.0
    margin = 34.0
    usable_w = page_w - 2 * margin
    cur = _cur(settings)

    page = doc.new_page(width=page_w, height=page_h)

    def draw_header(p: pymupdf.Page) -> float:
        y = margin
        # Outer header box
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 96), color=BORDER, fill=SOFT_BG, width=0.8)
        # Left: IMET Logo + Company info
        text_x = margin + 12
        if LOGO_PATH.is_file():
            logo_rect = pymupdf.Rect(margin + 12, y + 9, margin + 114, y + 40)
            p.insert_image(logo_rect, filename=str(LOGO_PATH), keep_proportion=True)
            addr_y = y + 46
        else:
            p.insert_text((text_x, y + 20), _trunc(settings.get("company_name", "IMET"), 42), fontsize=13, fontname="hebo", color=INK)
            addr_y = y + 32

        p.insert_textbox(
            pymupdf.Rect(text_x, addr_y, page_w - margin - 208, addr_y + 24),
            settings.get("company_address", ""),
            fontsize=7.3,
            fontname="helv",
            color=MUTED,
        )
        p.insert_text(
            (text_x, y + 73),
            f"GSTIN: {settings.get('company_gstin', '-')}   |   Ph: {settings.get('company_phone', '-')}",
            fontsize=7.6,
            fontname="hebo",
            color=INK,
        )
        email_str = settings.get("company_email") or ""
        if email_str:
            p.insert_text((text_x, y + 85), f"Email: {_trunc(email_str, 58)}", fontsize=7.4, fontname="helv", color=MUTED)

        # Right: Document Type Banner
        badge_w = 188.0
        bx = page_w - margin - badge_w - 10
        p.draw_rect(pymupdf.Rect(bx, y + 12, bx + badge_w, y + 34), color=HEADER_BG, fill=HEADER_BG)
        ptype = pass_data["pass_type"]
        title_txt = "RETURNABLE GATE PASS" if ptype == "RGP" else "NON-RETURNABLE GATE PASS"
        p.insert_textbox(
            pymupdf.Rect(bx, y + 17, bx + badge_w, y + 32),
            title_txt,
            fontsize=9,
            fontname="hebo",
            color=WHITE,
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
        p.insert_text((bx + 4, y + 51), f"Pass No : {pass_data['pass_no']}", fontsize=9.5, fontname="hebo", color=INK)
        p.insert_text((bx + 4, y + 65), f"Date    : {pass_data['issue_date']}", fontsize=8.5, fontname="helv", color=INK)
        if ptype == "RGP":
            exp = pass_data.get("expected_return_date") or "-"
            p.insert_text((bx + 4, y + 79), f"Exp.Ret : {exp}", fontsize=8.5, fontname="helv", color=INK)
        else:
            p.insert_text((bx + 4, y + 79), f"Status  : {pass_data.get('effective_status', '')}", fontsize=8.5, fontname="helv", color=INK)

        return y + 106

    y = draw_header(page)

    # Two-column metadata cards: Party & Logistics
    box_h = 100.0
    col_gap = 10.0
    col_w = (usable_w - col_gap) / 2.0

    # Left card: Partner Details
    r_left = pymupdf.Rect(margin, y, margin + col_w, y + box_h)
    page.draw_rect(r_left, color=BORDER, width=0.8)
    page.draw_rect(pymupdf.Rect(margin, y, margin + col_w, y + 18), color=BORDER, fill=SOFT_BG, width=0.8)
    page.insert_text((margin + 8, y + 12.5), "PARTNER DETAILS", fontsize=8, fontname="hebo", color=INK)
    page.insert_text((margin + 8, y + 32), _trunc(pass_data.get("party_name", ""), 38), fontsize=9.5, fontname="hebo", color=INK)
    page.insert_textbox(
        pymupdf.Rect(margin + 8, y + 36, margin + col_w - 8, y + 60),
        pass_data.get("party_address") or "-",
        fontsize=7.6,
        fontname="helv",
        color=MUTED,
    )
    page.insert_text((margin + 8, y + 68), f"GSTIN: {pass_data.get('party_gstin') or '-'}  |  Ph: {pass_data.get('party_phone') or '-'}", fontsize=7.6, fontname="helv", color=INK)
    page.insert_text((margin + 8, y + 80), f"Kind Attend: {_trunc(pass_data.get('party_kind_attend') or '-', 28)}", fontsize=7.5, fontname="helv", color=MUTED)
    state_str = f"{pass_data.get('party_state_name') or '-'}" + (f" ({pass_data['party_state_code']})" if pass_data.get("party_state_code") else "")
    page.insert_text((margin + 8, y + 92), f"State: {state_str}  |  Email: {_trunc(pass_data.get('party_email') or '-', 26)}", fontsize=7.4, fontname="helv", color=MUTED)

    # Right card: Logistics & Reference
    rx = margin + col_w + col_gap
    r_right = pymupdf.Rect(rx, y, rx + col_w, y + box_h)
    page.draw_rect(r_right, color=BORDER, width=0.8)
    page.draw_rect(pymupdf.Rect(rx, y, rx + col_w, y + 18), color=BORDER, fill=SOFT_BG, width=0.8)
    page.insert_text((rx + 8, y + 12.5), "TRANSPORT & DISPATCH DETAILS", fontsize=8, fontname="hebo", color=INK)
    meta_lines = [
        ("Department", pass_data.get("department") or "-"),
        ("Consume Person", pass_data.get("consume_person") or "-"),
        ("Purpose", _trunc(pass_data.get("purpose") or "-", 28)),
        ("Ref / PO No", pass_data.get("po_reference") or "-"),
        ("Vehicle / E-Way", f"{pass_data.get('vehicle_no') or '-'} / {pass_data.get('eway_bill_no') or '-'}"),
        ("Driver", f"{pass_data.get('driver_name') or '-'} ({pass_data.get('driver_phone') or '-'})"),
    ]
    my = y + 30
    for lbl, val in meta_lines:
        page.insert_text((rx + 8, my), f"{lbl}:", fontsize=7.5, fontname="hebo", color=MUTED)
        page.insert_text((rx + 78, my), val, fontsize=7.6, fontname="helv", color=INK)
        my += 12

    y += box_h + 14

    # Items Table Header
    cols = [
        ("#", 22, "L"),
        ("Code", 52, "L"),
        ("Item Description", 168, "L"),
        ("HSN", 40, "L"),
        ("Qty", 42, "R"),
        ("Unit", 32, "L"),
        (f"Rate", 52, "R"),
        (f"Amount", 61, "R"),
        ("Ret.", 29, "R"),
        ("Pend.", 29, "R"),
    ]

    def draw_table_header(p: pymupdf.Page, ty: float) -> float:
        p.draw_rect(pymupdf.Rect(margin, ty, page_w - margin, ty + 20), color=HEADER_BG, fill=HEADER_BG)
        cx = margin
        for label, w, align in cols:
            rect = pymupdf.Rect(cx + 3, ty + 5, cx + w - 3, ty + 18)
            p.insert_textbox(
                rect,
                label,
                fontsize=7.8,
                fontname="hebo",
                color=WHITE,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        return ty + 20

    y = draw_table_header(page, y)

    items = pass_data.get("items", [])
    for idx, it in enumerate(items, start=1):
        if y > page_h - 170:
            page = doc.new_page(width=page_w, height=page_h)
            y = draw_header(page)
            y = draw_table_header(page, y)

        row_h = 22.0
        fill = SOFT_BG if idx % 2 == 0 else WHITE
        page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + row_h), color=BORDER, fill=fill, width=0.5)

        pend = max(0.0, float(it["qty"]) - float(it["returned_qty"])) if pass_data["pass_type"] == "RGP" else 0.0
        desc = _trunc(it["item_name"], 34)
        vals = [
            (str(idx), "L"),
            (_trunc(it.get("item_code") or "-", 9), "L"),
            (desc, "L"),
            (_trunc(it.get("hsn_sac") or "-", 7), "L"),
            (_fmt_qty(it["qty"]), "R"),
            (it["unit"], "L"),
            (_fmt_num(it["rate"]), "R"),
            (_fmt_num(it["amount"]), "R"),
            (_fmt_qty(it["returned_qty"]) if pass_data["pass_type"] == "RGP" else "-", "R"),
            (_fmt_qty(pend) if pass_data["pass_type"] == "RGP" else "-", "R"),
        ]
        cx = margin
        for (val, align), (_, w, _) in zip(vals, cols):
            rect = pymupdf.Rect(cx + 3, y + 6, cx + w - 3, y + row_h - 2)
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

    # Totals Row
    page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 22), color=BORDER, fill=SOFT_BG, width=0.8)
    page.insert_text((margin + 8, y + 14.5), f"Total Items: {len(items)}   |   Total Qty: {_fmt_qty(pass_data.get('total_qty', 0))}", fontsize=8.2, fontname="hebo", color=INK)
    page.insert_textbox(
        pymupdf.Rect(page_w - margin - 210, y + 5, page_w - margin - 8, y + 18),
        f"Total Value: {cur} {_fmt_num(pass_data.get('total_value', 0))}",
        fontsize=9,
        fontname="hebo",
        color=INK,
        align=pymupdf.TEXT_ALIGN_RIGHT,
    )
    y += 30

    # Notes & Status
    status_str = pass_data.get("effective_status", pass_data.get("status", ""))
    page.insert_text((margin, y + 10), f"Current Status: {status_str}", fontsize=8.5, fontname="hebo", color=_status_color(status_str))
    if pass_data.get("notes"):
        page.insert_text((margin, y + 24), f"Remarks: {_trunc(pass_data['notes'], 95)}", fontsize=8, fontname="helv", color=MUTED)
        y += 34
    else:
        y += 18

    # Return Logs if any
    ret_logs = pass_data.get("return_logs") or []
    if ret_logs and y < page_h - 155:
        y += 6
        page.insert_text((margin, y + 10), "INWARD RETURN HISTORY", fontsize=8.5, fontname="hebo", color=INK)
        y += 14
        for rl in ret_logs[:5]:
            if y > page_h - 115:
                break
            line = f"- {rl['return_date']}  |  {rl['item_name']}  |  Qty: {_fmt_qty(rl['returned_qty'])} {rl['unit']}  |  Ref: {rl.get('return_challan_no') or '-'}  |  By: {rl.get('received_by') or '-'}"
            page.insert_text((margin + 4, y + 9), _trunc(line, 102), fontsize=7.6, fontname="helv", color=MUTED)
            y += 12

    # Footer: Terms & Signatures pinned near bottom
    sig_y = page_h - 108
    terms = settings.get("terms_note") or ""
    if terms:
        page.draw_line((margin, sig_y - 28), (page_w - margin, sig_y - 28), color=BORDER, width=0.6)
        page.insert_textbox(
            pymupdf.Rect(margin, sig_y - 24, page_w - margin, sig_y - 2),
            f"Terms: {terms}",
            fontsize=7.2,
            fontname="helv",
            color=MUTED,
        )

    sig_w = usable_w / 3.0
    sigs = [
        ("Prepared By", pass_data.get("prepared_by") or ""),
        ("Authorized Signatory", pass_data.get("approved_by") or ""),
        ("Security Gate / Receiver", pass_data.get("security_out_by") or ""),
    ]
    for i, (title, name) in enumerate(sigs):
        sx = margin + i * sig_w
        box = pymupdf.Rect(sx + (4 if i > 0 else 0), sig_y, sx + sig_w - (4 if i < 2 else 0), sig_y + 62)
        page.draw_rect(box, color=BORDER, width=0.7)
        page.insert_text((box.x0 + 8, box.y0 + 14), title, fontsize=8, fontname="hebo", color=INK)
        if name:
            page.insert_text((box.x0 + 8, box.y0 + 34), _trunc(name, 24), fontsize=8, fontname="helv", color=MUTED)
        page.draw_line((box.x0 + 8, box.y1 - 14), (box.x1 - 8, box.y1 - 14), color=BORDER, width=0.6)
        page.insert_text((box.x0 + 8, box.y1 - 5), "Signature & Stamp", fontsize=6.8, fontname="helv", color=MUTED)

    page.insert_text((margin, page_h - 20), f"Generated via RGP/NRGP Gate Pass ERP  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}", fontsize=7, fontname="helv", color=MUTED)
    return doc.tobytes()


def generate_report_pdf(
    report_data: dict[str, Any],
    filters: dict[str, Any],
    settings: dict[str, Any],
    report_view: str = "register",
) -> bytes:
    """Generate a Landscape A4 Gate Pass ERP Report PDF."""
    doc = pymupdf.open()
    page_w, page_h = 842.0, 595.0
    margin = 30.0
    usable_w = page_w - 2 * margin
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
            ("Party / Vendor", 132, "L"),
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
            ("Party / Vendor Name", 220, "L"),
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
            ("Party / Vendor", 136, "L"),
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
        y = margin
        p.insert_text((margin, y + 14), _trunc(settings.get("company_name", "Gate Pass ERP"), 60), fontsize=12, fontname="hebo", color=INK)
        p.insert_text((margin, y + 28), report_title, fontsize=9.5, fontname="hebo", color=MUTED)
        p.insert_textbox(
            pymupdf.Rect(page_w - margin - 260, y + 2, page_w - margin, y + 32),
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\nFilters: {_trunc(filter_str, 55)}",
            fontsize=7.8,
            fontname="helv",
            color=MUTED,
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )
        y += 38
        # KPI summary strip
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 22), color=BORDER, fill=SOFT_BG, width=0.7)
        kpi_line = (
            f"Passes: {summary.get('total_passes', 0)}    |    "
            f"Line Items: {summary.get('total_items', 0)}    |    "
            f"Overdue RGP: {summary.get('overdue_count', 0)}    |    "
            f"Total Value: {cur} {_fmt_num(summary.get('total_value', 0))}    |    "
            f"Pending RGP Value: {cur} {_fmt_num(summary.get('pending_value', 0))}"
        )
        p.insert_text((margin + 10, y + 14), kpi_line, fontsize=8.2, fontname="hebo", color=INK)
        y += 30

        # Table header
        p.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + 20), color=HEADER_BG, fill=HEADER_BG)
        cx = margin
        for lbl, w, align in cols:
            p.insert_textbox(
                pymupdf.Rect(cx + 3, y + 5, cx + w - 3, y + 18),
                lbl,
                fontsize=7.6,
                fontname="hebo",
                color=WHITE,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        return p, y + 20

    page, y = new_report_page()
    for idx, r in enumerate(raw_rows):
        if y > page_h - 52:
            page, y = new_report_page()
        row_h = 19.0
        fill = SOFT_BG if idx % 2 == 1 else WHITE
        page.draw_rect(pymupdf.Rect(margin, y, page_w - margin, y + row_h), color=BORDER, fill=fill, width=0.4)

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
            color = _status_color(r.get("effective_status", "")) if (report_view == "register" and val.startswith(("Overdue", "Returned", "Partial"))) else INK
            page.insert_textbox(
                pymupdf.Rect(cx + 3, y + 4.5, cx + w - 3, y + row_h - 1),
                val,
                fontsize=7.6,
                fontname="helv",
                color=color,
                align=pymupdf.TEXT_ALIGN_RIGHT if align == "R" else pymupdf.TEXT_ALIGN_LEFT,
            )
            cx += w
        y += row_h

    # Add page numbers on all pages
    total_pages = len(doc)
    for p_idx in range(total_pages):
        p = doc[p_idx]
        p.insert_text((margin, page_h - 16), f"{settings.get('company_name', 'Gate Pass ERP')}  -  Confidential Internal Register", fontsize=7, fontname="helv", color=MUTED)
        p.insert_textbox(
            pymupdf.Rect(page_w - margin - 120, page_h - 22, page_w - margin, page_h - 8),
            f"Page {p_idx + 1} of {total_pages}",
            fontsize=7.5,
            fontname="helv",
            color=MUTED,
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )

    return doc.tobytes()
