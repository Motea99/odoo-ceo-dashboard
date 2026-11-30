# DEPLOY-003 — Final Release Readiness Verification

**Final release decision: BLOCKED.** The local production-mode functional, UI, read-only, privacy, and Nginx security checks passed. A target Codespace was not exercised, the Nginx config still has sandbox-specific filesystem paths, and the sandbox UTC date differs from the Arena task date. Those are release-readiness blockers, not failures in the executed demo checks. No commit, push, external deployment, public-port visibility change, or Odoo port exposure occurred. The approved addon/ZIP baseline and stored expiry value were preserved.

## A. DEPLOY-002 — baseline and full verification evidence

### Scope and isolation

- Separate Odoo 20 companion addon: `demo/odoo_ceo_dashboard_public_demo/` (`20.0.1.0.0`), exposing `/ceo-demo` and `/ceo-demo/api/payload`.
- Default-deny proxy policy: `demo/nginx/ceo_public_demo.conf`.
- Original addon `odoo_ceo_dashboard` (`20.0.2.0.0`) and its approved ZIP were not rebuilt or edited. The Bootstrap helper inclusion is in the companion manifest only.
- Installation and each request are pinned to `ceo_synthetic_showcase`; non-showcase installation aborted with exit code `255`. `base.public_user` receives no dashboard/service groups. Payload queries use `__ceo_public_demo_readonly__`, with NULL password, `is_system=False`, read-only ACLs, and PostgreSQL read-only enforcement.
- Only explicit public fields are serialized; internal action/target descriptors are nulled, record IDs are replaced by synthetic labels, the company is relabelled as synthetic, and the public page/API use `no-store`.

### DEPLOY-002 Odoo test suites

The Odoo upgrade/test run recorded **0 failures and 0 errors**. Runner stats: `odoo_ceo_dashboard` — 15 checks, 3.38 seconds, 2,437 queries; `odoo_ceo_dashboard_public_demo` — 9 checks, 0.66 seconds, 572 queries. The final runner line reported `0 failed, 0 error(s) of 16 tests`, with 3,365 combined queries. Coverage included group separation, least-privilege ACLs, ORM create/write/unlink denial, PostgreSQL `transaction_read_only=on`, blocked raw SQL UPDATE, filter/payload sanitization, and expiry/disable behavior. This distinction between runner module stats and the final post-install method count is preserved as reported in the DEPLOY-002 evidence.

### DEPLOY-002 live HTTP functionality — 10/10 PASS

| ID | Test | Actual result |
|---|---|---|
| F01 | Anonymous public page | `200`, 1,121 bytes; mount root and demo bundle reference present. |
| F02 | Arabic page language | `200`, `data-initial-lang="ar"`. |
| F03 | English page language | `200`, `data-initial-lang="en"`. |
| F04 | Arabic telemetry payload | `200`, RTL, six KPIs, synthetic-demo marker. |
| F05 | English telemetry payload | `200`, LTR, synthetic company label. |
| F06 | Allowed filter combination | `200`; `7d`, `delayed`, `crm.lead`; resolved dates `2026-11-24` to `2026-11-30`. |
| F07 | Custom date range | `200`; `2026-11-01` through `2026-11-29`. |
| F08 | GET/HEAD monitoring | Page and API HEAD both `200`, empty response bodies. |
| F09 | Allowlisted assets | CSS `302,375` bytes, JS `578,253` bytes, Tajawal WOFF2 `8,944` bytes; all `200`, no Sass error fallback. |
| F10 | Root convenience redirect | `302` to `/ceo-demo`. |

### DEPLOY-002 live HTTP security — 12/12 PASS

