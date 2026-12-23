"""Vercel Serverless Function entrypoint for GateFlow ERP."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import db
from server import GatePassHandler

# Initialize SQLite database (uses /tmp on Vercel serverless)
db.init_db()


class handler(GatePassHandler):
    """Vercel Python runtime expects a BaseHTTPRequestHandler subclass named `handler`."""
    pass
