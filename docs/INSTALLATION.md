# Installation and upgrade

## Identify the package

| Item | Verified value |
| --- | --- |
| Addon | `odoo_ceo_dashboard` |
| Target | Odoo Community 20.0 |
| Manifest version | `20.0.2.0.0` |
| Required Odoo dependency | `web` |
| Approved file | [`odoo_ceo_dashboard.zip`](../packages/odoo_ceo_dashboard.zip?raw=true) |
| Size | 119,069 bytes |
| Contents | 25 files, all under `odoo_ceo_dashboard/` |
| SHA-256 | `c3f9b513333aa7754cf77486f0edb04acb67351d3665309726dfc656f95a7a24` |

```sh
sha256sum packages/odoo_ceo_dashboard.zip
unzip -t packages/odoo_ceo_dashboard.zip
```

The file paths and contents match every tracked file in the standalone addon. Earlier repository documentation cited the 118,821-byte package from commit `a4a70ad`. The approved package includes the developer-credit update and has the size and digest above. See the [tested runtime and support boundaries](COMPATIBILITY.md) before choosing a target. Only enable business apps that the company uses. Sales, Purchasing, Inventory, CRM, Projects, Activities, and Employees sources are discovered based on installed models and permissions.

## Install in staging

1. Back up the target database and its matching filestore before installation on an existing instance. Validate on a staging copy.
2. Extract the approved ZIP to the configured custom addons directory. Confirm that `odoo_ceo_dashboard/__manifest__.py` is one level below it. Keep one active copy of the technical module on the addons path.
3. Retain the site's existing official and custom addons paths. Append the custom directory to the existing `addons_path` in the site's configuration if needed.
4. Refresh the Apps list and install **Al-Nafitha CEO Monitoring Dashboard**. For CLI installation, run from the Odoo checkout with the same configuration, Python environment, and service account used by the target. The example assumes a staging database exists and demo data is disabled.

```sh
python odoo-bin -c /path/to/odoo.conf -d staging_db \
  -i odoo_ceo_dashboard --without-demo --stop-after-init
```

5. Assign the **Dashboard Viewer** or **Executive** role only to approved internal users. Grant underlying app and company access according to their existing responsibilities. Check both an authorized viewer and an ordinary internal user using the [security guide](SECURITY.md).

## Upgrade from 20.0.1.0.0

In staging, take a coordinated backup, replace the existing standalone source with the approved package, and update the installed module using the target's normal Odoo maintenance procedure.

```sh
python odoo-bin -c /path/to/odoo.conf -d staging_db \
  -u odoo_ceo_dashboard --stop-after-init
```

The migration activates a matching Arabic language record if inactive and removes the legacy implication from Internal User to Dashboard Viewer. Verify the Arabic interface, direct role assignments, the denied account, company scoping, and readiness after upgrade. For rollback, restore the prior source and matching pre-upgrade database and filestore through the operator's backup procedure. Keep demo fixtures on a separate showcase database. **Never install the public-demo companion on a real company database.** [Deployment checklist](DEPLOYMENT.md)
