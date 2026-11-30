# DEPLOY-004 — Portable, loopback-only Odoo CEO showcase

> **Demonstration only. Never install the public-demo companion on a real company database.** See the [deployment guide](../docs/DEPLOYMENT.md) for the standalone addon and the [verification report](../docs/TEST_REPORT.md) for Codespaces endpoint observations.

This directory contains the deployment companion for **شركة النافذة للتقنية / Al-Nafitha Technology**. The companion addon is `demo/odoo_ceo_dashboard_public_demo/` (`20.0.2.0.1`); it does not modify or rebuild the protected `odoo_ceo_dashboard` (`20.0.2.0.0`) addon or `packages/odoo_ceo_dashboard.zip`.

The intended topology remains read-only and private:

```text
local browser/curl -> Nginx 127.0.0.1:8080
                         -> Odoo 20 HTTP 127.0.0.1:8069
                         -> PostgreSQL 16 127.0.0.1:5432
Odoo gevent: 127.0.0.1:8072 (internal; no public forwarding)
```

Only Nginx is potentially eligible for a later, separately approved forwarding decision. **These files do not configure, request, or enable public forwarding.** Do not expose Odoo (`8069`/`8072`) or PostgreSQL (`5432`); do not make any port public. The current Nginx listener is loopback-only and has no TLS module because this bundle is strictly local-only. A future edge/TLS deployment would need its own review and is outside this task.

## Runtime availability and portability decision

The Arena verification environment has no Docker, Compose, Podman, or Docker socket. No official Odoo 20 container image is assumed or used. A pinned, source-based shell provisioner is provided instead; it is for Linux x86_64 only and is not a claim that a target Codespace was exercised.

| Component | Pinned input | Evidence and limitation |
|---|---|---|
| Odoo Community | GitHub commit `599423c9973e54c4403b4401a3f3048e09a6c00e` from the `20.0` branch; codeload archive SHA-256 `dbf2528a098876866436c13403b6a4cd03d3568d1804cf9c90512fbf5d18cbd6`; upstream `requirements.txt` SHA-256 `ccda41a05218bb913c4e5053e1a58ae08155c1abd7cc5c719c924251836204a2`. | Commit metadata and codeload archive were available and checksum-verified in Arena. Python 3.12.8 was used by the prior local Odoo verification. The target Python/toolchain is not verified. |
| PostgreSQL | `@embedded-postgres/linux-x64@16.16.0-beta.19`; underlying `postgres --version` and `initdb --version` both report PostgreSQL `16.16`; npm lock integrity is `sha512-99xFwRl+/dokUUBDjUC42CKUrWU+o9iJlbk4U7/S0RJ3fN3I2g3Dmcj1SBgKllrgvFXPRboqMB+SsApm6/W9EQ==`. | Registry metadata, tarball integrity, binary loading, initialization, and a loopback-only PostgreSQL 16.16 smoke check were verified in Arena. This is a third-party **beta-versioned binary package** (Apache-2.0 binaries/MIT package code), not the upstream PostgreSQL installer. Acceptability in a target Codespace is **NOT VERIFIED**. |
| Nginx | Stable source tag `release-1.30.8`, peeled commit `07c14df1341e261a400b37970eca8cfa275854c0`, codeload SHA-256 `966aa3aec5dc84e0dd6435673107210e7e21d820b8c795a8dfd8e3920491d4f7`; PCRE2 `10.49`, commit `6f9d7c1373262c541324a16a358785b33ef116cf`, codeload SHA-256 `d2be545b3f16571d37a81795d0e528007e882b9d95335d6e9344a1574a9ef431`. | Both source archives were fetched and checksum-verified. Nginx compiled in Arena with the bundled PCRE2 source and the checked-in config passed `nginx -t`. TLS and gzip are deliberately omitted; PCRE JIT is omitted because it is unnecessary here. |

