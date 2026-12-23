"""Pure-Python OOXML (.xlsx) workbook generator for RGP/NRGP Gate Pass ERP."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape


def _col_letter(idx: int) -> str:
    """Convert 1-based column index to Excel column letter (1 -> A, 27 -> AA)."""
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _clean_xml_text(val: Any) -> str:
    s = "" if val is None else str(val)
    # Strip ASCII control characters invalid in XML 1.0
    return "".join(ch for ch in s if ch in ("\t", "\n", "\r") or ord(ch) >= 32)


def _build_sheet_xml(
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[Any]],
    totals_row: list[Any] | None = None,
    numeric_cols: set[int] | None = None,
    integer_cols: set[int] | None = None,
) -> str:
    numeric_cols = numeric_cols or set()
    integer_cols = integer_cols or set()

    # Compute column widths
    widths: list[float] = [max(len(h) + 4, 10) for h in headers]
    for r in rows:
        for i, val in enumerate(r):
            if i < len(widths):
                s = f"{val:,.2f}" if _is_number(val) else str(val or "")
                widths[i] = min(max(widths[i], len(s) + 3), 42)
    if totals_row:
        for i, val in enumerate(totals_row):
            if i < len(widths) and val not in (None, ""):
                s = f"{val:,.2f}" if _is_number(val) else str(val)
                widths[i] = min(max(widths[i], len(s) + 4), 42)

    cols_xml = "\n".join(
        f'<col min="{i + 1}" max="{i + 1}" width="{w:.1f}" customWidth="1"/>'
        for i, w in enumerate(widths)
    )

    xml_rows: list[str] = []

    # Row 1: Title (style 1)
    xml_rows.append(
        f'<row r="1" ht="24" customHeight="1">'
        f'<c r="A1" t="inlineStr" s="1"><is><t>{escape(_clean_xml_text(title))}</t></is></c>'
        f"</row>"
    )
    # Row 2: Subtitle (style 2)
    xml_rows.append(
        f'<row r="2" ht="18" customHeight="1">'
        f'<c r="A2" t="inlineStr" s="2"><is><t>{escape(_clean_xml_text(subtitle))}</t></is></c>'
        f"</row>"
    )
    # Row 3: blank spacer
    xml_rows.append('<row r="3" ht="8" customHeight="1"/>')

    # Row 4: Headers (style 3)
    hdr_cells = []
    for c_idx, h in enumerate(headers, start=1):
        ref = f"{_col_letter(c_idx)}4"
        hdr_cells.append(f'<c r="{ref}" t="inlineStr" s="3"><is><t>{escape(_clean_xml_text(h))}</t></is></c>')
    xml_rows.append(f'<row r="4" ht="22" customHeight="1">{"".join(hdr_cells)}</row>')

    # Data rows starting at row 5
    current_row = 5
    for r_idx, row in enumerate(rows):
        is_alt = r_idx % 2 == 1
        cells = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{current_row}"
            col0 = c_idx - 1
            if _is_number(val):
                if col0 in integer_cols:
                    style = 9 if is_alt else 8
                elif col0 in numeric_cols:
                    style = 7 if is_alt else 6
                else:
                    style = 7 if is_alt else 6
                cells.append(f'<c r="{ref}" s="{style}"><v>{val}</v></c>')
            else:
                style = 5 if is_alt else 4
                cells.append(f'<c r="{ref}" t="inlineStr" s="{style}"><is><t>{escape(_clean_xml_text(val))}</t></is></c>')
        xml_rows.append(f'<row r="{current_row}" ht="19" customHeight="1">{"".join(cells)}</row>')
        current_row += 1

    # Optional Totals row
    if totals_row:
        t_cells = []
        for c_idx, val in enumerate(totals_row, start=1):
            ref = f"{_col_letter(c_idx)}{current_row}"
            col0 = c_idx - 1
            if _is_number(val):
                style = 12 if col0 in integer_cols else 11
                t_cells.append(f'<c r="{ref}" s="{style}"><v>{val}</v></c>')
            else:
                t_cells.append(f'<c r="{ref}" t="inlineStr" s="10"><is><t>{escape(_clean_xml_text(val))}</t></is></c>')
        xml_rows.append(f'<row r="{current_row}" ht="21" customHeight="1">{"".join(t_cells)}</row>')

    last_col = _col_letter(len(headers))
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="4" topLeftCell="A5" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        '<sheetFormatPr defaultRowHeight="19"/>'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(xml_rows)}</sheetData>'
        f'<autoFilter ref="A4:{last_col}4"/>'
        "</worksheet>"
    )


def _styles_xml() -> str:
    """Minimal monochrome ERP styles for Excel."""
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="2">
    <numFmt numFmtId="164" formatCode="#,##0.00"/>
    <numFmt numFmtId="165" formatCode="#,##0"/>
  </numFmts>
  <fonts count="4">
    <font><sz val="10"/><color rgb="FF18181B"/><name val="Calibri"/></font>
    <font><b/><sz val="14"/><color rgb="FF09090B"/><name val="Calibri"/></font>
    <font><sz val="10"/><color rgb="FF52525B"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
  </fonts>
  <fills count="5">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF18181B"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFAFAFA"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF4F4F5"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFE4E4E7"/></left>
      <right style="thin"><color rgb="FFE4E4E7"/></right>
      <top style="thin"><color rgb="FFE4E4E7"/></top>
      <bottom style="thin"><color rgb="FFE4E4E7"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="13">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="3" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="165" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="4" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="165" fontId="0" fillId="4" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
  </cellXfs>
</styleSheet>"""


