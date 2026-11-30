# DEPLOY-004 — Portable deployment verification

**Decision: BLOCKED for target deployment; PASS for isolated Arena database/Odoo verification.** A clean PostgreSQL 16.16 database was provisioned, the pinned Odoo source/module set installed with demo fixtures, the seed was checked, and both dashboard addons' Odoo tests passed. This is **not** a successful end-to-end run of `provision-portable.sh`, not a deployment to Codespaces, and not evidence of public availability. The full provisioner deliberately stopped at preflight because the inherited sandbox runtime already occupied the fixed default ports. No service in that inherited runtime was started, stopped, or reconfigured here.

## A. Scope, branch, and release baseline

- Branch: `arena/b6ab6e00-odoo-ceo-dashboard`; base commit `07baa6f29f5bc359069caef91573f054ec44e708`; current baseline HEAD `9235de0bd90eefa27dcc958f904868239fa78834`.
- Scope: portable, loopback-only deployment helpers under `demo/`, the isolated public-showcase companion addon, its test coverage, and this report. Codespaces provisioning, any public-forwarding decision, and activation of a final showcase period were not authorized or verified.
- The protected `odoo_ceo_dashboard` manifest remains version `20.0.2.0.0`; `packages/odoo_ceo_dashboard.zip` remains SHA-256 `c3f9b513333aa7754cf77486f0edb04acb67351d3665309726dfc656f95a7a24`.
- No tracked file diff was present at report time; `demo/` is the untracked proposed release tree. No commit, push, branch change, or ZIP rebuild occurred.

## B. Pinned runtime inputs

| Component | Pinned input and integrity | Arena evidence / limitation |
|---|---|---|
| Odoo Community | Commit `599423c9973e54c4403b4401a3f3048e09a6c00e`; codeload archive SHA-256 `dbf2528a098876866436c13403b6a4cd03d3568d1804cf9c90512fbf5d18cbd6`; `requirements.txt` SHA-256 `ccda41a05218bb913c4e5053e1a58ae08155c1abd7cc5c719c924251836204a2`. | The local checkout used for the fresh Odoo test resolved to that exact commit; archive and requirements checksums were verified earlier. This report does not claim the full source-download/provisioning script ran end to end. |
| PostgreSQL | `@embedded-postgres/linux-x64@16.16.0-beta.19`; lock integrity `sha512-99xFwRl+/dokUUBDjUC42CKUrWU+o9iJlbk4U7/S0RJ3fN3I2g3Dmcj1SBgKllrgvFXPRboqMB+SsApm6/W9EQ==`; binary version `16.16`. | `npm ci --ignore-scripts` succeeded earlier; the path-checked helper verified 14 relative library symlinks. A fresh temporary PostgreSQL cluster was initialized, started on loopback for the database/Odoo tests, and stopped after verification. This remains a third-party beta-versioned binary package; target acceptability is not verified. |
| Nginx | `release-1.30.8`, commit `07c14df1341e261a400b37970eca8cfa275854c0`, archive SHA-256 `966aa3aec5dc84e0dd6435673107210e7e21d820b8c795a8dfd8e3920491d4f7`; PCRE2 `10.49`, commit `6f9d7c1373262c541324a16a358785b33ef116cf`, archive SHA-256 `d2be545b3f16571d37a81795d0e528007e882b9d95335d6e9344a1574a9ef431`. | Nginx 1.30.8 was compiled in Arena without gzip or PCRE JIT. The portable-prefix copy of the checked-in config passed `nginx -t` again in this continuation. No new Nginx process was started for DEPLOY-004. |

## C. PostgreSQL helper, credentials, and disabled-by-default state

A separate test cluster in `/tmp/odoo-deploy004/fresh-seed-test/` used PostgreSQL 16.16, Unix-socket peer authentication for local administration, and TCP on `127.0.0.1:55433` for the application role. The existing `/tmp/odoo-runtime` cluster on port 5432 was not used for this fresh database test.

`prepare_demo_database.py` created `ceo_synthetic_showcase` owned by role `odoo`. The network application login returned `('odoo', 'ceo_synthetic_showcase', '127.0.0.1')`; the role flags were `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`, and `NOINHERIT`, with no role memberships. The generated password files and Odoo config were mode `0600`.

