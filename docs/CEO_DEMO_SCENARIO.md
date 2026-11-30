# CEO Demonstration & Executive Walkthrough Scenario

## 1. Preparing the Two Strict Environments

Never mix clean operational databases with demonstration datasets:

1. **Clean Baseline (`ceo_dashboard_demo` — Production Readiness Proof):**
   - Installed with `-i odoo_ceo_dashboard --without-demo`.
   - Demonstrates how **شركة النافذة للتقنية / Al-Nafitha Technology** handles unconfigured or empty modules honestly (`التطبيق غير مثبت` / `لا توجد سجلات`) with **zero fabricated zeros** and **no** demo warning banner.
2. **Executive Showcase (`ceo_synthetic_showcase` — Feature & Visualization Proof):**
   - Installed in a separate database with `-i odoo_ceo_dashboard,crm,project,sale_management,purchase,stock,hr --with-demo`.
   - Automatically displays the amber **تنبيه بيئة العرض التدريبية / Demonstration & Training Data Notice** banner at the top of the dashboard so stakeholders never mistake training records for live company performance.

---

## 2. Five-Minute Executive Walkthrough (`ceo_synthetic_showcase`)

1. **Open `/odoo/ceo-dashboard` as an Authorized Executive:**
   - Observe that the dashboard opens immediately in **Arabic (`dir="rtl"`)** under the **شركة النافذة للتقنية** header badge, displaying the active company (`My Company`), currency (`USD`), user pill, and verification timestamp.
   - Point out the prominent **Demonstration Environment** warning banner confirming transparent governance over training data.
2. **Review Headline Operational KPIs & Sector Highlights:**
   - Inspect the 6 headline operational KPIs (`إجمالي العمليات`, `العمليات المكتملة`, `قيد التنفيذ`, `بانتظار الإجراء`, `العمليات المتأخرة`, `معدل الإنجاز`).
   - Review the 5 commercial & operational sector cards right below: **Sales & Confirmed Revenue**, **Procurement & Purchases**, **Inventory, Movements & Availability** (transfers, stock moves, and in-stock vs out-of-stock storable products), **CRM Opportunities & Pipeline**, and **Projects & Task Execution**.
3. **Demonstrate Instant Bilingual Switching (`العربية | English`):**
   - Click **`English`** in the top-right header switcher: the entire interface flips instantaneously to `dir="ltr"` under **Al-Nafitha Technology**, re-rendering Chart.js legends/axes, KPI cards, alerts, and readiness tables in English without losing active filters.
   - Click **`العربية`** to return to RTL Arabic.
4. **Interactive Filtering, Drilldown & Reset:**
   - Filter by **Period** (`آخر 30 يوماً` / `Last 30 Days`) or **Operational Source** (`sale.order`): observe that KPIs become directly clickable and `Completion Rate` switches honestly to `Not Reliable` when filtering by a single status.
   - Click any workflow stage row or alert **`فحص السجلات` / `Inspect`** button to drill down directly into the matching Odoo list view, then use the browser/Odoo breadcrumb to return with filters preserved.
   - Click **`إعادة الضبط` / `Reset`** to restore all filters cleanly.
5. **Demonstrate Access Governance:**
   - Sign in as an ordinary internal employee (`demo` / `demo`) who lacks the *Dashboard Viewer* role and navigate to `/odoo/ceo-dashboard`: confirm that all executive telemetry is blocked behind the **صلاحية وصول مقيدة / Restricted Access** screen.