def generate_report_xlsx(report_data: dict[str, Any], filters: dict[str, Any], settings: dict[str, Any]) -> bytes:
    """Create a multi-sheet .xlsx workbook containing Gate Pass Register, Line Items, and Party Summary."""
    company = settings.get("company_name") or "Gate Pass ERP"
    currency = settings.get("currency_symbol") or "₹"
    generated_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    filter_parts = [f"{k}={v}" for k, v in filters.items() if v and v != "ALL"]
    subtitle = f"{company}  |  Generated: {generated_str}  |  Filters: {', '.join(filter_parts) if filter_parts else 'All Records'}"

    # Sheet 1: Gate Pass Register
    passes = report_data.get("passes", [])
    reg_headers = [
        "Pass No",
        "Type",
        "Issue Date",
        "Expected Return",
        "Party / Vendor",
        "GSTIN",
        "Department",
        "Purpose",
        "PO / Ref No",
        "Vehicle No",
        "Items",
        "Total Qty",
        "Returned Qty",
        "Pending Qty",
        f"Total Value ({currency})",
        f"Pending Value ({currency})",
        "Status",
        "Overdue Days",
    ]
    reg_rows = [
        [
            p["pass_no"],
            p["pass_type"],
            p["issue_date"],
            p.get("expected_return_date") or "-",
            p["party_name"],
            p.get("party_gstin") or "",
            p.get("department") or "",
            p.get("purpose") or "",
            p.get("po_reference") or "",
            p.get("vehicle_no") or "",
            p.get("item_count", 0),
            float(p.get("total_qty", 0)),
            float(p.get("returned_qty", 0)),
            float(p.get("pending_qty", 0)),
            float(p.get("total_value", 0)),
            float(p.get("pending_value", 0)),
            p.get("effective_status", p.get("status", "")),
            int(p.get("overdue_days", 0)),
        ]
        for p in passes
    ]
    reg_totals = [
        "TOTAL",
        f"{len(passes)} Passes",
        "", "", "", "", "", "", "", "",
        sum(p.get("item_count", 0) for p in passes),
        round(sum(float(p.get("total_qty", 0)) for p in passes), 2),
        round(sum(float(p.get("returned_qty", 0)) for p in passes), 2),
        round(sum(float(p.get("pending_qty", 0)) for p in passes), 2),
        round(sum(float(p.get("total_value", 0)) for p in passes), 2),
        round(sum(float(p.get("pending_value", 0)) for p in passes), 2),
        "",
        "",
    ]
    sheet1_xml = _build_sheet_xml(
        "RGP / NRGP Gate Pass Register",
        subtitle,
        reg_headers,
        reg_rows,
        totals_row=reg_totals,
        numeric_cols={11, 12, 13, 14, 15},
        integer_cols={10, 17},
    )

    # Sheet 2: Item Details
    items = report_data.get("items", [])
    item_headers = [
        "Pass No",
        "Type",
        "Issue Date",
        "Party / Vendor",
        "Status",
        "Item Code",
        "Item Description",
        "HSN/SAC",
        "Unit",
        "Dispatched Qty",
        "Returned Qty",
        "Pending Qty",
        f"Rate ({currency})",
        f"Amount ({currency})",
    ]
    item_rows = [
        [
            it["pass_no"],
            it["pass_type"],
            it["issue_date"],
            it["party_name"],
            it["status"],
            it.get("item_code") or "",
            it["item_name"],
            it.get("hsn_sac") or "",
            it["unit"],
            float(it["qty"]),
            float(it["returned_qty"]),
            float(it["pending_qty"]),
            float(it["rate"]),
            float(it["amount"]),
        ]
        for it in items
    ]
    item_totals = [
        "TOTAL",
        f"{len(items)} Lines",
        "", "", "", "", "", "", "",
        round(sum(float(it["qty"]) for it in items), 2),
        round(sum(float(it["returned_qty"]) for it in items), 2),
        round(sum(float(it["pending_qty"]) for it in items), 2),
        "",
        round(sum(float(it["amount"]) for it in items), 2),
    ]
    sheet2_xml = _build_sheet_xml(
        "Item-Wise Gate Pass Movement",
        subtitle,
        item_headers,
        item_rows,
        totals_row=item_totals,
        numeric_cols={9, 10, 11, 12, 13},
    )

    # Sheet 3: Party Summary
    parties = report_data.get("parties", [])
    party_headers = [
        "Party / Vendor Name",
        "GSTIN",
        "Total Passes",
        "RGP Count",
        "NRGP Count",
        "Pending RGP Passes",
        f"Total Value ({currency})",
        f"Pending RGP Value ({currency})",
    ]
    party_rows = [
        [
            pt["party_name"],
            pt.get("party_gstin") or "",
            int(pt["total_passes"]),
            int(pt["rgp_count"]),
            int(pt["nrgp_count"]),
            int(pt["pending_passes"]),
            float(pt["total_value"]),
            float(pt["pending_value"]),
        ]
        for pt in parties
    ]
    party_totals = [
        "TOTAL",
        f"{len(parties)} Parties",
        sum(int(pt["total_passes"]) for pt in parties),
        sum(int(pt["rgp_count"]) for pt in parties),
        sum(int(pt["nrgp_count"]) for pt in parties),
        sum(int(pt["pending_passes"]) for pt in parties),
        round(sum(float(pt["total_value"]) for pt in parties), 2),
        round(sum(float(pt["pending_value"]) for pt in parties), 2),
    ]
    sheet3_xml = _build_sheet_xml(
        "Party-Wise Gate Pass Summary",
        subtitle,
        party_headers,
        party_rows,
        totals_row=party_totals,
        numeric_cols={6, 7},
        integer_cols={2, 3, 4, 5},
    )

    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

    rels_root = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    workbook_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Gate Pass Register" sheetId="1" r:id="rId1"/>
    <sheet name="Item Details" sheetId="2" r:id="rId2"/>
    <sheet name="Party Summary" sheetId="3" r:id="rId3"/>
  </sheets>
</workbook>"""

    wb_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", _styles_xml())
        zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml)
        zf.writestr("xl/worksheets/sheet2.xml", sheet2_xml)
        zf.writestr("xl/worksheets/sheet3.xml", sheet3_xml)
    return buf.getvalue()
