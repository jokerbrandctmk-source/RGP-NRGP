"""SQLite database layer for RGP/NRGP Gate Pass Management ERP."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
if os.environ.get("VERCEL"):
    DATA_DIR = Path(tempfile.gettempdir()) / "gatepass_data"
else:
    DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "gatepass_erp.db"


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with foreign keys and Row factory enabled."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Create tables if they do not exist and seed initial settings & demo data."""
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                company_name TEXT NOT NULL DEFAULT 'IMET',
                company_tagline TEXT NOT NULL DEFAULT 'Idea To Reality',
                company_address TEXT NOT NULL DEFAULT 'Khewat No. 301/1, Pratap Complex, Plot No. 3, Indira Enclave Sector-21D, Ankheer, Faridabad, Haryana 121012, India',
                company_gstin TEXT NOT NULL DEFAULT '06BPUPM2794D1ZG',
                company_phone TEXT NOT NULL DEFAULT '8802006482',
                company_email TEXT NOT NULL DEFAULT 'info@imetfbd.com, imetfbd@gmail.com',
                company_state_name TEXT NOT NULL DEFAULT 'Haryana',
                company_state_code TEXT NOT NULL DEFAULT '06',
                rgp_prefix TEXT NOT NULL DEFAULT 'RGP',
                nrgp_prefix TEXT NOT NULL DEFAULT 'NRGP',
                currency_symbol TEXT NOT NULL DEFAULT '₹',
                terms_note TEXT NOT NULL DEFAULT '1. Returnable material must be returned on or before the expected return date with original gate pass copy. 2. Security stamp is mandatory at exit and re-entry.'
            );

            CREATE TABLE IF NOT EXISTS parties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                party_type TEXT NOT NULL DEFAULT 'Vendor',
                contact_person TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                email TEXT DEFAULT '',
                gstin TEXT DEFAULT '',
                address TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS gate_passes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pass_no TEXT NOT NULL UNIQUE,
                pass_type TEXT NOT NULL CHECK (pass_type IN ('RGP', 'NRGP')),
                issue_date TEXT NOT NULL,
                expected_return_date TEXT DEFAULT '',
                party_id INTEGER REFERENCES parties(id) ON DELETE SET NULL,
                party_name TEXT NOT NULL,
                party_phone TEXT DEFAULT '',
                party_email TEXT DEFAULT '',
                party_kind_attend TEXT DEFAULT '',
                party_gstin TEXT DEFAULT '',
                party_address TEXT DEFAULT '',
                party_state_name TEXT DEFAULT '',
                party_state_code TEXT DEFAULT '',
                department TEXT DEFAULT '',
                consume_person TEXT DEFAULT '',
                purpose TEXT DEFAULT '',
                po_reference TEXT DEFAULT '',
                vehicle_no TEXT DEFAULT '',
                eway_bill_no TEXT DEFAULT '',
                driver_name TEXT DEFAULT '',
                driver_phone TEXT DEFAULT '',
                prepared_by TEXT DEFAULT '',
                approved_by TEXT DEFAULT '',
                security_out_by TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Open',
                tracking_stage INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                total_value REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS gate_pass_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pass_id INTEGER NOT NULL REFERENCES gate_passes(id) ON DELETE CASCADE,
                item_code TEXT DEFAULT '',
                item_name TEXT NOT NULL,
                hsn_sac TEXT DEFAULT '',
                unit TEXT NOT NULL DEFAULT 'PCS',
                qty REAL NOT NULL DEFAULT 1,
                rate REAL NOT NULL DEFAULT 0,
                amount REAL NOT NULL DEFAULT 0,
                returned_qty REAL NOT NULL DEFAULT 0,
                remarks TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS return_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pass_id INTEGER NOT NULL REFERENCES gate_passes(id) ON DELETE CASCADE,
                item_id INTEGER NOT NULL REFERENCES gate_pass_items(id) ON DELETE CASCADE,
                return_date TEXT NOT NULL,
                returned_qty REAL NOT NULL,
                received_by TEXT DEFAULT '',
                return_challan_no TEXT DEFAULT '',
                remarks TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                entity_id INTEGER,
                action TEXT NOT NULL,
                details TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS inventory_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_code TEXT NOT NULL,
                item_name TEXT NOT NULL,
                category TEXT DEFAULT 'General',
                hsn_sac TEXT DEFAULT '',
                unit TEXT NOT NULL DEFAULT 'PCS',
                current_qty REAL NOT NULL DEFAULT 0,
                min_qty REAL NOT NULL DEFAULT 5,
                rate REAL NOT NULL DEFAULT 0,
                location TEXT DEFAULT 'Main Store',
                remarks TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS inventory_txns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL REFERENCES inventory_items(id) ON DELETE CASCADE,
                txn_type TEXT NOT NULL CHECK(txn_type IN ('IN', 'OUT')),
                qty REAL NOT NULL,
                ref_no TEXT DEFAULT '',
                department TEXT DEFAULT '',
                person_name TEXT DEFAULT '',
                txn_date TEXT NOT NULL,
                remarks TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            """
        )
        conn.execute("INSERT OR IGNORE INTO settings (id) VALUES (1);")
        # Safe migration for existing databases missing consume_person column
        cols = [r[1] for r in conn.execute("PRAGMA table_info(gate_passes)").fetchall()]
        if "consume_person" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN consume_person TEXT DEFAULT '';")
        if "eway_bill_no" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN eway_bill_no TEXT DEFAULT '';")
        if "party_email" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN party_email TEXT DEFAULT '';")
        if "party_kind_attend" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN party_kind_attend TEXT DEFAULT '';")
        if "party_state_name" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN party_state_name TEXT DEFAULT '';")
        if "party_state_code" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN party_state_code TEXT DEFAULT '';")
        if "tracking_stage" not in cols:
            conn.execute("ALTER TABLE gate_passes ADD COLUMN tracking_stage INTEGER NOT NULL DEFAULT 1;")
        scols = {row["name"] for row in conn.execute("PRAGMA table_info(settings)").fetchall()}
        if "company_state_name" not in scols:
            conn.execute("ALTER TABLE settings ADD COLUMN company_state_name TEXT NOT NULL DEFAULT 'Haryana';")
        if "company_state_code" not in scols:
            conn.execute("ALTER TABLE settings ADD COLUMN company_state_code TEXT NOT NULL DEFAULT '06';")
        conn.commit()

        count = conn.execute("SELECT COUNT(*) FROM gate_passes").fetchone()[0]
        party_count = conn.execute("SELECT COUNT(*) FROM parties").fetchone()[0]
        if count == 0 and party_count == 0:
            _seed_sample_data(conn)

        inv_count = conn.execute("SELECT COUNT(*) FROM inventory_items").fetchone()[0]
        if inv_count == 0:
            _seed_inventory_data(conn)
    finally:
        conn.close()


def _seed_sample_data(conn: sqlite3.Connection) -> None:
    """Populate realistic sample ERP records on initial setup."""
    parties = [
        ("Bharat CNC Calibration Labs", "Service Center", "Rajesh Sharma", "9811045210", "calibration@bharatcnc.in", "07AAACB8921K1Z2", "B-14 Okhla Industrial Area Phase II, New Delhi"),
        ("Kalyani Heat Treatment Pvt. Ltd.", "Job Worker", "Suresh Patel", "9820112233", "dispatch@kalyaniht.com", "27AAACK4512P1Z8", "MIDC Bhosari, Sector 7, Pune, Maharashtra"),
        ("Shree Ganesh Scrap & Metals", "Buyer", "Mahesh Agarwal", "9871234560", "accounts@ganeshmetals.in", "06AABCS7741D1Z9", "Plot 9, Scrap Yard Zone, Faridabad, Haryana"),
        ("Precision Tooling & Dies Co.", "Vendor", "Anil Verma", "9910556677", "anil@precisiontooling.in", "09AABCP1122H1Z4", "Site 4, Sahibabad Industrial Area, Ghaziabad"),
        ("Atlas Logistics & Packaging", "Transporter", "Vikram Singh", "9818990011", "ops@atlaspack.in", "06AABCA9087R1Z1", "NH-48 Transport Nagar, Manesar, Haryana"),
    ]
    party_ids: list[int] = []
    for p in parties:
        cur = conn.execute(
            "INSERT INTO parties (name, party_type, contact_person, phone, email, gstin, address) VALUES (?, ?, ?, ?, ?, ?, ?)",
            p,
        )
        party_ids.append(int(cur.lastrowid))

    today = datetime.now().date()
    d = lambda offset: (today + timedelta(days=offset)).isoformat()

    sample_passes = [
        # --- 5 RGP Entries ---
        {
            "pass_no": f"RGP-{today.year}-0001",
            "pass_type": "RGP",
            "issue_date": d(-24),
            "expected_return_date": d(-5),
            "party_idx": 0,
            "department": "Assembly",
            "consume_person": "Rajesh Sharma",
            "purpose": "Annual NABL Calibration",
            "po_reference": "WO-2026-104",
            "vehicle_no": "DL-1L-AB-4521",
            "eway_bill_no": "EWB-2026-1101",
            "driver_name": "Ramesh Kumar",
            "driver_phone": "9811223344",
            "tracking_stage": 2,
            "notes": "Handle precision instruments with foam casing.",
            "items": [
                ("QA-101", "Mitutoyo Digital Micrometer 0-25mm", "9017", "NOS", 4, 14500, 1, "Calibrate & certify"),
                ("QA-108", "Height Gauge 300mm Digital", "9017", "NOS", 2, 28000, 0, "Zero error check"),
            ],
        },
        {
            "pass_no": f"RGP-{today.year}-0002",
            "pass_type": "RGP",
            "issue_date": d(-12),
            "expected_return_date": d(6),
            "party_idx": 1,
            "department": "Production",
            "consume_person": "Suresh Patel",
            "purpose": "Induction Hardening Job Work",
            "po_reference": "JW-2026-088",
            "vehicle_no": "HR-55-T-9082",
            "eway_bill_no": "EWB-2026-1108",
            "driver_name": "Sunil Yadav",
            "driver_phone": "9899001122",
            "tracking_stage": 3,
            "notes": "Hardness required 58-62 HRC.",
            "items": [
                ("RM-440", "EN24 Alloy Steel Shafts", "7326", "PCS", 40, 1850, 20, "Batch #B22"),
                ("RM-445", "Drive Pinion Gear Blank", "8483", "PCS", 25, 2400, 0, "Batch #B23"),
            ],
        },
        {
            "pass_no": f"RGP-{today.year}-0003",
            "pass_type": "RGP",
            "issue_date": d(-18),
            "expected_return_date": d(-2),
            "party_idx": 3,
            "department": "Design",
            "consume_person": "Anil Verma",
            "purpose": "Die Resharpening & Refurbishment",
            "po_reference": "TR-2026-041",
            "vehicle_no": "UP-16-CT-7712",
            "eway_bill_no": "EWB-2026-1095",
            "driver_name": "Manoj Tiwari",
            "driver_phone": "9810778899",
            "tracking_stage": 4,
            "notes": "Return along with trial samples.",
            "items": [
                ("DIE-19", "Progressive Stamping Die Set #4", "8207", "SET", 1, 95000, 1, "Completed & received"),
            ],
        },
        {
            "pass_no": f"RGP-{today.year}-0004",
            "pass_type": "RGP",
            "issue_date": d(-4),
            "expected_return_date": d(14),
            "party_idx": 3,
            "department": "Accountant and Admin Maintenance",
            "consume_person": "Karan Gill",
            "purpose": "Hydraulic Pump Overhaul",
            "po_reference": "MNT-2026-073",
            "vehicle_no": "HR-55-M-6044",
            "eway_bill_no": "EWB-2026-1142",
            "driver_name": "Pawan Kumar",
            "driver_phone": "9811909090",
            "tracking_stage": 1,
            "notes": "Replace seals and pressure test at 250 bar.",
            "items": [
                ("MNT-302", "Rexroth Axial Piston Pump A10VSO", "8413", "NOS", 1, 68000, 0, "Serial #RX-88412"),
                ("MNT-309", "High Pressure Manifold Block", "8481", "NOS", 2, 12500, 0, "Check relief valve"),
            ],
        },
        {
            "pass_no": f"RGP-{today.year}-0005",
            "pass_type": "RGP",
            "issue_date": d(-9),
            "expected_return_date": d(-1),
            "party_idx": 0,
            "department": "Store",
            "consume_person": "Amit Joshi",
            "purpose": "Servo Drive Repair & Testing",
            "po_reference": "ST-2026-119",
            "vehicle_no": "HR-26-CN-4410",
            "eway_bill_no": "EWB-2026-1130",
            "driver_name": "Deepak Verma",
            "driver_phone": "9810334455",
            "tracking_stage": 4,
            "notes": "Repaired and verified on test bench.",
            "items": [
                ("EL-501", "AC Servo Drive 1.5kW", "8504", "NOS", 2, 32000, 2, "Returned with test report"),
            ],
        },
        # --- 5 NRGP Entries ---
        {
            "pass_no": f"NRGP-{today.year}-0001",
            "pass_type": "NRGP",
            "issue_date": d(-15),
            "expected_return_date": "",
            "party_idx": 2,
            "department": "Store",
            "consume_person": "Mahesh Agarwal",
            "purpose": "Metal Turning Scrap Disposal",
            "po_reference": "SO-SCRAP-019",
            "vehicle_no": "HR-38-V-3319",
            "eway_bill_no": "EWB-2026-2001",
            "driver_name": "Imran Khan",
            "driver_phone": "9711445566",
            "tracking_stage": 4,
            "notes": "Weighbridge slip attached.",
            "items": [
                ("SCR-01", "MS Turning & Boring Scrap", "7204", "KG", 1250, 34, 0, "Weighbridge #WB-991"),
                ("SCR-04", "Aluminium Swarf Scrap", "7602", "KG", 320, 145, 0, "Dry packed"),
            ],
        },
        {
            "pass_no": f"NRGP-{today.year}-0002",
            "pass_type": "NRGP",
            "issue_date": d(-10),
            "expected_return_date": "",
            "party_idx": 4,
            "department": "Assembly",
            "consume_person": "Vikram Singh",
            "purpose": "Customer Sample & Packaging Kit",
            "po_reference": "SMP-2026-205",
            "vehicle_no": "HR-26-DK-1180",
            "eway_bill_no": "EWB-2026-2014",
            "driver_name": "Deepak Sharma",
            "driver_phone": "9958112233",
            "tracking_stage": 4,
            "notes": "Non-returnable engineering evaluation samples.",
            "items": [
                ("FG-802", "CNC Machined Flange Housing", "8487", "PCS", 10, 3200, 0, "Sample batch"),
                ("PKG-12", "VCI Corrugated Export Boxes", "4819", "NOS", 10, 180, 0, "Packed"),
            ],
        },
        {
            "pass_no": f"NRGP-{today.year}-0003",
            "pass_type": "NRGP",
            "issue_date": d(-6),
            "expected_return_date": "",
            "party_idx": 1,
            "department": "Production",
            "consume_person": "Neha Kapoor",
            "purpose": "Consumable Welding Kit Supply",
            "po_reference": "PR-2026-312",
            "vehicle_no": "HR-51-AB-9201",
            "eway_bill_no": "EWB-2026-2028",
            "driver_name": "Sanjay Rao",
            "driver_phone": "9871229900",
            "tracking_stage": 4,
            "notes": "Dispatched to Pune job-work site.",
            "items": [
                ("CN-201", "MIG Welding Wire 1.2mm Spool", "8311", "KG", 45, 220, 0, "3 spools"),
                ("CN-209", "Anti-Spatter Spray Cans", "3810", "NOS", 12, 340, 0, "Box sealed"),
            ],
        },
        {
            "pass_no": f"NRGP-{today.year}-0004",
            "pass_type": "NRGP",
            "issue_date": d(-2),
            "expected_return_date": "",
            "party_idx": 4,
            "department": "Design",
            "consume_person": "Rohit Mehta",
            "purpose": "Prototype Enclosure Dispatch",
            "po_reference": "DS-2026-064",
            "vehicle_no": "HR-55-Q-7718",
            "eway_bill_no": "EWB-2026-2040",
            "driver_name": "Harish Kumar",
            "driver_phone": "9818007766",
            "tracking_stage": 2,
            "notes": "Packed in bubble wrap; ready for security exit.",
            "items": [
                ("PT-104", "3D Printed Control Panel Mockup", "3926", "NOS", 3, 4500, 0, "Rev B design"),
            ],
        },
        {
            "pass_no": f"NRGP-{today.year}-0005",
            "pass_type": "NRGP",
            "issue_date": d(0),
            "expected_return_date": "",
            "party_idx": 2,
            "department": "Accountant and Admin Maintenance",
            "consume_person": "Arjun Das",
            "purpose": "Old Wooden Pallets Disposal",
            "po_reference": "ADM-2026-021",
            "vehicle_no": "HR-38-K-5520",
            "eway_bill_no": "EWB-2026-2055",
            "driver_name": "Raju Yadav",
            "driver_phone": "9811440099",
            "tracking_stage": 1,
            "notes": "One-time non-returnable scrap clearance.",
            "items": [
                ("WD-09", "Used Heavy Duty Wooden Pallets", "4415", "NOS", 25, 420, 0, "Scrap lot"),
            ],
        },
    ]

    state_by_code = {"06": "Haryana", "07": "Delhi", "09": "Uttar Pradesh", "27": "Maharashtra"}

    for sp in sample_passes:
        party = conn.execute("SELECT * FROM parties WHERE id = ?", (party_ids[sp["party_idx"]],)).fetchone()
        gst_code = (party["gstin"] or "")[:2]
        st_name = state_by_code.get(gst_code, "")
        total_val = sum(qty * rate for _, _, _, _, qty, rate, _, _ in sp["items"])
        cur = conn.execute(
            """
            INSERT INTO gate_passes (
                pass_no, pass_type, issue_date, expected_return_date,
                party_id, party_name, party_phone, party_email, party_kind_attend,
                party_gstin, party_address, party_state_name, party_state_code,
                department, consume_person, purpose, po_reference,
                vehicle_no, eway_bill_no, driver_name, driver_phone,
                prepared_by, approved_by, security_out_by, status, tracking_stage, notes, total_value
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sp["pass_no"],
                sp["pass_type"],
                sp["issue_date"],
                sp["expected_return_date"],
                party["id"],
                party["name"],
                party["phone"],
                party["email"],
                party["contact_person"],
                party["gstin"],
                party["address"],
                st_name,
                gst_code,
                sp["department"],
                sp["consume_person"],
                sp["purpose"],
                sp["po_reference"],
                sp["vehicle_no"],
                sp["eway_bill_no"],
                sp["driver_name"],
                sp["driver_phone"],
                "Store Keeper",
                "IMET Admin",
                "Security Gate",
                "Open" if sp["pass_type"] == "RGP" else "Dispatched",
                sp["tracking_stage"],
                sp["notes"],
                total_val,
            ),
        )
        pass_id = int(cur.lastrowid)
        for item_code, item_name, hsn, unit, qty, rate, ret_qty, rem in sp["items"]:
            item_cur = conn.execute(
                """
                INSERT INTO gate_pass_items (pass_id, item_code, item_name, hsn_sac, unit, qty, rate, amount, returned_qty, remarks)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (pass_id, item_code, item_name, hsn, unit, qty, rate, qty * rate, ret_qty, rem),
            )
            if ret_qty > 0:
                conn.execute(
                    """
                    INSERT INTO return_logs (pass_id, item_id, return_date, returned_qty, received_by, return_challan_no, remarks)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (pass_id, int(item_cur.lastrowid), d(-2), ret_qty, "Store Keeper", f"RET-{pass_id}01", "Received in good condition"),
                )
        recompute_pass_status(conn, pass_id)

    conn.execute(
        "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES (?, ?, ?, ?)",
        ("system", None, "INIT", "Initialized ERP database with sample gate pass records"),
    )
    conn.commit()


