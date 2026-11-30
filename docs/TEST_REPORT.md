# Test and verification report

## Arena-local authenticated addon evidence

Historical Arena checks ran against this Odoo Community 20.0 runtime.

- **Odoo Core:** Odoo Community `20.0` (`abf4e22f0549e7800928549179f5dc30c4dd0a13`)
- **Python:** CPython `3.12.8`
- **Database Engine:** PostgreSQL `16.16`
- **Browser Engine:** Headless Chromium (`@sparticuz/chromium` + `playwright-core`) against live `odoo-bin` HTTP servers (`?debug=assets` Owl 3 `dev` mode enabled)

---

### Historical test matrix

| Verification Area | Command / Method Executed | Target Database(s) | Status | Result Summary |
|---|---|---|---|---|
| Fresh Addon Installation | `odoo-bin -i odoo_ceo_dashboard --without-demo --stop-after-init` | `ceo_dashboard_demo`, `ceo_dashboard_zero_records` | `TESTED` / `VERIFIED` | Installed cleanly (`exit_code=0`, `0` warnings/errors); `ar_001` activated; zero fabricated records. |
| Module Upgrade (`20.0.1.0.0` -> `20.0.2.0.0`) | `odoo-bin -u odoo_ceo_dashboard --stop-after-init` | `ceo_dashboard_demo`, `ceo_synthetic_showcase` | `TESTED` / `VERIFIED` | Post-migration ran in `1.19s`; `base.group_user` viewer implication revoked (`base.user_demo` `has_group == False`). |
| Automated Backend & HTTP Suite (Empty Stack) | `odoo-bin --test-enable --test-tags /odoo_ceo_dashboard --stop-after-init` | `ceo_dashboard_autotest` | `TESTED` / `VERIFIED` | **`0 failed, 0 error(s) of 11 tests`** (`15` test stats in `0.46s`). |
| Automated Backend, Security & ORM Cross-Check Suite (Full Stack) | `odoo-bin --test-enable --test-tags /odoo_ceo_dashboard --stop-after-init` | `ceo_synthetic_showcase` | `TESTED` / `VERIFIED` | **`0 failed, 0 error(s) of 11 tests`** (`15` test stats in `3.27s`). |
| Owl 3 `WebSuite` Unit Tests | `WebSuite.test_unit_desktop` & `MobileWebSuite.test_unit_mobile` | `ceo_dashboard_autotest`, `ceo_synthetic_showcase` | `TESTED` / `VERIFIED` | `0 failed, 0 error(s)`. |
| Live Browser Scenario A1: Bare Empty DB | Playwright + Chromium (`?debug=assets`) | `ceo_dashboard_demo` | `TESTED` / `VERIFIED` | `dir="rtl"`, brand `شركة النافذة للتقنية`, `0` demo banner, `6/6` `not_installed` (`—`), `0` JS/Owl errors, `0` warnings (`01_bare_odoo_empty_state.png`). |
| Live Browser Scenario A2: Installed Apps, Zero Records | Playwright + Chromium | `ceo_dashboard_zero_records` | `TESTED` / `VERIFIED` | `dir="rtl"`, `0` demo banner, `6/6` `no_records` (`لا توجد سجلات`), suppressed charts, `0` errors (`02_installed_apps_zero_records.png`). |
| Live Browser Scenario B: Populated Showcase (AR RTL + EN LTR + Mobile) | Playwright + Chromium (`?debug=assets`) | `ceo_synthetic_showcase` | `TESTED` / `VERIFIED` | Demo warning banner visible in AR & EN; instant `العربية \| English` switch (`rtl` <-> `ltr`); `2` Chart.js canvases; `5` sector cards; filter + `Reset` `<select>` sync (`all`); stage drilldown to `/odoo/ceo-dashboard/stock.picking` & back; `390px` mobile `mobileHorizontalOverflow=false`; `0` errors/warnings (`03`, `04`, `05`). |
| Live Browser Scenario D: Unauthorized Internal User | Playwright + Chromium (restricted internal test user, `?debug=assets`) | `ceo_synthetic_showcase` | `TESTED` / `VERIFIED` | Renders `صلاحية وصول مقيدة — لوحة القيادة التنفيذية`, `0` leaked KPI cards, `0` console errors (`06_unauthorized_internal_user_denied.png`). |
| Addon ZIP Integrity | Python `zipfile.testzip()` + SHA-256 parity check | `packages/odoo_ceo_dashboard.zip` | `TESTED` / `VERIFIED` | `119,069` bytes, `25` files, CRC checks passed, SHA-256 matches the approved digest, and all members match the tracked addon byte for byte. Reverified during RELEASE-001. |

