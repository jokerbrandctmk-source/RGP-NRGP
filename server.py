"""HTTP REST API & static file server for RGP/NRGP Gate Pass Management ERP."""

from __future__ import annotations

import json
import mimetypes
import os
import sys
import traceback
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import db
import pdf_export
import xlsx_export

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


class GatePassHandler(BaseHTTPRequestHandler):
    server_version = "GatePassERP/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise stdout logging (safe under pythonw.exe where stdout is None)
        if sys.stdout is not None:
            try:
                sys.stdout.write(f"[{datetime.now().strftime('%H:%M:%S')}] {self.address_string()} - {format % args}\n")
                sys.stdout.flush()
            except Exception:
                pass

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, status: int, data: bytes, content_type: str, filename: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _parse_filters(self, query_str: str) -> dict[str, Any]:
        qs = parse_qs(query_str)
        return {
            "pass_type": qs.get("pass_type", ["ALL"])[0],
            "status": qs.get("status", ["ALL"])[0],
            "date_from": qs.get("date_from", [""])[0],
            "date_to": qs.get("date_to", [""])[0],
            "party_id": qs.get("party_id", [""])[0],
            "department": qs.get("department", ["ALL"])[0],
            "search": qs.get("search", [""])[0],
            "view": qs.get("view", ["register"])[0],
        }

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/health":
                return self._send_json(HTTPStatus.OK, {"ok": True, "time": datetime.now().isoformat()})

            if path == "/api/dashboard":
                return self._send_json(HTTPStatus.OK, db.get_dashboard_summary())

            if path == "/api/passes/next-number":
                qs = parse_qs(parsed.query)
                ptype = qs.get("type", ["RGP"])[0]
                conn = db.get_connection()
                try:
                    num = db.generate_next_pass_no(conn, ptype if ptype in ("RGP", "NRGP") else "RGP")
                finally:
                    conn.close()
                return self._send_json(HTTPStatus.OK, {"pass_no": num})

            if path == "/api/passes":
                filters = self._parse_filters(parsed.query)
                return self._send_json(HTTPStatus.OK, {"passes": db.query_passes(filters, include_items=False)})

            if path.startswith("/api/passes/") and path.endswith("/pdf"):
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[2].isdigit():
                    pass_id = int(parts[2])
                    gp = db.get_pass_by_id(pass_id)
                    if not gp:
                        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Gate pass not found"})
                    pdf_bytes = pdf_export.generate_challan_pdf(gp, db.get_settings())
                    safe_no = gp["pass_no"].replace("/", "-")
                    return self._send_bytes(HTTPStatus.OK, pdf_bytes, "application/pdf", f"{safe_no}.pdf")

            if path.startswith("/api/passes/"):
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[2].isdigit():
                    gp = db.get_pass_by_id(int(parts[2]))
                    if not gp:
                        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Gate pass not found"})
                    return self._send_json(HTTPStatus.OK, gp)

            if path == "/api/reports":
                filters = self._parse_filters(parsed.query)
                return self._send_json(HTTPStatus.OK, db.get_analytics_report(filters))

            if path == "/api/export/excel":
                filters = self._parse_filters(parsed.query)
                report_data = db.get_analytics_report(filters)
                xlsx_bytes = xlsx_export.generate_report_xlsx(report_data, filters, db.get_settings())
                fname = f"GatePass_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
                return self._send_bytes(
                    HTTPStatus.OK,
                    xlsx_bytes,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    fname,
                )

            if path == "/api/export/pdf":
                filters = self._parse_filters(parsed.query)
                report_data = db.get_analytics_report(filters)
                pdf_bytes = pdf_export.generate_report_pdf(
                    report_data,
                    filters,
                    db.get_settings(),
                    report_view=filters.get("view", "register"),
                )
                fname = f"GatePass_{filters.get('view', 'register').title()}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
                return self._send_bytes(HTTPStatus.OK, pdf_bytes, "application/pdf", fname)

            if path == "/api/export/backup":
                backup = db.export_backup_json()
                raw = json.dumps(backup, indent=2, ensure_ascii=False).encode("utf-8")
                fname = f"GatePass_ERP_Backup_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
                return self._send_bytes(HTTPStatus.OK, raw, "application/json; charset=utf-8", fname)

            if path == "/api/parties":
                qs = parse_qs(parsed.query)
                search = qs.get("search", [""])[0]
                return self._send_json(HTTPStatus.OK, {"parties": db.list_parties(search)})

            if path == "/api/settings":
                return self._send_json(HTTPStatus.OK, db.get_settings())

            if path == "/api/inventory/dashboard":
                return self._send_json(HTTPStatus.OK, db.get_inventory_summary())

            if path == "/api/inventory/items":
                qs = parse_qs(parsed.query)
                return self._send_json(
                    HTTPStatus.OK,
                    {
                        "items": db.list_inventory_items(
                            search=qs.get("search", [""])[0],
                            category=qs.get("category", ["ALL"])[0],
                            stock_filter=qs.get("stock_filter", ["ALL"])[0],
                        )
                    },
                )

            if path == "/api/inventory/txns":
                qs = parse_qs(parsed.query)
                return self._send_json(
                    HTTPStatus.OK,
                    {
                        "txns": db.list_inventory_txns(
                            search=qs.get("search", [""])[0],
                            txn_type=qs.get("txn_type", ["ALL"])[0],
                        )
                    },
                )

            return self._serve_static(path)

        except Exception as exc:
            traceback.print_exc()
            return self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            payload = self._read_json_body()

            if path == "/api/passes":
                created = db.create_or_update_pass(payload, pass_id=None)
                return self._send_json(HTTPStatus.CREATED, created)

            if path.startswith("/api/passes/") and path.endswith("/return"):
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[2].isdigit():
                    updated = db.record_return(int(parts[2]), payload)
                    return self._send_json(HTTPStatus.OK, updated)

            if path.startswith("/api/passes/") and path.endswith("/stage"):
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[2].isdigit():
                    stage = int(payload.get("stage", 1))
                    updated = db.update_pass_stage(int(parts[2]), stage)
                    return self._send_json(HTTPStatus.OK, updated)

            if path == "/api/parties":
                party = db.save_party(payload, party_id=None)
                return self._send_json(HTTPStatus.CREATED, party)

            if path == "/api/inventory/items":
                item = db.save_inventory_item(payload, item_id=None)
                return self._send_json(HTTPStatus.CREATED, item)

            if path.startswith("/api/inventory/items/") and path.endswith("/txn"):
                parts = path.strip("/").split("/")
                if len(parts) == 5 and parts[3].isdigit():
                    updated = db.record_inventory_txn(int(parts[3]), payload)
                    return self._send_json(HTTPStatus.OK, updated)

            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
        except ValueError as exc:
            return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:
            traceback.print_exc()
            return self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            payload = self._read_json_body()

            if path.startswith("/api/passes/"):
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[2].isdigit():
                    updated = db.create_or_update_pass(payload, pass_id=int(parts[2]))
                    return self._send_json(HTTPStatus.OK, updated)

            if path.startswith("/api/parties/"):
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[2].isdigit():
                    party = db.save_party(payload, party_id=int(parts[2]))
                    return self._send_json(HTTPStatus.OK, party)

            if path == "/api/settings":
                updated = db.update_settings(payload)
                return self._send_json(HTTPStatus.OK, updated)

            if path.startswith("/api/inventory/items/"):
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[3].isdigit():
                    updated = db.save_inventory_item(payload, item_id=int(parts[3]))
                    return self._send_json(HTTPStatus.OK, updated)

            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
        except ValueError as exc:
            return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:
            traceback.print_exc()
            return self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path.startswith("/api/passes/"):
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[2].isdigit():
                    ok = db.delete_pass(int(parts[2]))
                    if not ok:
                        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Gate pass not found"})
                    return self._send_json(HTTPStatus.OK, {"deleted": True})

            if path.startswith("/api/parties/"):
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[2].isdigit():
                    ok = db.delete_party(int(parts[2]))
                    if not ok:
                        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Party not found"})
                    return self._send_json(HTTPStatus.OK, {"deleted": True})

            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
        except Exception as exc:
            traceback.print_exc()
            return self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def _serve_static(self, req_path: str) -> None:
        rel = req_path.lstrip("/")
        if not rel or rel == "/":
            rel = "index.html"
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            target = STATIC_DIR / "index.html"
        if not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Static file not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        if target.name == "manifest.json":
            content_type = "application/manifest+json; charset=utf-8"
        elif target.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        else:
            content_type = mime or "application/octet-stream"
            if content_type.startswith("text/") or content_type == "application/javascript":
                content_type += "; charset=utf-8"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if target.name == "sw.js":
            self.send_header("Service-Worker-Allowed", "/")
            self.send_header("Cache-Control", "no-cache")
        else:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def run_server(host: str = "127.0.0.1", port: int = 8080) -> None:
    db.init_db()
    server = ThreadingHTTPServer((host, port), GatePassHandler)
    print(f"RGP/NRGP Gate Pass ERP running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Gate Pass ERP...")
        server.server_close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("HOST", "127.0.0.1")
    run_server(host=host, port=port)
