# Part of Odoo. See LICENSE file for full copyright and licensing details.

from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests.common import HttpCase, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestCeoDashboardService(TransactionCase):
    """Validate data discovery, five-state honesty, ORM accuracy, and security."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.isolated_company = cls.env['res.company'].create({
            'name': 'CEO Test Isolated Holdings',
        })
        cls.viewer_group = cls.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        cls.internal_group = cls.env.ref('base.group_user')
        cls.portal_group = cls.env.ref('base.group_portal')

        cls.exec_user = new_test_user(
            cls.env,
            login='ceo_exec_tester',
            name='CEO Executive Tester',
            group_ids=[cls.internal_group.id, cls.viewer_group.id],
            company_id=cls.isolated_company.id,
            company_ids=[Command.set([cls.isolated_company.id])],
        )
        cls.portal_user = new_test_user(
            cls.env,
            login='ceo_portal_tester',
            name='Portal External User',
            group_ids=[cls.portal_group.id],
            company_id=cls.isolated_company.id,
            company_ids=[Command.set([cls.isolated_company.id])],
        )

    def _service_for(self, user, company=None):
        target_company = company or self.isolated_company
        self.env.invalidate_all()
        return (
            self.env['ceo.dashboard.service']
            .with_user(user)
            .with_company(target_company)
            .with_context(allowed_company_ids=[target_company.id])
        )

    def test_01_payload_contract_and_no_fake_zeros(self):
        """Unavailable KPIs must strictly return value=None, never fabricated zeros."""
        service = self._service_for(self.exec_user)
        payload = service.get_dashboard_payload()

        self.assertEqual(payload['meta']['company']['id'], self.isolated_company.id)
        self.assertEqual(payload['meta']['company']['name'], 'CEO Test Isolated Holdings')
        self.assertEqual(len(payload['data_sources']), 8)
        self.assertEqual(len(payload['kpis']), 6)

        for kpi in payload['kpis']:
            if kpi['state'] != 'available':
                self.assertIsNone(
                    kpi['value'],
                    f"Unavailable KPI {kpi['key']} ({kpi['state']}) must not return a numeric value.",
                )
                self.assertIsNone(kpi['formatted_value'])

    def test_02_all_optional_apps_missing_reports_not_installed(self):
        """When optional models are absent from registry, state must be not_installed."""
        service = self._service_for(self.exec_user)
        with patch.object(
            type(service),
            '_resolve_readable_model',
            autospec=True,
            return_value=(None, 'not_installed', None),
        ):
            payload = service.get_dashboard_payload()

        for kpi in payload['kpis']:
            self.assertEqual(kpi['state'], 'not_installed')
            self.assertIsNone(kpi['value'])

        self.assertEqual(payload['charts']['workflow_distribution']['state'], 'not_installed')
        self.assertEqual(payload['charts']['module_volume']['state'], 'not_installed')
        self.assertEqual(payload['alerts']['state'], 'not_installed')
        self.assertEqual(payload['recent_activities']['state'], 'not_installed')
        self.assertEqual(payload['department_performance']['state'], 'not_installed')

    def test_03_empty_company_scope_reports_no_records_when_apps_installed(self):
        """In an isolated company with 0 records, installed operational apps yield no_records."""
        installed_ops = [
            m for m in ('crm.lead', 'project.task', 'sale.order', 'purchase.order', 'stock.picking')
            if m in self.env and self.env[m].has_access('read')
        ]
        if not installed_ops:
            # Bare database (no optional business apps): verify not_installed honesty directly
            payload = self._service_for(self.exec_user).get_dashboard_payload()
            for kpi in payload['kpis']:
                self.assertEqual(kpi['state'], 'not_installed')
                self.assertIsNone(kpi['value'])
            return

        # Filter to an installed operational model that requires company_id (or check isolated scope)
        company_scoped_ops = [
            m for m in ('sale.order', 'purchase.order')
            if m in installed_ops
        ]
        if company_scoped_ops:
            target_model = company_scoped_ops[0]
            payload = self._service_for(self.exec_user).get_dashboard_payload({
                'source': target_model,
            })
            for kpi in payload['kpis']:
                self.assertEqual(kpi['state'], 'no_records')
                self.assertIsNone(kpi['value'])

    def test_04_portal_and_unauthorized_users_denied(self):
        """Portal users and users without viewer group cannot read executive telemetry."""
        portal_service = self._service_for(self.portal_user)
        with self.assertRaises(AccessError):
            portal_service.get_dashboard_payload()

        restricted_internal = new_test_user(
            self.env,
            login='ceo_no_viewer_user',
            name='Internal Without Viewer Group',
            group_ids=[self.internal_group.id],
            company_id=self.isolated_company.id,
            company_ids=[Command.set([self.isolated_company.id])],
        )
        # Explicitly remove implied viewer group if present on user
        restricted_internal.write({'group_ids': [Command.unlink(self.viewer_group.id)]})
        self.env.invalidate_all()
        if not restricted_internal.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer'):
            with self.assertRaises(AccessError):
                self._service_for(restricted_internal).get_dashboard_payload()

    def test_05_filter_sanitization_blocks_invalid_inputs(self):
        """Untrusted filter values normalize safely without raising or injecting domains."""
        service = self._service_for(self.exec_user)
        payload = service.get_dashboard_payload({
            'date_range': 'INVALID_SQL_INJECTION',
            'date_from': '2026-12-31',
            'date_to': '2026-01-01',
            'status': 'DROP_TABLE',
            'source': 'res.users',
        })
        meta_filters = payload['meta']['filters']
        self.assertEqual(meta_filters['date_range'], 'all')
        self.assertEqual(meta_filters['status'], 'all')
        self.assertEqual(meta_filters['source'], 'all')
        self.assertEqual(meta_filters['date_from'], '2026-01-01')
        self.assertEqual(meta_filters['date_to'], '2026-12-31')

    def test_06_project_task_kpis_and_reliability_when_installed(self):
        """When project is installed, verify exact KPI math and deadline reliability checks."""
        if 'project.task' not in self.env:
            return

        with self.mock_datetime_and_now('2026-11-29 12:00:00'):
            Project = self.env['project.project'].with_company(self.isolated_company)
            Task = self.env['project.task'].with_company(self.isolated_company)
            proj = Project.create({
                'name': 'Executive Transformation',
                'company_id': self.isolated_company.id,
            })

            # Step A: Open task WITHOUT deadline -> Delayed KPI must be 'not_reliable' (not 0!)
            t_open_unscheduled = Task.create({
                'name': 'Review Q4 Strategy',
                'project_id': proj.id,
                'company_id': self.isolated_company.id,
                'state': '01_in_progress',
                'date_deadline': False,
            })
            payload_unsched = self.env['ceo.dashboard.service'].with_company(
                self.isolated_company
            ).with_context(allowed_company_ids=[self.isolated_company.id]).get_dashboard_payload({
                'source': 'project.task',
            })
            kpi_by_key = {k['key']: k for k in payload_unsched['kpis']}
            self.assertEqual(kpi_by_key['delayed_operations']['state'], 'not_reliable')
            self.assertIsNone(kpi_by_key['delayed_operations']['value'])

            # Step B: Populate real deadlines and lifecycle states -> exact calculation
            t_open_unscheduled.write({'date_deadline': '2026-11-20 09:00:00'})  # Overdue!
            Task.create([
                {
                    'name': 'Board Deck Signoff',
                    'project_id': proj.id,
                    'company_id': self.isolated_company.id,
                    'state': '1_done',
                },
                {
                    'name': 'Vendor Contract Review',
                    'project_id': proj.id,
                    'company_id': self.isolated_company.id,
                    'state': '04_waiting_normal',
                    'date_deadline': '2026-12-10 17:00:00',
                },
                {
                    'name': 'Cancelled Initiative',
                    'project_id': proj.id,
                    'company_id': self.isolated_company.id,
                    'state': '1_canceled',
                },
            ])

            payload = self.env['ceo.dashboard.service'].with_company(
                self.isolated_company
            ).with_context(allowed_company_ids=[self.isolated_company.id]).get_dashboard_payload({
                'source': 'project.task',
            })
            kpis = {k['key']: k for k in payload['kpis']}
            self.assertEqual(kpis['total_operations']['value'], 4)
            self.assertEqual(kpis['completed_operations']['value'], 1)
            self.assertEqual(kpis['in_progress_operations']['value'], 1)
            self.assertEqual(kpis['pending_operations']['value'], 1)
            self.assertEqual(kpis['delayed_operations']['state'], 'available')
            self.assertEqual(kpis['delayed_operations']['value'], 1)
            # Completion rate = 1 completed / (4 total - 1 cancelled) = 33.3%
            self.assertEqual(kpis['completion_rate']['state'], 'available')
            self.assertAlmostEqual(kpis['completion_rate']['value'], 33.3, places=1)


@tagged('post_install', '-at_install')
class TestCeoDashboardHttp(HttpCase):
    """Verify JSON-RPC route and client action registration."""

    def test_jsonrpc_dashboard_endpoint(self):
        self.authenticate('admin', 'admin')
        result = self.make_jsonrpc_request(
            '/web/dataset/call_kw/ceo.dashboard.service/get_dashboard_payload',
            {
                'model': 'ceo.dashboard.service',
                'method': 'get_dashboard_payload',
                'args': [{}],
                'kwargs': {},
            },
        )
        self.assertIn('kpis', result)
        self.assertIn('data_sources', result)
        self.assertEqual(len(result['kpis']), 6)
        self.assertEqual(len(result['data_sources']), 8)