---

### Independent ORM cross-checks on synthetic data

Verified via `odoo-bin shell` against `My Company (San Francisco)` (`USD`):

- **Sales (`sale.order`):** `21` confirmed orders (`$ 102,965.13`), `5` open quotations (`$ 8,291.51`) — matches independent `sale.order` `_read_group` & currency conversion `100%`.
- **Purchases (`purchase.order`):** `5` confirmed POs (`$ 33,887.48`), `12` open RFQs, `0` awaiting approval — matches independent `purchase.order` query `100%`.
- **Inventory (`stock.picking`, `stock.move`, `product.product`, `stock.quant`):** `84` transfers (`31` done, `37` ready), `stock.move` `60` done / `76` open (`136` total), `37` storable products (`21` in-stock / `16` out-of-stock) — matches independent ORM queries `100%`.
- **CRM (`crm.lead`):** `39` total (`3` won, `36` open, `$ 707,244.00` expected open pipeline revenue) — matches independent ORM query `100%`.
- **Projects (`project.project`, `project.task`):** `7` active projects, `80` active company-scoped tasks (`7` done, `72` open, `1` cancelled, `6` overdue) — matches independent ORM query `100%`.

---

## Arena-local anonymous demo evidence

| Record | Scope |
| --- | --- |
| [DEPLOY-002](../demo/verification/DEPLOY-002-VERIFICATION.md) and [DEPLOY-003](../demo/verification/DEPLOY-003-RELEASE-READINESS.md) | Historical local anonymous browser, read-only, security, cache, and synthetic-data verification. |
| [DEPLOY-004](../demo/verification/DEPLOY-004-PORTABLE-DEPLOYMENT.md) | Isolated Arena database, local module tests, and portability checks. Full target provisioning remained unverified. |
| [DEPLOY-018](../demo/verification/DEPLOY-018-TARGETED-FIXES.md) | Focused Arena tests for source access, ACL reconciliation, icons, and public footer. Target state was outside that run's scope. |

## Codespaces public endpoint — RELEASE-001, 30 November 2026

| Check | Observed result |
| --- | --- |
| Public page and English JSON payload | HTTP 200. Page cache policy included `no-store`. The Codespaces relay issued a forwarding cookie. No Odoo session cookie was observed in the page response. |
| English payload coverage | Six KPIs, both chart structures, eight available sources, and all five operational sector highlights available in synthetic data. |
| Desktop browser | Dashboard opened after the GitHub forwarded-port notice without authentication. Arabic RTL, English LTR, KPI cards, charts, departments, and readiness rendered. Selecting Sales Orders narrowed KPI coverage from five sources to one. Reset returned the source selector to all. |
| Mobile browser | Headless Chromium emulated a 390 × 844 viewport. Arabic RTL, six KPIs, five sector cards, both chart canvases, and the demo notice were present. The dashboard and document measured 390 CSS pixels wide, with no horizontal overflow. No page or console errors were observed in this run. |
| Desktop browser diagnostics | Cloud browser instrumentation produced extension metadata errors, so no blanket zero-console-error result is claimed for desktop. |
| Evidence | [Current Codespaces screenshots](SCREENSHOTS.md#current-codespaces-anonymous-demo). |

These were read-only public observations. The target's installed-module state, internal permissions, persistence, backup and restore, and post-expiry behavior were outside the current target check. Earlier Arena test results remain valid evidence for their recorded environments. No customer environment was tested. [Compatibility matrix](COMPATIBILITY.md)
