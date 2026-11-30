# شركة النافذة للتقنية | Al-Nafitha Technology — CEO Monitoring Dashboard

Standalone bilingual (**Arabic RTL default + English LTR**) Executive Monitoring Dashboard addon (`odoo_ceo_dashboard` `20.0.2.0.0`) for **Odoo Community 20.0**, built with dynamic ORM discovery, strict five-state data honesty, explicit executive group isolation, Owl 3 (`3.0.0-beta.1`) compatibility, and zero fabricated business data.

---

## Deliverables Index

1. **Installable Addon Source Code (`IMPLEMENTED` / `VERIFIED`):** [`odoo_ceo_dashboard/`](odoo_ceo_dashboard/)
2. **Distributable Addon ZIP Package (`VERIFIED` — `118,821` bytes, 25 files):** [`packages/odoo_ceo_dashboard.zip`](packages/odoo_ceo_dashboard.zip)
3. **Exact State & Recovery Report:** [`docs/PROJECT_RECOVERY_REPORT.md`](docs/PROJECT_RECOVERY_REPORT.md)
4. **Installation & Upgrade Guide:** [`docs/INSTALLATION.md`](docs/INSTALLATION.md)
5. **KPI Definitions, Sector Highlights & ORM Mapping:** [`docs/KPI_AND_DATA_MAPPING.md`](docs/KPI_AND_DATA_MAPPING.md)
6. **Security & Multi-Company Governance Guide:** [`docs/SECURITY.md`](docs/SECURITY.md)
7. **Runtime Verification & Test Report:** [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md)
8. **CEO Demonstration & Executive Walkthrough Scenario:** [`docs/CEO_DEMO_SCENARIO.md`](docs/CEO_DEMO_SCENARIO.md)
9. **Production Deployment & Rollout Checklist:** [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
10. **Live Odoo 20.0 Runtime Screenshots (`VERIFIED` — Captured from Live `odoo-bin` + PostgreSQL 16 + Headless Chromium):**
    - [`docs/screenshots/01_bare_odoo_empty_state.png`](docs/screenshots/01_bare_odoo_empty_state.png) — Clean `ceo_dashboard_demo` database (`0` optional apps installed, Arabic RTL default, `التطبيق غير مثبت`, no demo banner, zero fabricated numbers)
    - [`docs/screenshots/02_installed_apps_zero_records.png`](docs/screenshots/02_installed_apps_zero_records.png) — Installed business modules with `0` operational records (`لا توجد سجلات` / `No Records`, suppressed charts, zero misleading zeros)
    - [`docs/screenshots/03_ceo_demo_populated_overview.png`](docs/screenshots/03_ceo_demo_populated_overview.png) — `ceo_synthetic_showcase` in Arabic RTL (`شركة النافذة للتقنية`) with unmistakable Demonstration / Training Data Warning Banner, 6 KPIs, 5 Sector Highlight cards, 2 Chart.js canvases, Alerts, Activities, Departments, and Readiness Matrix
    - [`docs/screenshots/04_mobile_responsive_view.png`](docs/screenshots/04_mobile_responsive_view.png) — Mobile responsive Arabic RTL view (`390px` viewport, zero horizontal overflow)
    - [`docs/screenshots/05_ceo_demo_english_ltr_overview.png`](docs/screenshots/05_ceo_demo_english_ltr_overview.png) — `ceo_synthetic_showcase` switched live in-dashboard to English LTR (`Al-Nafitha Technology`)
    - [`docs/screenshots/06_unauthorized_internal_user_denied.png`](docs/screenshots/06_unauthorized_internal_user_denied.png) — Ordinary internal user (`demo` / `base.group_user` only) blocked from executive telemetry (`صلاحية وصول مقيدة`)

---

## Core Architectural Guarantees

- **Approved Independent Brand Identity (`VERIFIED`):** Primary identity is **شركة النافذة للتقنية** (Arabic default, `dir="rtl"`) and **Al-Nafitha Technology** (English support, `dir="ltr"`), with an instant in-dashboard `العربية | English` switcher and bundled open-source `Tajawal` (SIL OFL 1.1) typography.
- **Zero Fake Data & Database Separation (`VERIFIED`):** Never inserts fabricated records into `ceo_dashboard_demo`, never confuses `None` (unavailable) with `0` (verified zero), and automatically displays a prominent warning banner whenever running on a demonstration/training database (`ceo_synthetic_showcase`).
- **Strict Executive Security (`VERIFIED` / `TESTED`):** Never auto-grants viewer access to `base.group_user`. Enforced across `ir.ui.menu`, Owl client action group verification, and server-side `@api.model` `AccessError` checks with zero `sudo()` permission bypass and zero raw SQL.
- **Owl 3 (`3.0.0-beta.1`) Hardened (`VERIFIED` / `TESTED`):** Uses `owl.useProps || owl.props`, `types.function()`, `signal.ref()`, single-argument `useEffect(fn)` + `untrack()`, QWeb `t-out` (zero deprecation warnings in `?debug=assets`), and controlled `<select t-att-value="...">` bindings.
