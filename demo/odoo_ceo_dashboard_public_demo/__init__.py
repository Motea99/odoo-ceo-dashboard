# Part of Al-Nafitha Technology Executive Suite — Isolated Showcase Companion.

from odoo.exceptions import UserError

from . import controllers
from . import models
from .models.public_demo_service import ALLOWED_DEMO_DBNAME


def _post_init_public_demo(env):
    """Initialize the isolated read-only identity and leave the demo disabled until explicit activation."""
    if env.cr.dbname != ALLOWED_DEMO_DBNAME:
        raise UserError(
            f"Security Violation: 'odoo_ceo_dashboard_public_demo' may ONLY be installed "
            f"on the isolated '{ALLOWED_DEMO_DBNAME}' showcase database "
            f"(attempted on '{env.cr.dbname}')."
        )
    env['ceo.public.demo.service'].sudo()._initialize_public_demo_environment()
