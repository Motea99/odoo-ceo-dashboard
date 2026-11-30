#!/usr/bin/env bash
# Fresh Linux x86_64 provisioning only. This never enables the public demo.
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=common.sh
. "$SCRIPT_DIR/common.sh"

PYTHON_BIN="${PYTHON_BIN:-python3.12}"
BUILD_JOBS="${BUILD_JOBS:-2}"
NGINX_SOURCE="$SOURCE_ROOT/nginx-$NGINX_VERSION"
PCRE2_SOURCE="$SOURCE_ROOT/pcre2-$PCRE2_VERSION"
ODOO_ARCHIVE="$SOURCE_CACHE/odoo-$ODOO_COMMIT.tar.gz"
NGINX_ARCHIVE="$SOURCE_CACHE/nginx-$NGINX_VERSION.tar.gz"
PCRE2_ARCHIVE="$SOURCE_CACHE/pcre2-$PCRE2_VERSION.tar.gz"
PG_WAS_STARTED=0

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

need_command() {
    command -v "$1" >/dev/null 2>&1 || fail "required command not found: $1"
}

verify_runtime() {
    [[ "$(uname -s)" == Linux ]] || fail "portable bundle supports Linux only"
    [[ "$(uname -m)" == x86_64 ]] || fail "pinned PostgreSQL binary package requires Linux x86_64"
    [[ "$EUID" -ne 0 ]] || fail "run as an unprivileged user, not root"
    [[ "$BUILD_JOBS" =~ ^[1-8]$ ]] || fail "BUILD_JOBS must be an integer from 1 to 8"

    for tool in curl sha256sum tar gcc make perl node npm; do
        need_command "$tool"
    done
    need_command "$PYTHON_BIN"

    local python_version node_major
    python_version="$($PYTHON_BIN -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
    [[ "$python_version" == 3.12 ]] || fail "Odoo bundle is pinned to Python 3.12; found $python_version"
    "$PYTHON_BIN" -c 'import venv, ssl' || fail "Python venv and SSL support are required"
    node_major="$(node -p 'process.versions.node.split(".")[0]')"
    [[ "$node_major" =~ ^[0-9]+$ ]] && (( node_major >= 16 )) || fail "Node.js >=16 is required by the pinned PostgreSQL package"

    case "$DEMO_HOME$REPO_ROOT" in
        *$'\n'*|*','*|*"'"*) fail "DEMO_HOME/repository paths cannot contain newline, comma, or apostrophe characters" ;;
    esac
    case "$DEMO_HOME/" in
        "$REPO_ROOT/"*|"$DEMO_DIR/"*) fail "DEMO_HOME must be outside the Git checkout so databases/secrets stay out of Git" ;;
    esac
    [[ "$DEMO_HOME" == /* ]] || fail "DEMO_HOME must resolve to an absolute path"

    [[ ! -e "$POSTGRES_DATA/PG_VERSION" ]] || fail "PostgreSQL data already exists at $POSTGRES_DATA; refusing to initialize or reset it"
    [[ ! -e "$ODOO_CONFIG" ]] || fail "Odoo config already exists at $ODOO_CONFIG; use the existing deployment without rerunning provisioning"
    [[ ! -e "$STATE_ROOT/provisioned" ]] || fail "deployment marker already exists; use scripts/stack.sh for service control"

    # Avoid colliding with existing services on any fixed loopback listener.
    "$PYTHON_BIN" - <<'PY'
import os
import socket
ports = {
    "PostgreSQL": int(os.environ["PG_PORT"]),
    "Odoo HTTP": int(os.environ["ODOO_PORT"]),
    "Odoo gevent": int(os.environ["ODOO_GEVENT_PORT"]),
    "Nginx": int(os.environ["NGINX_PORT"]),
}
for service, port in ports.items():
    with socket.socket() as sock:
        sock.settimeout(0.5)
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(
                f"ERROR: 127.0.0.1:{port} is already in use ({service}); "
                "refusing to collide with another service."
            )
PY
}

download_verified() {
    local url="$1" expected_sha="$2" destination="$3" temporary
    mkdir -p "$(dirname -- "$destination")"
    if [[ -f "$destination" ]]; then
        printf '%s  %s\n' "$expected_sha" "$destination" | sha256sum --check --status \
            || fail "cached archive checksum mismatch: $destination (preserved; inspect it manually)"
        printf 'Verified cached %s\n' "$(basename -- "$destination")"
        return
    fi

    temporary="$(mktemp "${destination}.part.XXXXXX")"
    curl --fail --location --retry 3 --retry-all-errors --connect-timeout 15 --max-time 900 \
        --silent --show-error "$url" --output "$temporary"
    printf '%s  %s\n' "$expected_sha" "$temporary" | sha256sum --check --status \
        || fail "download checksum mismatch for $url"
    mv -- "$temporary" "$destination"
    printf 'Downloaded and SHA-256 verified %s\n' "$(basename -- "$destination")"
}

extract_pinned_source() {
    local archive="$1" destination="$2" revision="$3" required_file="$4" temporary
    if [[ -d "$destination" ]]; then
        [[ -f "$destination/.deploy004-source-revision" ]] \
            || fail "unmarked source directory exists; refusing to overwrite: $destination"
        [[ "$(<"$destination/.deploy004-source-revision")" == "$revision" ]] \
            || fail "source revision mismatch in $destination"
        [[ -f "$destination/$required_file" ]] || fail "source tree is incomplete: $destination"
        printf 'Verified existing source %s (%s)\n' "$(basename -- "$destination")" "$revision"
        return
    fi

    temporary="$(mktemp -d "$SOURCE_ROOT/.extract.XXXXXX")"
    tar -xzf "$archive" --strip-components=1 -C "$temporary"
    [[ -f "$temporary/$required_file" ]] || fail "expected source file not found in $archive: $required_file"
    printf '%s\n' "$revision" > "$temporary/.deploy004-source-revision"
    mv -- "$temporary" "$destination"
    printf 'Extracted pinned source %s (%s)\n' "$(basename -- "$destination")" "$revision"
}

stop_postgres_on_exit() {
    local result=$?
    trap - EXIT
    if (( PG_WAS_STARTED )); then
        "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -m fast -w stop >/dev/null 2>&1 || {
            printf 'WARNING: PostgreSQL shutdown needs attention; inspect %s\n' "$POSTGRES_LOG" >&2
            result=1
        }
    fi
    exit "$result"
}

verify_runtime
umask 077
mkdir -p "$DEMO_HOME" "$SOURCE_CACHE" "$SOURCE_ROOT" "$BUILD_ROOT" \
    "$OPT_ROOT" "$DATA_ROOT" "$RUN_ROOT" "$LOG_ROOT" "$ETC_ROOT" \
    "$SECRET_ROOT" "$STATE_ROOT" "$POSTGRES_SOCKET"
chmod 700 "$DEMO_HOME" "$SECRET_ROOT" "$DATA_ROOT" "$RUN_ROOT" "$LOG_ROOT" "$ETC_ROOT" "$STATE_ROOT"

# Odoo Community 20.0 source snapshot, pinned to the verified GitHub commit.
download_verified \
    "https://codeload.github.com/odoo/odoo/tar.gz/$ODOO_COMMIT" \
    "$ODOO_ARCHIVE_SHA256" "$ODOO_ARCHIVE"
extract_pinned_source "$ODOO_ARCHIVE" "$ODOO_SOURCE" "$ODOO_COMMIT" "odoo-bin"
printf '%s  %s\n' "$ODOO_REQUIREMENTS_SHA256" "$ODOO_SOURCE/requirements.txt" | sha256sum --check --status \
    || fail "Odoo requirements.txt does not match the reviewed pinned SHA-256"

# PostgreSQL 16.16 binaries are distributed as a pinned NPM package. NPM verifies
# the lockfile's SHA-512 integrity; its install hook is suppressed and audited
# relative symlinks are recreated by our small, path-checked helper.
mkdir -p "$POSTGRES_PACKAGE_ROOT"
cp "$DEMO_DIR/provision/postgres/package.json" "$POSTGRES_PACKAGE_ROOT/package.json"
cp "$DEMO_DIR/provision/postgres/package-lock.json" "$POSTGRES_PACKAGE_ROOT/package-lock.json"
npm ci --prefix "$POSTGRES_PACKAGE_ROOT" --ignore-scripts --no-audit --no-fund
"$PYTHON_BIN" "$SCRIPT_DIR/hydrate_postgres_symlinks.py" "$POSTGRES_PACKAGE"
pg_version="$($POSTGRES_BIN/postgres --version)"
[[ "$pg_version" == "postgres (PostgreSQL) $POSTGRES_SERVER_VERSION" ]] \
    || fail "pinned PostgreSQL runtime mismatch: $pg_version"

# Install the exact upstream Python requirement file into an isolated environment.
if [[ ! -x "$ODOO_VENV/bin/python" ]]; then
    "$PYTHON_BIN" -m venv "$ODOO_VENV"
fi
"$ODOO_VENV/bin/python" -m pip install --disable-pip-version-check --no-cache-dir \
    -r "$ODOO_SOURCE/requirements.txt"
"$ODOO_VENV/bin/python" -m pip check

# Build a relocatable Nginx binary with PCRE2 from source. TLS and gzip modules
# are deliberately omitted: the checked-in proxy is loopback-only and does not
# terminate public TLS or use compression. PCRE JIT is omitted; it is not needed.
download_verified \
    "https://codeload.github.com/nginx/nginx/tar.gz/$NGINX_COMMIT" \
    "$NGINX_ARCHIVE_SHA256" "$NGINX_ARCHIVE"
download_verified \
    "https://codeload.github.com/PCRE2Project/pcre2/tar.gz/$PCRE2_COMMIT" \
    "$PCRE2_ARCHIVE_SHA256" "$PCRE2_ARCHIVE"
extract_pinned_source "$NGINX_ARCHIVE" "$NGINX_SOURCE" "$NGINX_COMMIT" "auto/configure"
extract_pinned_source "$PCRE2_ARCHIVE" "$PCRE2_SOURCE" "$PCRE2_COMMIT" "configure"

if [[ ! -x "$NGINX_BINARY" ]]; then
    mkdir -p "$BUILD_ROOT/nginx-$NGINX_VERSION"
    if [[ -e "$BUILD_ROOT/nginx-$NGINX_VERSION/auto" ]]; then
        fail "partial Nginx build tree exists; choose a new DEMO_HOME rather than deleting state"
    fi
    cp -a "$NGINX_SOURCE/." "$BUILD_ROOT/nginx-$NGINX_VERSION/"
    (
        cd "$BUILD_ROOT/nginx-$NGINX_VERSION"
        ./auto/configure \
            --prefix="$NGINX_PREFIX" \
            --with-pcre="$PCRE2_SOURCE" \
            --without-http_gzip_module
        make -j"$BUILD_JOBS"
        make install
    )
fi
nginx_version="$($NGINX_BINARY -v 2>&1)"
[[ "$nginx_version" == "nginx version: nginx/$NGINX_VERSION" ]] \
    || fail "pinned Nginx runtime mismatch: $nginx_version"
mkdir -p "$NGINX_PREFIX/run" "$NGINX_LOG" \
    "$NGINX_PREFIX/temp/client_body" "$NGINX_PREFIX/temp/proxy" \
    "$NGINX_PREFIX/temp/fastcgi" "$NGINX_PREFIX/temp/uwsgi" "$NGINX_PREFIX/temp/scgi"
install -m 0644 "$DEMO_DIR/nginx/ceo_public_demo.conf" "$NGINX_CONFIG"
"$NGINX_BINARY" -p "$NGINX_PREFIX/" -c conf/ceo_public_demo.conf -t

# Initialize a private PostgreSQL cluster exactly once. It listens only on IPv4
# loopback; local administration uses Unix-socket peer authentication.
"$POSTGRES_BIN/initdb" -D "$POSTGRES_DATA" \
    --username="$(id -un)" \
    --auth-local=peer \
    --auth-host=scram-sha-256 \
    --encoding=UTF8 \
    --locale=C.UTF-8
cat >> "$POSTGRES_DATA/postgresql.conf" <<EOF

# DEPLOY-004 portable demo: local-only service endpoints.
listen_addresses = '127.0.0.1'
port = $PG_PORT
unix_socket_directories = '$POSTGRES_SOCKET'
password_encryption = 'scram-sha-256'
EOF

trap stop_postgres_on_exit EXIT
"$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -l "$POSTGRES_LOG" -w start
PG_WAS_STARTED=1

export PG_ADMIN_USER="$(id -un)"
"$ODOO_VENV/bin/python" "$SCRIPT_DIR/prepare_demo_database.py"

MODULES='base,web,mail,account,crm,project,sale_management,sale_project,purchase,purchase_stock,project_purchase,stock,hr,hr_skills,l10n_us,odoo_ceo_dashboard,odoo_ceo_dashboard_public_demo'
"$ODOO_VENV/bin/python" "$ODOO_SOURCE/odoo-bin" server \
    --config="$ODOO_CONFIG" \
    --database="$DB_NAME" \
    --addons-path="$ODOO_SOURCE/addons,$REPO_ROOT,$DEMO_DIR" \
    --data-dir="$ODOO_DATA" \
    --init="$MODULES" \
    --with-demo \
    --stop-after-init \
    --no-http \
    --logfile="$LOG_ROOT/initial-install.log"
SHOWCASE_SEED_CHECK="$SCRIPT_DIR/verify_showcase_seed.py" \
    "$ODOO_VENV/bin/python" "$ODOO_SOURCE/odoo-bin" shell \
    --config="$ODOO_CONFIG" \
    --database="$DB_NAME" \
    --no-http <<'PY'
import os
from runpy import run_path
run_path(os.environ["SHOWCASE_SEED_CHECK"], init_globals={"env": env})
PY
ODOO_ADMIN_PASSWORD="$(<"$ODOO_ADMIN_PASSWORD_FILE")" \
    "$ODOO_VENV/bin/python" "$ODOO_SOURCE/odoo-bin" shell \
    --config="$ODOO_CONFIG" \
    --database="$DB_NAME" \
    --no-http <<'PY'
import os
env.ref('base.user_admin').sudo().write({
    'password': os.environ['ODOO_ADMIN_PASSWORD'],
})
env.cr.commit()
print('Set a random private password for Odoo login admin.')
PY
"$ODOO_VENV/bin/python" "$SCRIPT_DIR/verify_demo_disabled.py"

"$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -m fast -w stop
PG_WAS_STARTED=0
printf 'Odoo %s, PostgreSQL %s, and Nginx %s provisioned. No service remains running; public demo is disabled.\n' \
    "$ODOO_COMMIT" "$POSTGRES_SERVER_VERSION" "$NGINX_VERSION"
printf 'Private data/config/logs are under %s. Use scripts/stack.sh for controlled loopback startup.\n' "$DEMO_HOME"
{
    printf 'odoo_commit=%s\n' "$ODOO_COMMIT"
    printf 'odoo_archive_sha256=%s\n' "$ODOO_ARCHIVE_SHA256"
    printf 'postgres_server_version=%s\n' "$POSTGRES_SERVER_VERSION"
    printf 'postgres_npm_version=%s\n' "$POSTGRES_NPM_VERSION"
    printf 'nginx_version=%s\n' "$NGINX_VERSION"
    printf 'nginx_commit=%s\n' "$NGINX_COMMIT"
    printf 'pcre2_version=%s\n' "$PCRE2_VERSION"
    printf 'pcre2_commit=%s\n' "$PCRE2_COMMIT"
    printf 'provisioned_at_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'activation=disabled\n'
} > "$STATE_ROOT/provisioned"
chmod 600 "$STATE_ROOT/provisioned"
trap - EXIT
