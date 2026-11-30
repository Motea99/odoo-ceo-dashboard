# Part of Al-Nafitha Technology Executive Suite. See LICENSE file for details.

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Ensure Arabic language is active and revoke broad internal-user viewer link on upgrade."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    ar_lang = env['res.lang'].with_context(active_test=False).search(
        [('code', 'in', ['ar_001', 'ar'])],
        limit=1,
    )
    if ar_lang and not ar_lang.active:
        ar_lang.action_unarchive()

    viewer_group = env.ref(
        'odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer',
        raise_if_not_found=False,
    )
    internal_group = env.ref('base.group_user', raise_if_not_found=False)
    if viewer_group and internal_group and viewer_group in internal_group.implied_ids:
        internal_group.write({'implied_ids': [(3, viewer_group.id)]})
