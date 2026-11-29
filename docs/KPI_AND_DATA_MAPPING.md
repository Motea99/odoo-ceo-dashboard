# KPI Definitions & Data-Source Mapping Specification

## 1. Core Integrity Principle & Five-State Availability Model

`odoo_ceo_dashboard` enforces a strict **Zero Synthetic Data** rule: it never generates dummy records, random KPI numbers, fabricated percentages, artificial chart series, or misleading zero values.

Every data source, KPI card, chart panel, alert feed, activity list, and department breakdown resolves to one of **five explicit availability states**:

| State Code | UI Badge | Meaning & Trigger Condition | KPI Value Rendered |
| :--- | :--- | :--- | :--- |
| `not_installed` | **App Not Installed** | Required Odoo business module/model is not present in `self.env`. | `—` (*Not Installed*) |
| `no_records` | **No Records** | Model is installed, readable, and schema-verified, but `0` records exist in the active company/filter scope. | `—` (*No Records*) |
| `available` | **Available** | Verified real records exist, required fields are readable, and the metric is reliably calculated via Odoo ORM. | Exact ORM value |
| `missing_fields` | **Missing Fields** | Records exist (`> 0`), but one or more required fields are absent on the model or restricted by field-level `groups`. | `—` (*Missing Fields*) |
| `not_reliable` | **Not Reliable** | Model/records exist, but calculation is statistically or operationally unreliable/inapplicable (e.g., user lacks `read` ACL, open records have no deadline dates populated, all matching records are cancelled, single-status filter is active on a ratio KPI, or HR employees are not linked to operational `res.users`). | `—` (*Not Applicable*) |

---

## 2. Dynamic Data-Source Discovery Matrix (Odoo 20.0 Verified)

All queries use Odoo ORM (`search_count`, `_read_group`, `search_fetch`, `has_access`, `has_field_access`) and `odoo.fields.Domain` under the current user's security context and `self.env.companies` — **zero raw SQL** and **zero `sudo()`**.

### A. Operational Workflow Sources

| Odoo Model | Business App | Required Fields | Optional Enrichment Fields | Date Filter Field | Completed | In Progress | Pending | Cancelled | Delayed (Overdue Open Items) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `crm.lead` | CRM (`crm`) | `name`, `stage_id`, `probability`, `active`, `create_date` | `date_deadline`, `user_id`, `company_id`, `expected_revenue` | `create_date` | `stage_id.is_won = True` or `probability >= 100` | Open & `stage_id != False` & `10 < probability < 100` | Open & (`stage_id = False` or `probability <= 10`) | *(Archived lost leads excluded by `active=True`)* | Open & `date_deadline < today` |
| `project.task` | Project (`project`) | `name`, `state`, `create_date` | `stage_id`, `date_deadline`, `user_ids`, `company_id` | `create_date` | `state = '1_done'` | `state in ('01_in_progress', '02_changes_requested', '03_approved')` | `state = '04_waiting_normal'` | `state = '1_canceled'` | Open & `date_deadline < now` |
| `sale.order` | Sales (`sale`) | `name`, `state`, `date_order` | `validity_date`, `commitment_date`, `user_id`, `company_id`, `amount_total` | `date_order` | `state = 'sale'` *(Note: Odoo 20.0 replaced `'done'` with `locked` on `'sale'`)* | `state = 'sent'` | `state = 'draft'` | `state = 'cancel'` | Open (`draft`/`sent`) & `validity_date < today` |
| `purchase.order` | Purchase (`purchase`) | `name`, `state`, `date_order` | `date_planned`, `date_approve`, `user_id`, `company_id`, `amount_total` | `date_order` | `state = 'purchase'` *(Odoo 20.0 confirmed PO state)* | `state = 'sent'` | `state in ('draft', 'to approve')` | `state = 'cancel'` | Open (`draft`/`sent`/`to approve`) & (`date_order < now` or `date_planned < now`) |
| `stock.picking` | Inventory (`stock`) | `name`, `state`, `create_date` | `scheduled_date`, `date_deadline`, `date_done`, `user_id`, `company_id` | `scheduled_date` *(fallback `create_date`)* | `state = 'done'` | `state = 'assigned'` | `state in ('draft', 'waiting', 'confirmed')` | `state = 'cancel'` | Open & (`date_deadline < now` or `scheduled_date < now`) |

