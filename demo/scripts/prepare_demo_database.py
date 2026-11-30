#!/usr/bin/env python3
"""Create a least-privilege PostgreSQL role/database and private Odoo config."""

from pathlib import Path
import os
import re
import secrets
import stat
import sys

import psycopg2
from psycopg2 import sql


DB_NAME = "ceo_synthetic_showcase"
DB_USER = "odoo"
SECRET_RE = re.compile(r"^[0-9a-f]{64}$")


def env_path(name):
    try:
        return Path(os.environ[name]).resolve()
    except KeyError as exc:
        raise SystemExit(f"missing required environment variable: {name}") from exc


def read_secret(path):
    if not path.is_file():
        return None
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise SystemExit(f"secret file permissions must be 0600: {path}")
    value = path.read_text(encoding="ascii").strip()
    if not SECRET_RE.fullmatch(value):
        raise SystemExit(f"secret file has an unexpected format: {path}")
    return value


def create_secret(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(value + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def write_config_once(path, content):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists():
        if path.read_text(encoding="utf-8") != content:
            raise SystemExit(
                f"refusing to replace an existing Odoo config; inspect it manually: {path}"
            )
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise SystemExit(f"Odoo config permissions must be 0600: {path}")
        return

    temporary = path.with_name(path.name + f".tmp-{os.getpid()}")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def main():
    demo_home = env_path("DEMO_HOME")
    socket_dir = env_path("POSTGRES_SOCKET")
    odoo_source = env_path("ODOO_SOURCE")
    odoo_data = env_path("ODOO_DATA")
    repo_root = env_path("REPO_ROOT")
    demo_dir = env_path("DEMO_DIR")
    logs_dir = env_path("LOG_ROOT")
    config_path = env_path("ODOO_CONFIG")
    db_password_path = env_path("ODOO_DB_PASSWORD_FILE")
    master_password_path = env_path("ODOO_MASTER_PASSWORD_FILE")
    admin_password_path = env_path("ODOO_ADMIN_PASSWORD_FILE")

    if not socket_dir.is_dir():
        raise SystemExit(f"PostgreSQL socket directory does not exist: {socket_dir}")
    if not (odoo_source / "odoo-bin").is_file():
        raise SystemExit(f"Odoo source is missing: {odoo_source}")
    for path in (demo_home, odoo_data, logs_dir):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)

    db_password = read_secret(db_password_path)
    master_password = read_secret(master_password_path)
    admin_password = read_secret(admin_password_path)
    secret_values = (db_password, master_password, admin_password)

    # A role/database without its generated password files is never repaired by
    # guessing or rotating credentials. This makes reruns fail closed.
    admin_user = os.environ.get("PG_ADMIN_USER") or os.environ.get("USER")
    if not admin_user:
        raise SystemExit("cannot determine the local PostgreSQL peer-authenticated admin role")

    with psycopg2.connect(
        dbname="postgres",
        user=admin_user,
        host=str(socket_dir),
        port=int(os.environ.get("PG_PORT", "5432")),
        connect_timeout=5,
    ) as admin_conn:
        with admin_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (DB_USER,))
            role_exists = cur.fetchone() is not None
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
            database_exists = cur.fetchone() is not None

        if (role_exists or database_exists) and any(value is None for value in secret_values):
            raise SystemExit(
                "PostgreSQL role/database exists but a required private password file is missing; "
                "refusing to reset credentials or alter the showcase database."
            )
        if any(value is None for value in secret_values) and any(value is not None for value in secret_values):
            raise SystemExit("some secret files are missing; refusing an incomplete provisioning state")
        if db_password is None:
            db_password = secrets.token_hex(32)
            master_password = secrets.token_hex(32)
            admin_password = secrets.token_hex(32)
            create_secret(db_password_path, db_password)
            create_secret(master_password_path, master_password)
            create_secret(admin_password_path, admin_password)

        with admin_conn.cursor() as cur:
            cur.execute(
                "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
                "rolreplication, rolbypassrls, rolinherit "
                "FROM pg_roles WHERE rolname = %s",
                (DB_USER,),
            )
            role = cur.fetchone()
            if role is None:
                create_role = sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}"
                ).format(sql.Identifier(DB_USER), sql.Literal(db_password))
                cur.execute(create_role)
            elif role != (True, False, False, False, False, False, False):
                raise SystemExit(
                    "existing PostgreSQL role 'odoo' is not the required unprivileged login; "
                    "refusing to modify it."
                )
            cur.execute(
                "SELECT parent.rolname FROM pg_auth_members membership "
                "JOIN pg_roles parent ON parent.oid = membership.roleid "
                "JOIN pg_roles member ON member.oid = membership.member "
                "WHERE member.rolname = %s",
                (DB_USER,),
            )
            if cur.fetchall():
                raise SystemExit("PostgreSQL role 'odoo' has role memberships; refusing elevated access")
        admin_conn.commit()

        with admin_conn.cursor() as cur:
            cur.execute("SELECT datdba FROM pg_database WHERE datname = %s", (DB_NAME,))
            database_owner = cur.fetchone()
        if database_owner is None:
            create_conn = psycopg2.connect(
                dbname="postgres",
                user=admin_user,
                host=str(socket_dir),
                port=int(os.environ.get("PG_PORT", "5432")),
                connect_timeout=5,
            )
            create_conn.autocommit = True
            try:
                with create_conn.cursor() as cur:
                    cur.execute(
                        sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(
                            sql.Identifier(DB_NAME),
                            sql.Identifier(DB_USER),
                        )
                    )
            finally:
                create_conn.close()
        else:
            with admin_conn.cursor() as cur:
                cur.execute("SELECT oid FROM pg_roles WHERE rolname = %s", (DB_USER,))
                expected_owner = cur.fetchone()[0]
            if database_owner[0] != expected_owner:
                raise SystemExit(
                    "existing showcase database is not owned by PostgreSQL role 'odoo'; "
                    "refusing to change its owner."
                )

    # Verify the non-superuser network credential before writing Odoo's config.
    with psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=db_password,
        host="127.0.0.1",
        port=int(os.environ.get("PG_PORT", "5432")),
        connect_timeout=5,
        sslmode="disable",
    ) as app_conn:
        with app_conn.cursor() as cur:
            cur.execute("SELECT current_user, current_database(), host(inet_server_addr())")
            current_user, current_database, server_address = cur.fetchone()
            if (current_user, current_database, server_address) != (DB_USER, DB_NAME, "127.0.0.1"):
                raise SystemExit("PostgreSQL application login or loopback bind verification failed")

    addons_path = f"{odoo_source / 'addons'},{repo_root},{demo_dir}"
    options = {
        "admin_passwd": master_password,
        "addons_path": addons_path,
        "data_dir": str(odoo_data),
        "db_host": "127.0.0.1",
        "db_port": os.environ.get("PG_PORT", "5432"),
        "db_user": DB_USER,
        "db_password": db_password,
        "db_name": DB_NAME,
        "dbfilter": f"^{DB_NAME}$",
        "list_db": "False",
        "http_interface": "127.0.0.1",
        "http_port": os.environ.get("ODOO_PORT", "8069"),
        "gevent_port": os.environ.get("ODOO_GEVENT_PORT", "8072"),
        "proxy_mode": "True",
        "max_cron_threads": "0",
        "log_level": "info",
        "logfile": str(logs_dir / "odoo.log"),
    }
    config_content = "[options]\n" + "".join(
        f"{key} = {value}\n" for key, value in options.items()
    )
    write_config_once(config_path, config_content)

    os.chmod(db_password_path, 0o600)
    os.chmod(master_password_path, 0o600)
    os.chmod(config_path, 0o600)
    print(f"Created/verified loopback-only PostgreSQL database {DB_NAME} as role {DB_USER}.")
    print(f"Wrote private Odoo config: {config_path}")
    print("PostgreSQL application role is NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION, and NOINHERIT.")


if __name__ == "__main__":
    try:
        main()
    except psycopg2.Error as exc:
        print(f"PostgreSQL provisioning failed: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
