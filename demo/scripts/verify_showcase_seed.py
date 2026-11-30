#!/usr/bin/env python3
"""Verify pinned Odoo demo fixtures populate the isolated showcase database.

Run this file inside ``odoo-bin shell`` with its ``env`` global supplied. The
seed itself is Odoo Community's bundled demo data from the commit pinned in
versions.env; this verifier intentionally creates or modifies no records.
"""

import json


DB_NAME = "ceo_synthetic_showcase"
REQUIRED_MODELS = (
    "crm.lead",
    "project.task",
    "sale.order",
    "purchase.order",
    "stock.picking",
    "hr.employee",
    "hr.department",
    "mail.activity",
)
REQUIRED_HIGHLIGHTS = ("sales", "purchases", "inventory", "crm", "projects")


def verify_showcase_seed(env):
    if env.cr.dbname != DB_NAME:
        raise SystemExit(f"showcase seed verification is restricted to {DB_NAME}")

    demo_module_count = env["ir.module.module"].sudo().search_count(
        [("state", "=", "installed"), ("demo", "=", True)]
    )
    if demo_module_count < 1:
        raise SystemExit("no installed Odoo modules are marked as carrying demo fixtures")
    if not env.ref("base.user_demo", raise_if_not_found=False):
        raise SystemExit("the pinned base demo fixture user is missing")

    company = env.ref("base.main_company")
    dashboard = (
        env["ceo.dashboard.service"]
        .with_user(env.ref("base.user_admin"))
        .with_company(company)
        .with_context(allowed_company_ids=[company.id])
    )
    payload = dashboard.get_dashboard_payload({"lang": "en"})

    sources = {item.get("model"): item for item in payload.get("data_sources", [])}
    source_summary = {}
    for model_name in REQUIRED_MODELS:
        result = sources.get(model_name)
        count = result.get("total_records") if result else None
        if not result or result.get("state") != "available" or not isinstance(count, int) or count < 1:
            raise SystemExit(
                f"pinned demo fixtures did not populate {model_name}: "
                f"state={result.get('state') if result else None!r}, count={count!r}"
            )
        source_summary[model_name] = count

    highlights = {item.get("key"): item for item in payload.get("domain_highlights", [])}
    highlight_summary = {}
    for key in REQUIRED_HIGHLIGHTS:
        result = highlights.get(key)
        if not result or result.get("state") != "available":
            raise SystemExit(
                f"demo fixtures did not produce an available {key} highlight: "
                f"{result.get('state') if result else None!r}"
            )
        highlight_summary[key] = result.get("headline_value")

    result = {
        "database": DB_NAME,
        "seed": "Odoo Community bundled demo fixtures",
        "installed_demo_modules": demo_module_count,
        "company_scope": company.name,
        "record_counts": source_summary,
        "available_highlights": highlight_summary,
    }
    print("PASS: reproducible synthetic showcase seed verified.")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return result


try:
    _odoo_env = env
except NameError as exc:
    raise SystemExit("run this verifier from odoo-bin shell; the Odoo 'env' global is required") from exc

verify_showcase_seed(_odoo_env)
