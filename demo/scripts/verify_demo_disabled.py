#!/usr/bin/env python3
"""Read-only post-install check: provisioning must leave activation disabled."""

from pathlib import Path
import os
import sys

import psycopg2


DB_NAME = "ceo_synthetic_showcase"
PARAMS = (
    "ceo_public_demo.enabled",
    "ceo_public_demo.deployed_at",
    "ceo_public_demo.ttl_days",
    "ceo_public_demo.expires_at",
)


def main():
    home = Path(os.environ["DEMO_HOME"])
    password_path = home / "secrets" / "odoo_db_password"
    password = password_path.read_text(encoding="ascii").strip()
    with psycopg2.connect(
        dbname=DB_NAME,
        user="odoo",
        password=password,
        host="127.0.0.1",
        port=int(os.environ.get("PG_PORT", "5432")),
        connect_timeout=5,
        sslmode="disable",
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT key, value FROM ir_config_parameter WHERE key = ANY(%s)",
                (list(PARAMS),),
            )
            values = dict(cur.fetchall())

    if values.get("ceo_public_demo.enabled") != "0":
        raise SystemExit(f"expected public demo disabled, got {values.get('ceo_public_demo.enabled')!r}")
    if values.get("ceo_public_demo.ttl_days") != "10":
        raise SystemExit(f"expected fixed TTL 10, got {values.get('ceo_public_demo.ttl_days')!r}")
    if values.get("ceo_public_demo.deployed_at") or values.get("ceo_public_demo.expires_at"):
        raise SystemExit("activation timestamps must be empty after initial provisioning")
    print(f"PASS: {DB_NAME} provisioned disabled; fixed TTL=10; no activation timestamps.")


if __name__ == "__main__":
    main()
