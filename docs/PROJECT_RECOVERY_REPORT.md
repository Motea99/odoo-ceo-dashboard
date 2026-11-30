# Exact Project State Recovery & Continuation Audit

## 1. Repository, Branch & Workspace Recovery (`VERIFIED`)

| Item | Verified Value | Status |
|---|---|---|
| Repository | `Motea99/odoo-ceo-dashboard` | `VERIFIED` |
| Local Checkout Path | `/home/user/odoo-ceo-dashboard` | `VERIFIED` |
| Protected Default Branch | `main` at `07baa6f29f5bc359069caef91573f054ec44e708` (untouched) | `VERIFIED` |
| Active Development Branch | `arena/b6ab6e00-odoo-ceo-dashboard` (recovered at `cffb398a4afb493d3c99ac7022fc659e72cd0147`) | `VERIFIED` |
| Pre-Modification Backup | `/tmp/backups/arena_cffb398_backup.tar.gz` (SHA-256 verified outside git repo) | `VERIFIED` |
| Uncommitted / Stashed / Worktree Changes at Recovery | `0` uncommitted files, `0` stashes, `1` worktree | `VERIFIED` |
| Open Pull Requests / Issues | `0` open PRs, `0` issues on GitHub remote | `VERIFIED` |

### Note on External Codespaces Session Artifacts
An intermediate ChatGPT Work review ran inside a separate GitHub Codespaces container (`/workspaces/odoo-ceo-dashboard`) and was never pushed to `origin`. Consequently, files created exclusively inside that external Codespaces container (such as a local `addons/odoo_ceo_dashboard/` copy or its local PostgreSQL instance) are `NOT ACCESSIBLE FROM ARENA SANDBOX`. Instead of guessing or overwriting prior work, we audited every finding reported from that session directly against live **Odoo Community 20.0** (`abf4e22f05`), **Python 3.12.8**, **PostgreSQL 16.16**, and **Headless Chromium** inside an isolated runtime (`/tmp/odoo-runtime`) outside the Git repository.

---

## 2. Root-Cause Findings Verified Before Editing

### A. Owl 3 Compatibility Findings (`VERIFIED` -> `IMPLEMENTED` -> `TESTED`)
1. **Cross-Revision `props()` vs `useProps()` API Shift:** Odoo 20.0 commit `a3e934d6` (2026-10-23) renamed `owl.props()` to `owl.useProps()` in `@odoo/owl` (`3.0.0-beta.1`), while `owl3_compatibility_layer.js` throws if Owl 2 `static props` / `static defaultProps` / `useState` / `useRef` are used. Resolved via `const defineProps = owl.useProps || owl.props`.
2. **Removed `@web/webclient/actions/action_service` & `dev`-Mode `actionId: false` Prop Validation:** Odoo 20.0 commit `1067f1f3` replaced `action_service.js` with `action_plugin.js`, and programmatic action calls pass `actionId: false`. Resolved with an inline Owl 3 `CEO_ACTION_PROPS` schema (`actionId: t.or([t.number(), t.boolean()]).optional()`, `updateActionState: t.function().optional()`) and `static path = "ceo-dashboard"`.
3. **Self-Contained Owl 3 Chart Lifecycle:** Replaced internal `@web/core/utils/chart_hook` dependency with `CeoChartCanvas` using `signal.ref()`, `loadBundle("web.chartjs_lib")`, single-argument Owl 3 `useEffect(fn)`, and `untrack()` so Chart.js instances re-render cleanly on filter, refresh, and RTL/LTR transitions.
4. **Owl 3 QWeb `dev`-Mode Strictness (`?debug=assets`):** Replaced all deprecated `t-esc` directives with `t-out`, replaced bare template JS globals (`Boolean(...)`, `Math.min(...)`) with `!!(...)` and `this.clampPercent(...)`, added `t-att-value` on `<select>` elements so `Reset` synchronizes live DOM `.value`, and ensured headings inherit bundled `Tajawal` Arabic typography over Odoo's `$headings-font-family`.

### B. Security Over-Granting Finding (`VERIFIED` -> `IMPLEMENTED` -> `TESTED`)
- **Defect at `cffb398`:** `odoo_ceo_dashboard/security/odoo_ceo_dashboard_security.xml` appended `odoo_ceo_dashboard_group_viewer` into `base.group_user.implied_ids`, automatically granting dashboard access to every internal user (and causing `test_04`'s conditional `if not restricted_internal.has_group(...)` check to skip `AccessError` verification).
- **Resolution (`20.0.2.0.0`):** Reversed direction so `odoo_ceo_dashboard_group_viewer` implies `base.group_user` (requiring an internal user without auto-granting to `base.group_user`), explicitly unlinked `odoo_ceo_dashboard_group_viewer` from `base.group_user.implied_ids` in XML, `_post_init_ceo_dashboard`, and `migrations/20.0.2.0.0/post-migrate.py`, placed both `Dashboard Viewer` and `Executive` under `res_groups_privilege_ceo_dashboard`, and enforced multi-company/record-rule scoping on polymorphic `mail.activity` records.

### C. Service & Database Separation Findings (`VERIFIED` -> `IMPLEMENTED` -> `TESTED`)
- Fixed SQL three-valued `NULL` handling on `crm.lead` (`stage_id` / `probability`) so `completed + in_progress + pending == total` holds strictly.
- Fixed `purchase.order` overdue comparison against `today_start_str` (`00:00:00`) so newly created RFQs today are not prematurely flagged overdue.
- Added multi-currency-aware `domain_highlights` across Sales (`sale.order`), Purchases (`purchase.order`), Inventory Transfers + Stock Movements + Product Availability (`stock.picking`, `stock.move`, `product.product`, `stock.quant`), CRM (`crm.lead`), and Projects (`project.project`, `project.task`).
- Added automatic non-`sudo()` demonstration/training database detection (`ir.module.module` `demo=True` + `base.user_demo` XMLID + DB name check) displaying an unmistakable warning banner on `ceo_synthetic_showcase` while keeping `ceo_dashboard_demo` completely clean.
