# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'CEO Executive Dashboard',
    'version': '20.0.1.0.0',
    'summary': 'Executive operational overview with dynamic data-source discovery and honest empty states',
    'description': """
CEO Executive Dashboard
=======================
A standalone executive operations dashboard for Odoo Community 20.0.

Key Capabilities:
- Dynamic discovery of installed Odoo operational, HR, and activity models.
- Strict five-state data availability model (Available, App Not Installed,
  No Records, Missing Fields, Not Reliable / Not Applicable).
- Zero synthetic, dummy, or misleading zero KPI values.
- Respects Odoo ORM access control, field-level groups, and multi-company context.
- Interactive date, status, and module filters with direct record drill-down.
""",
    'category': 'Productivity',
    'author': 'Motea99',
    'website': 'https://github.com/Motea99/odoo-ceo-dashboard',
    'license': 'LGPL-3',
    'depends': ['web'],
    'data': [
        'security/odoo_ceo_dashboard_security.xml',
        'views/ceo_dashboard_menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'odoo_ceo_dashboard/static/src/dashboard/**/*.scss',
            'odoo_ceo_dashboard/static/src/dashboard/**/*.xml',
            'odoo_ceo_dashboard/static/src/dashboard/**/*.js',
        ],
    },
    'application': True,
    'installable': True,
}
