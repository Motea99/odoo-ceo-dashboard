# DEPLOY-002 — Isolated Anonymous Read-Only Demo Verification

**Overall result: PASS.** The demo is implemented as a separate Odoo companion addon and Nginx configuration; it does not change the production dashboard addon or its distributable ZIP.

## A. Scope and implementation

- Added `demo/odoo_ceo_dashboard_public_demo/` (`20.0.1.0.0`) with public routes `/ceo-demo` and `/ceo-demo/api/payload`.
- Added `demo/nginx/ceo_public_demo.conf` and deployment/security notes in `demo/README.md`.
- The public page bundles only the demo dashboard assets; the Odoo dashboard module remains the data source.

## B. Isolation and least privilege

- Both installation and runtime logic are locked to `ceo_synthetic_showcase`; non-showcase installation was separately verified to abort with exit code `255`.
- The anonymous `base.public_user` receives no dashboard viewer/executive or service groups. Payload queries use the dedicated `__ceo_public_demo_readonly__` account with a NULL password, `is_system=False`, and read-only ACLs. Public HR access is limited to `hr.employee.public`.
- Nginx only permits `GET`/`HEAD`, the demo page/API, and explicitly allowlisted demo CSS/JS/fonts. Alternative `db` selectors are denied before proxying; all other Odoo, RPC, login, database-manager, and back-office paths are default-denied.
- API payloads are recursively allowlisted; unsupported, duplicate, or over-bounds filters are rejected. The temporary demo TTL is configured to 10 days and verified against the stored deployment/expiration timestamps.

## C. Verification runtime

- Debian GNU/Linux 12 (`x86_64`), Python `3.12.8`, PostgreSQL `16.16`, Odoo Community `20.0` (`599423c9973e54c4403b4401a3f3048e09a6c00e`), Nginx `1.26.2`, and headless Chromium.
- The showcase stack was kept on loopback: PostgreSQL `127.0.0.1:5432`, Odoo HTTP `127.0.0.1:8069`, and Nginx `127.0.0.1:8080`.
- For live verification, Odoo was started with `--dev=replica` against the local PostgreSQL endpoint to exercise a real read-only cursor; live page and API request logs ended in `ro`. The service also enforces `SET LOCAL transaction_read_only = on` around payload reads, independently of replica configuration.

## D. Odoo automated suites

The final upgrade/test run used `--test-enable` for both addons on `ceo_synthetic_showcase`:

- `odoo_ceo_dashboard`: 15 runner test checks, `3.38s`, `2,437` queries.
- `odoo_ceo_dashboard_public_demo`: 9 runner test checks, `0.66s`, `572` queries.
- Combined result: **0 failures, 0 errors**; 16 post-install test methods/cases reported by the runner, `3,365` total queries.
- The tests verified public/service-user group separation, least-privilege ACLs, ORM create/write/unlink denials, PostgreSQL `transaction_read_only=on`, rejection of a raw SQL `UPDATE`, filter/payload sanitization, and 10-day expiry/disable behavior.

## E. Live HTTP functionality — 10/10 PASS

The case-by-case results are in `demo/verification/http_test_results.json`. Checks covered anonymous page rendering, Arabic and English selection, localized payloads, a supported multi-filter request, custom dates, `HEAD`, allowlisted CSS/JS/Tajawal font retrieval, and the root redirect.

The compiled public CSS is `302,375` bytes and contains no Sass error fallback; the JS bundle is `578,253` bytes. The valid Tajawal WOFF2 request returned `200`.

## F. Live HTTP security — 12/12 PASS

The same JSON report records all 12 grouped security checks. They verified stateless responses/no session cookies, security and cache headers/CSP, case-insensitive `db` query rejection (`403`), non-read methods (`405`), default-denied back-office/RPC paths and non-demo assets (`404`), unknown/forged/duplicate/invalid/oversized parameters (`400`), recursive payload sanitization, clean-DB isolation, and unchanged synthetic operational row counts/company/TTL values across the HTTP run.

## G. Clean-database cross-check

- Created `ceo_clean_isolation_check` from `base` with demo data disabled. Odoo’s normal framework/bootstrap auto-installation left 16 standard core modules installed; neither `odoo_ceo_dashboard` nor `odoo_ceo_dashboard_public_demo` was installed there.
- On a separately bound clean-database Odoo HTTP listener with `--db-filter=^ceo_clean_isolation_check$`, `/ceo-demo` and an attempt to select `ceo_synthetic_showcase` both returned `404`.
- Through the public Nginx listener, attempts to select `postgres`, the clean DB, or the showcase DB all returned `403`.

## H. Unauthenticated browser verification

Three full-page Chromium screenshots are saved under `demo/verification/screenshots/`:

1. `01_public_demo_arabic_desktop.png` — Arabic/RTL, `1440 × 1080` viewport.
2. `02_public_demo_english_desktop.png` — English/LTR, `1440 × 1080` viewport.
3. `03_public_demo_arabic_mobile_390.png` — Arabic/RTL, `390 × 844` viewport.

All three rendered the synthetic showcase, warning banner, and two charts; Tajawal loaded; there was no CSS error banner, failed request, console error, page error, cookie, or horizontal overflow (`documentElement.scrollWidth` matched each viewport width).

## I. Proxy and asset verification

- `nginx -t -c demo/nginx/ceo_public_demo.conf`: **syntax OK; test successful**.
- Fixed the public bundle’s missing frontend Bootstrap helper inclusion in the companion manifest (`web._assets_frontend_helpers`). This resolved the Sass `alpha(rgba(var(--bs-body-bg), 0.9))` compilation error; final browser and HTTP checks confirmed the compiled 302 KB CSS, responsive grid, and font rules.

## J. Repository integrity and handoff

- Current branch: `arena/b6ab6e00-odoo-ceo-dashboard`; current HEAD remains `9235de0bd90eefa27dcc958f904868239fa78834`.
- `git diff -- odoo_ceo_dashboard/` is empty. `packages/odoo_ceo_dashboard.zip` SHA-256 remains `c3f9b513333aa7754cf77486f0edb04acb67351d3665309726dfc656f95a7a24`.
- Verification evidence is contained in this directory. No commit or push was made.