def compute_effective_status(row: dict[str, Any]) -> str:
    """Return effective status including dynamic Overdue detection for RGP."""
    status = row["status"]
    if row["pass_type"] == "RGP" and status in ("Open", "Partial Return"):
        exp = row.get("expected_return_date") or ""
        if exp:
            today_str = datetime.now().date().isoformat()
            if exp < today_str:
                return "Overdue"
    return status


def recompute_pass_status(conn: sqlite3.Connection, pass_id: int) -> None:
    """Recalculate total_value and return status from line items."""
    gp = conn.execute("SELECT pass_type, status FROM gate_passes WHERE id = ?", (pass_id,)).fetchone()
    if not gp:
        return
    items = conn.execute("SELECT qty, returned_qty, amount FROM gate_pass_items WHERE pass_id = ?", (pass_id,)).fetchall()
    total_value = sum(float(i["amount"] or 0) for i in items)

    new_status = gp["status"]
    if new_status != "Cancelled":
        if gp["pass_type"] == "NRGP":
            new_status = "Dispatched"
        else:
            total_qty = sum(float(i["qty"] or 0) for i in items)
            total_ret = sum(float(i["returned_qty"] or 0) for i in items)
            if total_qty > 0 and total_ret >= total_qty - 1e-6:
                new_status = "Returned"
            elif total_ret > 0:
                new_status = "Partial Return"
            else:
                new_status = "Open"

    conn.execute(
        "UPDATE gate_passes SET total_value = ?, status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
        (round(total_value, 2), new_status, pass_id),
    )