The PostgreSQL source tag `REL_16_16` was also available on GitHub, but building that GitHub archive in Arena was blocked because Bison/Flex are absent and PostgreSQL requires Bison-generated parser output. The portable path therefore uses the exact npm binary package above, not a claim of a source build. The current repository has no Compose file and there is no installed Composer runtime in Arena.

## Target prerequisites — Codespaces status is NOT VERIFIED

The provisioner checks and requires:

- Linux x86_64, a non-root account, Python 3.12 with `venv` and pip, Node.js 16+ and npm.
- `bash`, `curl`, `sha256sum`, `tar`, GCC, GNU make, Perl, plus the OS headers/libraries required if Odoo's pinned Python dependencies need to build from source.
- Free loopback ports `5432`, `8069`, `8072`, and `8080`; writable persistent storage outside the Git checkout.
- Outbound access to the pinned GitHub codeload archives, `registry.npmjs.org`, PyPI, and `files.pythonhosted.org`.

For an **Ubuntu 24.04 x86_64 host** (an assumption, not verified as the image of a Codespace), the expected OS-package command is:

```sh
sudo apt-get update
sudo apt-get install -y \
  build-essential ca-certificates curl nodejs npm perl tar \
  python3.12 python3.12-venv python3.12-dev \
  libldap2-dev libsasl2-dev libxml2-dev libxslt1-dev libpq-dev \
  libjpeg-dev zlib1g-dev libtiff-dev libopenjp2-7-dev \
  libfreetype6-dev liblcms2-dev libwebp-dev libffi-dev libssl-dev libmagic1
```

This command was **not run** in Arena; its apt repository/package availability is **NOT VERIFIED** for Codespaces. The Arena Debian 12 apt cache had no candidates. Do not proceed if the OS, Python, architecture, dependencies, or port prerequisites differ; resolve and re-test them first. The shell script does not silently install system packages or modify the repository's root development environment.

## Fresh provisioning — exact commands

Pick a storage location that persists for the life of the target environment and is **outside the Git checkout**. Codespaces persistence/rebuild semantics were not available for verification; confirm the chosen location before use. Example only:

```sh
export DEMO_HOME="$HOME/.local/share/odoo-ceo-demo"
bash demo/scripts/provision-portable.sh
```

The script pins and checks the source archives, installs the PostgreSQL package using the checked-in `demo/provision/postgres/package-lock.json` (`npm ci --ignore-scripts` plus a path-checked library-symlink helper), creates a Python 3.12 virtual environment, installs the exact Odoo requirement file, compiles Nginx, and creates a private PostgreSQL cluster/database. It then installs Odoo Community modules and both dashboard addons with `--with-demo`, sets random application/admin credentials, and verifies the final activation parameters.

The reproducible showcase seed is **Odoo Community's bundled demo fixtures from the exact pinned Odoo commit**—not a checked-in database dump, a hand-entered one-off seed, or production data. The provisioner runs `demo/scripts/verify_showcase_seed.py` immediately after module installation; it is read-only and fails unless the expected CRM, project, sales, purchase, inventory, HR, and activity sources contain records and all five operational highlights are available. A fresh Arena install using the pinned source and module list returned these company-scope counts: `crm.lead` 39, `project.task` 80, `sale.order` 26, `purchase.order` 17, `stock.picking` 84, `hr.employee` 22, `hr.department` 6, and `mail.activity` 38. This verifies fixture coverage in Arena only; it is not a Codespaces run.

Provisioning is **fresh-install only**. It refuses to initialize an existing PostgreSQL data directory, replace an existing Odoo config, or rerun after its provisioned marker exists. It never drops a database or rotates credentials. If it stops partway through, inspect logs and use a new, empty `DEMO_HOME` for a clean retry rather than deleting or reinitializing user data.

The runtime, downloaded sources, database, Odoo filestore, logs, configuration, and secrets are stored under `DEMO_HOME` (not Git). Successful provisioning leaves all services stopped and the demonstration disabled. Expected initial parameters are `enabled=0`, `ttl_days=10`, and empty `deployed_at`/`expires_at`.