| ID | Test | Actual result |
|---|---|---|
| S01 | Stateless responses | No `Set-Cookie` on page or API. |
| S02 | Cache/security headers | `no-store, no-cache, must-revalidate, max-age=0`, Pragma, Referrer-Policy, X-Robots-Tag, `nosniff`, `DENY`, Permissions-Policy, and CSP verified. |
| S03 | Database selectors | `db=postgres`, `db=ceo_synthetic_showcase`, `db=ceo_clean_isolation_check`, and case-variant `Db=postgres` all `403`. |
| S04 | Non-read methods | POST, PUT, DELETE, PATCH all `405`. |
| S05 | Admin/RPC routes | `/web/login`, database selector, back office, JSON-RPC, XML-RPC, websocket, and `/admin` all `404`. |
| S06 | Non-demo assets | Backend/website bundles, arbitrary font path, and Odoo source path all `404`. |
| S07 | Forged/unknown query keys | `hacker`, `allowed_company_ids`, `uid`, `context` all `400`. |
| S08 | Invalid/duplicate/bounds filters | Duplicate/unsupported language, unsupported range/status/source, invalid custom date, and invalid page language all `400`. |
| S09 | Length limits | Query over 256 bytes and filter over 64 characters both `400`. |
| S10 | Recursive output sanitization | No forbidden domain/action/record keys, raw IDs, or navigable actions; issues `[]`. |
| S11 | Clean-database isolation | On `ceo_clean_isolation_check`, page and cross-DB selection returned `404`; 16 standard core modules only, neither dashboard addon installed. |
| S12 | No anonymous mutations | CRM 44, project tasks 93, sales 26, purchases 17, stock pickings 84, activities 50, partners 66, companies, and TTL/config snapshot unchanged. |

The complete source evidence is `demo/verification/DEPLOY-002-VERIFICATION.md` and `demo/verification/http_test_results.json`.

### DEPLOY-002 clean DB, browser, and assets

- `ceo_clean_isolation_check` was created from `base` with demo data disabled; `/ceo-demo` and attempted switch to the showcase DB returned `404`. Nginx database selectors returned `403`.
- Earlier DEPLOY-002 browser runs used `--dev=replica`. Arabic/RTL desktop (`1440×1080`), English/LTR desktop (`1440×1080`), and Arabic/RTL mobile (`390×844`) rendered two charts and the demo notice; Tajawal loaded; no horizontal overflow, failed requests, console/page errors, or cookies.
- Nginx syntax passed. The Sass `alpha(rgba(var(--bs-body-bg), 0.9))` fallback was fixed by adding `web._assets_frontend_helpers` to the companion manifest only; the compiled public CSS, responsive layout, and font rules then loaded correctly.

## B. DEPLOY-003 — production-compatible Odoo and read-only enforcement

A separate Odoo 20.0 process ran with **no `--dev=replica`** and a production `db_replica_host` configuration. Its command was:

```sh
/tmp/odoo-runtime/venv/bin/python /tmp/odoo-runtime/odoo/odoo-bin \
  --addons-path=/tmp/odoo-runtime/odoo/addons,/home/user/odoo-ceo-dashboard,/home/user/odoo-ceo-dashboard/demo \
  --data-dir=/tmp/odoo-runtime/filestore \
  --db_host=127.0.0.1 --db_port=5432 --db_user=odoo \
  --db_replica_host=127.0.0.1 --db_replica_port=5432 \
  -d ceo_synthetic_showcase --db-filter='^ceo_synthetic_showcase$' \
  --no-database-list --http-interface=127.0.0.1 --http-port=8069 \
  --gevent-port=8072 --proxy-mode --without-demo=False
```

The local verification mapped the configured replica endpoint to the same loopback PostgreSQL service, without changing database permissions. Odoo startup/registry load succeeded; `/ceo-demo` and the API returned `200`; production-mode request logs showed the `ro` cursor marker. The read-only HTTP routes therefore used Odoo's production replica/read-only cursor behavior rather than the development-only flag.

A separate production-shell probe, with neither `--dev=replica` nor `db_replica_host`, verified the service's non-replica fallback. PostgreSQL `SHOW transaction_read_only` returned `on`; ORM create/write/unlink each raised `AccessError`; raw SQL `UPDATE res_company ...` raised `psycopg2.errors.ReadOnlySqlTransaction`. The probe did not alter the database. Mechanism: the service uses `SET LOCAL transaction_read_only=on` if the current transaction is clean, or a dedicated `registry.cursor(readonly=True)` if it is already dirty; ORM guards and read ACLs add separate enforcement.

A read-only service-user ACL check also confirmed `mail.activity` readable, `hr.employee` denied, and `hr.employee.public` readable. This prevents the HR employee records backing generated HR activities from being read as private employee rows by the public service identity.

## C. DEPLOY-003 — production UI, assets, and browser interactions

Machine-readable results: `demo/verification/DEPLOY-003-browser-results.json`.