def generate_next_pass_no(conn: sqlite3.Connection, pass_type: str) -> str:
    """Generate sequential pass number like RGP-2026-0005."""
    settings = conn.execute("SELECT rgp_prefix, nrgp_prefix FROM settings WHERE id = 1").fetchone()
    prefix = settings["rgp_prefix"] if pass_type == "RGP" else settings["nrgp_prefix"]
    year = datetime.now().year
    like_pattern = f"{prefix}-{year}-%"
    rows = conn.execute(
        "SELECT pass_no FROM gate_passes WHERE pass_no LIKE ? ORDER BY id DESC",
        (like_pattern,),
    ).fetchall()
    max_seq = 0
    for r in rows:
        parts = str(r["pass_no"]).split("-")
        if parts and parts[-1].isdigit():
            max_seq = max(max_seq, int(parts[-1]))
    return f"{prefix}-{year}-{max_seq + 1:04d}"


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def enrich_pass(conn: sqlite3.Connection, gp_row: sqlite3.Row, include_items: bool = True) -> dict[str, Any]:
    gp = row_to_dict(gp_row) or {}
    gp["effective_status"] = compute_effective_status(gp)
    items_rows = conn.execute("SELECT * FROM gate_pass_items WHERE pass_id = ? ORDER BY id ASC", (gp["id"],)).fetchall()
    items = [row_to_dict(r) for r in items_rows]
    total_qty = sum(float(i["qty"]) for i in items)
    returned_qty = sum(float(i["returned_qty"]) for i in items)
    pending_qty = max(0.0, total_qty - returned_qty) if gp["pass_type"] == "RGP" else 0.0
    pending_value = (
        sum(max(0.0, float(i["qty"]) - float(i["returned_qty"])) * float(i["rate"]) for i in items)
        if gp["pass_type"] == "RGP"
        else 0.0
    )
    gp["item_count"] = len(items)
    gp["total_qty"] = round(total_qty, 3)
    gp["returned_qty"] = round(returned_qty, 3)
    gp["pending_qty"] = round(pending_qty, 3)
    gp["pending_value"] = round(pending_value, 2)

    if gp["pass_type"] == "RGP" and gp.get("expected_return_date") and gp["effective_status"] == "Overdue":
        try:
            exp_dt = datetime.strptime(gp["expected_return_date"], "%Y-%m-%d").date()
            gp["overdue_days"] = (datetime.now().date() - exp_dt).days
        except ValueError:
            gp["overdue_days"] = 0
    else:
        gp["overdue_days"] = 0

    if include_items:
        gp["items"] = items
        logs = conn.execute(
            """
            SELECT rl.*, gpi.item_name, gpi.unit
            FROM return_logs rl
            JOIN gate_pass_items gpi ON gpi.id = rl.item_id
            WHERE rl.pass_id = ?
            ORDER BY rl.return_date DESC, rl.id DESC
            """,
            (gp["id"],),
        ).fetchall()
        gp["return_logs"] = [row_to_dict(l) for l in logs]
    return gp