### B. Supporting Workforce & Activity Sources

| Odoo Model | Business App | Security / Fallback Handling | Dashboard Role |
| :--- | :--- | :--- | :--- |
| `hr.employee` | Employees (`hr`) | Checks `hr.employee.has_access('read')`; automatically falls back to `hr.employee.public` for non-HR internal users without `sudo()`. | Maps operational `user_id` / `user_ids` to `department_id` and counts active department headcount. |
| `hr.department` | Employees (`hr`) | Readable by `base.group_user` (`ir.access` multi-company scoped). | Supplies verified department entities for Department Operational Performance. |
| `mail.activity` | Discuss / Mail (`mail`) | Respects Odoo 20.0 `mail.activity` record access rules (`user_id = user.id` or `res_access_read = True`). | Powers Recent Operational Activities (scheduled & archived done items) and Overdue Activity Alerts. |

---

## 3. Executive KPI Formulas

Let $\mathcal{S}$ be the set of operational workflow sources currently in state `available` for the selected company, date window, status, and module filter. If $\mathcal{S} = \emptyset$, all six KPIs inherit the aggregate unavailable state (`not_installed`, `no_records`, `missing_fields`, or `not_reliable`) with `value = None`.

1. **Total Operations (`total_operations`)**
   $$\text{Total Operations} = \sum_{s \in \mathcal{S}} \text{total}_s$$
   Includes all accessible operational records matching the active scope (`completed + in_progress + pending + cancelled`).

2. **Completed Operations (`completed_operations`)**
   $$\text{Completed Operations} = \sum_{s \in \mathcal{S}} \text{completed}_s$$

3. **In Progress (`in_progress_operations`)**
   $$\text{In Progress} = \sum_{s \in \mathcal{S}} \text{in\_progress}_s$$

4. **Pending (`pending_operations`)**
   $$\text{Pending} = \sum_{s \in \mathcal{S}} \text{pending}_s$$

5. **Delayed Operations (`delayed_operations`)**
   - If no active source exposes a readable deadline field -> `missing_fields` (`value = None`).
   - If open operations exist ($\text{open} > 0$) and **zero** open operations have a deadline date populated ($\text{scheduled\_open} = 0$) -> `not_reliable` (`value = None`), preventing a false `"0 Delayed"` signal when deadlines are unconfigured.
   - Otherwise -> `available`:
     $$\text{Delayed Operations} = \sum_{s \in \mathcal{S}} \text{delayed}_s$$

6. **Completion Rate (`completion_rate`)**
   - Let $\text{Evaluable} = \sum_{s \in \mathcal{S}} (\text{total}_s - \text{cancelled}_s)$.
   - If a single-status filter is active (`status != 'all'`) or $\text{Evaluable} = 0$ (all matching records are cancelled) -> `not_reliable` (`value = None`).
   - Otherwise -> `available`:
     $$\text{Completion Rate (\%)} = \operatorname{round}\!\left(\frac{\text{Completed Operations}}{\text{Evaluable}} \times 100,\; 1\right)$$

---

## 4. Conditional Sections

- **Workflow & Stage Distribution Chart / Domain Volume Chart:** Rendered via Odoo 20.0 `useChart` (`Chart.js`) **only** when `state == 'available'`. Suppressed with an explicit diagnostic panel otherwise.
- **Pending & Overdue Alerts:** Evaluates overdue `mail.activity` items, delayed open operational records per module, `purchase.order` records in `'to approve'`, `project.task` records in `'02_changes_requested'`, and `stock.picking` transfers waiting on availability (`'waiting'`, `'confirmed'`).
- **Department Operational Performance:** Displayed **only** when `hr.department`, `hr.employee` (or `hr.employee.public`), and at least one operational model are installed, populated, and at least one operational record's assignee (`user_id` / `user_ids`) maps to an employee with a populated `department_id`. Unassigned/unmapped operations are disclosed explicitly rather than fabricated or hidden.
