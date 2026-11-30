# KPI Definitions, Sector Highlights & ORM Data Mapping

## 1. Five-State Availability & Data Honesty Contract

The dashboard uses five explicit states to explain whether a metric can be calculated. A count of zero is distinct from an unavailable value.

| State Code | Arabic Label | English Label | Meaning & Rendering Rule |
|---|---|---|---|
| `available` | `متاح وموثق` | `Available` | Model installed, readable, required fields accessible, `>= 1` record in scope, metric mathematically valid. |
| `not_installed` | `التطبيق غير مثبت` | `App Not Installed` | Underlying Odoo business module is not installed in the current database (`value = None`, rendered as `—`). |
| `no_records` | `لا توجد سجلات` | `No Records` | Module is installed and readable, but `0` records exist in the active company/filter scope (`value = None`, rendered as `—`). |
| `missing_fields` | `حقول مطلوبة مفقودة` | `Missing Fields` | Records exist, but required fields are missing or restricted by field-level groups (`value = None`, rendered as `—`). |
| `not_reliable` | `غير قابل للاحتساب` | `Not Reliable` | User lacks model read ACL, open records lack deadlines, or attribution link is absent (`value = None`, rendered as `—`). |

---

## 2. Executive Headline KPIs (`payload['kpis']`)

Aggregated across all active operational models (`crm.lead`, `project.task`, `sale.order`, `purchase.order`, `stock.picking`) within `self.env.companies` and the selected date/status/source filters:

| KPI Key | Arabic / English Title | Exact ORM Formula | Edge-Case Protection |
|---|---|---|---|
| `total_operations` | `إجمالي العمليات` / `Total Operations` | Sum of `search_count(active_scope)` across available operational models. | `None` if `0` operational models have records in scope. |
| `completed_operations` | `العمليات المكتملة` / `Completed Operations` | `crm.lead` (`stage_id.is_won=True` or `probability>=100`) + `project.task` (`state='1_done'`) + `sale.order` (`state='sale'`) + `purchase.order` (`state='purchase'`) + `stock.picking` (`state='done'`). | Completed records are distinct from pending and in-progress records. Some upstream states may be outside those buckets. |
| `in_progress_operations` | `قيد التنفيذ` / `In Progress` | Qualified open `crm.lead` (`stage_id!=False` & `10 < probability < 100`) + `project.task` (`01_in_progress`, `02_changes_requested`, `03_approved`) + `sale.order` (`sent`) + `purchase.order` (`sent`) + `stock.picking` (`assigned`). | Excludes won, draft/waiting, and cancelled records. |
| `pending_operations` | `بانتظار الإجراء` / `Pending` | Early/unstaged `crm.lead` (`stage_id=False` or `probability<=10` or `probability=False`) + `project.task` (`04_waiting_normal`) + `sale.order` (`draft`) + `purchase.order` (`draft`, `to approve`) + `stock.picking` (`draft`, `waiting`, `confirmed`). | SQL NULL-safe on `stage_id` and `probability`. |
| `delayed_operations` | `العمليات المتأخرة` / `Delayed Operations` | Open records past `date_deadline` (`crm.lead`, `project.task`), `validity_date` (`sale.order`), `date_order < today_start` or `date_planned < now` (`purchase.order`), or `date_deadline`/`scheduled_date < now` (`stock.picking`). | Returns `not_reliable` (`None`) if open records exist with `0` deadlines set. |
| `completion_rate` | `معدل الإنجاز` / `Completion Rate` | `round((completed_ops / (total_ops - cancelled_ops)) * 100.0, 1)`. | Returns `not_reliable` (`None`) when filtering by a single status or when all records are cancelled. |

---

## 3. Commercial, Inventory & Project Sector Highlights (`payload['domain_highlights']`)

| Sector Key | Verified Odoo 20.0 Models | Verified Metrics & Currency Handling |
|---|---|---|
| `sales` | `sale.order` | Confirmed order total (`state='sale'`) grouped by `currency_id` via `_read_group` and converted to `env.company.currency_id` via `currency._convert`; confirmed order count; open quotation count & value (`draft`, `sent`). |
| `purchases` | `purchase.order` | Confirmed purchase spend (`state='purchase'`) grouped by `currency_id` and converted to `env.company.currency_id`; confirmed PO count; open RFQ count (`draft`, `sent`); awaiting-approval count (`to approve`). |
| `inventory` | `stock.picking`, `stock.move`, `product.product`, `stock.quant` | Total transfer orders, done vs ready (`assigned`) transfers; `stock.move` completed (`done`) vs open movements (compatible with Odoo 20.0 schema where `stock.move.name` was removed); storable products (`is_storable=True`) in-stock (`stock.quant` net internal `location_id.usage='internal'` `quantity > 0`) vs out-of-stock. |
| `crm` | `crm.lead`, `crm.stage` | Expected open pipeline revenue (`expected_revenue` grouped by `company_currency` converted to `env.company.currency_id`), open pipeline count, won opportunity count. |
| `projects` | `project.project`, `project.task` | Active projects count, total tasks, tasks done (`1_done`) vs open, overdue open tasks (`date_deadline < now`). |

---

## 4. Scope, charts, and supporting data

The headline total can include cancelled records. The completion-rate denominator excludes them. Delays are a subset of open operations and can overlap with pending or in-progress records. Source, date, and workflow filters apply according to the metric's data domain. Supporting panels have their own scopes. For example, inventory availability is derived from internal stock quants.

- **Workflow Distribution and Operational Volume:** The charts aggregate the readable operational models by lifecycle status, with a stage breakdown where the model supplies one. The operational volume chart compares the available sources.
- **Alerts:** The service evaluates operational deadlines, stock queues, pending purchase approvals, and activity follow-up where corresponding models and fields are accessible.

- **Scheduled Activities (`mail.activity`):** Filtered via `_filter_accessible_company_activities` using batched per-model `search` on `(res_model, res_id)` so polymorphic activities attached to another company's documents or inaccessible models never leak across company or ACL boundaries.
- **Department Performance (`hr.department` + `hr.employee` / `hr.employee.public`):** Resolves `hr.employee` when HR read ACL is held and automatically falls back to `hr.employee.public` for non-HR executive viewers. Attributes operational assignments only where `employee.user_id` maps to `employee.department_id`, reporting unattributed counts transparently.

See the [technical architecture](ARCHITECTURE.md) and [compatibility guide](COMPATIBILITY.md) for access and environment boundaries.
