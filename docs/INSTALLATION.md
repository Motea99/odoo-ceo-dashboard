# Installation, Upgrade & Environment Guide

## 1. System Requirements

- **Odoo Version:** Odoo Community `20.0`
- **Python Version:** Python `3.12+`
- **Database:** PostgreSQL `16+`
- **Required Odoo Dependency:** `web` (`base` implied)
- **Optional Business Modules (Auto-Discovered Dynamically):**
  `crm`, `project`, `sale` / `sale_management`, `purchase`, `stock`, `hr`, `mail`

---

## 2. Installing from Repository Checkout or ZIP Package

### Option A: Add Repository Root to `--addons-path`
```bash
python odoo-bin \
  -c odoo.conf \
  --addons-path=/path/to/odoo/addons,/path/to/odoo-ceo-dashboard \
  -d ceo_dashboard_demo \
  -i odoo_ceo_dashboard \
  --without-demo \
  --stop-after-init
```

### Option B: Extract Distributable ZIP (`packages/odoo_ceo_dashboard.zip`)
```bash
unzip packages/odoo_ceo_dashboard.zip -d /path/to/custom-addons/
python odoo-bin \
  -c odoo.conf \
  --addons-path=/path/to/odoo/addons,/path/to/custom-addons \
  -d ceo_dashboard_demo \
  -i odoo_ceo_dashboard \
  --without-demo \
  --stop-after-init
```

---

## 3. Upgrading an Existing Installation (`20.0.1.0.0` -> `20.0.2.0.0`)

```bash
python odoo-bin \
  -c odoo.conf \
  -d ceo_dashboard_demo \
  -u odoo_ceo_dashboard \
  --stop-after-init
```

During upgrade, `migrations/20.0.2.0.0/post-migrate.py` and `security/odoo_ceo_dashboard_security.xml` automatically:
1. Activate the Arabic language pack (`ar_001`) in `res.lang` if inactive.
2. Unlink `odoo_ceo_dashboard_group_viewer` from `base.group_user.implied_ids` so ordinary internal employees no longer inherit executive dashboard access automatically.

---

## 4. Granting User Access After Installation

By design, only `Administrator` (`base.user_admin`) and `__system__` (`base.user_root`) are pre-assigned to the **Executive** role. To authorize a CEO or executive viewer:

1. Navigate to **Settings -> Users & Companies -> Users**.
2. Open the target internal user.
3. Under **Productivity -> Al-Nafitha Executive Dashboard**, select either:
   - **Dashboard Viewer** (authorized read-only access to the dashboard), or
   - **Executive** (leadership role, implies *Dashboard Viewer*).
4. Ensure the user also holds the standard Odoo application groups (`Sales`, `Purchase`, `Inventory`, `Project`, `CRM`, `Employees`) and **Allowed Companies** for the business sectors they are authorized to monitor.

---

## 5. Strict Database Separation Policy

- **Production / Clean Database (`ceo_dashboard_demo`):** Always initialize with `--without-demo`. Never load fabricated or synthetic records into a production or clean baseline database.
- **Demonstration / Showcase Database (`ceo_synthetic_showcase`):** If you create a separate showcase database with `--with-demo` to preview populated charts and alerts, keep it in a strictly separate PostgreSQL database named `ceo_synthetic_showcase`. The dashboard automatically detects demonstration data and displays a prominent non-production warning banner at the top of the screen.
