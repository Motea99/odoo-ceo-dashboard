# DEPLOY-018 — targeted showcase coverage and icon fixes

- **Branch:** `arena/b6ab6e00-odoo-ceo-dashboard`
- **Code commit:** `7012ca4f782169206205d3973d0da344c201b295`
- **Previous release:** `91471fd8a5db399491c5bb44c75ba8c7709356d0`
- **Target status:** not upgraded or independently inspected by Arena.

## Findings and root-cause boundary

The operator-reported target API showed 8 sources, 4 available and 4 `not_reliable`, with five operational models installed but only one supplying records. In the protected dashboard service, source resolution returns `not_reliable` when its model-level `has_access('read')` check fails, before the company/date record aggregation. That narrows the target symptom to the effective read-access state of the target's dedicated service identity; it does **not** reveal which target ACL, group, rule, registry, or module-installation state caused it.

Arena could not inspect the Codespace database or runtime, so the target root cause remains unconfirmed. A separate Arena-local shell check (not target evidence) found the dedicated service user limited to the dashboard viewer/read-only groups and one company; the five operational models had read access, required fields were readable, and create/write/unlink remained denied. `hr.employee` itself was not readable, while the intended `hr.employee.public` fallback was. PostgreSQL reported a read-only transaction. The local payload had 8/8 sources and all five operational sectors. That local database also reported companion module metadata `20.0.1.0.0` while the then-checked-out addon manifest was `20.0.2.0.0`; this is a local version mismatch only and does not establish the target's installed module version.

The companion addon is now version `20.0.2.0.1`. The safe operator procedure in [`../README.md`](../README.md) performs an in-place `-u odoo_ceo_dashboard_public_demo`, which re-runs the existing secure service-user and explicit read-only ACL reconciliation. A regression test deletes the four operational read ACL rows inside a rollback-only savepoint, invokes that same initializer, and verifies read access returns while all write operations remain denied. This demonstrates the intended repair path if stale/missing ACL state is the target cause; it is not proof that the target has been corrected.

## Icon and public-footer findings

The dashboard uses `.oi` elements with Material Symbols names such as `shopping_cart`, `warning`, and `inventory_2`. The old public bundle included the Odoo UI font-face CSS, but not the Material Symbols Outlined font stylesheet or Odoo's `.oi` base/pseudo-element rules. Its compiled CSS therefore lacked both the Material Symbols face and `.oi:before` rendering. The Nginx policy already permits the **compiled** `web.material_symbols_outlined` WOFF2 asset, serves it as `font/woff2`, and denies the raw Material Symbols source path. The existing `font-src 'self'` CSP is sufficient. The patch includes only the outlined icon bundle, its RTL mapping, and Odoo's icon rules; Nginx's narrow allowlist and CSP are unchanged.

The public mount now removes the year from the public copy of the dashboard template before rendering, with a public-only CSS fallback. The protected original dashboard template still contains `@2027`, and the original addon and ZIP were not modified.

## Changes

- `demo/odoo_ceo_dashboard_public_demo/__manifest__.py`: bump companion version; load the compiled Material Symbols Outlined font plus `.oi` rules and RTL mapping.
- `demo/odoo_ceo_dashboard_public_demo/static/src/public_mount.js` and `public_demo.scss`: render the requested public credit text only, without changing the protected addon.
- `demo/odoo_ceo_dashboard_public_demo/tests/test_public_demo.py`: verify operational ACL/field/company constraints, all eight seeded sources and five highlights, KPI reconciliation, charts/filters, sanitized synthetic payloads, missing-ACL reconciliation, CSP, compiled icon CSS/font, and public footer behavior.
- `demo/README.md`: exact existing-Codespace upgrade and code rollback commands. No provisioning, activation, port, URL, or forwarding command is included.

## Arena verification

| Check | Result |
|---|---|
| Focused Odoo update/test run on the separate Arena `ceo_synthetic_showcase` test database | PASS; `0 failed, 0 error(s)` across 8 post-tests. The added ACL-reconciliation, full-coverage/KPI/filter, and anonymous HTTP/asset tests ran. The deliberate raw-SQL update was rejected by PostgreSQL read-only mode as expected. |
| Synthetic fixture verifier | PASS: all eight sources had records. Counts: CRM 39, Projects 80, Sales 26, Purchase 17, Inventory 84, Employees 22, Departments 6, Activities 38. All five highlights were available. |
| Activation/expiry preservation in the isolated test database | PASS: after tests, the database remained disabled with TTL 10 and no deployment/expiry timestamps. This is not the target activation state. |
| Public CSS/JS and icon font over Odoo HTTP | PASS: dedicated bundle returned successfully; CSS contained Material Symbols and `.oi` rules; compiled WOFF2 returned HTTP 200 with `font/woff2`. |
| Existing local Arena Nginx policy | PASS: `nginx -t`; compiled icon WOFF2 path returned 200; raw Material Symbols source path returned 404; `/web/login`, `/web/database/selector`, `/odoo`, `/jsonrpc`, and `/admin` returned 404; POST returned 405; `?db=postgres` returned 403. CSP remained self-only for fonts and connections. |
| Python/JavaScript syntax, manifest parse, `git diff --check` | PASS. |
| Protected addon and ZIP | PASS: `odoo_ceo_dashboard/` unchanged; `packages/odoo_ceo_dashboard.zip` SHA-256 remains `c3f9b513333aa7754cf77486f0edb04acb67351d3665309726dfc656f95a7a24`. |

No browser executable was available in Arena, so no real-browser console run was performed. Target browser checks, target API recheck, target ACL/module-state inspection, and target deployment remain **NOT VERIFIED**. No target database, filestore, generated credentials, activation window, public URL, port visibility, or unrelated service was changed by Arena.

## Remote status

The code commit was pushed to `origin/arena/b6ab6e00-odoo-ceo-dashboard`; `git ls-remote` matched `7012ca4f782169206205d3973d0da344c201b295` at verification time. The documented operator update has not been run against the target.