def query_passes(filters: dict[str, Any], include_items: bool = False) -> list[dict[str, Any]]:
    """Query gate passes with flexible ERP filters."""
    conn = get_connection()
    try:
        sql = "SELECT * FROM gate_passes WHERE 1=1"
        params: list[Any] = []

        if filters.get("pass_type") and filters["pass_type"] != "ALL":
            sql += " AND pass_type = ?"
            params.append(filters["pass_type"])

        if filters.get("date_from"):
            sql += " AND issue_date >= ?"
            params.append(filters["date_from"])

        if filters.get("date_to"):
            sql += " AND issue_date <= ?"
            params.append(filters["date_to"])

        if filters.get("party_id"):
            sql += " AND party_id = ?"
            params.append(int(filters["party_id"]))

        if filters.get("department") and filters["department"] != "ALL":
            sql += " AND department = ?"
            params.append(filters["department"])

        if filters.get("search"):
            q = f"%{filters['search'].strip()}%"
            sql += """ AND (
                pass_no LIKE ? OR party_name LIKE ? OR vehicle_no LIKE ? OR eway_bill_no LIKE ?
                OR po_reference LIKE ? OR purpose LIKE ? OR department LIKE ? OR consume_person LIKE ?
                OR id IN (SELECT pass_id FROM gate_pass_items WHERE item_name LIKE ? OR item_code LIKE ?)
            )"""
            params.extend([q, q, q, q, q, q, q, q, q, q])

        sql += " ORDER BY issue_date DESC, id DESC"
        rows = conn.execute(sql, params).fetchall()
        results = [enrich_pass(conn, r, include_items=include_items) for r in rows]

        status_filter = filters.get("status")
        if status_filter and status_filter != "ALL":
            if status_filter == "PENDING_RGP":
                results = [r for r in results if r["pass_type"] == "RGP" and r["effective_status"] in ("Open", "Partial Return", "Overdue")]
            else:
                results = [r for r in results if r["effective_status"] == status_filter]

        return results
    finally:
        conn.close()


def get_pass_by_id(pass_id: int) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM gate_passes WHERE id = ?", (pass_id,)).fetchone()
        if not row:
            return None
        return enrich_pass(conn, row, include_items=True)
    finally:
        conn.close()