The helper was run a second time after module installation. It verified the existing role/database and application login, and the config plus all three secret files remained byte-for-byte unchanged. `verify_demo_disabled.py` passed after installation and again after the complete Odoo test run: `enabled=0`, `ttl_days=10`, and empty deployment/expiry timestamps. The separate test database was not activated persistently.

## D. Reproducible synthetic showcase seed

The seed is Odoo Community's bundled demo fixtures from the exact pinned commit—not a database dump, custom one-off record generator, or imported production database. The fresh install used the portable module list and `--with-demo --stop-after-init --no-http`; installation exited successfully in 146.971 seconds. The new read-only `demo/scripts/verify_showcase_seed.py` runs from Odoo shell immediately after module installation in the provisioner. It fails unless the base demo user exists, demo modules are installed, each expected operational/supporting source has records, and all five domain highlights are available. It creates or modifies no records.

The verifier passed on the fresh `ceo_synthetic_showcase` database. Company-scope results for `My Company (San Francisco)` were:

| Source | Records |
|---|---:|
| `crm.lead` | 39 |
| `project.task` | 80 |
| `sale.order` | 26 |
| `purchase.order` | 17 |
| `stock.picking` | 84 |
| `hr.employee` | 22 |
| `hr.department` | 6 |
| `mail.activity` | 38 |

All five highlights—sales, purchases, inventory, CRM, and projects—were `available`. The Odoo module registry reported 111 installed modules carrying demo fixtures. These counts verify the pinned fixture set in Arena; they do not establish Codespaces compatibility.

## E. Odoo test suites

On the fresh test database, both dashboard modules were updated and their Odoo post-install suites were run with HTTP enabled on `127.0.0.1:18069`:

```sh
/tmp/odoo-runtime/venv/bin/python /tmp/odoo-runtime/odoo/odoo-bin server \
  --config=/tmp/odoo-deploy004/fresh-seed-test/etc/odoo.conf \
  --database=ceo_synthetic_showcase \
  --addons-path=/tmp/odoo-runtime/odoo/addons,/home/user/odoo-ceo-dashboard,/home/user/odoo-ceo-dashboard/demo \
  --data-dir=/tmp/odoo-deploy004/fresh-seed-test/data/odoo \
  --update=odoo_ceo_dashboard,odoo_ceo_dashboard_public_demo \
  --test-enable --test-tags=/odoo_ceo_dashboard,/odoo_ceo_dashboard_public_demo \
  --stop-after-init --http-interface=127.0.0.1 --http-port=18069 --gevent-port=18072
```

The final command exited `0`; Odoo logged `17 post-tests in 5.74s, 3506 queries` and `0 failed, 0 error(s) of 17 tests`. Its module stats lines reported `odoo_ceo_dashboard: 15 tests, 3.34s, 2419 queries` and `odoo_ceo_dashboard_public_demo: 10 tests, 0.78s, 731 queries`; both are preserved as the runner emitted them. Coverage included dashboard payload/readiness behavior, company and user access controls, public-user/service-user privilege separation, ORM and PostgreSQL write denial, filter validation, activation/expiry/clock logic, anonymous HTTP success/disabled behavior, method restrictions, and public payload sanitization. The expected blocked raw SQL `UPDATE` appeared in the log as an Odoo SQL error; the test asserted that exception and the suite passed.

Full test log: `/tmp/odoo-deploy004/fresh-seed-test/logs/full-tests.log` (temporary, not part of the release set).

## F. Live Odoo HTTP checks and temporary activation rollback

The test suite exercised the Odoo routes directly; these were not requests through the Nginx proxy:

| Case | Result |
|---|---|
| Fresh disabled `GET /ceo-demo` | `410`; `no-store`; no `session_id` cookie. |
| Fresh disabled `GET /ceo-demo/api/payload?lang=en` | `410`; `no-store`; no `session_id` cookie. |
| Savepoint-scoped temporary activation, anonymous page | `200`; mount root present; `no-store`, `Referrer-Policy: no-referrer`, `X-Robots-Tag: noindex`; no session cookie. |
| Savepoint-scoped temporary activation, English payload | `200`; LTR; synthetic-demo flag and visitor label; six KPIs; recursive output allowlist found no forbidden keys/IDs/actions; `no-store`; no session cookie. |
| Unknown query parameter | `400`. |
| Alternate `db=postgres` selection | `403`. |
| Non-GET write method (`POST`) | `405`. |

The test's temporary activation was rolled back. A subsequent disabled-state check confirmed `enabled=0` and blank timestamps. The historical runtime's activation state was not used to satisfy this fresh-database test.

## G. Script, config, and packaging checks

- `bash -n` passed for the deployment shell scripts; Python AST parsing passed for all demo helpers and addon Python files, including the new seed verifier. Odoo updated/loaded both addons and their XML successfully. The checked-in JSON lock/manifest and JavaScript files were also syntax checked.
- Nginx 1.30.8 accepted the copied config with `nginx -t` (`syntax is ok`; `test is successful`). This was a syntax test only; Nginx was not started by DEPLOY-004.
- `stack.sh --help` worked and `stack.sh status` correctly refused an unprovisioned `DEMO_HOME` with exit `1`.
- The provisioner now preflights all four fixed loopback ports (PostgreSQL 5432, Odoo HTTP 8069, Odoo gevent 8072, Nginx 8080) before creating the deployment home. That preflight was tested against the inherited listener on `127.0.0.1:5432`: it exited `1` with a clear collision message and created no deployment directory. The full `provision-portable.sh` was therefore intentionally **not** run in this occupied-port sandbox.
- The reviewed dashboard ZIP hash and manifest version remained unchanged.

## H. Isolation, activation, and inherited runtime qualification

The new database test used only loopback listeners on ports 55433 and 18069; PostgreSQL was stopped after verification. The Nginx deployment config is loopback-only (`127.0.0.1:8080`) and its syntax was checked, but the DEPLOY-004 Nginx process and end-to-end proxy path were not started. No public-forwarding command or port-visibility setting was changed. No final activation was performed.

A separate earlier runtime under `/tmp/odoo-runtime` was already running before this continuation and was left untouched. A read-only query from the earlier verification observed its `ceo_synthetic_showcase` parameters as `enabled=1`, `ttl_days=10`, deployed `2026-11-30 10:23:12 UTC`, expiry `2026-12-10 10:23:12 UTC`. This is historical state from earlier work—not a DEPLOY-004 activation and not evidence of a fresh portable deployment. PostgreSQL, Odoo, Nginx, and `169.254.0.21` relay listeners for that separate runtime were observed in the sandbox; their external visibility was not changed or independently determined here.

## I. Codespaces and full portable-stack status — NOT VERIFIED

No target Codespace was provisioned or exercised. The complete `provision-portable.sh` path (source downloads through runtime build, initial module install, start/health/stop) remains unverified as one end-to-end command. The Arena environment has an inherited runtime occupying the fixed ports, so using those ports would risk colliding with a separate service. Codespaces image/architecture, Python 3.12 availability, OS build dependencies, npm beta-package acceptability, persistence/rebuild semantics, and package repository availability remain unverified. Ubuntu 24.04 package instructions in `demo/README.md` are an explicit assumption, not a confirmed Codespaces image or package set.

## J. Final decision and next gate

**Do not treat DEPLOY-004 as target-ready.** The isolated fresh database, fixed-source demo fixture coverage, least-privilege PostgreSQL setup, Odoo tests, and direct HTTP route tests passed. Target Codespaces provisioning, full stack startup, Nginx-to-Odoo proxy health, backup/restore, and public forwarding remain unverified.

Before any target use, run the guide on a clean supported Linux x86_64 environment with the documented prerequisites and free fixed ports; complete `provision-portable.sh`; then verify `stack.sh start`, `health`, `status`, and `stop`, disabled parameters, local-only listeners, and Nginx proxy behavior. Keep the demonstration disabled and do not expose a port or activate the final ten-day period unless separately authorized. No commit or push was performed in this turn.