- Arabic desktop: HTTP `200`, RTL, 2 charts, Tajawal loaded, demo warning visible, `1440px` document width equals viewport.
- English desktop: HTTP `200`, LTR, 2 charts, Tajawal loaded, demo warning visible, `1440px` document width equals viewport.
- Arabic mobile: HTTP `200`, RTL, 2 charts, Tajawal loaded, demo warning visible, `390px` document width equals viewport.
- All three: zero cookies, failed requests, console errors, or page errors.
- Interactive Arabic→English→Arabic changes each issued successful API calls and rendered the expected language; selecting `7d` changed the date filter and returned API `200`.
- Screenshots: `demo/verification/screenshots/01_public_demo_arabic_desktop.png`, `02_public_demo_english_desktop.png`, and `03_public_demo_arabic_mobile_390.png`.

## D. DEPLOY-003 — production security results (10/10 PASS)

All ten machine-readable groups are in `demo/verification/DEPLOY-003-security-results.json`; same-browser expiry evidence is in `demo/verification/DEPLOY-003-cache-results.json`.

| # | Check | Actual result |
|---|---|---|
| 1 | Configurable TTL | `enabled=1`, `ttl_days=10`, stored deployment `2026-11-30 10:23:12 UTC`, stored expiry `2026-12-10 10:23:12 UTC`; exact duration 10 days. The stored expiration was restored exactly after forced-expiry tests. |
| 2 | Recursive output allowlist | All 26 expected schema nodes checked; no unexpected fields; company label synthetic; `is_demo_showcase=true`, `is_system=false`, actions disabled. |
| 3 | Public-payload privacy | Email patterns `0`, token patterns `0`, sensitive keys `[]`, `Set-Cookie=null`. |
| 4 | Company fixture identity | Three company rows matched standard Odoo 20 stock/l10n_us demo fixtures: `stock_demo.xml` and `l10n_us/demo/demo_company.xml`. Public API company identity is synthetic. Operational row totals are in section E. |
| 5 | Cache/security headers | Page `200`; `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`; no cookie; required Pragma, Referrer-Policy, X-Robots-Tag, X-Content-Type-Options, X-Frame-Options, Permissions-Policy, and CSP checked. |
| 6 | Unauthorized/invalid filters | Forged company scope, `source=res.users`, invalid status, duplicate language, and invalid custom date each `400`. |
| 7 | Nginx restrictions | Alternative/other database selectors `403`; login, DB manager, back office, JSON-RPC, XML-RPC, websocket, and backend assets `404`. |
| 8 | Expiration/cache behavior | Warmed exact page and API URLs `200`; after forcing expiry, both same URLs `410` with `no-store`, API error `demo_expired`; restored expiry made both `200` again. |
| 9 | API rate limiting | A 24-request burst produced 9×`200`, 15×`429`; configured `5 r/s`, burst `8`, `nodelay`. |
| 10 | Anonymous data immutability | Operational rows, company rows, and TTL were unchanged; the forced-expiry value was restored exactly. |

**Clock qualification:** the stored TTL arithmetic passes, but absolute time readiness is **BLOCKED** until the target clock is confirmed. Arena's authoritative task date is `2026-11-29 UTC`; `date -u` in the sandbox returned `2026-11-30T11:27:07Z`. The one-calendar-day mismatch means the deployment/expiry timestamps and “not yet expired” result are host-clock-relative. I did not modify the stored dates. See the `clock_observation` in the provenance JSON.

## E. Data provenance and real-data/privacy review — PASS for this showcase DB

The read-only provenance audit is `demo/verification/DEPLOY-003-provenance-results.json`. The showcase was initialized with Odoo 20 bundled demo data (`--without-demo=False`); no customer/production database was imported during this verification. This is a populated training/demo database, not an empty database. The source records, generated derivatives, public response, and screenshots were separately reviewed.

| Model | Rows | Odoo external-ID-backed fixture records | Provenance notes |
|---|---:|---:|---|
| `crm.lead` | 44 | 44 (`crm`) | Standard CRM demo records. |
| `project.task` | 93 | 84 (`project`) | 9 without XML IDs: 5 linked to fixture-backed sales orders; 4 Odoo onboarding/standalone tasks. |
| `sale.order` | 26 | 26 (`sale`, `sale_stock`, `sale_project`) | Standard Odoo sales/project/stock demo records. |
| `purchase.order` | 17 | 14 (`purchase`, `purchase_stock`, `project_purchase`) | 3 generated by stock orderpoint flow (`OP/` sequence); all suppliers and product variants link to fixture records. |
| `stock.picking` | 84 | 60 (`stock`, `purchase_stock`) | 24 derived pickings all resolve to fixture-backed or derived sales/purchase orders. |
| `mail.activity` | 50 | 42 (`account`, `crm`, `mail`, `project`, `purchase`, `sale`) | 8 generated HR activities: 6 contract-expiry reminders and 2 skills-document reminders. Their targets are private `hr.employee` records; service-user read access is denied. |
| `res.partner` | 66 | 65 (`base`, `account`, `hr`, `l10n_us`, `stock`) | One unlinked partner is the companion addon's read-only service user, not a customer. |
| `hr.employee` / `hr.department` | 22 / 6 | 22 / 6 (`hr`) | Standard Odoo HR demo fixtures; no employee names were found in public API responses. |
| `res.company` | 3 | 3 (`base`, `l10n_us`, `stock`) | All rows match standard Odoo demo company fixtures. |

