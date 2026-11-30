# Part of Al-Nafitha Technology Executive Suite — Isolated Showcase Companion.

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import re

import psycopg2
from werkzeug.datastructures import MultiDict

from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from ..models.public_demo_readonly_guard import DEMO_READONLY_USER_LOGIN
from ..models.public_demo_service import (
    ALLOWED_DEMO_DBNAME,
    PARAM_DEPLOYED_AT,
    PARAM_ENABLED,
    PARAM_EXPIRES_AT,
    PARAM_TTL_DAYS,
    PublicDemoDatabaseForbiddenError,
    PublicDemoExpiredError,
    PublicDemoFilterValidationError,
)

FORBIDDEN_PAYLOAD_KEYS = frozenset({
    'domain',
    'action_domain',
    'res_id',
    'res_model',
})


def _collect_forbidden_exposures(node, path='root'):
    """Recursively inspect a JSON payload for any forbidden internal keys or non-null actions."""
    issues = []
    if isinstance(node, dict):
        for k, v in node.items():
            sub_path = f"{path}.{k}"
            if k in FORBIDDEN_PAYLOAD_KEYS:
                issues.append(f"Forbidden key present: {sub_path}")
            if k in ('action', 'target') and v is not None:
                issues.append(f"Non-null navigation descriptor exposed at {sub_path}: {v!r}")
            if k == 'can_open' and v is not False:
                issues.append(f"can_open must be False at {sub_path}, got {v!r}")
            if k == 'id' and isinstance(v, int):
                issues.append(f"Integer database record ID exposed at {sub_path}: {v}")
            if k == 'id' and isinstance(v, str) and v.startswith('activity_'):
                issues.append(f"Internal activity record ID exposed at {sub_path}: {v}")
            issues.extend(_collect_forbidden_exposures(v, sub_path))
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            issues.extend(_collect_forbidden_exposures(item, f"{path}[{idx}]"))
    return issues


@contextmanager
def _temporary_activation(case):
    """Exercise protected endpoints inside a savepoint that always rolls back activation."""
    class RollbackActivation(Exception):
        pass

    try:
        with case.env.cr.savepoint():
            ICP = case.env['ir.config_parameter'].sudo()
            service = case.env['ceo.public.demo.service']
            if ICP.get_str(PARAM_ENABLED) != '1':
                service.sudo()._activate_public_demo(ALLOWED_DEMO_DBNAME)
            yield
            raise RollbackActivation()
    except RollbackActivation:
        pass
    finally:
        case.env.invalidate_all()


