# Part of Al-Nafitha Technology Executive Suite. See LICENSE file for details.

{
    'name': 'Al-Nafitha CEO Monitoring Dashboard | لوحة متابعة الأداء التنفيذي',
    'version': '20.0.2.0.0',
    'summary': 'شركة النافذة للتقنية — لوحة متابعة تنفيذية ثنائية اللغة (عربي/إنجليزي) مع حوكمة صلاحيات صارمة',
    'description': """
شركة النافذة للتقنية — Al-Nafitha Technology
============================================
CEO Executive Monitoring Dashboard (Bilingual Arabic / English, RTL / LTR)

Key Capabilities:
- Independent Al-Nafitha Technology (شركة النافذة للتقنية) executive identity.
- Arabic default interface (RTL) with instant in-dashboard Arabic / English (LTR) switching.
- Dedicated CEO Dashboard authorization groups (never auto-granted to all internal users).
- Dynamic ORM discovery of Sales, Purchase, Inventory, Stock Movements, Product Availability,
  CRM, Projects, Scheduled Activities, and HR Departments.
- Strict five-state availability model with zero fabricated metrics or misleading zeros.
- Automatic detection and clear labeling of synthetic/demonstration databases.
""",
    'category': 'Productivity',
    'author': 'Al-Nafitha Technology | شركة النافذة للتقنية',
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
    'post_init_hook': '_post_init_ceo_dashboard',
    'application': True,
    'installable': True,
}
