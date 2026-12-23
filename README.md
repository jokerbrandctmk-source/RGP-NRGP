# GateFlow ERP — RGP / NRGP Gate Pass Management Software

A local ERP web application for managing **Returnable Gate Passes (RGP)** and **Non-Returnable Gate Passes (NRGP)** with a persistent SQLite database, live dashboard, ECG/heartbeat trend graph, Excel (`.xlsx`) & PDF exports, and IMET official challan generation.

## Features
- **Dashboard:** Sliding RGP / NRGP Hero Carousel, KPI cards with sparklines, live Green/Red ECG Monthly Dispatch Trend graph, Status Breakdown, Pending & Overdue Returns, Recent Gate Passes, and ERP Audit Trail.
- **Notifications & Alerts:** Live bell modal showing overdue RGPs, pending returns, and recent activity.
- **Gate Pass Register:** Full Create, Edit, Return Tracking (partial/full), View, PDF Download, and Delete support.
- **Partner & Transport Details:** Mandatory Partner Details (with saved-partner autocomplete), Department dropdown (`Design`, `Accountant and Admin Maintenance`, `Production`, `Store`, `Assembly`, `Other`), Consume Person Name, Reference No., Purpose, and Transport Details (Vehicle No, E-Way No, Driver Name, Driver No.).
- **Reports & Exports:** Multi-sheet Excel workbook (`.xlsx`) and A4 Portrait/Landscape PDF reports with embedded IMET logo and company details.

## Quick Start

```bash
npm run dev
```
Then open **http://127.0.0.1:8080** in your browser.
*(Requires Python 3 with `pymupdf` installed for PDF generation.)*