The public response audit exercised 14 language/source/date-filter combinations; all returned `200`. Across those payloads: zero exact fixture employee-name matches, zero partner-name matches, zero email or token patterns, no sensitive field names, only the synthetic company label, and recent-activity assignees replaced with the generic demo-team label. All 35 department labels returned in the sweep matched HR fixture names. The screenshots were visually reviewed: they show aggregate KPIs, generic demo activity labels, and department aggregates, not customer/employee names or contact details. The database includes standard HR training identities internally; the finding is that no real customer/production dataset was imported or exposed through these public responses.

A scan of the proposed release set found 26 included files (23 text files and 3 screenshots): zero email-pattern matches and zero private-key/token/credential-bearing URL matches; no DB dump, `.env`, log, or secret-file names. Ignored Python bytecode caches were removed and are not part of the release file list.

## F. Git integrity, approved baseline, and exact proposed release file list

Fresh checks are summarized below; final status is only the untracked `demo/` tree, with no tracked diff.

- Branch `arena/b6ab6e00-odoo-ceo-dashboard`; HEAD `9235de0bd90eefa27dcc958f904868239fa78834`.
- `git diff --stat`, `git diff --name-only`, and `git diff -- odoo_ceo_dashboard/` are empty; `git diff --check` passes.
- `odoo_ceo_dashboard/__manifest__.py` remains `20.0.2.0.0`; approved ZIP `packages/odoo_ceo_dashboard.zip` SHA-256 is `c3f9b513333aa7754cf77486f0edb04acb67351d3665309726dfc656f95a7a24`.
- The Bootstrap helper change exists only in `demo/odoo_ceo_dashboard_public_demo/__manifest__.py`. No original addon, Odoo core checkout, or `main` branch was changed during DEPLOY-003. The Nginx path note is comments only; `nginx -t` passed after it was added.
- No commit, push, branch switch, or public-port visibility change occurred.

Exact 26-file proposed release set (`git ls-files --others --exclude-standard`):

```text
demo/README.md
demo/nginx/ceo_public_demo.conf
demo/odoo_ceo_dashboard_public_demo/__init__.py
demo/odoo_ceo_dashboard_public_demo/__manifest__.py
demo/odoo_ceo_dashboard_public_demo/controllers/__init__.py
demo/odoo_ceo_dashboard_public_demo/controllers/public_demo_controller.py
demo/odoo_ceo_dashboard_public_demo/models/__init__.py
demo/odoo_ceo_dashboard_public_demo/models/public_demo_readonly_guard.py
demo/odoo_ceo_dashboard_public_demo/models/public_demo_service.py
demo/odoo_ceo_dashboard_public_demo/security/public_demo_security.xml
demo/odoo_ceo_dashboard_public_demo/static/src/public_demo.scss
demo/odoo_ceo_dashboard_public_demo/static/src/public_mount.js
demo/odoo_ceo_dashboard_public_demo/static/src/public_shims.js
demo/odoo_ceo_dashboard_public_demo/tests/__init__.py
demo/odoo_ceo_dashboard_public_demo/tests/test_public_demo.py
demo/odoo_ceo_dashboard_public_demo/views/public_demo_templates.xml
demo/verification/DEPLOY-002-VERIFICATION.md
demo/verification/DEPLOY-003-RELEASE-READINESS.md
demo/verification/DEPLOY-003-browser-results.json
demo/verification/DEPLOY-003-cache-results.json
demo/verification/DEPLOY-003-provenance-results.json
demo/verification/DEPLOY-003-security-results.json
demo/verification/http_test_results.json
demo/verification/screenshots/01_public_demo_arabic_desktop.png
demo/verification/screenshots/02_public_demo_english_desktop.png
demo/verification/screenshots/03_public_demo_arabic_mobile_390.png
```

## G. Codespaces run/restart procedure and ports — BLOCKED for a clean Codespace

