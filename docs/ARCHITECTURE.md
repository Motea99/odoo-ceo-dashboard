# Technical architecture

## Authenticated dashboard

| Layer | Implementation |
| --- | --- |
| Entry point | Odoo menu and Owl client action under `/odoo/ceo-dashboard` |
| Interface | Owl 3 components and QWeb templates, JavaScript, SCSS, Tajawal fonts, and Chart.js from `web.chartjs_lib` |
| Data request | The web client calls `ceo.dashboard.service.get_dashboard_payload` using Odoo's ORM service |
| Data scope | The Python service normalizes filters, discovers installed business models, checks read and field access, and applies company scope and Odoo record rules |
| Aggregation | Odoo ORM domains, counts, grouped queries, and accessible record searches feed KPIs, sector cards, charts, alerts, activities, department attribution, and readiness |
| Access | Explicit dashboard groups at menu, frontend, and service boundaries. The authenticated telemetry service runs in the viewer's context |
| Storage | PostgreSQL via Odoo. Indicators are derived from source records when the dashboard loads or refreshes |

Read [KPI and data-source mapping](KPI_AND_DATA_MAPPING.md) for operational definitions and [security](SECURITY.md) for access decisions.

## Anonymous demonstration

A separate Nginx entry point serves the showcase page, selected compiled assets, and a limited payload endpoint from the companion addon. The companion reuses the dashboard layout and charts with public shims. A dedicated service identity reads from the synthetic showcase database. The public response is sanitized and omits Odoo record-navigation actions. Activation and expiry gate public access, and the page and payload use `no-store`.

**Demonstration only. Never install the companion on a real company database.** See the [operator runbook](../demo/README.md) for implementation boundaries and environment-specific checks.
