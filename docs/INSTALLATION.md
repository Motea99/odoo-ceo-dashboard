# Installation & Deployment Guide (`odoo_ceo_dashboard`)

Target Platform: **Odoo Community 20.0** (Python >= 3.12, PostgreSQL >= 16).

`odoo_ceo_dashboard` is a standalone Odoo 20.0 application whose only manifest dependency is `web` (`base` is implied automatically). It requires **no optional business modules** (`crm`, `project`, `sale`, `purchase`, `stock`, `hr`, `mail`) to install cleanly on a fresh database.

---

## Option A: Install in the Existing GitHub Codespaces Environment

This repository already places `odoo_ceo_dashboard/` at the repository root (`/workspaces/odoo-ceo-dashboard/odoo_ceo_dashboard`).

### 1. Pull the Feature Branch in Codespaces

```bash
cd /workspaces/odoo-ceo-dashboard
git fetch origin
git checkout arena/b6ab6e00-odoo-ceo-dashboard
```

### 2. Verify `addons_path` Includes `/workspaces/odoo-ceo-dashboard`

Check `~/.config/odoo-ceo/odoo.conf` without overwriting existing credentials or database settings:

```bash
grep "^addons_path" ~/.config/odoo-ceo/odoo.conf
```

Ensure `/workspaces/odoo-ceo-dashboard` is listed alongside `/workspaces/odoo-ceo-dashboard/odoo/addons`, for example:

```ini
addons_path = /workspaces/odoo-ceo-dashboard/odoo/addons,/workspaces/odoo-ceo-dashboard
```

*(Alternatively, pass `--addons-path=/workspaces/odoo-ceo-dashboard/odoo/addons,/workspaces/odoo-ceo-dashboard` on the CLI without modifying `~/.config/odoo-ceo/odoo.conf` at all.)*

### 3. Install the Addon into `ceo_dashboard_demo`

Stop any running `odoo-bin` process on port `8069`, install `odoo_ceo_dashboard`, and start Odoo:

```bash
/workspaces/odoo-ceo-dashboard/venv/bin/python \
  /workspaces/odoo-ceo-dashboard/odoo/odoo-bin \
  -c ~/.config/odoo-ceo/odoo.conf \
  --addons-path=/workspaces/odoo-ceo-dashboard/odoo/addons,/workspaces/odoo-ceo-dashboard \
  -d ceo_dashboard_demo \
  -i odoo_ceo_dashboard \
  --stop-after-init
```

Then start the Odoo server normally:

```bash
/workspaces/odoo-ceo-dashboard/venv/bin/python \
  /workspaces/odoo-ceo-dashboard/odoo/odoo-bin \
  -c ~/.config/odoo-ceo/odoo.conf \
  --addons-path=/workspaces/odoo-ceo-dashboard/odoo/addons,/workspaces/odoo-ceo-dashboard \
  -d ceo_dashboard_demo
```

### 4. Open the Dashboard

1. Log into Odoo at `http://localhost:8069` (or your forwarded Codespaces port `8069` URL).
2. Open the **Home Menu** (top-left apps switcher) and click **CEO Dashboard** (or navigate directly to `/odoo/ceo-dashboard`).

---

## Option B: Install from the Deliverable ZIP Package

Archive path: [`packages/odoo_ceo_dashboard.zip`](../packages/odoo_ceo_dashboard.zip)

1. Extract `packages/odoo_ceo_dashboard.zip` into any directory listed in your Odoo 20.0 `addons_path`:
   ```bash
   unzip packages/odoo_ceo_dashboard.zip -d /path/to/custom-addons/
   ```
2. Restart Odoo 20.0, enable **Developer Mode**, go to **Apps -> Update Apps List**, search for **CEO Executive Dashboard** (`odoo_ceo_dashboard`), and click **Activate**.

---

## Running the Automated Test Suite in Codespaces

To execute the included Odoo 20.0 `TransactionCase` and `HttpCase` test suite (`odoo_ceo_dashboard/tests/test_ceo_dashboard.py`) against an isolated test database (preserving `ceo_dashboard_demo` untouched):

```bash
/workspaces/odoo-ceo-dashboard/venv/bin/python \
  /workspaces/odoo-ceo-dashboard/odoo/odoo-bin \
  -c ~/.config/odoo-ceo/odoo.conf \
  --addons-path=/workspaces/odoo-ceo-dashboard/odoo/addons,/workspaces/odoo-ceo-dashboard \
  -d ceo_dashboard_autotest \
  -i odoo_ceo_dashboard \
  --test-enable \
  --test-tags /odoo_ceo_dashboard \
  --stop-after-init
```