@tagged('post_install', '-at_install')
class TestCeoPublicDemoUnit(TransactionCase):

    def test_01_public_user_never_privileged_and_service_user_least_privilege(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        public_user = self.env.ref('base.public_user')
        viewer_group = self.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        exec_group = self.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_executive')

        self.assertFalse(public_user._is_internal())
        self.assertFalse(public_user.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer'))
        self.assertNotIn(viewer_group, public_user.group_ids)
        self.assertNotIn(exec_group, public_user.group_ids)

        service_user = self.env['res.users'].sudo().search(
            [('login', '=', DEMO_READONLY_USER_LOGIN)], limit=1
        )
        self.assertTrue(service_user, "Dedicated service user must exist.")
        self.assertTrue(service_user._is_internal())
        self.assertFalse(self.env(user=service_user).is_system())
        self.assertEqual(
            service_user.company_ids.ids,
            [self.env.ref('base.main_company').id],
            "The demo service identity must stay scoped to the single showcase company.",
        )

        # The five operational sources must be readable through explicit showcase ACLs.
        required_read_fields = {
            'crm.lead': ('name', 'stage_id', 'probability', 'active', 'create_date'),
            'project.task': ('name', 'state', 'create_date'),
            'sale.order': ('name', 'state', 'date_order'),
            'purchase.order': ('name', 'state', 'date_order'),
            'stock.picking': ('name', 'state', 'create_date'),
        }
        for model_name, field_names in required_read_fields.items():
            model_as_demo = self.env[model_name].with_user(service_user)
            self.assertTrue(
                model_as_demo.has_access('read'),
                f"{model_name} must be readable by the dedicated showcase identity",
            )
            for field_name in field_names:
                field = model_as_demo._fields.get(field_name)
                self.assertTrue(
                    field and model_as_demo.has_field_access(field, 'read'),
                    f"{model_name}.{field_name} must be readable by the showcase identity",
                )

        # Password must be NULL so interactive login is impossible
        self.env.cr.execute("SELECT password FROM res_users WHERE id = %s", (service_user.id,))
        self.assertIsNone(self.env.cr.fetchone()[0])

        # Verify write/create/unlink permissions are False across every operational and base model
        models_to_verify = [
            'res.partner',
            'res.company',
            'ir.config_parameter',
            'mail.activity',
            'crm.lead',
            'project.task',
            'sale.order',
            'purchase.order',
            'stock.picking',
            'hr.employee',
            'hr.department',
        ]
        for model_name in models_to_verify:
            if model_name not in self.env:
                continue
            model_as_demo = self.env[model_name].with_user(service_user)
            self.assertFalse(
                model_as_demo.has_access('create'),
                f"{model_name} must deny create for demo service user",
            )
            self.assertFalse(
                model_as_demo.has_access('write'),
                f"{model_name} must deny write for demo service user",
            )
            self.assertFalse(
                model_as_demo.has_access('unlink'),
                f"{model_name} must deny unlink for demo service user",
            )

    def test_02_orm_and_database_write_attempts_fail_in_demo_context(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        svc = self.env['ceo.public.demo.service']
        with svc._open_readonly_demo_env() as ro_env:
            # 1. ORM create fails
            with self.assertRaises(AccessError):
                ro_env['res.partner'].create({'name': 'Unauthorized Demo Partner'})

            # 2. ORM write fails
            partner = ro_env['res.partner'].search([], limit=1)
            if partner:
                with self.assertRaises(AccessError):
                    partner.write({'name': 'Mutated Name'})

                # 3. ORM unlink fails
                with self.assertRaises(AccessError):
                    partner.unlink()

            # 4. PostgreSQL engine-level transaction_read_only blocks raw SQL mutations
            ro_env.cr.execute("SHOW transaction_read_only")
            self.assertEqual(ro_env.cr.fetchone()[0], 'on')
            with self.assertRaises(psycopg2.errors.ReadOnlySqlTransaction):
                ro_env.cr.execute("UPDATE res_company SET name = 'MUTATED_BY_SQL'")

    def test_03_filter_validation_and_sanitized_payload_allowlist(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        svc = self.env['ceo.public.demo.service']

        # Reject alternative database selection
        with self.assertRaises(PublicDemoDatabaseForbiddenError):
            svc.validate_query_args(MultiDict([('db', 'postgres')]))

        # Reject unknown parameters, duplicate parameters, invalid enums, and out-of-bounds dates
        invalid_cases = [
            MultiDict([('unauthorized_param', '1')]),
            MultiDict([('allowed_company_ids', '2')]),
            MultiDict([('lang', 'ar'), ('lang', 'en')]),
            MultiDict([('lang', 'fr')]),
            MultiDict([('date_range', '999d')]),
            MultiDict([('status', 'cancel')]),
            MultiDict([('source', 'res.users')]),
            MultiDict([('date_range', '30d'), ('date_from', '2026-01-01')]),
            MultiDict([('date_range', 'custom'), ('date_from', '2026-13-40')]),
            MultiDict([('date_range', 'custom'), ('date_from', '1990-01-01')]),
            MultiDict([('date_range', 'custom'), ('date_from', '2026-06-01'), ('date_to', '2026-05-01')]),
        ]
        for bad_args in invalid_cases:
            with self.assertRaises(PublicDemoFilterValidationError):
                svc.validate_query_args(bad_args)

        # Temporary activation is contained by a savepoint and never persists to the database.
        with _temporary_activation(self):
            payload_ar = svc.get_public_demo_payload(MultiDict([('lang', 'ar')]))
            payload_en = svc.get_public_demo_payload(MultiDict([('lang', 'en')]))

            self.assertEqual(_collect_forbidden_exposures(payload_ar), [])
            self.assertEqual(_collect_forbidden_exposures(payload_en), [])

            self.assertEqual(payload_ar['meta']['direction'], 'rtl')
            self.assertEqual(payload_en['meta']['direction'], 'ltr')
            self.assertFalse(payload_ar['meta']['is_system'])
            self.assertTrue(payload_ar['meta']['environment']['is_demo_showcase'])
            self.assertEqual(payload_en['meta']['user_name'], 'Read-Only Demo Visitor')

    def test_04_activation_is_explicit_single_use_and_exactly_ten_utc_days(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        ICP = self.env['ir.config_parameter'].sudo()
        service = self.env['ceo.public.demo.service']
        param_keys = [PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT]

        class RollbackActivationTest(Exception):
            pass

        try:
            with self.env.cr.savepoint():
                ICP.search([('key', 'in', param_keys)]).unlink()
                service.sudo()._ensure_expiration_parameters()
                self.assertEqual(ICP.get_str(PARAM_ENABLED), '0')
                self.assertEqual(ICP.get_str(PARAM_TTL_DAYS), '10')
                self.assertFalse(ICP.get_str(PARAM_DEPLOYED_AT))
                self.assertFalse(ICP.get_str(PARAM_EXPIRES_AT))
                with self.assertRaises(PublicDemoExpiredError):
                    service.check_demo_active_and_unexpired()

                with self.assertRaises(AccessError):
                    service.with_user(self.env.ref('base.public_user'))._activate_public_demo(
                        ALLOWED_DEMO_DBNAME
                    )
                with self.assertRaises(UserError):
                    service.sudo()._activate_public_demo('incorrect-confirmation')
                self.assertEqual(ICP.get_str(PARAM_ENABLED), '0')
                self.assertFalse(ICP.get_str(PARAM_DEPLOYED_AT))

                before = datetime.now(timezone.utc)
                activated = service.sudo()._activate_public_demo(ALLOWED_DEMO_DBNAME)
                deployed_dt = service._parse_utc_timestamp(activated['deployed_at'])
                expires_dt = service._parse_utc_timestamp(activated['expires_at'])
                self.assertEqual(activated['enabled'], '1')
                self.assertEqual(activated['ttl_days'], '10')
                self.assertTrue(activated['deployed_at'].endswith('Z'))
                self.assertTrue(activated['expires_at'].endswith('Z'))
                self.assertLessEqual(abs((deployed_dt - before).total_seconds()), 60)
                self.assertEqual(expires_dt - deployed_dt, timedelta(days=10))

                activated_params = {key: ICP.get_str(key) for key in param_keys}
                service.sudo()._ensure_expiration_parameters()  # restart/post-init simulation
                self.assertEqual(
                    {key: ICP.get_str(key) for key in param_keys},
                    activated_params,
                )
                with self.assertRaises(UserError):
                    service.sudo()._activate_public_demo(ALLOWED_DEMO_DBNAME)

                self.assertEqual(
                    service._assert_activation_clocks_synced(
                        before,
                        before + timedelta(seconds=60),
                    ),
                    60,
                )
                with self.assertRaises(UserError):
                    service._assert_activation_clocks_synced(
                        before,
                        before + timedelta(seconds=60, microseconds=1),
                    )
                with self.assertRaises(UserError):
                    service._assert_activation_clocks_synced(
                        before,
                        before.replace(tzinfo=None),
                    )
                raise RollbackActivationTest()
        except RollbackActivationTest:
            pass
        finally:
            self.env.invalidate_all()

    def test_05_expiration_is_persistent_and_blocks_when_expired(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        with _temporary_activation(self):
            ICP = self.env['ir.config_parameter'].sudo()
            service = self.env['ceo.public.demo.service']
            deployed_at = service._parse_utc_timestamp(ICP.get_str(PARAM_DEPLOYED_AT))
            expires_at = service._parse_utc_timestamp(ICP.get_str(PARAM_EXPIRES_AT))
            self.assertEqual(ICP.get_str(PARAM_ENABLED), '1')
            self.assertEqual(ICP.get_str(PARAM_TTL_DAYS), '10')
            self.assertIsNotNone(deployed_at)
            self.assertIsNotNone(expires_at)
            self.assertEqual(expires_at - deployed_at, timedelta(days=10))
            service.check_demo_active_and_unexpired()

            # Re-running initialization must preserve the one-time activation and expiry.
            active_params = {
                key: ICP.get_str(key)
                for key in (PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT)
            }
            service.sudo()._ensure_expiration_parameters()
            self.assertEqual(
                {
                    key: ICP.get_str(key)
                    for key in (PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT)
                },
                active_params,
            )

            # Keep an exact 10-day UTC window but place its end in the past.
            forced_expiry = (datetime.now(timezone.utc) - timedelta(seconds=10)).replace(
                microsecond=0
            )
            forced_deployment = forced_expiry - timedelta(days=10)
            deployed_str = forced_deployment.isoformat(timespec='seconds').replace('+00:00', 'Z')
            expires_str = forced_expiry.isoformat(timespec='seconds').replace('+00:00', 'Z')
            ICP.set_str(PARAM_DEPLOYED_AT, deployed_str)
            ICP.set_str(PARAM_EXPIRES_AT, expires_str)
            ICP.set_str(PARAM_TTL_DAYS, '10')
            ICP.set_str(PARAM_ENABLED, '1')
            ICP.flush_model(['key', 'value'])
            self.assertEqual(
                service._parse_utc_timestamp(expires_str)
                - service._parse_utc_timestamp(deployed_str),
                timedelta(days=10),
            )
            with self.assertRaises(PublicDemoExpiredError):
                service.check_demo_active_and_unexpired()

            # Restart initialization cannot extend an already-expired activation.
            expired_params = {
                key: ICP.get_str(key)
                for key in (PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT)
            }
            service.sudo()._ensure_expiration_parameters()
            self.assertEqual(
                {
                    key: ICP.get_str(key)
                    for key in (PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT)
                },
                expired_params,
            )

            ICP.set_str(PARAM_ENABLED, '0')
            ICP.flush_model(['key', 'value'])
            with self.assertRaises(PublicDemoExpiredError):
                service.get_public_demo_payload(MultiDict([('lang', 'ar')]))

            ICP.set_str(PARAM_ENABLED, '1')
            ICP.set_str(PARAM_TTL_DAYS, '9')
            ICP.flush_model(['key', 'value'])
            with self.assertRaises(PublicDemoExpiredError):
                service.check_demo_active_and_unexpired()

    def test_06_seeded_public_payload_coverage_kpis_charts_and_filters(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        expected_sources = {
            'crm.lead',
            'project.task',
            'sale.order',
            'purchase.order',
            'stock.picking',
            'hr.employee',
            'hr.department',
            'mail.activity',
        }
        operational_sources = {
            'crm.lead',
            'project.task',
            'sale.order',
            'purchase.order',
            'stock.picking',
        }
        expected_highlights = {'sales', 'purchases', 'inventory', 'crm', 'projects'}
        service = self.env['ceo.public.demo.service']

        with _temporary_activation(self):
            payload = service.get_public_demo_payload(MultiDict([('lang', 'en')]))
            source_filtered = service.get_public_demo_payload(
                MultiDict([('lang', 'en'), ('source', 'sale.order')])
            )
            date_filtered = service.get_public_demo_payload(
                MultiDict([('lang', 'en'), ('date_range', '30d')])
            )
            status_filtered = service.get_public_demo_payload(
                MultiDict([('lang', 'en'), ('status', 'completed')])
            )

        sources = {source['model']: source for source in payload['data_sources']}
        self.assertEqual(set(sources), expected_sources)
        for model_name, source in sources.items():
            self.assertEqual(source['state'], 'available', model_name)
            self.assertTrue(source['accessible'], model_name)
            self.assertIsInstance(source['total_records'], int, model_name)
            self.assertGreater(source['total_records'], 0, model_name)

        readiness = payload['readiness_summary']
        self.assertEqual(readiness['total_sources'], 8)
        self.assertEqual(readiness['counts_by_state']['available'], 8)
        self.assertEqual(readiness['operational_installed'], 5)
        self.assertEqual(readiness['operational_with_records'], 5)

        highlights = {item['key']: item for item in payload['domain_highlights']}
        self.assertEqual(set(highlights), expected_highlights)
        for key, highlight in highlights.items():
            self.assertEqual(highlight['state'], 'available', key)
            self.assertTrue(highlight['headline_value'], key)

        kpis = {item['key']: item for item in payload['kpis']}
        self.assertEqual(len(kpis), 6)
        for key in (
            'total_operations',
            'completed_operations',
            'in_progress_operations',
            'pending_operations',
            'completion_rate',
        ):
            self.assertEqual(kpis[key]['state'], 'available', key)

        source_total = sum(sources[name]['filtered_records'] for name in operational_sources)
        self.assertEqual(kpis['total_operations']['value'], source_total)
        completed = kpis['completed_operations']['value']
        in_progress = kpis['in_progress_operations']['value']
        pending = kpis['pending_operations']['value']
        rate_denominator = completed + in_progress + pending
        self.assertGreater(rate_denominator, 0)
        self.assertEqual(
            kpis['completion_rate']['value'],
            round(completed / rate_denominator * 100, 1),
        )

        self.assertEqual(payload['charts']['workflow_distribution']['state'], 'available')
        self.assertTrue(payload['charts']['workflow_distribution']['lifecycle_series'])
        module_volume = payload['charts']['module_volume']
        self.assertEqual(module_volume['state'], 'available')
        self.assertEqual(
            {item['model'] for item in module_volume['items']},
            operational_sources,
        )

        self.assertEqual(source_filtered['meta']['filters']['source'], 'sale.order')
        filtered_kpis = {item['key']: item for item in source_filtered['kpis']}
        self.assertEqual(
            filtered_kpis['total_operations']['value'],
            sources['sale.order']['filtered_records'],
        )
        self.assertEqual(
            {item['model'] for item in source_filtered['charts']['module_volume']['items']},
            {'sale.order'},
        )
        self.assertEqual(date_filtered['meta']['filters']['date_range'], '30d')
        self.assertTrue(date_filtered['meta']['filters']['resolved_from'])
        self.assertTrue(date_filtered['meta']['filters']['resolved_to'])
        self.assertEqual(status_filtered['meta']['filters']['status'], 'completed')
        self.assertEqual(
            {item['key']: item for item in status_filtered['kpis']}['total_operations']['value'],
            {item['key']: item for item in status_filtered['kpis']}['completed_operations']['value'],
        )

        self.assertEqual(payload['meta']['company']['name'], 'Synthetic Showcase Company (Demo)')
        self.assertTrue(payload['meta']['environment']['is_demo_showcase'])
        self.assertEqual(payload['meta']['user_name'], 'Read-Only Demo Visitor')
        serialized = json.dumps(payload, ensure_ascii=False).lower()
        for credential_marker in ('password', 'session_id', 'db_password', 'admin_passwd'):
            self.assertNotIn(credential_marker, serialized)
        self.assertEqual(_collect_forbidden_exposures(payload), [])

    def test_07_module_upgrade_reconciles_missing_operational_read_acls(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        operational_models = (
            'crm.lead',
            'sale.order',
            'purchase.order',
            'stock.picking',
        )
        service_user = self.env['res.users'].sudo().search(
            [('login', '=', DEMO_READONLY_USER_LOGIN)], limit=1
        )
        readonly_group = self.env.ref(
            'odoo_ceo_dashboard_public_demo.group_public_demo_readonly_service'
        )
        IrAccess = self.env['ir.access'].sudo()
        model_ids = self.env['ir.model'].sudo().search(
            [('model', 'in', operational_models)]
        ).ids

        class RollbackAclReconciliation(Exception):
            pass

        try:
            with self.env.cr.savepoint():
                stale_rows = IrAccess.search([
                    ('group_id', '=', readonly_group.id),
                    ('model_id', 'in', model_ids),
                ])
                self.assertEqual(
                    set(stale_rows.mapped('model_id.model')),
                    set(operational_models),
                )
                stale_rows.unlink()
                service_env = self.env(user=service_user)
                for model_name in operational_models:
                    self.assertFalse(
                        service_env[model_name].has_access('read'),
                        f"{model_name} should fail closed while its explicit demo ACL is absent",
                    )

                # This is the function invoked by upgrading the companion addon.
                self.env['ceo.public.demo.service'].sudo()._initialize_public_demo_environment()
                service_env = self.env(user=service_user)
                for model_name in operational_models:
                    model = service_env[model_name]
                    self.assertTrue(model.has_access('read'), model_name)
                    self.assertFalse(model.has_access('create'), model_name)
                    self.assertFalse(model.has_access('write'), model_name)
                    self.assertFalse(model.has_access('unlink'), model_name)
                raise RollbackAclReconciliation()
        except RollbackAclReconciliation:
            pass
        finally:
            self.env.invalidate_all()


@tagged('post_install', '-at_install')
class TestCeoPublicDemoHttp(HttpCase):

    def test_http_anonymous_readonly_and_method_restrictions(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            self.skipTest(f"Only runs on {ALLOWED_DEMO_DBNAME}")

        ICP = self.env['ir.config_parameter'].sudo()
        enabled_before = ICP.get_str(PARAM_ENABLED)

        # A freshly provisioned endpoint stays disabled until operator activation.
        if enabled_before != '1':
            page_resp = self.url_open('/ceo-demo')
            api_resp = self.url_open('/ceo-demo/api/payload?lang=en')
            self.assertEqual(page_resp.status_code, 410)
            self.assertEqual(api_resp.status_code, 410)
            self.assertIn('no-store', page_resp.headers.get('Cache-Control', ''))
            self.assertIn('no-store', api_resp.headers.get('Cache-Control', ''))
            self.assertNotIn('session_id=', page_resp.headers.get('Set-Cookie', ''))
            self.assertNotIn('session_id=', api_resp.headers.get('Set-Cookie', ''))

        # Exercise the live anonymous success path with an activation contained
        # in this HTTP test's rollback-only transaction. No activation is left
        # behind in the showcase database.
        with _temporary_activation(self):
            page_resp = self.url_open('/ceo-demo?lang=en')
            self.assertEqual(page_resp.status_code, 200)
            self.assertIn('ceo_public_demo_root', page_resp.text)
            self.assertIn('no-store', page_resp.headers.get('Cache-Control', ''))
            self.assertEqual(page_resp.headers.get('Referrer-Policy'), 'no-referrer')
            self.assertIn('noindex', page_resp.headers.get('X-Robots-Tag', ''))
            self.assertNotIn('session_id=', page_resp.headers.get('Set-Cookie', ''))

            csp = page_resp.headers.get('Content-Security-Policy', '')
            self.assertIn("font-src 'self'", csp)
            self.assertIn("connect-src 'self'", csp)
            self.assertNotIn("script-src *", csp)

            css_match = re.search(
                r'href="([^\"]*/web/assets/[^\"]+/odoo_ceo_dashboard_public_demo\.assets_public_demo(?:\.min)?\.css)"',
                page_resp.text,
            )
            self.assertTrue(css_match, "Public page must link its dedicated CSS bundle.")
            css_resp = self.url_open(css_match.group(1))
            self.assertEqual(css_resp.status_code, 200)
            css_text = css_resp.text
            self.assertIn('Material Symbols Outlined', css_text)
            self.assertIn('.oi:before', css_text)
            self.assertIn('content: attr(data-icon)', css_text)
            self.assertRegex(
                css_text,
                r'\.o_ceo_public_demo_root \.o_odoo_ceo_dashboard_credit_year\{[^}]*display:\s*none',
            )

            font_match = re.search(
                r'url\([\"\']?(/web/assets/[^\"\')]+/web\.material_symbols_outlined(?:\.min)?\.woff2)[\"\']?\)',
                css_text,
            )
            self.assertTrue(
                font_match,
                "Material Symbols must use the explicitly allowlisted compiled WOFF2 asset.",
            )
            font_resp = self.url_open(font_match.group(1))
            self.assertEqual(font_resp.status_code, 200)
            self.assertIn('font/woff2', font_resp.headers.get('Content-Type', ''))

            js_match = re.search(
                r'src="([^\"]*/web/assets/[^\"]+/odoo_ceo_dashboard_public_demo\.assets_public_demo(?:\.min)?\.js)"',
                page_resp.text,
            )
            self.assertTrue(js_match, "Public page must link its dedicated JS bundle.")
            js_resp = self.url_open(js_match.group(1))
            self.assertEqual(js_resp.status_code, 200)
            self.assertIn('publicCredit.textContent', js_resp.text)
            self.assertIn('تطوير : د. مطيع السماوي', js_resp.text)

            api_resp = self.url_open('/ceo-demo/api/payload?lang=en')
            self.assertEqual(api_resp.status_code, 200)
            data = json.loads(api_resp.text)
            self.assertEqual(_collect_forbidden_exposures(data), [])
            self.assertEqual(data['meta']['lang'], 'en')
            self.assertEqual(data['meta']['direction'], 'ltr')
            self.assertTrue(data['meta']['environment']['is_demo_showcase'])
            self.assertEqual(data['meta']['user_name'], 'Read-Only Demo Visitor')
            self.assertEqual(len(data['kpis']), 6)
            self.assertIn('no-store', api_resp.headers.get('Cache-Control', ''))
            self.assertNotIn('session_id=', api_resp.headers.get('Set-Cookie', ''))

            # Reject unauthorized filters and alternate database selection while active.
            bad_filter_resp = self.url_open('/ceo-demo/api/payload?hacker=1')
            self.assertEqual(bad_filter_resp.status_code, 400)
            bad_db_resp = self.url_open('/ceo-demo/api/payload?db=postgres')
            self.assertEqual(bad_db_resp.status_code, 403)

            post_resp = self.url_open(
                '/ceo-demo/api/payload',
                data={'lang': 'en'},
                method='POST',
            )
            self.assertEqual(post_resp.status_code, 405)

        self.assertEqual(ICP.get_str(PARAM_ENABLED), enabled_before)
