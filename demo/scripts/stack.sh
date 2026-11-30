#!/usr/bin/env bash
# Start/stop/status/health controls. All listeners stay on IPv4 loopback.
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=common.sh
. "$SCRIPT_DIR/common.sh"

usage() {
    cat <<'EOF'
Usage: demo/scripts/stack.sh {start|stop|restart|status|health|logs|nginx-test}

The script manages only the private DEPLOY-004 instance under DEMO_HOME.
It does not activate the demonstration, enable forwarding, or expose Odoo/PostgreSQL.
EOF
}

require_provisioned() {
    [[ -f "$STATE_ROOT/provisioned" ]] || {
        printf 'Not provisioned. Run demo/scripts/provision-portable.sh once on a supported Linux x86_64 host.\n' >&2
        exit 1
    }
}

process_is_running() {
    local pid_file="$1" pid
    [[ -f "$pid_file" ]] || return 1
    pid="$(<"$pid_file")"
    [[ "$pid" =~ ^[0-9]+$ ]] || return 1
    kill -0 "$pid" 2>/dev/null
}

wait_for_url() {
    local url="$1" expected="$2" pid="$3" attempt status
    for attempt in $(seq 1 60); do
        status="$(curl --silent --show-error --max-time 2 -o /dev/null -w '%{http_code}' "$url" 2>/dev/null || true)"
        if [[ "$status" == "$expected" ]]; then
            return 0
        fi
        if [[ -n "$pid" ]] && ! kill -0 "$pid" 2>/dev/null; then
            return 1
        fi
        sleep 1
    done
    return 1
}

start_postgres() {
    if "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" status >/dev/null 2>&1; then
        printf 'PostgreSQL already running (cluster %s).\n' "$POSTGRES_DATA"
        return
    fi
    "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -l "$POSTGRES_LOG" -w start
}

start_odoo() {
    if process_is_running "$ODOO_PIDFILE"; then
        printf 'Odoo already running (PID %s).\n' "$(<"$ODOO_PIDFILE")"
        return
    fi
    if [[ -f "$ODOO_PIDFILE" ]]; then
        rm -f -- "$ODOO_PIDFILE"
    fi

    nohup "$ODOO_VENV/bin/python" "$ODOO_SOURCE/odoo-bin" server \
        --config="$ODOO_CONFIG" \
        --database="$DB_NAME" \
        --db-filter="^$DB_NAME$" \
        --no-database-list \
        --http-interface=127.0.0.1 \
        --http-port="$ODOO_PORT" \
        --gevent-port="$ODOO_GEVENT_PORT" \
        --proxy-mode \
        --pidfile="$ODOO_PIDFILE" \
        --logfile="$ODOO_LOG" \
        >> "$LOG_ROOT/odoo-launch.log" 2>&1 &
    local pid=$!
    for _ in $(seq 1 60); do
        if [[ -f "$ODOO_PIDFILE" ]] && wait_for_url "http://127.0.0.1:$ODOO_PORT/web/health" 200 "$pid"; then
            printf 'Odoo healthy on 127.0.0.1:%s (PID %s).\n' "$ODOO_PORT" "$pid"
            return
        fi
        if ! kill -0 "$pid" 2>/dev/null; then
            break
        fi
        sleep 1
    done
    tail -n 80 "$ODOO_LOG" "$LOG_ROOT/odoo-launch.log" 2>/dev/null || true
    printf 'Odoo failed its local /web/health check.\n' >&2
    exit 1
}

start_nginx() {
    "$NGINX_BINARY" -p "$NGINX_PREFIX/" -c conf/ceo_public_demo.conf -t
    if [[ -f "$NGINX_PREFIX/run/nginx.pid" ]] && kill -0 "$(<"$NGINX_PREFIX/run/nginx.pid")" 2>/dev/null; then
        printf 'Nginx already running (PID %s).\n' "$(<"$NGINX_PREFIX/run/nginx.pid")"
        return
    fi
    "$NGINX_BINARY" -p "$NGINX_PREFIX/" -c conf/ceo_public_demo.conf
    for _ in $(seq 1 30); do
        if curl --silent --show-error --max-time 2 -o /dev/null http://127.0.0.1:"$NGINX_PORT"/robots.txt 2>/dev/null; then
            printf 'Nginx listening on 127.0.0.1:%s only.\n' "$NGINX_PORT"
            return
        fi
        sleep 1
    done
    tail -n 80 "$NGINX_LOG/error.log" 2>/dev/null || true
    printf 'Nginx failed its loopback listener check.\n' >&2
    exit 1
}

stop_nginx() {
    local pid_file="$NGINX_PREFIX/run/nginx.pid" pid
    [[ -f "$pid_file" ]] || return 0
    pid="$(<"$pid_file")"
    if [[ ! "$pid" =~ ^[0-9]+$ ]] || ! kill -0 "$pid" 2>/dev/null; then
        printf 'Nginx PID file is stale; not signalling another process: %s\n' "$pid_file" >&2
        return 1
    fi
    "$NGINX_BINARY" -p "$NGINX_PREFIX/" -c conf/ceo_public_demo.conf -s quit
    for _ in $(seq 1 30); do
        kill -0 "$pid" 2>/dev/null || return 0
        sleep 1
    done
    printf 'Nginx did not stop within 30 seconds.\n' >&2
    return 1
}