## Start, status, diagnostics, health, stop, restart

Run these commands from the repository root, in the same shell where `DEMO_HOME` is exported (or leave it at the default):

```sh
bash demo/scripts/stack.sh start
bash demo/scripts/stack.sh status
bash demo/scripts/stack.sh health
bash demo/scripts/stack.sh logs
bash demo/scripts/stack.sh nginx-test
bash demo/scripts/stack.sh stop
```

To perform a controlled restart without invoking provisioning or changing activation state:

```sh
bash demo/scripts/stack.sh restart
```

Startup order is PostgreSQL → Odoo → Nginx. Shutdown order is Nginx → Odoo → PostgreSQL. The scripts do not create a `systemd` unit, keep-alive process, port-forward rule, or restart-triggered Odoo installation. After a container stop/start, issue `stack.sh start`; it reuses the persistent PostgreSQL cluster and Odoo filestore. Do **not** rerun `provision-portable.sh` for a restart.

Local-only diagnostics and URL checks:

```sh
# Odoo health (direct internal loopback request; never forward 8069)
curl -i http://127.0.0.1:8069/web/health

# Nginx's public-demo surface, still loopback-only
curl -i http://127.0.0.1:8080/ceo-demo
curl -i 'http://127.0.0.1:8080/ceo-demo/api/payload?lang=en'

# Expected before activation and after expiry: HTTP 410 with no-store.
# A healthy active period returns HTTP 200. No command above activates it.
```

The `stack.sh health` check validates the PostgreSQL application login (non-superuser, TCP loopback), Odoo `/web/health`, Nginx syntax, and `/ceo-demo`. It treats `200` (active) and `410` (disabled/expired) as valid application states, and requires `Cache-Control: no-store` with no Odoo session cookie. A `503` clock-skew response is an operational failure to resolve, not permission to proceed.

Logs are in `$DEMO_HOME/logs/` and `$DEMO_HOME/opt/nginx/1.30.8/logs/`. PostgreSQL state is `$DEMO_HOME/data/postgres/`; Odoo filestore is `$DEMO_HOME/data/odoo/`; configs are `$DEMO_HOME/etc/`; source/runtime installs are under `$DEMO_HOME/src/` and `$DEMO_HOME/opt/`.

For a stopped, consistent filesystem snapshot, keep the backup outside the repository and protect it because it contains credentials and data:

```sh
bash demo/scripts/stack.sh stop
umask 077
backup="$HOME/odoo-ceo-demo-backup-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
tar -C "$(dirname "$DEMO_HOME")" -czf "$backup" "$(basename "$DEMO_HOME")"
chmod 600 "$backup"
# Encrypt and move the backup to approved protected storage before relying on it.
```

The PostgreSQL data directory and Odoo filestore must be backed up/restored together. Codespaces retention, backup restore, and persistence across Codespace rebuild/deletion are **NOT VERIFIED**; do not treat a stopped Codespace as a backup.

## DEPLOY-018 — targeted update of the existing Codespace (operator-run)

This is a controlled **module update**, not provisioning. It assumes the operator-provided release worktree `/workspaces/odoo-ceo-release` and runtime `/home/codespace/.local/share/odoo-ceo-demo`. Arena has not run these commands against that target. Expect a brief service interruption while the managed Odoo/Nginx processes stop and restart. The current public Codespace URL and port `8080` are not changed by this procedure; do not change Codespaces port visibility.

The update checks out code commit `7012ca4f782169206205d3973d0da344c201b295`, stops only the stack managed by `stack.sh`, starts PostgreSQL on its existing loopback-only configuration, updates only `odoo_ceo_dashboard_public_demo`, then starts the same stack. The XML upgrade hook re-synchronizes the dedicated service identity and explicit read-only ACLs. It never adds rights to `base.public_user` or manager groups. `--no-http` keeps Odoo HTTP/gevent listeners off during the one-shot update. No database, filestore, secret, activation, Nginx, URL, or port initialization/reset is performed.