**Ports and current bind:** PostgreSQL `127.0.0.1:5432` (internal); Odoo HTTP `127.0.0.1:8069` and gevent `127.0.0.1:8072` (internal, never forward); clean-DB regression listener `127.0.0.1:8078` (test-only); Nginx `127.0.0.1:8080` (loopback only, visibility unchanged). Local smoke URL: `http://127.0.0.1:8080/ceo-demo`. Do not expose `8069`, `8072`, `8078`, or `5432`; no Codespaces port-visibility setting was changed.

The verified sandbox replay is PostgreSQL → Odoo → Nginx:

```sh
# Terminal 1: PostgreSQL (existing initialized data directory)
export PG_ROOT=/tmp/odoo-runtime/node/node_modules/@embedded-postgres/linux-x64/native
export LD_LIBRARY_PATH="$PG_ROOT/lib"
"$PG_ROOT/bin/postgres" -D /tmp/odoo-runtime/pgdata

# Terminal 2: Odoo (use the exact production-mode command in section B)
# It binds 127.0.0.1:8069, has no --dev=replica, and does not expose the database list.

# Terminal 3: Nginx, after Odoo is healthy
/tmp/odoo-runtime/nginx/sbin/nginx -t -c /home/user/odoo-ceo-dashboard/demo/nginx/ceo_public_demo.conf
/tmp/odoo-runtime/nginx/sbin/nginx -c /home/user/odoo-ceo-dashboard/demo/nginx/ceo_public_demo.conf -g 'daemon off;'

# Smoke check
curl -i http://127.0.0.1:8080/ceo-demo
curl -i 'http://127.0.0.1:8080/ceo-demo/api/payload?lang=en'
```

For a full restart, leave PostgreSQL running if it is healthy; stop Odoo with Ctrl-C and rerun the same section-B command. If Nginx is running in its foreground terminal, stop it with Ctrl-C, run `nginx -t`, then start the foreground command above after Odoo is healthy. To reload rather than stop Nginx, run `nginx -t` first, then `/tmp/odoo-runtime/nginx/sbin/nginx -s reload -c /home/user/odoo-ceo-dashboard/demo/nginx/ceo_public_demo.conf`. Stop the foreground PostgreSQL process with Ctrl-C only for a DB restart. Keep every listener loopback-only.

**Why this is not yet a clean-Codespaces procedure:** the checked-in Nginx file contains `pid /tmp/odoo-runtime/nginx_run/nginx.pid`, `error_log /tmp/odoo-runtime/nginx_run/error.log`, `access_log /tmp/odoo-runtime/nginx_run/access.log`, `include /tmp/odoo-runtime/nginx/conf/mime.types`, and temp directories `/tmp/odoo-runtime/nginx_run/{client_body,proxy,fastcgi,uwsgi,scgi}`; the verified binary is `/tmp/odoo-runtime/nginx/sbin/nginx`. The file now explicitly documents these environment-specific paths and is not a drop-in Codespaces config. The repository also does not package Odoo 20, its Python venv, PostgreSQL, the initialized showcase database/filestore, or a Codespaces provisioning/seed procedure. A clean Codespace therefore cannot reproduce the demo from the proposed files alone. Resolve those paths and provisioning, then rerun the full verification; do not widen the listener or change port visibility without authorization.

## H. Final status, blockers, and authorization

**Test results:** PASS for DEPLOY-002 (10/10 functional, 12/12 security), DEPLOY-003 production-compatible Odoo/read-only behavior, browser/UI checks, 10/10 production security groups, data provenance/privacy review, and the local Nginx syntax check. No executed functional/security test failed.

**Release readiness:** BLOCKED pending Technical Lead review/authorization, for these specific reasons:

1. Target Codespace and its provisioning were not exercised; a clean Codespace lacks the Odoo/PostgreSQL/database/filestore setup needed to replay the test.
2. Nginx runtime/mime/temp/log paths are sandbox-specific and must be adapted and retested for the target environment.
3. Arena task date (`2026-11-29 UTC`) and sandbox host date (`2026-11-30 UTC`) disagree; confirm clock alignment before relying on an absolute demo expiration. The exact 10-day stored duration passed, and its value was not changed.
4. Public binding/port forwarding was intentionally not tested; Nginx remains loopback-only and all port visibility settings remain unchanged.

**No commit, push, external publication, paid-hosting deployment, or Odoo port exposure was performed.** The approved addon/ZIP baseline is preserved. Stopping here and awaiting Technical Lead authorization.
