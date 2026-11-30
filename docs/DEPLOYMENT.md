# Production Deployment & Governance Checklist

## 1. Pre-Deployment Checklist

- [x] Verify target server runs **Odoo Community 20.0**, **Python 3.12+**, and **PostgreSQL 16+**.
- [x] Confirm production `odoo.conf` initializes/operates with `--without-demo` (or `without_demo = all`) so demonstration records are never loaded into production.
- [x] Deploy `odoo_ceo_dashboard` (`20.0.2.0.0`) from `packages/odoo_ceo_dashboard.zip` or a tagged release commit after reviewing branch `arena/b6ab6e00-odoo-ceo-dashboard`.
- [x] Run `python odoo-bin -c /etc/odoo/odoo.conf -d <PROD_DB> -i odoo_ceo_dashboard --without-demo --stop-after-init` (or `-u odoo_ceo_dashboard` when upgrading).

---

## 2. Post-Deployment Security & User Provisioning

1. **Verify Group Isolation:**
   - Confirm in **Settings -> Users & Companies -> Groups** that `Internal User` (`base.group_user`) does **not** imply `Al-Nafitha Executive Dashboard / Dashboard Viewer`.
2. **Assign Authorized Leadership Accounts Only:**
   - Grant **Executive** or **Dashboard Viewer** strictly to the CEO and explicitly approved leadership personnel.
   - Confirm each authorized viewer has the appropriate **Allowed Companies** and underlying module read groups (`Sales / User: All Documents`, `Purchase / User`, `Inventory / User`, `Project / User`, `CRM`, `Employees`) matching their governance scope.
3. **Verify Banner Absence on Production:**
   - Open `/odoo/ceo-dashboard` on the production database and confirm that **no** Demonstration / Training Data warning banner appears (confirming zero `demo=True` modules in production).

---

## 3. Known Architectural Scope & Remaining Limitations

- **Accounting / General Ledger P&L Not Assumed:** Odoo Community 20.0 does not bundle Enterprise Accounting reports (`account_reports`). Commercial revenue and procurement spend totals in `domain_highlights` are derived strictly from confirmed `sale.order` (`state='sale'`) and `purchase.order` (`state='purchase'`) documents converted to the active company currency rather than unverified journal approximations.
- **Department Attribution Requires Linked `user_id` + `department_id`:** Operational records assigned to users without an HR employee record linked to an HR department are transparently reported under `unattributed_operations` rather than guessed.