Run from a Bash shell in the Codespace:

```bash
set -Eeuo pipefail
cd /workspaces/odoo-ceo-release
git fetch origin arena/b6ab6e00-odoo-ceo-dashboard
git checkout --detach 7012ca4f782169206205d3973d0da344c201b295
export DEMO_HOME=/home/codespace/.local/share/odoo-ceo-demo

bash demo/scripts/stack.sh status
bash demo/scripts/stack.sh stop
source demo/scripts/common.sh
"$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -l "$POSTGRES_LOG" -w start
"$ODOO_VENV/bin/python" "$ODOO_SOURCE/odoo-bin" server \
  --config="$ODOO_CONFIG" \
  --database="$DB_NAME" \
  --addons-path="$ODOO_SOURCE/addons,$REPO_ROOT,$DEMO_DIR" \
  --data-dir="$ODOO_DATA" \
  --update=odoo_ceo_dashboard_public_demo \
  --stop-after-init \
  --no-http \
  --logfile="$LOG_ROOT/deploy-018-update.log"
bash demo/scripts/stack.sh start
bash demo/scripts/stack.sh health
```

If the update fails, do not run the fresh provisioner, `--init`, database creation/drop commands, activation methods, or any port-forwarding changes. Roll back the code and re-run the same targeted module update at the previous release:

```bash
set -Eeuo pipefail
cd /workspaces/odoo-ceo-release
git fetch origin arena/b6ab6e00-odoo-ceo-dashboard
git checkout --detach 91471fd8a5db399491c5bb44c75ba8c7709356d0
export DEMO_HOME=/home/codespace/.local/share/odoo-ceo-demo

bash demo/scripts/stack.sh stop
source demo/scripts/common.sh
"$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -l "$POSTGRES_LOG" -w start
"$ODOO_VENV/bin/python" "$ODOO_SOURCE/odoo-bin" server \
  --config="$ODOO_CONFIG" \
  --database="$DB_NAME" \
  --addons-path="$ODOO_SOURCE/addons,$REPO_ROOT,$DEMO_DIR" \
  --data-dir="$ODOO_DATA" \
  --update=odoo_ceo_dashboard_public_demo \
  --stop-after-init \
  --no-http \
  --logfile="$LOG_ROOT/deploy-018-rollback.log"
bash demo/scripts/stack.sh start
bash demo/scripts/stack.sh health
```

Rollback restores the previous source/module version in place; it does not restore, recreate, or reinitialize PostgreSQL or the Odoo filestore. Neither command calls the one-time activation method. The initialization routine only supplies missing defaults and preserves existing activation parameters; operators must still compare the target's persisted activation/expiry values before and after the maintenance window. If the service remains unhealthy, keep the data directories intact and investigate logs under `$DEMO_HOME/logs/`.

## Credentials

The provisioner generates independent random 256-bit hex values and stores them with mode `0600` under `$DEMO_HOME/secrets/`:

- `odoo_db_password` — PostgreSQL login for Odoo's restricted `odoo` DB role.
- `odoo_master_password` — Odoo database-manager master password (`admin_passwd`). Database listing/manager routes are disabled and Nginx denies them.
- `odoo_admin_password` — password for Odoo's `admin` login; the provisioner sets it while HTTP is disabled.

The Odoo config is also mode `0600`; do not check it, secrets, logs, database files, filestore, or backups into Git or paste their contents into chat. PostgreSQL's local administrative role is the current OS user via Unix-socket peer authentication; the Odoo application role is `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`, and `NOINHERIT`. PostgreSQL host authentication is SCRAM and listening is restricted to `127.0.0.1`.

## Read-only/public security and Nginx policy

1. Installation and request handling are hard-locked to `ceo_synthetic_showcase`.
2. Anonymous `base.public_user` is not a dashboard user. Public reads run through the dedicated `__ceo_public_demo_readonly__` identity with password `NULL`, `is_system=False`, and explicit read-only model ACLs.
3. HTTP routes use `readonly=True` and `save_session=False`; payload reads also enforce PostgreSQL `transaction_read_only=on` and ORM mutation guards.
4. Filters and routes are allowlisted; unknown/duplicate/out-of-range filters are rejected. Payload serialization removes database IDs, internal domains, navigation actions, and other non-public fields.
5. Nginx permits only `GET`/`HEAD`, `/ceo-demo`, `/ceo-demo/api/payload`, robots, and exact compiled asset/font paths. It rejects alternate database selection, blocks Odoo/RPC/admin/database routes by default, strips cookies, applies security headers and rate limits, and does not cache HTML/API responses. The asset MIME include is resolved relative to the Nginx prefix; the provisioner copies this file into `$NGINX_PREFIX/conf/` and tests it there.
6. Only Nginx has a loopback listener (`127.0.0.1:8080`). Odoo (`8069`, `8072`) and PostgreSQL (`5432`) remain internal. There is no `0.0.0.0` bind, external deployment, paid service, public forwarding, or public-port authorization in these scripts.

## Explicit one-time UTC activation (NOT performed during provisioning)

Installation creates `enabled=0` and `ttl_days=10` only; no activation timestamp or expiry is generated. A private model method requires Odoo superuser mode, exact database confirmation, a writable DB transaction, unused activation fields, fixed TTL 10, and Odoo/PostgreSQL UTC clocks within 60 seconds. The leading underscore prevents invocation through Odoo's external model-method RPC dispatcher. The activation method is only shown for a separately approved operator action and is **not** called by provisioning/start/restart.

**Do not run this command for DEPLOY-004. Do not activate the final demonstration period.** If a future operator explicitly authorizes activation, use a local shell only after clock/approval checks:

```sh
"$DEMO_HOME/venv/bin/python" \
  "$DEMO_HOME/src/odoo-599423c9973e54c4403b4401a3f3048e09a6c00e/odoo-bin" shell \
  --config="$DEMO_HOME/etc/odoo.conf" \
  --database=ceo_synthetic_showcase \
  --no-http <<'PY'
result = env['ceo.public.demo.service'].sudo()._activate_public_demo(
    'ceo_synthetic_showcase'
)
env.cr.commit()
print(result)
PY
```

The activated timestamp and expiry are persisted as UTC ISO-8601 `Z` values, exactly ten 24-hour days apart. The activation cannot be repeated or reset; database/parameter edits are not a renewal process. At every page/API request the service also compares Odoo and PostgreSQL UTC clocks; drift over 60 seconds fails closed with `503`. A future activation timestamp or an expired/invalid period fails closed with `410`. Keep the host clock synchronized to a reliable UTC time source; host timezone display settings do not replace correct wall-clock time.

Both Odoo and Nginx use `no-store`/cache-bypass for the page/API, so a warmed page or payload URL must return `410` after expiry, without a stale successful cached response. Static, allowlisted assets contain no showcase payload and are not the access gate.

## Prior reports and current release gate

`verification/DEPLOY-002-VERIFICATION.md` and `verification/DEPLOY-003-RELEASE-READINESS.md` are historical records of the earlier dynamic-expiry implementation and Arena tests. DEPLOY-004 supersedes their deployment assumptions with explicit disabled-by-default activation and portable paths; their original files are preserved. See [`verification/DEPLOY-004-PORTABLE-DEPLOYMENT.md`](verification/DEPLOY-004-PORTABLE-DEPLOYMENT.md) for the A–J report, including what is verified in Arena versus **NOT VERIFIED/BLOCKED** for Codespaces. No public forwarding, external deployment, or final-period activation is performed here.
