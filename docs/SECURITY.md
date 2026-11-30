# Security and access control

## 1. Explicit Authorization Model (No Broad Internal-User Grant)

Access to the **شركة النافذة للتقنية / Al-Nafitha Technology** CEO Monitoring Dashboard is governed by dedicated groups under `odoo_ceo_dashboard.res_groups_privilege_ceo_dashboard`:

1. **`odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer` (*Dashboard Viewer*)**
   - Implies `base.group_user` (requires an internal user account).
   - **Never** implied by `base.group_user` (`[(3, ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer'))]` is enforced in `security/odoo_ceo_dashboard_security.xml`, `_post_init_ceo_dashboard`, and `migrations/20.0.2.0.0/post-migrate.py`).
   - Ordinary internal employees, portal users, and public users have **zero** access by default.
2. **`odoo_ceo_dashboard.odoo_ceo_dashboard_group_executive` (*Executive*)**
   - Implies `odoo_ceo_dashboard_group_viewer`.
   - Pre-assigned only to `base.user_root` and `base.user_admin`.

---

## 2. Defense-in-Depth Enforcement Layers

Because `ir.actions.client` in Odoo 20.0 does not carry a `group_ids` column on the action record itself, authorization is enforced across four independent layers:

1. **Menu Visibility (`ir.ui.menu`):** Both `ceo_dashboard_menu_root` and `ceo_dashboard_menu_overview` restrict `groups="odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer"`.
2. **Frontend Client Action Guard (`ceo_dashboard.js`):** Checks `user.hasGroup("odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer")` before issuing telemetry RPCs and renders a dedicated `صلاحية وصول مقيدة / Restricted Access` screen with zero leaked KPI cards if an unauthorized internal user navigates directly to `/odoo/ceo-dashboard`.
3. **Backend RPC Guard (`ceo_dashboard_service.py`):** `get_dashboard_payload` verifies `self.env.user._is_internal() and self.env.user.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')` and raises `odoo.exceptions.AccessError` on any direct ORM or HTTP JSON-RPC call (`/web/dataset/call_kw/ceo.dashboard.service/get_dashboard_payload`) by an unauthorized user.
4. **Pure User-Context ORM Execution (Zero `sudo()`, Zero Raw SQL):**
   - `ceo_dashboard_service.py` contains **zero** `.sudo()` calls and **zero** `env.cr.execute()` raw SQL queries.
   - Model ACLs are verified via `model.has_access('read')`; field-level group restrictions are verified via `model.has_field_access(field, 'read')`.
   - Standard Odoo `ir.rule` record rules execute automatically on every `search_count`, `search_fetch`, and `_read_group` call.
   - Multi-company context is validated via `self.env.companies` and `self.env.company` (raising `AccessError` if an unauthorized `allowed_company_ids` ID is supplied), plus explicit company domains and polymorphic target-record company filtering on `mail.activity`.

---

## 3. Verified Security Personas (`TESTED` in `test_ceo_dashboard.py` & Live Browser)

| Persona | Test Coverage | Result |
|---|---|---|
| **1. Authorized CEO / Executive User** | `test_01`, `test_04`, `TestCeoDashboardHttp`, Live Chromium (`admin`) | `TESTED` / `VERIFIED` — Full authorized payload returned within allowed company scope. |
| **2. Ordinary Internal User (No Dashboard Access)** | `test_04`, `TestCeoDashboardHttp` (`http_ordinary_internal`), Live Chromium (`demo` user -> `06_unauthorized_internal_user_denied.png`) | `TESTED` / `VERIFIED` — `has_group == False`; ORM & HTTP JSON-RPC raise `AccessError`; direct `/odoo/ceo-dashboard` shows Restricted Access with `0` KPI cards. |
| **3. Restricted-Company User** | `test_05_security_multi_company_isolation_and_forged_context_blocked` | `TESTED` / `VERIFIED` — Sees only `Company Alpha` records; `Company Beta` polymorphic `mail.activity` excluded; forged `allowed_company_ids=[company_beta.id]` raises `AccessError`. |
| **4. User with Restricted App Access** | `test_06_security_restricted_app_permissions_respected` | `TESTED` / `VERIFIED` — Inaccessible models (`sale.order` without `group_sale_salesman`) report `state='not_reliable'`, `accessible=False`, `total_records=None`; `hr.employee` safely falls back to `hr.employee.public`. |

## Access review and public demo boundary

In staging, verify direct role assignments, allowed companies, app read permissions, and record rules with the actual executive and a separate ordinary internal test user. Test the denied user by menu and direct dashboard navigation. Confirm that disabled or out-of-scope sources appear with the appropriate readiness state. Dashboard roles do not confer general read access to business records.

The anonymous demo has a separate service identity, sanitized payload, allowed routes and assets, a read-only transaction, and an activation window. Arena tests cover those controls. See the [verification report](TEST_REPORT.md) for the narrower set checked against the live Codespaces endpoint. **Never install the public-demo companion on a real company database.** [Demo operator runbook](../demo/README.md)
