# Proposed GitHub Release

**Title:** CEO Executive Dashboard for Odoo Community 20.0 — 20.0.2.0.0

**Proposed tag:** `v20.0.2.0.0`

**Status:** Awaiting Technical Lead approval

## Release notes

`odoo_ceo_dashboard` `20.0.2.0.0` provides a bilingual executive view for Odoo Community 20.0 under the **Al-Nafitha Technology | شركة النافذة للتقنية** identity.

- Six executive KPIs and five sector views covering sales, purchasing, inventory, CRM, and projects.
- Interactive charts and filters, with operational alerts, recent activities, department performance, and source readiness.
- Arabic RTL and English LTR layouts, including a responsive mobile view.
- Explicit Dashboard Viewer and Executive roles, with aggregation through Odoo ORM access and company context.
- Upgrade from `20.0.1.0.0` activates a matching Arabic language record when required and removes legacy broad internal-user inheritance of the dashboard viewer role.

Arena records cover installation, upgrade, and security tests on a specific Odoo Community 20.0 revision. The [compatibility guide](COMPATIBILITY.md) lists the tested environments and customer validation still required. The temporary Codespaces showcase uses synthetic training records and a separate companion addon. **Never install that companion on a real company database.** [Installation and upgrade](INSTALLATION.md) · [Verification](TEST_REPORT.md) · [Changelog](../CHANGELOG.md)

**تطوير: د. مطيع السماوي**

## Proposed asset

| Field | Value |
| --- | --- |
| Filename | `odoo_ceo_dashboard.zip` |
| Repository path | [`packages/odoo_ceo_dashboard.zip`](../packages/odoo_ceo_dashboard.zip?raw=true) |
| Size | 119,069 bytes |
| Contents | 25 files in the standalone addon only |
| SHA-256 | `c3f9b513333aa7754cf77486f0edb04acb67351d3665309726dfc656f95a7a24` |

Attach the existing ZIP as the curated asset once approved. GitHub-generated repository archives cover the whole repository, including demo source, and are unsuitable as the installable addon artifact.

## Proposed integration into main

1. Open a draft PR from `arena/b6ab6e00-odoo-ceo-dashboard` into `main`. Review the **entire** branch comparison. The branch also carries earlier addon and demo commits.
2. Verify the latest `main` base and check existing PRs, rules, and CI. Render the README and gallery on GitHub, test the ZIP download and checksum, and review the retained historical records and screenshots for public disclosure. Resolve any license documentation decision with the owner before publication. Both manifests declare `LGPL-3` and no standalone repository license file is tracked. The bundled Tajawal fonts include their own [OFL text](../odoo_ceo_dashboard/static/src/fonts/OFL.txt).
3. After approval for integration, merge through GitHub using the repository's approved strategy. Confirm the README, media, and package from `main`. Keep Codespaces runtime and port settings managed independently from the PR.
4. After explicit Technical Lead release approval, tag the approved `main` commit, attach the existing ZIP, verify the uploaded bytes against the approved SHA-256, and publish the release.
