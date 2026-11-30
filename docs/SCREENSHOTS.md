# Dashboard screenshot gallery

## Current Codespaces anonymous demo

Captured on 30 November 2026 from the [public Codespaces dashboard](https://obscure-space-engine-7vqj96vxwvvr2x9g4-8080.app.github.dev/ceo-demo) without signing in. Desktop captures use a 1348 × 926 screenshot frame. Mobile captures use a 390 × 844 emulated viewport. The figures and activity examples come from synthetic training fixtures.

| Screenshot | What it shows |
| --- | --- |
| [Arabic overview](screenshots/public-demo/arabic-overview.jpg) | RTL interface, demo notice, filters, and six KPIs. |
| [English overview](screenshots/public-demo/english-overview.jpg) | LTR interface, demo notice, and six KPIs. |
| [Operational sectors and workflow charts](screenshots/public-demo/sectors-and-charts.jpg) | Sales, purchasing, inventory, CRM, projects, workflow distribution, and operational volume. |
| [Alerts and activities](screenshots/public-demo/alerts-and-activities.jpg) | Operational follow-up queues and recent synthetic activities. |
| [Department performance and data readiness](screenshots/public-demo/departments-and-readiness.jpg) | Department attribution and the source-readiness panel. The public view illustrates readiness. Access-denial evidence is in the authenticated gallery below. |
| Arabic mobile ([overview](screenshots/public-demo/arabic-mobile.png) · [KPI cards](screenshots/public-demo/arabic-mobile-kpis.png)) | RTL layout at 390 CSS pixels, including the bilingual switch, filters, and stacked KPI cards. |

## Historical Arena authenticated addon

These captures show the authenticated standalone addon in a historical Arena Odoo/Chromium run. The populated views used an isolated synthetic database. The access-denied capture illustrates the internal role boundary.

| Screenshot | What it shows |
| --- | --- |
| [Bare Odoo](screenshots/01_bare_odoo_empty_state.png) | No optional operational apps installed. |
| [Installed apps without records](screenshots/02_installed_apps_zero_records.png) | Optional apps installed and no records to report. |
| [Arabic populated overview](screenshots/03_ceo_demo_populated_overview.png) | Full RTL page with KPIs, sectors, charts, alerts, activities, departments, and readiness. |
| [Arabic mobile](screenshots/04_mobile_responsive_view.png) | 390 px responsive authenticated view. |
| [English populated overview](screenshots/05_ceo_demo_english_ltr_overview.png) | Full LTR page with populated synthetic data. |
| [Restricted access](screenshots/06_unauthorized_internal_user_denied.png) | Ordinary internal user denied executive dashboard access. |

## Historical Arena anonymous demo

Earlier anonymous captures were taken against the Arena-local runtime. [DEPLOY-002 verification](../demo/verification/DEPLOY-002-VERIFICATION.md)

- [Arabic desktop](../demo/verification/screenshots/01_public_demo_arabic_desktop.png)
- [English desktop](../demo/verification/screenshots/02_public_demo_english_desktop.png)
- [Arabic 390 px mobile](../demo/verification/screenshots/03_public_demo_arabic_mobile_390.png)
