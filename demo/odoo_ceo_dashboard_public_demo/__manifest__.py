# Part of Al-Nafitha Technology Executive Suite — Isolated Showcase Companion.
# See LICENSE file for details.

{
    'name': 'Al-Nafitha CEO Dashboard — Public Read-Only Showcase Endpoint',
    'version': '20.0.2.0.1',
    'summary': 'Isolated anonymous read-only demonstration endpoint restricted strictly to ceo_synthetic_showcase',
    'description': """
Al-Nafitha Technology — Isolated Public Read-Only Demonstration Companion
=========================================================================
Provides a temporary, anonymous, strictly read-only demonstration endpoint
(`/ceo-demo` and `/ceo-demo/api/payload`) for the finalized `odoo_ceo_dashboard`
module without modifying a single file of `odoo_ceo_dashboard`.

Security Controls:
- Hard-locked to database `ceo_synthetic_showcase` (refuses installation and runtime execution on any other database).
- Dedicated non-interactive least-privilege service user (`password=False`, `is_system=False`).
- Never grants internal-user or viewer rights to `base.public_user`.
- Triple-layer read-only enforcement: HTTP readonly=True cursor, PostgreSQL transaction_read_only = on, and ORM _access_domain / CRUD mutation block for the demo execution context.
- Strict input filter allowlisting and explicit recursive output-field allowlisting/sanitization.
- Explicit, one-time server-side activation; the exact 10-day UTC window is persistent and installation never starts it.
""",
    'category': 'Productivity',
    'author': 'Al-Nafitha Technology | شركة النافذة للتقنية',
    'website': 'https://github.com/Motea99/odoo-ceo-dashboard',
    'license': 'LGPL-3',
    'depends': ['odoo_ceo_dashboard'],
    'data': [
        'security/public_demo_security.xml',
        'views/public_demo_templates.xml',
    ],
    'assets': {
        'odoo_ceo_dashboard_public_demo.assets_public_demo': [
            ('include', 'web._assets_helpers'),
            ('include', 'web._assets_frontend_helpers'),
            'web/static/src/scss/pre_variables.scss',
            'web/static/lib/bootstrap/scss/_variables.scss',
            'web/static/lib/bootstrap/scss/_variables-dark.scss',
            'web/static/lib/bootstrap/scss/_maps.scss',
            ('include', 'web._assets_bootstrap_frontend'),
            ('include', 'web.material_symbols_outlined'),
            'web/static/src/webclient/icons_mappings/rtl_icons.scss',
            'web/static/src/webclient/icons.scss',
            'odoo_ceo_dashboard/static/src/dashboard/ceo_dashboard.scss',
            'odoo_ceo_dashboard_public_demo/static/src/public_demo.scss',
            'web/static/src/module_loader.js',
            'web/static/lib/owl/owl.js',
            'web/static/src/owl2/owl3_compatibility_layer.js',
            'web/static/src/owl2/utils.js',
            'web/static/lib/owl/odoo_module.js',
            'web/static/lib/Chart/Chart.js',
            'odoo_ceo_dashboard_public_demo/static/src/public_shims.js',
            'odoo_ceo_dashboard/static/src/dashboard/ceo_dashboard.xml',
            'odoo_ceo_dashboard/static/src/dashboard/ceo_dashboard.js',
            'odoo_ceo_dashboard_public_demo/static/src/public_mount.js',
        ],
    },
    'post_init_hook': '_post_init_public_demo',
    'application': False,
    'installable': True,
}
