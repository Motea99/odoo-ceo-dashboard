# Part of Al-Nafitha Technology Executive Suite — Isolated Showcase Companion.

from odoo import api, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

DEMO_READONLY_USER_LOGIN = '__ceo_public_demo_readonly__'
DEMO_READONLY_CTX_KEY = 'ceo_public_demo_readonly'


class IrAccessPublicDemoGuard(models.Model):
    _inherit = 'ir.access'

    def _get_access_context(self):
        yield from super()._get_access_context()
        yield bool(self.env.context.get(DEMO_READONLY_CTX_KEY))


class BasePublicDemoReadonlyGuard(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _is_ceo_public_demo_readonly_active(self) -> bool:
        if self.env.context.get(DEMO_READONLY_CTX_KEY):
            return True
        if not self.env.su and self.env.uid:
            # Check login without triggering recursive access checks
            user_row = self.env.cr.execute(
                "SELECT login FROM res_users WHERE id = %s",
                (self.env.uid,),
            )
            row = self.env.cr.fetchone()
            if row and row[0] == DEMO_READONLY_USER_LOGIN:
                return True
        return False

    @api.model
    def _access_domain(self, operation: str) -> Domain:
        if operation != 'read' and self._is_ceo_public_demo_readonly_active():
            return Domain.FALSE
        return super()._access_domain(operation)

    @api.model_create_multi
    def create(self, vals_list):
        if self._is_ceo_public_demo_readonly_active():
            raise AccessError(
                "Write/Create operations are strictly forbidden in the read-only CEO demonstration context."
            )
        return super().create(vals_list)

    def write(self, vals):
        if self._is_ceo_public_demo_readonly_active():
            raise AccessError(
                "Write/Update operations are strictly forbidden in the read-only CEO demonstration context."
            )
        return super().write(vals)

    def unlink(self):
        if self._is_ceo_public_demo_readonly_active():
            raise AccessError(
                "Delete/Unlink operations are strictly forbidden in the read-only CEO demonstration context."
            )
        return super().unlink()