def create_or_update_pass(payload: dict[str, Any], pass_id: int | None = None) -> dict[str, Any]:
    conn = get_connection()
    try:
        pass_type = payload.get("pass_type", "RGP")
        if pass_type not in ("RGP", "NRGP"):
            raise ValueError("pass_type must be RGP or NRGP")

        items = payload.get("items") or []
        if not items:
            raise ValueError("At least one line item is required")

        party_name = (payload.get("party_name") or "").strip()
        if not party_name:
            raise ValueError("Party / Vendor name is required")

        party_id = payload.get("party_id")
        if party_id:
            party_id = int(party_id)
        elif payload.get("save_party"):
            cur_p = conn.execute(
                "INSERT INTO parties (name, party_type, contact_person, phone, email, gstin, address) VALUES (?, 'Vendor', ?, ?, ?, ?, ?)",
                (
                    party_name,
                    payload.get("party_kind_attend", ""),
                    payload.get("party_phone", ""),
                    payload.get("party_email", ""),
                    payload.get("party_gstin", ""),
                    payload.get("party_address", ""),
                ),
            )
            party_id = int(cur_p.lastrowid)
        else:
            party_id = None

        issue_date = payload.get("issue_date") or datetime.now().date().isoformat()
        expected_return_date = payload.get("expected_return_date", "") if pass_type == "RGP" else ""

        if pass_id is None:
            pass_no = (payload.get("pass_no") or "").strip() or generate_next_pass_no(conn, pass_type)
            cur = conn.execute(
                """
                INSERT INTO gate_passes (
                    pass_no, pass_type, issue_date, expected_return_date,
                    party_id, party_name, party_phone, party_email, party_kind_attend, party_gstin, party_address, party_state_name, party_state_code,
                    department, consume_person, purpose, po_reference, vehicle_no, eway_bill_no, driver_name, driver_phone,
                    prepared_by, approved_by, security_out_by, status, notes, total_value
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    pass_no,
                    pass_type,
                    issue_date,
                    expected_return_date,
                    party_id,
                    party_name,
                    payload.get("party_phone", ""),
                    payload.get("party_email", ""),
                    payload.get("party_kind_attend", ""),
                    payload.get("party_gstin", ""),
                    payload.get("party_address", ""),
                    payload.get("party_state_name", ""),
                    payload.get("party_state_code", ""),
                    payload.get("department", ""),
                    payload.get("consume_person", ""),
                    payload.get("purpose", ""),
                    payload.get("po_reference", ""),
                    payload.get("vehicle_no", ""),
                    payload.get("eway_bill_no", ""),
                    payload.get("driver_name", ""),
                    payload.get("driver_phone", ""),
                    payload.get("prepared_by", ""),
                    payload.get("approved_by", ""),
                    payload.get("security_out_by", ""),
                    "Cancelled" if payload.get("status") == "Cancelled" else ("Open" if pass_type == "RGP" else "Dispatched"),
                    payload.get("notes", ""),
                ),
            )
            new_id = int(cur.lastrowid)
            for item in items:
                qty = max(0.0, float(item.get("qty") or 0))
                rate = max(0.0, float(item.get("rate") or 0))
                ret_qty = min(qty, max(0.0, float(item.get("returned_qty") or 0))) if pass_type == "RGP" else 0.0
                conn.execute(
                    """
                    INSERT INTO gate_pass_items (pass_id, item_code, item_name, hsn_sac, unit, qty, rate, amount, returned_qty, remarks)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_id,
                        (item.get("item_code") or "").strip(),
                        (item.get("item_name") or "").strip(),
                        (item.get("hsn_sac") or "").strip(),
                        (item.get("unit") or "PCS").strip(),
                        qty,
                        rate,
                        round(qty * rate, 2),
                        ret_qty,
                        (item.get("remarks") or "").strip(),
                    ),
                )
            recompute_pass_status(conn, new_id)
            conn.execute(
                "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES (?, ?, ?, ?)",
                ("gate_pass", new_id, "CREATE", f"Created {pass_no} ({pass_type}) for {party_name}"),
            )
            conn.commit()
            return get_pass_by_id(new_id)  # type: ignore[return-value]

        existing = conn.execute("SELECT * FROM gate_passes WHERE id = ?", (pass_id,)).fetchone()
        if not existing:
            raise ValueError("Gate pass not found")

        pass_no = (payload.get("pass_no") or "").strip() or existing["pass_no"]
        new_status = "Cancelled" if payload.get("status") == "Cancelled" else ("Open" if pass_type == "RGP" else "Dispatched")

        conn.execute(
            """
            UPDATE gate_passes SET
                pass_no = ?, pass_type = ?, issue_date = ?, expected_return_date = ?,
                party_id = ?, party_name = ?, party_phone = ?, party_email = ?, party_kind_attend = ?, party_gstin = ?, party_address = ?, party_state_name = ?, party_state_code = ?,
                department = ?, consume_person = ?, purpose = ?, po_reference = ?, vehicle_no = ?, eway_bill_no = ?, driver_name = ?, driver_phone = ?,
                prepared_by = ?, approved_by = ?, security_out_by = ?, status = ?, notes = ?,
                updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (
                pass_no,
                pass_type,
                issue_date,
                expected_return_date,
                party_id,
                party_name,
                payload.get("party_phone", ""),
                payload.get("party_email", ""),
                payload.get("party_kind_attend", ""),
                payload.get("party_gstin", ""),
                payload.get("party_address", ""),
                payload.get("party_state_name", ""),
                payload.get("party_state_code", ""),
                payload.get("department", ""),
                payload.get("consume_person", ""),
                payload.get("purpose", ""),
                payload.get("po_reference", ""),
                payload.get("vehicle_no", ""),
                payload.get("eway_bill_no", ""),
                payload.get("driver_name", ""),
                payload.get("driver_phone", ""),
                payload.get("prepared_by", ""),
                payload.get("approved_by", ""),
                payload.get("security_out_by", ""),
                new_status,
                payload.get("notes", ""),
                pass_id,
            ),
        )

        # Preserve returned_qty for matching existing item IDs if not explicitly overridden
        existing_items = {
            r["id"]: float(r["returned_qty"])
            for r in conn.execute("SELECT id, returned_qty FROM gate_pass_items WHERE pass_id = ?", (pass_id,)).fetchall()
        }
        submitted_ids = [int(i["id"]) for i in items if i.get("id")]
        for old_id in list(existing_items.keys()):
            if old_id not in submitted_ids:
                conn.execute("DELETE FROM gate_pass_items WHERE id = ?", (old_id,))

        for item in items:
            qty = max(0.0, float(item.get("qty") or 0))
            rate = max(0.0, float(item.get("rate") or 0))
            item_id = int(item["id"]) if item.get("id") else None
            default_ret = existing_items.get(item_id, 0.0) if item_id else 0.0
            ret_qty = float(item["returned_qty"]) if "returned_qty" in item and item["returned_qty"] is not None else default_ret
            ret_qty = min(qty, max(0.0, ret_qty)) if pass_type == "RGP" else 0.0

            if item_id and item_id in existing_items:
                conn.execute(
                    """
                    UPDATE gate_pass_items SET
                        item_code = ?, item_name = ?, hsn_sac = ?, unit = ?,
                        qty = ?, rate = ?, amount = ?, returned_qty = ?, remarks = ?
                    WHERE id = ? AND pass_id = ?
                    """,
                    (
                        (item.get("item_code") or "").strip(),
                        (item.get("item_name") or "").strip(),
                        (item.get("hsn_sac") or "").strip(),
                        (item.get("unit") or "PCS").strip(),
                        qty,
                        rate,
                        round(qty * rate, 2),
                        ret_qty,
                        (item.get("remarks") or "").strip(),
                        item_id,
                        pass_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO gate_pass_items (pass_id, item_code, item_name, hsn_sac, unit, qty, rate, amount, returned_qty, remarks)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pass_id,
                        (item.get("item_code") or "").strip(),
                        (item.get("item_name") or "").strip(),
                        (item.get("hsn_sac") or "").strip(),
                        (item.get("unit") or "PCS").strip(),
                        qty,
                        rate,
                        round(qty * rate, 2),
                        ret_qty,
                        (item.get("remarks") or "").strip(),
                    ),
                )

        recompute_pass_status(conn, pass_id)
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES (?, ?, ?, ?)",
            ("gate_pass", pass_id, "UPDATE", f"Updated {pass_no}"),
        )
        conn.commit()
        return get_pass_by_id(pass_id)  # type: ignore[return-value]
    finally:
        conn.close()


def delete_pass(pass_id: int) -> bool:
    conn = get_connection()
    try:
        row = conn.execute("SELECT pass_no FROM gate_passes WHERE id = ?", (pass_id,)).fetchone()
        if not row:
            return False
        conn.execute("DELETE FROM gate_passes WHERE id = ?", (pass_id,))
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES (?, ?, ?, ?)",
            ("gate_pass", pass_id, "DELETE", f"Deleted {row['pass_no']}"),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def update_pass_stage(pass_id: int, stage: int) -> dict[str, Any]:
    """Update visual tracking stepper stage (1..4) for a gate pass."""
    stage = max(1, min(4, int(stage)))
    conn = get_connection()
    try:
        gp = conn.execute("SELECT pass_no, pass_type FROM gate_passes WHERE id = ?", (pass_id,)).fetchone()
        if not gp:
            raise ValueError("Gate pass not found")
        labels_rgp = {1: "Issued", 2: "In Transit", 3: "Partial Return", 4: "Closed"}
        labels_nrgp = {1: "Issued", 2: "Packed", 3: "Security Exit", 4: "Dispatched"}
        label = (labels_rgp if gp["pass_type"] == "RGP" else labels_nrgp)[stage]
        conn.execute(
            "UPDATE gate_passes SET tracking_stage = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (stage, pass_id),
        )
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES (?, ?, ?, ?)",
            ("gate_pass", pass_id, "STAGE", f"Updated {gp['pass_no']} stage to {label}"),
        )
        conn.commit()
        return get_pass_by_id(pass_id)  # type: ignore[return-value]
    finally:
        conn.close()


def record_return(pass_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Record partial or full inward return against an RGP gate pass."""
    conn = get_connection()
    try:
        gp = conn.execute("SELECT * FROM gate_passes WHERE id = ?", (pass_id,)).fetchone()
        if not gp:
            raise ValueError("Gate pass not found")
        if gp["pass_type"] != "RGP":
            raise ValueError("Returns can only be recorded for RGP gate passes")

        return_date = payload.get("return_date") or datetime.now().date().isoformat()
        received_by = (payload.get("received_by") or "").strip()
        return_challan_no = (payload.get("return_challan_no") or "").strip()
        remarks = (payload.get("remarks") or "").strip()
        entries = payload.get("items") or []

        total_logged = 0.0
        for entry in entries:
            item_id = int(entry["item_id"])
            add_qty = float(entry.get("return_qty") or 0)
            if add_qty <= 0:
                continue
            item = conn.execute(
                "SELECT * FROM gate_pass_items WHERE id = ? AND pass_id = ?",
                (item_id, pass_id),
            ).fetchone()
            if not item:
                continue
            pending = max(0.0, float(item["qty"]) - float(item["returned_qty"]))
            actual_add = min(add_qty, pending)
            if actual_add <= 0:
                continue
            new_ret = round(float(item["returned_qty"]) + actual_add, 3)
            conn.execute("UPDATE gate_pass_items SET returned_qty = ? WHERE id = ?", (new_ret, item_id))
            conn.execute(
                """
                INSERT INTO return_logs (pass_id, item_id, return_date, returned_qty, received_by, return_challan_no, remarks)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (pass_id, item_id, return_date, actual_add, received_by, return_challan_no, remarks),
            )
            total_logged += actual_add

        if total_logged <= 0:
            raise ValueError("Enter a valid return quantity greater than 0")

        recompute_pass_status(conn, pass_id)
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES (?, ?, ?, ?)",
            ("gate_pass", pass_id, "RETURN", f"Recorded return of {total_logged:g} units on {gp['pass_no']}"),
        )
        conn.commit()
        return get_pass_by_id(pass_id)  # type: ignore[return-value]
    finally:
        conn.close()


def get_dashboard_summary() -> dict[str, Any]:
    """Compute executive KPIs, monthly trends, overdue alerts, and recent activity."""
    all_passes = query_passes({}, include_items=False)
    today = datetime.now().date()
    month_prefix = today.strftime("%Y-%m")

    total_passes = len(all_passes)
    rgp_passes = [p for p in all_passes if p["pass_type"] == "RGP" and p["effective_status"] != "Cancelled"]
    nrgp_passes = [p for p in all_passes if p["pass_type"] == "NRGP" and p["effective_status"] != "Cancelled"]

    open_rgp = [p for p in rgp_passes if p["effective_status"] in ("Open", "Partial Return", "Overdue")]
    overdue_rgp = [p for p in rgp_passes if p["effective_status"] == "Overdue"]
    returned_rgp = [p for p in rgp_passes if p["effective_status"] == "Returned"]

    open_nrgp = [p for p in nrgp_passes if int(p.get("tracking_stage") or 1) < 4]
    closed_nrgp = [p for p in nrgp_passes if int(p.get("tracking_stage") or 1) >= 4]

    pending_value = round(sum(p["pending_value"] for p in open_rgp), 2)
    total_outward_value = round(sum(p["total_value"] for p in all_passes if p["effective_status"] != "Cancelled"), 2)
    this_month_count = sum(1 for p in all_passes if (p.get("issue_date") or "").startswith(month_prefix))

    # Last 6 months trend
    months: list[dict[str, Any]] = []
    for m_offset in range(5, -1, -1):
        # approximate month calculation cleanly
        y = today.year
        m = today.month - m_offset
        while m <= 0:
            m += 12
            y -= 1
        ym = f"{y:04d}-{m:02d}"
        label = datetime(y, m, 1).strftime("%b %y")
        m_rgp = sum(1 for p in all_passes if p["pass_type"] == "RGP" and (p.get("issue_date") or "").startswith(ym))
        m_nrgp = sum(1 for p in all_passes if p["pass_type"] == "NRGP" and (p.get("issue_date") or "").startswith(ym))
        m_val = round(sum(p["total_value"] for p in all_passes if (p.get("issue_date") or "").startswith(ym)), 2)
        months.append({"month": ym, "label": label, "rgp": m_rgp, "nrgp": m_nrgp, "value": m_val})

    status_counts = {
        "Open": sum(1 for p in all_passes if p["effective_status"] == "Open"),
        "Partial Return": sum(1 for p in all_passes if p["effective_status"] == "Partial Return"),
        "Overdue": len(overdue_rgp),
        "Returned": len(returned_rgp),
        "Dispatched": len(nrgp_passes),
        "Cancelled": sum(1 for p in all_passes if p["effective_status"] == "Cancelled"),
    }

    conn = get_connection()
    try:
        logs = [
            row_to_dict(r)
            for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 12").fetchall()
        ]
        party_count = conn.execute("SELECT COUNT(*) FROM parties").fetchone()[0]
    finally:
        conn.close()

    return {
        "kpis": {
            "total_passes": total_passes,
            "rgp_count": len(rgp_passes),
            "nrgp_count": len(nrgp_passes),
            "pending_rgp_count": len(open_rgp),
            "overdue_rgp_count": len(overdue_rgp),
            "returned_rgp_count": len(returned_rgp),
            "nrgp_open_count": len(open_nrgp),
            "nrgp_closed_count": len(closed_nrgp),
            "pending_value": pending_value,
            "total_outward_value": total_outward_value,
            "this_month_count": this_month_count,
            "party_count": party_count,
        },
        "monthly_trend": months,
        "status_counts": status_counts,
        "overdue_list": sorted(overdue_rgp, key=lambda x: x.get("overdue_days", 0), reverse=True)[:8],
        "pending_list": open_rgp[:8],
        "latest_nrgp": nrgp_passes[0] if nrgp_passes else None,
        "recent_passes": all_passes[:8],
        "audit_logs": logs,
    }


def get_analytics_report(filters: dict[str, Any]) -> dict[str, Any]:
    """Return register, item-wise, and party-wise breakdown for Reports view."""
    passes = query_passes(filters, include_items=True)
    item_rows: list[dict[str, Any]] = []
    party_map: dict[str, dict[str, Any]] = {}

    for p in passes:
        p_key = p["party_name"]
        if p_key not in party_map:
            party_map[p_key] = {
                "party_name": p["party_name"],
                "party_gstin": p.get("party_gstin", ""),
                "total_passes": 0,
                "rgp_count": 0,
                "nrgp_count": 0,
                "pending_passes": 0,
                "total_value": 0.0,
                "pending_value": 0.0,
            }
        pm = party_map[p_key]
        pm["total_passes"] += 1
        if p["pass_type"] == "RGP":
            pm["rgp_count"] += 1
        else:
            pm["nrgp_count"] += 1
        if p["effective_status"] in ("Open", "Partial Return", "Overdue"):
            pm["pending_passes"] += 1
        pm["total_value"] = round(pm["total_value"] + float(p["total_value"]), 2)
        pm["pending_value"] = round(pm["pending_value"] + float(p["pending_value"]), 2)

        for it in p.get("items", []):
            pending_q = max(0.0, float(it["qty"]) - float(it["returned_qty"])) if p["pass_type"] == "RGP" else 0.0
            item_rows.append(
                {
                    "pass_id": p["id"],
                    "pass_no": p["pass_no"],
                    "pass_type": p["pass_type"],
                    "issue_date": p["issue_date"],
                    "expected_return_date": p.get("expected_return_date", ""),
                    "party_name": p["party_name"],
                    "status": p["effective_status"],
                    "item_code": it.get("item_code", ""),
                    "item_name": it["item_name"],
                    "hsn_sac": it.get("hsn_sac", ""),
                    "unit": it["unit"],
                    "qty": it["qty"],
                    "returned_qty": it["returned_qty"],
                    "pending_qty": round(pending_q, 3),
                    "rate": it["rate"],
                    "amount": it["amount"],
                }
            )

    party_rows = sorted(party_map.values(), key=lambda x: x["total_value"], reverse=True)
    summary = {
        "total_passes": len(passes),
        "total_items": len(item_rows),
        "total_value": round(sum(float(p["total_value"]) for p in passes), 2),
        "pending_value": round(sum(float(p["pending_value"]) for p in passes), 2),
        "overdue_count": sum(1 for p in passes if p["effective_status"] == "Overdue"),
    }
    return {
        "summary": summary,
        "passes": passes,
        "items": item_rows,
        "parties": party_rows,
    }


def list_parties(search: str = "") -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        if search.strip():
            q = f"%{search.strip()}%"
            rows = conn.execute(
                "SELECT * FROM parties WHERE name LIKE ? OR contact_person LIKE ? OR gstin LIKE ? OR phone LIKE ? ORDER BY name ASC",
                (q, q, q, q),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM parties ORDER BY name ASC").fetchall()
        result = []
        for r in rows:
            d = row_to_dict(r) or {}
            stats = conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(SUM(total_value), 0) AS val FROM gate_passes WHERE party_id = ? OR party_name = ?",
                (d["id"], d["name"]),
            ).fetchone()
            d["pass_count"] = stats["cnt"]
            d["total_value"] = round(float(stats["val"]), 2)
            result.append(d)
        return result
    finally:
        conn.close()


def save_party(payload: dict[str, Any], party_id: int | None = None) -> dict[str, Any]:
    name = (payload.get("name") or "").strip()
    if not name:
        raise ValueError("Party name is required")
    conn = get_connection()
    try:
        fields = (
            name,
            (payload.get("party_type") or "Vendor").strip(),
            (payload.get("contact_person") or "").strip(),
            (payload.get("phone") or "").strip(),
            (payload.get("email") or "").strip(),
            (payload.get("gstin") or "").strip(),
            (payload.get("address") or "").strip(),
        )
        if party_id is None:
            cur = conn.execute(
                "INSERT INTO parties (name, party_type, contact_person, phone, email, gstin, address) VALUES (?, ?, ?, ?, ?, ?, ?)",
                fields,
            )
            pid = int(cur.lastrowid)
        else:
            conn.execute(
                "UPDATE parties SET name=?, party_type=?, contact_person=?, phone=?, email=?, gstin=?, address=? WHERE id=?",
                (*fields, party_id),
            )
            pid = party_id
        conn.commit()
        row = conn.execute("SELECT * FROM parties WHERE id = ?", (pid,)).fetchone()
        return row_to_dict(row) or {}
    finally:
        conn.close()


def delete_party(party_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM parties WHERE id = ?", (party_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_settings() -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        return row_to_dict(row) or {}
    finally:
        conn.close()


def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE settings SET
                company_name = ?, company_tagline = ?, company_address = ?,
                company_gstin = ?, company_phone = ?, company_email = ?,
                company_state_name = ?, company_state_code = ?,
                rgp_prefix = ?, nrgp_prefix = ?, currency_symbol = ?, terms_note = ?
            WHERE id = 1
            """,
            (
                (payload.get("company_name") or "").strip() or "Company Name",
                (payload.get("company_tagline") or "").strip(),
                (payload.get("company_address") or "").strip(),
                (payload.get("company_gstin") or "").strip(),
                (payload.get("company_phone") or "").strip(),
                (payload.get("company_email") or "").strip(),
                (payload.get("company_state_name") or "Haryana").strip(),
                (payload.get("company_state_code") or "06").strip(),
                (payload.get("rgp_prefix") or "RGP").strip().upper(),
                (payload.get("nrgp_prefix") or "NRGP").strip().upper(),
                (payload.get("currency_symbol") or "₹").strip(),
                (payload.get("terms_note") or "").strip(),
            ),
        )
        conn.commit()
        return get_settings()
    finally:
        conn.close()


def export_backup_json() -> dict[str, Any]:
    """Export entire ERP database as structured JSON for backup."""
    conn = get_connection()
    try:
        return {
            "exported_at": datetime.now().isoformat(),
            "settings": get_settings(),
            "parties": [row_to_dict(r) for r in conn.execute("SELECT * FROM parties ORDER BY id").fetchall()],
            "gate_passes": query_passes({}, include_items=True),
            "inventory_items": [row_to_dict(r) for r in conn.execute("SELECT * FROM inventory_items ORDER BY id").fetchall()],
            "inventory_txns": [row_to_dict(r) for r in conn.execute("SELECT * FROM inventory_txns ORDER BY id").fetchall()],
        }
    finally:
        conn.close()


# ---------------- Inventory Module ----------------
def _seed_inventory_data(conn: sqlite3.Connection) -> None:
    """Seed realistic sample IMET inventory stock items on first setup."""
    today = datetime.now().date()
    d = lambda offset: (today + timedelta(days=offset)).isoformat()
    sample_items = [
        ("EL-501", "AC Servo Drive 1.5kW", "Electrical", "8504", "NOS", 8, 3, 32000.0, "Rack A-1", "Delta / Yaskawa compatible"),
        ("MNT-302", "Rexroth Axial Piston Pump A10VSO", "Hydraulic", "8413", "NOS", 2, 3, 68000.0, "Rack B-4", "Low stock — reorder soon"),
        ("CAB-104", "PVC Cable Duct 60x80 200mm", "Electrical", "3925", "EA", 42, 15, 50.0, "Bin C-12", "With cover"),
        ("CAB-108", "PVC Cable Duct 45x45 200mm", "Electrical", "3925", "EA", 6, 10, 50.0, "Bin C-14", "Low stock"),
        ("MEC-210", "Linear Guide Rail HGR25 (1m)", "Mechanical", "8482", "PCS", 14, 5, 4800.0, "Rack D-2", "Hiwin standard"),
        ("SEN-044", "Inductive Proximity Sensor M12", "Sensors", "8536", "PCS", 0, 8, 650.0, "Drawer E-3", "Out of stock — urgent"),
        ("TL-019", "Carbide End Mill 10mm", "Tooling", "8207", "PCS", 22, 6, 1250.0, "Tool Crib T-1", "4-flute coated"),
        ("PNU-088", "Solenoid Valve 5/2 Way 24V DC", "Pneumatic", "8481", "NOS", 3, 5, 1850.0, "Rack F-1", "SMC / Festo"),
    ]
    item_ids: list[int] = []
    for row in sample_items:
        cur = conn.execute(
            """
            INSERT INTO inventory_items (item_code, item_name, category, hsn_sac, unit, current_qty, min_qty, rate, location, remarks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        item_ids.append(int(cur.lastrowid))

    sample_txns = [
        (item_ids[0], "IN", 5, "GRN-2026-041", "Store", "Amit Joshi", d(-12), "Monthly procurement"),
        (item_ids[0], "OUT", 2, "ISS-2026-102", "Assembly", "Karan Gill", d(-5), "Panel assembly line 2"),
        (item_ids[2], "IN", 30, "CHL012548", "Store", "Rajesh Sharma", d(-3), "Received from Trinity Touch"),
        (item_ids[4], "OUT", 4, "ISS-2026-114", "Production", "Deepak Verma", d(-2), "CNC fixture retrofit"),
        (item_ids[5], "OUT", 6, "ISS-2026-119", "Maintenance", "Anil Verma", d(-1), "Sensor replacement"),
        (item_ids[6], "IN", 10, "GRN-2026-052", "Store", "Amit Joshi", d(0), "Tool crib replenishment"),
    ]
    for t in sample_txns:
        conn.execute(
            """
            INSERT INTO inventory_txns (item_id, txn_type, qty, ref_no, department, person_name, txn_date, remarks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            t,
        )
    conn.commit()


def _enrich_inv_item(row: dict[str, Any]) -> dict[str, Any]:
    qty = float(row.get("current_qty") or 0)
    min_q = float(row.get("min_qty") or 0)
    rate = float(row.get("rate") or 0)
    row["stock_value"] = round(qty * rate, 2)
    if qty <= 0:
        row["stock_status"] = "Out of Stock"
    elif qty <= min_q:
        row["stock_status"] = "Low Stock"
    else:
        row["stock_status"] = "In Stock"
    return row


def list_inventory_items(search: str = "", category: str = "ALL", stock_filter: str = "ALL") -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = [_enrich_inv_item(row_to_dict(r)) for r in conn.execute("SELECT * FROM inventory_items ORDER BY updated_at DESC, id DESC").fetchall()]
        q = (search or "").strip().lower()
        out = []
        for r in rows:
            if category and category != "ALL" and str(r.get("category") or "").lower() != category.lower():
                continue
            if stock_filter == "LOW" and r["stock_status"] not in ("Low Stock", "Out of Stock"):
                continue
            if stock_filter == "OUT" and r["stock_status"] != "Out of Stock":
                continue
            if stock_filter == "OK" and r["stock_status"] != "In Stock":
                continue
            if q:
                hay = " ".join(str(r.get(k) or "") for k in ("item_code", "item_name", "category", "location", "hsn_sac")).lower()
                if q not in hay:
                    continue
            out.append(r)
        return out
    finally:
        conn.close()


def list_inventory_txns(search: str = "", txn_type: str = "ALL") -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        sql = """
            SELECT t.*, i.item_code, i.item_name, i.unit
            FROM inventory_txns t
            JOIN inventory_items i ON i.id = t.item_id
            ORDER BY t.txn_date DESC, t.id DESC
            LIMIT 200
        """
        rows = [row_to_dict(r) for r in conn.execute(sql).fetchall()]
        q = (search or "").strip().lower()
        out = []
        for r in rows:
            if txn_type in ("IN", "OUT") and r.get("txn_type") != txn_type:
                continue
            if q:
                hay = " ".join(str(r.get(k) or "") for k in ("item_code", "item_name", "ref_no", "department", "person_name", "remarks")).lower()
                if q not in hay:
                    continue
            out.append(r)
        return out
    finally:
        conn.close()


def get_inventory_summary() -> dict[str, Any]:
    items = list_inventory_items()
    txns = list_inventory_txns()
    total_items = len(items)
    in_stock = sum(1 for i in items if i["stock_status"] == "In Stock")
    low_stock = sum(1 for i in items if i["stock_status"] == "Low Stock")
    out_of_stock = sum(1 for i in items if i["stock_status"] == "Out of Stock")
    total_qty = round(sum(float(i.get("current_qty") or 0) for i in items), 2)
    total_value = round(sum(float(i.get("stock_value") or 0) for i in items), 2)
    in_txns = sum(1 for t in txns if t.get("txn_type") == "IN")
    out_txns = sum(1 for t in txns if t.get("txn_type") == "OUT")
    categories = sorted({str(i.get("category") or "General") for i in items})
    return {
        "kpis": {
            "total_items": total_items,
            "in_stock_count": in_stock,
            "low_stock_count": low_stock,
            "out_of_stock_count": out_of_stock,
            "low_or_out_count": low_stock + out_of_stock,
            "total_qty": total_qty,
            "total_value": total_value,
            "in_txn_count": in_txns,
            "out_txn_count": out_txns,
            "total_txn_count": len(txns),
        },
        "categories": categories,
        "recent_txns": txns[:12],
    }


def save_inventory_item(payload: dict[str, Any], item_id: int | None = None) -> dict[str, Any]:
    item_code = (payload.get("item_code") or "").strip()
    item_name = (payload.get("item_name") or "").strip()
    if not item_name:
        raise ValueError("Item name is required.")
    if not item_code:
        item_code = f"ITM-{datetime.now().strftime('%H%M%S')}"
    category = (payload.get("category") or "General").strip()
    hsn_sac = (payload.get("hsn_sac") or "").strip()
    unit = (payload.get("unit") or "PCS").strip().upper()
    current_qty = max(0.0, float(payload.get("current_qty") or 0))
    min_qty = max(0.0, float(payload.get("min_qty") or 0))
    rate = max(0.0, float(payload.get("rate") or 0))
    location = (payload.get("location") or "Main Store").strip()
    remarks = (payload.get("remarks") or "").strip()

    conn = get_connection()
    try:
        if item_id:
            conn.execute(
                """
                UPDATE inventory_items
                SET item_code = ?, item_name = ?, category = ?, hsn_sac = ?, unit = ?,
                    current_qty = ?, min_qty = ?, rate = ?, location = ?, remarks = ?,
                    updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (item_code, item_name, category, hsn_sac, unit, current_qty, min_qty, rate, location, remarks, item_id),
            )
            target_id = item_id
        else:
            cur = conn.execute(
                """
                INSERT INTO inventory_items (item_code, item_name, category, hsn_sac, unit, current_qty, min_qty, rate, location, remarks)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (item_code, item_name, category, hsn_sac, unit, current_qty, min_qty, rate, location, remarks),
            )
            target_id = int(cur.lastrowid)
            if current_qty > 0:
                conn.execute(
                    """
                    INSERT INTO inventory_txns (item_id, txn_type, qty, ref_no, department, person_name, txn_date, remarks)
                    VALUES (?, 'IN', ?, 'OPENING', 'Store', '', ?, 'Opening stock balance')
                    """,
                    (target_id, current_qty, datetime.now().date().isoformat()),
                )
        conn.commit()
        row = conn.execute("SELECT * FROM inventory_items WHERE id = ?", (target_id,)).fetchone()
        return _enrich_inv_item(row_to_dict(row))
    finally:
        conn.close()


def record_inventory_txn(item_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    txn_type = (payload.get("txn_type") or "IN").strip().upper()
    if txn_type not in ("IN", "OUT"):
        raise ValueError("Transaction type must be IN or OUT.")
    qty = float(payload.get("qty") or 0)
    if qty <= 0:
        raise ValueError("Quantity must be greater than 0.")
    ref_no = (payload.get("ref_no") or "").strip()
    department = (payload.get("department") or "").strip()
    person_name = (payload.get("person_name") or "").strip()
    txn_date = (payload.get("txn_date") or datetime.now().date().isoformat()).strip()
    remarks = (payload.get("remarks") or "").strip()

    conn = get_connection()
    try:
        item = conn.execute("SELECT * FROM inventory_items WHERE id = ?", (item_id,)).fetchone()
        if not item:
            raise ValueError("Inventory item not found.")
        cur_qty = float(item["current_qty"] or 0)
        new_qty = cur_qty + qty if txn_type == "IN" else cur_qty - qty
        if new_qty < 0:
            raise ValueError(f"Insufficient stock. Available: {cur_qty} {item['unit']}")

        conn.execute(
            """
            UPDATE inventory_items
            SET current_qty = ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (round(new_qty, 3), item_id),
        )
        conn.execute(
            """
            INSERT INTO inventory_txns (item_id, txn_type, qty, ref_no, department, person_name, txn_date, remarks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (item_id, txn_type, qty, ref_no, department, person_name, txn_date, remarks),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM inventory_items WHERE id = ?", (item_id,)).fetchone()
        return _enrich_inv_item(row_to_dict(updated))
    finally:
        conn.close()
