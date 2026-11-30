# Compatibility and limitations

| Scope | Evidence |
| --- | --- |
| Standalone addon | Odoo Community 20.0, Odoo commit `abf4e22f0549e7800928549179f5dc30c4dd0a13`, CPython 3.12.8, PostgreSQL 16.16, and Chromium in Arena. |
| Separate demo runtime | Arena records also cover Odoo commit `599423c9973e54c4403b4401a3f3048e09a6c00e`, PostgreSQL 16.16, and Nginx 1.30.8. These are reference test configurations. |
| Current Codespaces endpoint | Public HTTP and browser smoke checks recorded in [the verification report](TEST_REPORT.md). Clean Codespace provisioning, persistence across rebuild, and target backup/restore are still unverified. |
| Customer environments | Installation, upgrade, compatibility with a customer's specific Odoo build, localizations, custom modules, permissions, and data remain unverified. Validate in staging. |
| Other versions and editions | No compatibility claim for earlier Odoo releases, Enterprise, later builds, or arbitrary Python/PostgreSQL combinations. |

- KPI coverage depends on installed applications, readable fields, records in scope, and deadlines. The readiness table describes coverage.
- Completion and delay describe operational workflow. Confirmed sales and purchase amounts use order documents. Financial reporting, P&L and accounting recognition are outside the dashboard's scope.
- Department attribution requires operation-to-user and employee-to-department mappings. The table identifies unattributed operations.
- Authenticated drill-down depends on the source and viewer access. The anonymous view has filters and charts, with record-level navigation omitted.
- Public availability depends on the temporary Codespace and its existing activation window. The gallery and package are available directly from the repository.