stop_odoo() {
    local pid_file="$ODOO_PIDFILE" pid command_line
    [[ -f "$pid_file" ]] || return 0
    pid="$(<"$pid_file")"
    if [[ ! "$pid" =~ ^[0-9]+$ ]] || ! kill -0 "$pid" 2>/dev/null; then
        printf 'Odoo PID file is stale; not signalling another process: %s\n' "$pid_file" >&2
        return 1
    fi
    [[ -r "/proc/$pid/cmdline" ]] || {
        printf 'Cannot validate Odoo PID %s; not signalling it.\n' "$pid" >&2
        return 1
    }
    command_line="$(tr '\0' ' ' < "/proc/$pid/cmdline")"
    [[ "$command_line" == *"$ODOO_SOURCE/odoo-bin"* ]] || {
        printf 'PID %s is not the pinned Odoo command; refusing to signal it.\n' "$pid" >&2
        return 1
    }
    kill -TERM "$pid"
    for _ in $(seq 1 60); do
        kill -0 "$pid" 2>/dev/null || return 0
        sleep 1
    done
    printf 'Odoo did not stop within 60 seconds; PostgreSQL will be left running.\n' >&2
    return 1
}

stop_stack() {
    stop_nginx
    stop_odoo
    if "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" status >/dev/null 2>&1; then
        "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" -m fast -w stop
    else
        printf 'PostgreSQL is already stopped.\n'
    fi
}

health_check() {
    local header_file status
    require_provisioned
    "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" status >/dev/null
    "$ODOO_VENV/bin/python" - <<'PY'
import os
from pathlib import Path
import psycopg2
password = Path(os.environ["ODOO_DB_PASSWORD_FILE"]).read_text(encoding="ascii").strip()
with psycopg2.connect(
    dbname=os.environ["DB_NAME"],
    user=os.environ["DB_USER"],
    password=password,
    host="127.0.0.1",
    port=int(os.environ["PG_PORT"]),
    connect_timeout=5,
    sslmode="disable",
) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT current_user, current_database(), host(inet_server_addr())")
        row = cur.fetchone()
        if row != (os.environ["DB_USER"], os.environ["DB_NAME"], "127.0.0.1"):
            raise SystemExit(f"unexpected PostgreSQL health result: {row!r}")
print("PASS: PostgreSQL application login is loopback-only and non-superuser.")
PY
    curl --fail --silent --show-error --max-time 5 \
        "http://127.0.0.1:$ODOO_PORT/web/health" >/dev/null
    printf 'PASS: Odoo /web/health on 127.0.0.1:%s.\n' "$ODOO_PORT"
    "$NGINX_BINARY" -p "$NGINX_PREFIX/" -c conf/ceo_public_demo.conf -t
    header_file="$(mktemp)"
    status="$(curl --silent --show-error --max-time 10 -D "$header_file" -o /dev/null \
        -w '%{http_code}' "http://127.0.0.1:$NGINX_PORT/ceo-demo" || true)"
    case "$status" in
        200|410) ;;
        *)
            cat "$header_file" >&2 || true
            rm -f -- "$header_file"
            printf 'Nginx demo endpoint returned %s (expected 200 or disabled/expired 410).\n' "$status" >&2
            return 1
            ;;
    esac
    grep -Eiq '^Cache-Control:.*no-store' "$header_file" || {
        rm -f -- "$header_file"
        printf 'Nginx response missing no-store cache protection.\n' >&2
        return 1
    }
    if grep -Eiq '^Set-Cookie:.*session_id=' "$header_file"; then
        rm -f -- "$header_file"
        printf 'Nginx demo response unexpectedly set an Odoo session cookie.\n' >&2
        return 1
    fi
    rm -f -- "$header_file"
    printf 'PASS: Nginx /ceo-demo returned %s with no-store and no Odoo session cookie.\n' "$status"
}

status_report() {
    require_provisioned
    if "$POSTGRES_BIN/pg_ctl" -D "$POSTGRES_DATA" status >/dev/null 2>&1; then
        printf 'PostgreSQL: running, bound by config to 127.0.0.1:%s\n' "$PG_PORT"
    else
        printf 'PostgreSQL: stopped\n'
    fi
    if process_is_running "$ODOO_PIDFILE"; then
        printf 'Odoo: running, HTTP 127.0.0.1:%s; gevent 127.0.0.1:%s (internal)\n' "$ODOO_PORT" "$ODOO_GEVENT_PORT"
    else
        printf 'Odoo: stopped\n'
    fi
    if [[ -f "$NGINX_PREFIX/run/nginx.pid" ]] && kill -0 "$(<"$NGINX_PREFIX/run/nginx.pid")" 2>/dev/null; then
        printf 'Nginx: running, bound by checked-in policy to 127.0.0.1:%s\n' "$NGINX_PORT"
    else
        printf 'Nginx: stopped\n'
    fi
    printf 'Public forwarding: not configured or enabled by these scripts.\n'
}

logs_report() {
    require_provisioned
    for log in "$POSTGRES_LOG" "$ODOO_LOG" "$LOG_ROOT/odoo-launch.log" "$LOG_ROOT/initial-install.log" "$NGINX_LOG/access.log" "$NGINX_LOG/error.log"; do
        [[ -f "$log" ]] || continue
        printf '\n--- %s ---\n' "$log"
        tail -n 80 "$log"
    done
}

command="${1:-}"
case "$command" in
    start)
        require_provisioned
        start_postgres
        start_odoo
        start_nginx
        health_check
        ;;
    stop)
        require_provisioned
        stop_stack
        ;;
    restart)
        require_provisioned
        stop_stack
        start_postgres
        start_odoo
        start_nginx
        health_check
        ;;
    status)
        status_report
        ;;
    health)
        health_check
        ;;
    logs)
        logs_report
        ;;
    nginx-test)
        require_provisioned
        "$NGINX_BINARY" -p "$NGINX_PREFIX/" -c conf/ceo_public_demo.conf -t
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac
