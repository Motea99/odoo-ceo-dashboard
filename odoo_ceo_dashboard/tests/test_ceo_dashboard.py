# Part of Al-Nafitha Technology Executive Suite. See LICENSE file for details.

from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError
from odoo.fields import Domain
from odoo.tests.common import HttpCase, JsonRpcException, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestCeoDashboardService(TransactionCase):
    """Validate Owl/ORM contract, five-state honesty, multi-company & ACL security, and ORM accuracy."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_alpha = cls.env['res.company'].create({
            'name': 'Al-Nafitha Alpha Branch',
        })
        cls.company_beta = cls.env['res.company'].create({
            'name': 'Al-Nafitha Beta Branch',
        })
        cls.viewer_group = cls.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        cls.exec_group = cls.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_executive')
        cls.internal_group = cls.env.ref('base.group_user')
        cls.portal_group = cls.env.ref('base.group_portal')

        # Persona 1: Explicitly authorized Executive / Viewer user scoped to Company Alpha
        cls.exec_user = new_test_user(
            cls.env,
            login='aln_ceo_exec_tester',
            name='Authorized CEO Executive',
            groups='base.group_user,odoo_ceo_dashboard.odoo_ceo_dashboard_group_executive',
            company_id=cls.company_alpha.id,
            company_ids=[Command.set([cls.company_alpha.id])],
        )
        # Persona 2: Ordinary internal user WITHOUT CEO dashboard group
        cls.ordinary_user = new_test_user(
            cls.env,
            login='aln_ordinary_internal',
            name='Ordinary Internal Employee',
            groups='base.group_user',
            company_id=cls.company_alpha.id,
            company_ids=[Command.set([cls.company_alpha.id])],
        )
        # External portal user
        cls.portal_user = new_test_user(
            cls.env,
            login='aln_portal_external',
            name='External Portal Contact',
            groups='base.group_portal',
            company_id=cls.company_alpha.id,
            company_ids=[Command.set([cls.company_alpha.id])],
        )

    def _service_for(self, user, company=None):
        target_company = company or self.company_alpha
        self.env.invalidate_all()
        return (
            self.env['ceo.dashboard.service']
            .with_user(user)
            .with_company(target_company)
            .with_context(allowed_company_ids=[target_company.id])
        )

    def test_01_payload_contract_branding_and_no_fake_zeros(self):
        """Verify Arabic default, English switch, Al-Nafitha branding, and value=None on empty KPIs."""
        service = self._service_for(self.exec_user)

        # Default call -> Arabic (RTL) + Al-Nafitha Arabic brand
        payload_ar = service.get_dashboard_payload()
        self.assertEqual(payload_ar['meta']['lang'], 'ar')
        self.assertEqual(payload_ar['meta']['direction'], 'rtl')
        self.assertEqual(payload_ar['meta']['brand']['ar'], 'شركة النافذة للتقنية')
        self.assertEqual(payload_ar['meta']['brand']['en'], 'Al-Nafitha Technology')
        self.assertEqual(payload_ar['meta']['brand']['active'], 'شركة النافذة للتقنية')
        self.assertEqual(payload_ar['meta']['company']['id'], self.company_alpha.id)
        self.assertEqual(len(payload_ar['data_sources']), 8)
        self.assertEqual(len(payload_ar['kpis']), 6)
        self.assertEqual(len(payload_ar['domain_highlights']), 5)

        for kpi in payload_ar['kpis']:
            if kpi['state'] != 'available':
                self.assertIsNone(kpi['value'])
                self.assertIsNone(kpi['formatted_value'])

        # English call -> LTR + Al-Nafitha English brand
        payload_en = service.get_dashboard_payload({'lang': 'en'})
        self.assertEqual(payload_en['meta']['lang'], 'en')
        self.assertEqual(payload_en['meta']['direction'], 'ltr')
        self.assertEqual(payload_en['meta']['brand']['active'], 'Al-Nafitha Technology')

    def test_02_all_optional_apps_missing_reports_not_installed(self):
        """Scenario C: When optional models are absent, state must be not_installed with None values."""
        service = self._service_for(self.exec_user)
        with patch.object(
            type(service),
            '_resolve_readable_model',
            autospec=True,
            return_value=(None, 'not_installed', None),
        ):
            payload = service.get_dashboard_payload({'lang': 'en'})

        for kpi in payload['kpis']:
            self.assertEqual(kpi['state'], 'not_installed')
            self.assertIsNone(kpi['value'])

        self.assertEqual(payload['charts']['workflow_distribution']['state'], 'not_installed')
        self.assertEqual(payload['charts']['module_volume']['state'], 'not_installed')
        self.assertEqual(payload['alerts']['state'], 'not_installed')
        self.assertEqual(payload['recent_activities']['state'], 'not_installed')
        self.assertEqual(payload['department_performance']['state'], 'not_installed')

    def test_03_empty_company_scope_reports_no_records_when_apps_installed(self):
        """Installed operational apps with 0 records in active company must report no_records (never 0)."""
        admin_user = self.env.ref('base.user_admin')
        admin_user.write({'company_ids': [Command.link(self.company_alpha.id)]})
        company_scoped_ops = [
            m for m in ('sale.order', 'purchase.order')
            if m in self.env and self.env[m].with_user(admin_user).has_access('read')
        ]
        if not company_scoped_ops:
            payload = self._service_for(self.exec_user).get_dashboard_payload({'lang': 'en'})
            for kpi in payload['kpis']:
                self.assertIn(kpi['state'], ('not_installed', 'no_records'))
                self.assertIsNone(kpi['value'])
            return

        target_model = company_scoped_ops[0]
        payload = self._service_for(admin_user, self.company_alpha).get_dashboard_payload({
            'source': target_model,
            'lang': 'en',
        })
        for kpi in payload['kpis']:
            self.assertEqual(kpi['state'], 'no_records')
            self.assertIsNone(kpi['value'])

    def test_04_security_ordinary_internal_and_portal_users_denied(self):
        """Persona 2: Ordinary internal users MUST NOT auto-inherit viewer access and MUST be denied."""
        self.assertNotIn(
            self.viewer_group,
            self.internal_group.implied_ids,
            "base.group_user must never auto-imply odoo_ceo_dashboard_group_viewer!",
        )
        self.assertFalse(
            self.ordinary_user.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer'),
            "Ordinary internal user must not automatically belong to Dashboard Viewer group.",
        )

        with self.assertRaises(AccessError):
            self._service_for(self.ordinary_user).get_dashboard_payload()

        with self.assertRaises(AccessError):
            self._service_for(self.portal_user).get_dashboard_payload()

        # Verify Persona 1 (Authorized CEO user) succeeds cleanly
        ok_payload = self._service_for(self.exec_user).get_dashboard_payload()
        self.assertEqual(ok_payload['meta']['company']['id'], self.company_alpha.id)

    def test_05_security_multi_company_isolation_and_forged_context_blocked(self):
        """Persona 3: Restricted-company user sees only Alpha data and cannot forge Beta context."""
        # Forging allowed_company_ids for an unauthorized company must raise AccessError
        with self.assertRaises(AccessError):
            (
                self.env['ceo.dashboard.service']
                .with_user(self.exec_user)
                .with_context(allowed_company_ids=[self.company_beta.id])
                .get_dashboard_payload()
            )

        # Create a partner + overdue mail.activity strictly inside Company Beta (when mail installed)
        partner_beta = self.env['res.partner'].with_company(self.company_beta).create({
            'name': 'Confidential Beta Partner',
            'company_id': self.company_beta.id,
        })
        if 'mail.activity.type' in self.env and 'mail.activity' in self.env:
            act_type = self.env['mail.activity.type'].search([], limit=1)
            if act_type:
                res_model_id = self.env['ir.model']._get_id('res.partner')
                self.env['mail.activity'].create({
                    'res_model_id': res_model_id,
                    'res_id': partner_beta.id,
                    'activity_type_id': act_type.id,
                    'summary': 'TOP SECRET BETA FOLLOWUP',
                    'date_deadline': '2026-01-05',
                    'user_id': self.env.ref('base.user_admin').id,
                })

                alpha_payload = self._service_for(self.exec_user, self.company_alpha).get_dashboard_payload({
                    'lang': 'en',
                })
                recent_titles = [it['title'] for it in alpha_payload['recent_activities']['items']]
                self.assertNotIn(
                    'TOP SECRET BETA FOLLOWUP',
                    recent_titles,
                    "Activities attached to Company Beta records must never leak into Company Alpha scope!",
                )

    def test_06_security_restricted_app_permissions_respected(self):
        """Persona 4: User with restricted app access never bypasses ACLs; inaccessible models report not_reliable."""
        service = self._service_for(self.exec_user)
        if 'sale.order' in self.env and not self.env['sale.order'].with_user(self.exec_user).has_access('read'):
            # Real Odoo ACL enforcement: exec_user has CEO group, lacks sales_team.group_sale_salesman
            payload = service.get_dashboard_payload({'lang': 'en'})
            sale_src = next(s for s in payload['data_sources'] if s['model'] == 'sale.order')
            self.assertEqual(sale_src['state'], 'not_reliable')
            self.assertFalse(sale_src['accessible'])
            self.assertIsNone(sale_src['total_records'])
        else:
            orig_resolve = type(service)._resolve_readable_model

            def mocked_resolve(svc_self, sdef):
                if sdef['model'] == 'sale.order':
                    return None, 'not_reliable', 'sale.order'
                return orig_resolve(svc_self, sdef)

            with patch.object(type(service), '_resolve_readable_model', autospec=True, side_effect=mocked_resolve):
                payload = service.get_dashboard_payload({'lang': 'en'})

            sale_src = next(s for s in payload['data_sources'] if s['model'] == 'sale.order')
            self.assertEqual(sale_src['state'], 'not_reliable')
            self.assertFalse(sale_src['accessible'])
            self.assertIsNone(sale_src['total_records'])

        # If hr is installed, verify non-HR viewer safely resolves hr.employee via hr.employee.public
        if 'hr.employee' in self.env and 'hr.employee.public' in self.env:
            emp_src = next(s for s in payload['data_sources'] if s['model'] == 'hr.employee')
            self.assertTrue(emp_src['accessible'])
            self.assertIn(emp_src['resolved_model'], ('hr.employee', 'hr.employee.public'))

    def test_07_filter_sanitization_blocks_invalid_inputs(self):
        """Untrusted filter values normalize safely without raising or injecting domains."""
        service = self._service_for(self.exec_user)
        payload = service.get_dashboard_payload({
            'lang': 'DROP_LANG',
            'date_range': 'INVALID_SQL_INJECTION',
            'date_from': '2026-12-31',
            'date_to': '2026-01-01',
            'status': 'DROP_TABLE',
            'source': 'res.users',
        })
        meta_filters = payload['meta']['filters']
        self.assertEqual(meta_filters['lang'], 'ar')
        self.assertEqual(meta_filters['date_range'], 'all')
        self.assertEqual(meta_filters['status'], 'all')
        self.assertEqual(meta_filters['source'], 'all')
        self.assertEqual(meta_filters['date_from'], '2026-01-01')
        self.assertEqual(meta_filters['date_to'], '2026-12-31')

    def test_08_project_task_kpis_and_reliability_when_installed(self):
        """When project is installed, verify exact KPI math and deadline reliability checks."""
        if 'project.task' not in self.env:
            return

        with self.mock_datetime_and_now('2026-11-29 12:00:00'):
            Project = self.env['project.project'].with_company(self.company_alpha)
            Task = self.env['project.task'].with_company(self.company_alpha)
            # Isolate from pre-existing global (company_id=False) demo tasks inside this test transaction
            Task.search([('company_id', '=', False)]).write({'active': False})
            proj = Project.create({
                'name': 'Executive Transformation',
                'company_id': self.company_alpha.id,
            })

            t_open_unscheduled = Task.create({
                'name': 'Review Q4 Strategy',
                'project_id': proj.id,
                'company_id': self.company_alpha.id,
                'state': '01_in_progress',
                'date_deadline': False,
            })
            payload_unsched = self.env['ceo.dashboard.service'].with_company(
                self.company_alpha
            ).with_context(allowed_company_ids=[self.company_alpha.id]).get_dashboard_payload({
                'source': 'project.task',
                'lang': 'en',
            })
            kpi_by_key = {k['key']: k for k in payload_unsched['kpis']}
            self.assertEqual(kpi_by_key['delayed_operations']['state'], 'not_reliable')
            self.assertIsNone(kpi_by_key['delayed_operations']['value'])

            t_open_unscheduled.write({'date_deadline': '2026-11-20 09:00:00'})
            Task.create([
                {
                    'name': 'Board Deck Signoff',
                    'project_id': proj.id,
                    'company_id': self.company_alpha.id,
                    'state': '1_done',
                },
                {
                    'name': 'Vendor Contract Review',
                    'project_id': proj.id,
                    'company_id': self.company_alpha.id,
                    'state': '04_waiting_normal',
                    'date_deadline': '2026-12-10 17:00:00',
                },
                {
                    'name': 'Cancelled Initiative',
                    'project_id': proj.id,
                    'company_id': self.company_alpha.id,
                    'state': '1_canceled',
                },
            ])

            payload = self.env['ceo.dashboard.service'].with_company(
                self.company_alpha
            ).with_context(allowed_company_ids=[self.company_alpha.id]).get_dashboard_payload({
                'source': 'project.task',
                'lang': 'en',
            })
            kpis = {k['key']: k for k in payload['kpis']}
            self.assertEqual(kpis['total_operations']['value'], 4)
            self.assertEqual(kpis['completed_operations']['value'], 1)
            self.assertEqual(kpis['in_progress_operations']['value'], 1)
            self.assertEqual(kpis['pending_operations']['value'], 1)
            self.assertEqual(kpis['delayed_operations']['state'], 'available')
            self.assertEqual(kpis['delayed_operations']['value'], 1)
            self.assertEqual(kpis['completion_rate']['state'], 'available')
            self.assertAlmostEqual(kpis['completion_rate']['value'], 33.3, places=1)

    def test_09_independent_orm_cross_check_across_installed_domains(self):
        """Cross-verify KPI and domain highlight totals against independent ORM queries."""
        main_company = self.env.ref('base.main_company')
        service = (
            self.env['ceo.dashboard.service']
            .with_company(main_company)
            .with_context(allowed_company_ids=[main_company.id])
        )
        payload = service.get_dashboard_payload({'lang': 'en'})
        highlights = {d['key']: d for d in payload['domain_highlights']}

        # Sales independent ORM verification
        if 'sale.order' in self.env:
            Sale = self.env['sale.order'].with_company(main_company)
            expected_confirmed = Sale.search_count([
                ('company_id', '=', main_company.id),
                ('state', '=', 'sale'),
            ])
            expected_quotes = Sale.search_count([
                ('company_id', '=', main_company.id),
                ('state', 'in', ['draft', 'sent']),
            ])
            if expected_confirmed + expected_quotes + Sale.search_count([
                ('company_id', '=', main_company.id),
                ('state', '=', 'cancel'),
            ]) > 0:
                self.assertEqual(highlights['sales']['state'], 'available')
                self.assertEqual(highlights['sales']['confirmed_count'], expected_confirmed)
                self.assertEqual(highlights['sales']['quotation_count'], expected_quotes)

        # Purchase independent ORM verification
        if 'purchase.order' in self.env:
            PO = self.env['purchase.order'].with_company(main_company)
            total_po = PO.search_count([('company_id', '=', main_company.id)])
            if total_po > 0:
                self.assertEqual(highlights['purchases']['state'], 'available')
                self.assertEqual(
                    highlights['purchases']['confirmed_count'],
                    PO.search_count([('company_id', '=', main_company.id), ('state', '=', 'purchase')]),
                )

        # Inventory transfers, stock movements & product availability verification
        if 'stock.picking' in self.env:
            Pick = self.env['stock.picking'].with_company(main_company)
            comp_dom = Domain('company_id', 'in', [main_company.id, False])
            expected_picks = Pick.search_count(comp_dom)
            if expected_picks > 0:
                self.assertEqual(highlights['inventory']['state'], 'available')
                self.assertEqual(highlights['inventory']['transfers_total'], expected_picks)
                if 'stock.move' in self.env:
                    Move = self.env['stock.move'].with_company(main_company)
                    expected_done_moves = Move.search_count(comp_dom & Domain('state', '=', 'done'))
                    self.assertEqual(highlights['inventory']['moves_done'], expected_done_moves)

    def test_10_demo_environment_detection_honesty(self):
        """Verify demonstration warning banner activates only when demo modules or showcase DB detected."""
        admin_service = self._service_for(self.env.ref('base.user_admin'))
        ModuleModel = type(self.env['ir.module.module'])
        IrModelData = type(self.env['ir.model.data'])

        with (
            patch.object(ModuleModel, 'search_count', autospec=True, return_value=0),
            patch.object(IrModelData, '_xmlid_to_res_id', autospec=True, return_value=None),
        ):
            clean_env = admin_service._detect_environment_mode('ar')
            if not any(tok in (self.env.cr.dbname or '').lower() for tok in ('synthetic', 'showcase', 'training')):
                self.assertFalse(clean_env['is_demo_showcase'])

        with patch.object(ModuleModel, 'search_count', autospec=True, return_value=15):
            demo_env_ar = admin_service._detect_environment_mode('ar')
            demo_env_en = admin_service._detect_environment_mode('en')
            self.assertTrue(demo_env_ar['is_demo_showcase'])
            self.assertEqual(demo_env_ar['demo_modules_count'], 15)
            self.assertIn('تدريبية', demo_env_ar['title'])
            self.assertIn('شركة النافذة للتقنية', demo_env_ar['message'])
            self.assertIn('Demonstration', demo_env_en['title'])
            self.assertIn('Al-Nafitha Technology', demo_env_en['message'])


@tagged('post_install', '-at_install')
class TestCeoDashboardHttp(HttpCase):
    """Verify live HTTP JSON-RPC authorization and denial."""

    def test_jsonrpc_authorized_and_unauthorized_endpoints(self):
        # 1. Authorized admin user -> succeeds
        self.authenticate('admin', 'admin')
        result = self.make_jsonrpc_request(
            '/web/dataset/call_kw/ceo.dashboard.service/get_dashboard_payload',
            {
                'model': 'ceo.dashboard.service',
                'method': 'get_dashboard_payload',
                'args': [{'lang': 'ar'}],
                'kwargs': {},
            },
        )
        self.assertEqual(result['meta']['brand']['ar'], 'شركة النافذة للتقنية')
        self.assertEqual(result['meta']['direction'], 'rtl')
        self.assertEqual(len(result['kpis']), 6)
        self.assertEqual(len(result['domain_highlights']), 5)
        self.assertEqual(len(result['data_sources']), 8)

        # 2. Ordinary internal user without CEO viewer group -> rejected over HTTP JSON-RPC!
        ordinary_http_user = new_test_user(
            self.env,
            login='http_ordinary_internal',
            password='http_ordinary_password_123',
            groups='base.group_user',
        )
        self.assertFalse(
            ordinary_http_user.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        )
        self.authenticate('http_ordinary_internal', 'http_ordinary_password_123')
        with self.assertRaises(JsonRpcException) as ctx:
            self.make_jsonrpc_request(
                '/web/dataset/call_kw/ceo.dashboard.service/get_dashboard_payload',
                {
                    'model': 'ceo.dashboard.service',
                    'method': 'get_dashboard_payload',
                    'args': [{}],
                    'kwargs': {},
                },
            )
        self.assertIn('AccessError', str(ctx.exception))
