# CEO Executive Demonstration Scenario (5-Minute Walkthrough)

This walkthrough demonstrates `odoo_ceo_dashboard` to a Chief Executive Officer or executive stakeholder, starting from the **exact current state** of `ceo_dashboard_demo` (base Odoo 20.0 with zero operational apps and zero records) and progressing to live operational intelligence — without ever introducing fake data.

---

## Scene 1: Honest Baseline on an Unconfigured ERP (`0:00 – 1:30`)

*(Reference visual: [`docs/screenshots/01_bare_odoo_empty_state.png`](screenshots/01_bare_odoo_empty_state.png))*

1. **Open the App:** Log into Odoo 20.0 (`ceo_dashboard_demo`) and select **CEO Dashboard** from the Odoo Home Menu (`/odoo/ceo-dashboard`).
2. **Executive Talking Point — Trust Before Vanity Metrics:**
   - Point to the **Executive Header**: it immediately confirms the active company context, currency, UTC snapshot timestamp, and **`0 / 8 Sources Active`**.
   - Point to the **Readiness Banner**: *"No Operational Applications Installed — Indicators are shown as unavailable rather than misleading zeros."*
   - Point to the **6 KPI Cards** (`Total Operations`, `Completed`, `In Progress`, `Pending`, `Delayed`, `Completion Rate`): every card displays `— Not Installed` with an **App Not Installed** badge instead of `0` or `0.0%`. Explain why: *"In an executive briefing, '0 Delayed Operations' looks like operational perfection, while '0% Completion Rate' looks like operational failure. Refusing to show false zeros guarantees boardroom trust."*
   - Scroll to **Charts, Alerts, Activities, and Department Performance**: all four panels explicitly explain why charts and tables are suppressed rather than rendering empty axes or placeholder bars.
   - Inspect the **Data Source Readiness & ORM Discovery Matrix** at the bottom: all 8 target Odoo models (`crm.lead`, `project.task`, `sale.order`, `purchase.order`, `stock.picking`, `hr.employee`, `hr.department`, `mail.activity`) are audited in real time.

---

## Scene 2: Installing a Business Module Before Data Entry (`1:30 – 2:30`)

*(Reference visual: [`docs/screenshots/02_installed_apps_zero_records.png`](screenshots/02_installed_apps_zero_records.png))*

1. Click **Open Odoo Apps** right from the readiness banner (visible to system administrators) and activate **Project** or **Sales** (with demo data **off**).
2. Return to **CEO Dashboard** and click **Refresh Telemetry**.
3. **Executive Talking Point — Schema Verification & Empty-Database Honesty:**
   - In the **Data Source Readiness Matrix**, the newly installed module transitions automatically from `App Not Installed` to `No Records`, confirming `3/3 required fields` verified and providing a live **Open** button.
   - KPI cards transition to `— No Records` (still never showing fake zeros!).

---

## Scene 3: Live Operational Telemetry, Reliability Guards & Drill-Down (`2:30 – 5:00`)

*(Reference visual: [`docs/screenshots/03_ceo_demo_populated_overview.png`](screenshots/03_ceo_demo_populated_overview.png))*

Once real business operations begin (even a few real quotations, purchase orders awaiting approval, or project tasks):

1. **Deadline Reliability Guard (`Not Reliable` State):**
   - If open tasks exist without any deadline dates assigned, **Delayed Operations** honestly reports **`Not Reliable`** (*"Open records exist, but none have a deadline date populated"*) rather than falsely claiming `0` delays.
2. **Live Executive KPIs & Charts:**
   - As scheduled deadlines and workflow stages are used, all 6 KPI cards light up with verified ORM counts and true non-cancelled **Completion Rate (%)**.
   - **Workflow & Stage Distribution** (Chart.js doughnut + clickable stage breakdown) and **Operations by Business Domain** (stacked bar chart) appear automatically.
3. **Actionable Escalations & Direct Odoo Navigation:**
   - In **Pending & Overdue Alerts**, click **Inspect** on *Purchase Orders Awaiting Approval* or *Delayed Project Tasks* to jump directly into the filtered Odoo 20.0 list/form view for immediate executive sign-off.
   - Use the **Period**, **Lifecycle Status**, and **Operational Domain** filters at the top to slice operations by last 7/30/90 days or focus on a single business unit, and inspect **Department Operational Performance** once HR employees link operational users to departments.
