# Part of Odoo. See LICENSE file for full copyright and licensing details.

from datetime import datetime, time, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

STATE_NOT_INSTALLED = 'not_installed'
STATE_NO_RECORDS = 'no_records'
STATE_AVAILABLE = 'available'
STATE_MISSING_FIELDS = 'missing_fields'
STATE_NOT_RELIABLE = 'not_reliable'

VALID_DATE_RANGES = {'all', 'today', '7d', '30d', '90d', 'ytd', 'custom'}
VALID_STATUSES = {'all', 'completed', 'in_progress', 'pending', 'delayed'}
OPERATIONAL_MODELS = (
    'crm.lead',
    'project.task',
    'sale.order',
    'purchase.order',
    'stock.picking',
)


class CeoDashboardService(models.AbstractModel):
    _name = 'ceo.dashboard.service'
    _description = 'CEO Executive Dashboard Service'

    @api.model
    def get_dashboard_payload(self, filters=None):
        """Return the executive dashboard state, KPIs, charts, alerts, and readiness.

        All calculations strictly use the Odoo ORM under the current user's
        access control and allowed company context. No synthetic, dummy, or
        misleading zero metrics are ever returned.
        """
        if not (
            self.env.user._is_internal()
            and self.env.user.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        ):
            raise AccessError(_("You do not have permission to access the CEO Executive Dashboard."))

        normalized_filters = self._normalize_filters(filters)
        now_dt = fields.Datetime.now()
        today_date = fields.Date.context_today(self)
        now_str = fields.Datetime.to_string(now_dt)
        today_str = fields.Date.to_string(today_date)

        date_window = self._resolve_date_window(normalized_filters, today_date)
        companies = self.env.companies
        active_company = self.env.company

        source_defs = self._get_source_definitions()
        sources_report = []
        operational_results = {}
        supporting_results = {}

        for sdef in source_defs:
            model_key = sdef['model']
            if sdef['category'] == 'operational':
                if (
                    normalized_filters['source'] != 'all'
                    and normalized_filters['source'] != model_key
                ):
                    # Still report readiness of unselected operational sources,
                    # while keeping operational KPI aggregation scoped to the selected source.
                    readiness_only = self._inspect_source_readiness(sdef, companies)
                    readiness_only['excluded_by_source_filter'] = True
                    sources_report.append(readiness_only)
                    continue

                op_eval = self._evaluate_operational_source(
                    sdef,
                    companies=companies,
                    date_window=date_window,
                    status_filter=normalized_filters['status'],
                    today_str=today_str,
                    now_str=now_str,
                )
                operational_results[model_key] = op_eval
                sources_report.append(op_eval['readiness'])
            else:
                sup_eval = self._inspect_source_readiness(sdef, companies)
                supporting_results[model_key] = sup_eval
                sources_report.append(sup_eval)

        kpis = self._build_executive_kpis(
            operational_results=operational_results,
            normalized_filters=normalized_filters,
        )
        charts = self._build_charts(
            operational_results=operational_results,
            normalized_filters=normalized_filters,
        )
        alerts = self._build_operational_alerts(
            operational_results=operational_results,
            supporting_results=supporting_results,
            companies=companies,
            today_str=today_str,
            now_str=now_str,
        )
        recent_activities = self._build_recent_activities(
            operational_results=operational_results,
            supporting_results=supporting_results,
            companies=companies,
            today_date=today_date,
        )
        department_performance = self._build_department_performance(
            operational_results=operational_results,
            supporting_results=supporting_results,
            companies=companies,
            date_window=date_window,
            status_filter=normalized_filters['status'],
            today_str=today_str,
            now_str=now_str,
        )
        readiness_summary = self._summarize_readiness(sources_report)

        return {
            'meta': {
                'generated_at': now_str,
                'today': today_str,
                'user_name': self.env.user.name,
                'is_system': self.env.is_system(),
                'company': {
                    'id': active_company.id,
                    'name': active_company.name,
                    'currency_name': active_company.currency_id.name or '',
                    'currency_symbol': active_company.currency_id.symbol or '',
                    'selected_companies': [
                        {'id': comp.id, 'name': comp.name}
                        for comp in companies
                    ],
                },
                'filters': {
                    **normalized_filters,
                    'resolved_from': (
                        fields.Date.to_string(date_window[0]) if date_window[0] else False
                    ),
                    'resolved_to': (
                        fields.Date.to_string(date_window[1]) if date_window[1] else False
                    ),
                },
                'state_labels': self._get_state_labels(),
            },
            'readiness_summary': readiness_summary,
            'kpis': kpis,
            'charts': charts,
            'alerts': alerts,
            'recent_activities': recent_activities,
            'department_performance': department_performance,
            'data_sources': sources_report,
        }

    # -------------------------------------------------------------------------
    # Configuration & Input Normalization
    # -------------------------------------------------------------------------

    @api.model
    def _get_state_labels(self):
        return {
            STATE_AVAILABLE: _("Available"),
            STATE_NOT_INSTALLED: _("App Not Installed"),
            STATE_NO_RECORDS: _("No Records"),
            STATE_MISSING_FIELDS: _("Missing Fields"),
            STATE_NOT_RELIABLE: _("Not Reliable"),
        }

    @api.model
    def _get_source_definitions(self):
        return [
            {
                'model': 'crm.lead',
                'label': _("CRM Pipeline"),
                'app_name': _("CRM"),
                'module': 'crm',
                'category': 'operational',
                'icon': 'fa-bullseye',
                'required_fields': ['name', 'stage_id', 'probability', 'active', 'create_date'],
                'optional_fields': ['date_deadline', 'user_id', 'company_id', 'expected_revenue'],
                'date_field': 'create_date',
                'date_type': 'datetime',
                'company_optional': True,
            },
            {
                'model': 'project.task',
                'label': _("Project Tasks"),
                'app_name': _("Project"),
                'module': 'project',
                'category': 'operational',
                'icon': 'fa-tasks',
                'required_fields': ['name', 'state', 'create_date'],
                'optional_fields': ['stage_id', 'date_deadline', 'user_ids', 'company_id'],
                'date_field': 'create_date',
                'date_type': 'datetime',
                'company_optional': True,
            },
            {
                'model': 'sale.order',
                'label': _("Sales Orders"),
                'app_name': _("Sales"),
                'module': 'sale',
                'category': 'operational',
                'icon': 'fa-shopping-cart',
                'required_fields': ['name', 'state', 'date_order'],
                'optional_fields': ['validity_date', 'commitment_date', 'user_id', 'company_id', 'amount_total'],
                'date_field': 'date_order',
                'date_type': 'datetime',
                'company_optional': False,
            },
            {
                'model': 'purchase.order',
                'label': _("Purchase Orders"),
                'app_name': _("Purchase"),
                'module': 'purchase',
                'category': 'operational',
                'icon': 'fa-truck',
                'required_fields': ['name', 'state', 'date_order'],
                'optional_fields': ['date_planned', 'date_approve', 'user_id', 'company_id', 'amount_total'],
                'date_field': 'date_order',
                'date_type': 'datetime',
                'company_optional': False,
            },
            {
                'model': 'stock.picking',
                'label': _("Inventory Transfers"),
                'app_name': _("Inventory"),
                'module': 'stock',
                'category': 'operational',
                'icon': 'fa-cubes',
                'required_fields': ['name', 'state', 'create_date'],
                'optional_fields': ['scheduled_date', 'date_deadline', 'date_done', 'user_id', 'company_id'],
                'date_field': 'scheduled_date',
                'fallback_date_field': 'create_date',
                'date_type': 'datetime',
                'company_optional': True,
            },
            {
                'model': 'hr.employee',
                'fallback_model': 'hr.employee.public',
                'label': _("Workforce Directory"),
                'app_name': _("Employees"),
                'module': 'hr',
                'category': 'supporting',
                'icon': 'fa-id-badge',
                'required_fields': ['name', 'active'],
                'optional_fields': ['department_id', 'user_id', 'company_id'],
                'company_optional': True,
            },
            {
                'model': 'hr.department',
                'label': _("HR Departments"),
                'app_name': _("Employees"),
                'module': 'hr',
                'category': 'supporting',
                'icon': 'fa-sitemap',
                'required_fields': ['name', 'active'],
                'optional_fields': ['company_id'],
                'company_optional': True,
            },
            {
                'model': 'mail.activity',
                'label': _("Scheduled Activities"),
                'app_name': _("Discuss / Mail"),
                'module': 'mail',
                'category': 'supporting',
                'icon': 'fa-clock-o',
                'required_fields': ['res_name', 'date_deadline', 'user_id', 'active'],
                'optional_fields': ['summary', 'activity_type_id', 'res_model', 'res_id', 'date_done'],
                'company_optional': True,
                'include_archived_in_readiness': True,
            },
        ]

    @api.model
    def _normalize_filters(self, filters):
        raw = filters if isinstance(filters, dict) else {}
        date_range = raw.get('date_range')
        if date_range not in VALID_DATE_RANGES:
            date_range = 'all'

        status = raw.get('status')
        if status not in VALID_STATUSES:
            status = 'all'

        source = raw.get('source')
        if source not in {'all', *OPERATIONAL_MODELS}:
            source = 'all'

        date_from = self._parse_safe_date(raw.get('date_from'))
        date_to = self._parse_safe_date(raw.get('date_to'))
        if date_from and date_to and date_from > date_to:
            date_from, date_to = date_to, date_from

        if date_range == 'custom' and not (date_from or date_to):
            date_range = 'all'

        return {
            'date_range': date_range,
            'date_from': fields.Date.to_string(date_from) if date_from else '',
            'date_to': fields.Date.to_string(date_to) if date_to else '',
            'status': status,
            'source': source,
        }

    @api.model
    def _parse_safe_date(self, val):
        if not val or not isinstance(val, str):
            return None
        try:
            return fields.Date.to_date(val[:10])
        except (ValueError, TypeError):
            return None

    @api.model
    def _resolve_date_window(self, normalized_filters, today_date):
        dr = normalized_filters['date_range']
        if dr == 'all':
            return (None, None)
        if dr == 'today':
            return (today_date, today_date)
        if dr == '7d':
            return (today_date - timedelta(days=6), today_date)
        if dr == '30d':
            return (today_date - timedelta(days=29), today_date)
        if dr == '90d':
            return (today_date - timedelta(days=89), today_date)
        if dr == 'ytd':
            return (today_date.replace(month=1, day=1), today_date)
        if dr == 'custom':
            d_from = self._parse_safe_date(normalized_filters['date_from'])
            d_to = self._parse_safe_date(normalized_filters['date_to'])
            return (d_from, d_to)
        return (None, None)

    # -------------------------------------------------------------------------
    # Data Discovery & Schema Readiness
    # -------------------------------------------------------------------------

    @api.model
    def _resolve_readable_model(self, sdef):
        """Resolve installed model and verify read access without sudo()."""
        primary_name = sdef['model']
        if primary_name not in self.env:
            return None, STATE_NOT_INSTALLED, None

        primary_model = self.env[primary_name]
        if primary_model.has_access('read'):
            return primary_model, None, primary_name

        fallback_name = sdef.get('fallback_model')
        if fallback_name and fallback_name in self.env:
            fallback_model = self.env[fallback_name]
            if fallback_model.has_access('read'):
                return fallback_model, None, fallback_name

        return None, STATE_NOT_RELIABLE, primary_name

    @api.model
    def _check_fields(self, model_obj, field_names):
        present = []
        missing = []
        for fname in field_names:
            field = model_obj._fields.get(fname)
            if field is not None and model_obj.has_field_access(field, 'read'):
                present.append(fname)
            else:
                missing.append(fname)
        return present, missing

    @api.model
    def _build_company_domain(self, model_obj, companies, company_optional=True):
        company_field = model_obj._fields.get('company_id')
        if company_field is None or not model_obj.has_field_access(company_field, 'read'):
            return Domain.TRUE
        allowed_ids = companies.ids
        if company_optional:
            return Domain('company_id', 'in', [*allowed_ids, False])
        return Domain('company_id', 'in', allowed_ids)

    @api.model
    def _build_date_domain(self, model_obj, field_name, date_window):
        start_date, end_date = date_window
        if not start_date and not end_date:
            return Domain.TRUE
        field = model_obj._fields.get(field_name)
        if field is None or not model_obj.has_field_access(field, 'read'):
            return Domain.TRUE

        clauses = []
        if field.type == 'datetime':
            if start_date:
                start_str = fields.Datetime.to_string(datetime.combine(start_date, time.min))
                clauses.append(Domain(field_name, '>=', start_str))
            if end_date:
                end_str = fields.Datetime.to_string(datetime.combine(end_date, time.max))
                clauses.append(Domain(field_name, '<=', end_str))
        else:
            if start_date:
                clauses.append(Domain(field_name, '>=', fields.Date.to_string(start_date)))
            if end_date:
                clauses.append(Domain(field_name, '<=', fields.Date.to_string(end_date)))
        return Domain.AND(clauses) if clauses else Domain.TRUE

    @api.model
    def _inspect_source_readiness(self, sdef, companies):
        model_obj, err_state, resolved_name = self._resolve_readable_model(sdef)
        base_info = {
            'model': sdef['model'],
            'resolved_model': resolved_name or sdef['model'],
            'label': sdef['label'],
            'app_name': sdef['app_name'],
            'module': sdef['module'],
            'category': sdef['category'],
            'icon': sdef['icon'],
            'installed': err_state != STATE_NOT_INSTALLED,
            'accessible': model_obj is not None,
            'required_fields': sdef['required_fields'],
            'verified_fields': [],
            'missing_fields': [],
            'available_optional_fields': [],
            'total_records': None,
            'filtered_records': None,
            'can_open': False,
            'action_domain': [],
            'excluded_by_source_filter': False,
        }

        if err_state == STATE_NOT_INSTALLED:
            base_info.update({
                'state': STATE_NOT_INSTALLED,
                'status_message': _(
                    "Application '%(app)s' (%(model)s) is not installed.",
                    app=sdef['app_name'],
                    model=sdef['model'],
                ),
            })
            return base_info

        if err_state == STATE_NOT_RELIABLE or model_obj is None:
            base_info.update({
                'state': STATE_NOT_RELIABLE,
                'status_message': _(
                    "Model '%(model)s' is installed, but your user lacks read permission.",
                    model=sdef['model'],
                ),
            })
            return base_info

        verified_req, missing_req = self._check_fields(model_obj, sdef['required_fields'])
        avail_opt, _missing_opt = self._check_fields(model_obj, sdef.get('optional_fields', []))

        comp_domain = self._build_company_domain(
            model_obj, companies, company_optional=sdef.get('company_optional', True)
        )
        search_model = (
            model_obj.with_context(active_test=False)
            if sdef.get('include_archived_in_readiness')
            else model_obj
        )
        total_count = search_model.search_count(comp_domain)

        base_info.update({
            'verified_fields': verified_req,
            'missing_fields': missing_req,
            'available_optional_fields': avail_opt,
            'total_records': total_count,
            'filtered_records': total_count,
            'can_open': True,
            'action_domain': list(comp_domain),
        })

        fallback_note = ""
        if resolved_name != sdef['model']:
            fallback_note = _(
                " (via %(fallback)s directory view)",
                fallback=resolved_name,
            )

        if total_count == 0:
            base_info.update({
                'state': STATE_NO_RECORDS,
                'status_message': _(
                    "Model installed%(note)s — no records available in the active company scope.",
                    note=fallback_note,
                ),
            })
        elif missing_req:
            base_info.update({
                'state': STATE_MISSING_FIELDS,
                'status_message': _(
                    "Records exist (%(count)s), but required fields are missing or restricted: %(fields)s.",
                    count=total_count,
                    fields=", ".join(missing_req),
                ),
            })
        else:
            base_info.update({
                'state': STATE_AVAILABLE,
                'status_message': _(
                    "Ready%(note)s — %(count)s accessible record(s) verified.",
                    note=fallback_note,
                    count=total_count,
                ),
            })
        return base_info

    # -------------------------------------------------------------------------
    # Operational Source Classification & ORM Aggregation
    # -------------------------------------------------------------------------

    @api.model
    def _get_source_status_domains(self, model_key, model_obj, available_optional, today_str, now_str):
        """Return exact ORM Domain definitions for lifecycle buckets per model."""
        has_opt = set(available_optional)

        if model_key == 'crm.lead':
            stage_model = self.env.get('crm.stage')
            has_is_won = (
                stage_model is not None
                and 'is_won' in stage_model._fields
                and stage_model.has_access('read')
            )
            if has_is_won:
                completed_dom = Domain('stage_id.is_won', '=', True) | Domain('probability', '>=', 100)
                open_base = Domain('stage_id.is_won', '=', False) & Domain('probability', '<', 100)
            else:
                completed_dom = Domain('probability', '>=', 100)
                open_base = Domain('probability', '<', 100)

            pending_dom = open_base & (
                Domain('stage_id', '=', False) | Domain('probability', '<=', 10)
            )
            in_progress_dom = open_base & Domain('stage_id', '!=', False) & Domain('probability', '>', 10)
            cancelled_dom = Domain.FALSE

            deadline_supported = 'date_deadline' in has_opt
            scheduled_open_dom = (
                open_base & Domain('date_deadline', '!=', False)
                if deadline_supported
                else Domain.FALSE
            )
            delayed_dom = (
                open_base & Domain('date_deadline', '!=', False) & Domain('date_deadline', '<', today_str)
                if deadline_supported
                else Domain.FALSE
            )
            return {
                'completed': completed_dom,
                'in_progress': in_progress_dom,
                'pending': pending_dom,
                'cancelled': cancelled_dom,
                'open': open_base,
                'deadline_supported': deadline_supported,
                'scheduled_open': scheduled_open_dom,
                'delayed': delayed_dom,
                'stage_groupby': 'stage_id',
            }

        if model_key == 'project.task':
            completed_dom = Domain('state', '=', '1_done')
            cancelled_dom = Domain('state', '=', '1_canceled')
            pending_dom = Domain('state', '=', '04_waiting_normal')
            in_progress_dom = Domain(
                'state', 'in', ['01_in_progress', '02_changes_requested', '03_approved']
            )
            open_base = Domain('state', 'not in', ['1_done', '1_canceled'])
            deadline_supported = 'date_deadline' in has_opt
            scheduled_open_dom = (
                open_base & Domain('date_deadline', '!=', False)
                if deadline_supported
                else Domain.FALSE
            )
            delayed_dom = (
                open_base & Domain('date_deadline', '!=', False) & Domain('date_deadline', '<', now_str)
                if deadline_supported
                else Domain.FALSE
            )
            return {
                'completed': completed_dom,
                'in_progress': in_progress_dom,
                'pending': pending_dom,
                'cancelled': cancelled_dom,
                'open': open_base,
                'deadline_supported': deadline_supported,
                'scheduled_open': scheduled_open_dom,
                'delayed': delayed_dom,
                'stage_groupby': 'stage_id' if 'stage_id' in has_opt else 'state',
            }

        if model_key == 'sale.order':
            completed_dom = Domain('state', '=', 'sale')
            in_progress_dom = Domain('state', '=', 'sent')
            pending_dom = Domain('state', '=', 'draft')
            cancelled_dom = Domain('state', '=', 'cancel')
            open_base = Domain('state', 'in', ['draft', 'sent'])
            deadline_supported = 'validity_date' in has_opt
            scheduled_open_dom = (
                open_base & Domain('validity_date', '!=', False)
                if deadline_supported
                else Domain.FALSE
            )
            delayed_dom = (
                open_base & Domain('validity_date', '!=', False) & Domain('validity_date', '<', today_str)
                if deadline_supported
                else Domain.FALSE
            )
            return {
                'completed': completed_dom,
                'in_progress': in_progress_dom,
                'pending': pending_dom,
                'cancelled': cancelled_dom,
                'open': open_base,
                'deadline_supported': deadline_supported,
                'scheduled_open': scheduled_open_dom,
                'delayed': delayed_dom,
                'stage_groupby': 'state',
            }

        if model_key == 'purchase.order':
            completed_dom = Domain('state', '=', 'purchase')
            in_progress_dom = Domain('state', '=', 'sent')
            pending_dom = Domain('state', 'in', ['draft', 'to approve'])
            cancelled_dom = Domain('state', '=', 'cancel')
            open_base = Domain('state', 'in', ['draft', 'sent', 'to approve'])
            # On purchase.order, date_order is required ("Order Deadline")
            deadline_supported = 'date_order' in model_obj._fields
            scheduled_open_dom = (
                open_base & Domain('date_order', '!=', False)
                if deadline_supported
                else Domain.FALSE
            )
            if 'date_planned' in has_opt:
                delayed_cond = (
                    (Domain('date_order', '!=', False) & Domain('date_order', '<', now_str))
                    | (Domain('date_planned', '!=', False) & Domain('date_planned', '<', now_str))
                )
            else:
                delayed_cond = Domain('date_order', '!=', False) & Domain('date_order', '<', now_str)
            delayed_dom = open_base & delayed_cond if deadline_supported else Domain.FALSE
            return {
                'completed': completed_dom,
                'in_progress': in_progress_dom,
                'pending': pending_dom,
                'cancelled': cancelled_dom,
                'open': open_base,
                'deadline_supported': deadline_supported,
                'scheduled_open': scheduled_open_dom,
                'delayed': delayed_dom,
                'stage_groupby': 'state',
            }

        # stock.picking
        completed_dom = Domain('state', '=', 'done')
        in_progress_dom = Domain('state', '=', 'assigned')
        pending_dom = Domain('state', 'in', ['draft', 'waiting', 'confirmed'])
        cancelled_dom = Domain('state', '=', 'cancel')
        open_base = Domain('state', 'in', ['draft', 'waiting', 'confirmed', 'assigned'])

        has_sched = 'scheduled_date' in has_opt
        has_dead = 'date_deadline' in has_opt
        deadline_supported = has_sched or has_dead

        sched_clauses = []
        delay_clauses = []
        if has_dead:
            sched_clauses.append(Domain('date_deadline', '!=', False))
            delay_clauses.append(
                Domain('date_deadline', '!=', False) & Domain('date_deadline', '<', now_str)
            )
        if has_sched:
            sched_clauses.append(Domain('scheduled_date', '!=', False))
            delay_clauses.append(
                Domain('scheduled_date', '!=', False) & Domain('scheduled_date', '<', now_str)
            )

        scheduled_open_dom = open_base & Domain.OR(sched_clauses) if sched_clauses else Domain.FALSE
        delayed_dom = open_base & Domain.OR(delay_clauses) if delay_clauses else Domain.FALSE
        return {
            'completed': completed_dom,
            'in_progress': in_progress_dom,
            'pending': pending_dom,
            'cancelled': cancelled_dom,
            'open': open_base,
            'deadline_supported': deadline_supported,
            'scheduled_open': scheduled_open_dom,
            'delayed': delayed_dom,
            'stage_groupby': 'state',
        }

    @api.model
    def _evaluate_operational_source(
        self, sdef, companies, date_window, status_filter, today_str, now_str
    ):
        readiness = self._inspect_source_readiness(sdef, companies)
        model_key = sdef['model']
        result = {
            'model': model_key,
            'label': sdef['label'],
            'app_name': sdef['app_name'],
            'icon': sdef['icon'],
            'readiness': readiness,
            'state': readiness['state'],
            'scope_empty': False,
            'metrics': None,
            'stages': [],
            'domains': {},
        }

        if readiness['state'] != STATE_AVAILABLE:
            return result

        model_obj = self.env[readiness['resolved_model']]
        comp_domain = self._build_company_domain(
            model_obj, companies, company_optional=sdef.get('company_optional', True)
        )

        date_field = sdef['date_field']
        if date_field not in model_obj._fields and sdef.get('fallback_date_field'):
            date_field = sdef['fallback_date_field']
        date_domain = self._build_date_domain(model_obj, date_field, date_window)

        sdoms = self._get_source_status_domains(
            model_key,
            model_obj,
            readiness['available_optional_fields'],
            today_str=today_str,
            now_str=now_str,
        )

        base_scope = comp_domain & date_domain
        if status_filter != 'all':
            active_scope = base_scope & sdoms[status_filter]
        else:
            active_scope = base_scope

        total_in_scope = model_obj.search_count(active_scope)
        readiness['filtered_records'] = total_in_scope
        readiness['action_domain'] = list(active_scope)

        if total_in_scope == 0:
            result['state'] = STATE_NO_RECORDS
            result['scope_empty'] = True
            return result

        # Compute lifecycle counts cleanly via ORM
        if model_key in ('sale.order', 'purchase.order', 'stock.picking', 'project.task'):
            grouped_states = {
                state_val: count
                for state_val, count in model_obj._read_group(active_scope, ['state'], ['__count'])
            }
            completed, in_progress, pending, cancelled = self._map_grouped_states(
                model_key, grouped_states
            )
        else:
            # crm.lead uses stage_id.is_won & probability
            completed = model_obj.search_count(active_scope & sdoms['completed'])
            in_progress = model_obj.search_count(active_scope & sdoms['in_progress'])
            pending = model_obj.search_count(active_scope & sdoms['pending'])
            cancelled = 0

        open_count = in_progress + pending
        scheduled_open_count = (
            model_obj.search_count(active_scope & sdoms['scheduled_open'])
            if open_count > 0 and sdoms['deadline_supported']
            else 0
        )
        delayed_count = (
            model_obj.search_count(active_scope & sdoms['delayed'])
            if scheduled_open_count > 0
            else 0
        )

        stages = self._collect_stage_distribution(
            model_obj=model_obj,
            model_key=model_key,
            active_scope=active_scope,
            groupby_field=sdoms['stage_groupby'],
        )

        result['metrics'] = {
            'total': total_in_scope,
            'completed': completed,
            'in_progress': in_progress,
            'pending': pending,
            'cancelled': cancelled,
            'open': open_count,
            'evaluable': total_in_scope - cancelled,
            'deadline_supported': sdoms['deadline_supported'],
            'scheduled_open': scheduled_open_count,
            'delayed': delayed_count,
        }
        result['stages'] = stages
        result['domains'] = {
            'all': list(active_scope),
            'completed': list(active_scope & sdoms['completed']),
            'in_progress': list(active_scope & sdoms['in_progress']),
            'pending': list(active_scope & sdoms['pending']),
            'delayed': list(active_scope & sdoms['delayed']),
        }
        return result

    @api.model
    def _map_grouped_states(self, model_key, grouped_states):
        if model_key == 'project.task':
            completed = grouped_states.get('1_done', 0)
            cancelled = grouped_states.get('1_canceled', 0)
            pending = grouped_states.get('04_waiting_normal', 0)
            in_progress = sum(
                count
                for st, count in grouped_states.items()
                if st not in {'1_done', '1_canceled', '04_waiting_normal'}
            )
            return completed, in_progress, pending, cancelled

        if model_key == 'sale.order':
            return (
                grouped_states.get('sale', 0),
                grouped_states.get('sent', 0),
                grouped_states.get('draft', 0),
                grouped_states.get('cancel', 0),
            )

        if model_key == 'purchase.order':
            return (
                grouped_states.get('purchase', 0),
                grouped_states.get('sent', 0),
                grouped_states.get('draft', 0) + grouped_states.get('to approve', 0),
                grouped_states.get('cancel', 0),
            )

        # stock.picking
        return (
            grouped_states.get('done', 0),
            grouped_states.get('assigned', 0),
            (
                grouped_states.get('draft', 0)
                + grouped_states.get('waiting', 0)
                + grouped_states.get('confirmed', 0)
            ),
            grouped_states.get('cancel', 0),
        )

    @api.model
    def _collect_stage_distribution(self, model_obj, model_key, active_scope, groupby_field):
        stages = []
        field = model_obj._fields.get(groupby_field)
        if field is None or not model_obj.has_field_access(field, 'read'):
            return stages

        selection_labels = {}
        if field.type == 'selection':
            sel = field._description_selection(self.env)
            selection_labels = dict(sel)

        rows = model_obj._read_group(active_scope, [groupby_field], ['__count'])
        for group_val, count in rows:
            if not count:
                continue
            if field.type == 'many2one':
                if group_val:
                    stage_label = group_val.display_name
                    stage_dom = active_scope & Domain(groupby_field, '=', group_val.id)
                    sort_key = group_val.id
                else:
                    stage_label = _("Unstaged")
                    stage_dom = active_scope & Domain(groupby_field, '=', False)
                    sort_key = 0
            else:
                stage_label = selection_labels.get(group_val, str(group_val or _("Unspecified")))
                stage_dom = active_scope & Domain(groupby_field, '=', group_val)
                sort_key = str(group_val or '')

            stages.append({
                'model': model_key,
                'stage_name': stage_label,
                'count': count,
                'sort_key': str(sort_key),
                'domain': list(stage_dom),
            })

        stages.sort(key=lambda item: (-item['count'], item['stage_name'], item['sort_key']))
        return stages

    # -------------------------------------------------------------------------
    # Executive KPIs Builder (Strict 5-State Honesty)
    # -------------------------------------------------------------------------

    @api.model
    def _resolve_aggregate_unavailable_state(self, operational_results):
        """Determine exact reason when zero operational sources yielded records."""
        if not operational_results:
            return (
                STATE_NOT_INSTALLED,
                _("No operational Odoo applications are installed."),
            )

        states = [res['state'] for res in operational_results.values()]
        if all(st == STATE_NOT_INSTALLED for st in states):
            return (
                STATE_NOT_INSTALLED,
                _(
                    "Operational applications (CRM, Project, Sales, Purchase, Inventory) "
                    "are not installed in this database."
                ),
            )
        if any(st == STATE_MISSING_FIELDS for st in states) and not any(
            st == STATE_NO_RECORDS for st in states
        ):
            missing_models = [
                res['label']
                for res in operational_results.values()
                if res['state'] == STATE_MISSING_FIELDS
            ]
            return (
                STATE_MISSING_FIELDS,
                _(
                    "Records exist in %(models)s, but required fields are missing or restricted.",
                    models=", ".join(missing_models),
                ),
            )
        if any(st == STATE_NOT_RELIABLE for st in states) and not any(
            st == STATE_NO_RECORDS for st in states
        ):
            return (
                STATE_NOT_RELIABLE,
                _("Your user account does not have read permission on installed operational models."),
            )

        any_scope_empty = any(res.get('scope_empty') for res in operational_results.values())
        if any_scope_empty:
            return (
                STATE_NO_RECORDS,
                _("No operational records match the currently selected filter criteria."),
            )

        installed_labels = [
            res['app_name']
            for res in operational_results.values()
            if res['readiness']['installed'] and res['readiness']['accessible']
        ]
        return (
            STATE_NO_RECORDS,
            _(
                "Installed module(s) (%(apps)s) currently contain zero operational records.",
                apps=", ".join(dict.fromkeys(installed_labels)),
            ),
        )

    @api.model
    def _build_executive_kpis(self, operational_results, normalized_filters):
        active_sources = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]

        if not active_sources:
            unavail_state, unavail_reason = self._resolve_aggregate_unavailable_state(
                operational_results
            )
            return [
                self._make_kpi_card(
                    key='total_operations',
                    title=_("Total Operations"),
                    icon='fa-Briefcase',
                    fa_icon='fa-layer-group',
                    ui_icon='fa-cubes',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                ),
                self._make_kpi_card(
                    key='completed_operations',
                    title=_("Completed Operations"),
                    icon='fa-check-circle',
                    fa_icon='fa-check-circle',
                    ui_icon='fa-check-circle',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                ),
                self._make_kpi_card(
                    key='in_progress_operations',
                    title=_("In Progress"),
                    icon='fa-spinner',
                    fa_icon='fa-spinner',
                    ui_icon='fa-refresh',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                ),
                self._make_kpi_card(
                    key='pending_operations',
                    title=_("Pending"),
                    icon='fa-hourglass-half',
                    fa_icon='fa-hourglass-half',
                    ui_icon='fa-hourglass-half',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                ),
                self._make_kpi_card(
                    key='delayed_operations',
                    title=_("Delayed Operations"),
                    icon='fa-exclamation-triangle',
                    fa_icon='fa-exclamation-triangle',
                    ui_icon='fa-exclamation-triangle',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                ),
                self._make_kpi_card(
                    key='completion_rate',
                    title=_("Completion Rate"),
                    icon='fa-pie-chart',
                    fa_icon='fa-pie-chart',
                    ui_icon='fa-line-chart',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='percentage',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                ),
            ]

        total_ops = sum(s['metrics']['total'] for s in active_sources)
        completed_ops = sum(s['metrics']['completed'] for s in active_sources)
        in_progress_ops = sum(s['metrics']['in_progress'] for s in active_sources)
        pending_ops = sum(s['metrics']['pending'] for s in active_sources)
        cancelled_ops = sum(s['metrics']['cancelled'] for s in active_sources)
        open_ops = sum(s['metrics']['open'] for s in active_sources)
        evaluable_ops = sum(s['metrics']['evaluable'] for s in active_sources)
        scheduled_open_ops = sum(s['metrics']['scheduled_open'] for s in active_sources)
        delayed_ops = sum(s['metrics']['delayed'] for s in active_sources)
        any_deadline_field = any(s['metrics']['deadline_supported'] for s in active_sources)

        source_names = [s['label'] for s in active_sources]
        single_source = active_sources[0] if len(active_sources) == 1 else None

        def drilldown_for(bucket):
            if not single_source:
                return None
            return {
                'name': f"{single_source['label']} — {bucket.replace('_', ' ').title()}",
                'res_model': single_source['model'],
                'domain': single_source['domains'].get(bucket, []),
            }

        # Delayed KPI reliability check:
        # 1) If no deadline field exists on active source(s) -> missing_fields
        # 2) If open operations exist, yet ZERO open records have a deadline date set -> not_reliable
        #    (prevents displaying a misleading "0 Delayed" when deadlines are unconfigured!)
        if not any_deadline_field:
            delayed_state = STATE_MISSING_FIELDS
            delayed_val = None
            delayed_fmt = None
            delayed_sub = _("Active operational model(s) do not expose a readable deadline field.")
        elif open_ops > 0 and scheduled_open_ops == 0:
            delayed_state = STATE_NOT_RELIABLE
            delayed_val = None
            delayed_fmt = None
            delayed_sub = _(
                "%(open)s open record(s) exist, but none have a deadline date populated.",
                open=open_ops,
            )
        else:
            delayed_state = STATE_AVAILABLE
            delayed_val = delayed_ops
            delayed_fmt = f"{delayed_ops:,}"
            if open_ops == 0:
                delayed_sub = _("All active records are closed — 0 open items overdue.")
            else:
                delayed_sub = _(
                    "%(delayed)s overdue out of %(sched)s deadline-scheduled open record(s).",
                    delayed=delayed_ops,
                    sched=scheduled_open_ops,
                )

        # Completion Rate reliability check:
        # 1) If user is filtering by a single lifecycle status -> ratio is not applicable
        # 2) If all matching records are cancelled (evaluable_ops == 0) -> not_reliable
        if normalized_filters['status'] != 'all':
            rate_state = STATE_NOT_RELIABLE
            rate_val = None
            rate_fmt = None
            rate_sub = _(
                "Completion rate is not applicable while filtering by a single status (%(status)s).",
                status=normalized_filters['status'].replace('_', ' '),
            )
        elif evaluable_ops <= 0:
            rate_state = STATE_NOT_RELIABLE
            rate_val = None
            rate_fmt = None
            rate_sub = _(
                "All %(total)s matching record(s) are cancelled; completion rate cannot be calculated.",
                total=total_ops,
            )
        else:
            rate_state = STATE_AVAILABLE
            rate_val = round((completed_ops / evaluable_ops) * 100.0, 1)
            rate_fmt = f"{rate_val:.1f}%"
            excl_note = (
                _(" (excluding %(canc)s cancelled)", canc=cancelled_ops)
                if cancelled_ops
                else ""
            )
            rate_sub = _(
                "%(comp)s completed of %(eval)s active/closed record(s)%(note)s.",
                comp=completed_ops,
                eval=evaluable_ops,
                note=excl_note,
            )

        return [
            self._make_kpi_card(
                key='total_operations',
                title=_("Total Operations"),
                icon='fa-cubes',
                fa_icon='fa-cubes',
                ui_icon='fa-cubes',
                state=STATE_AVAILABLE,
                value=total_ops,
                formatted_value=f"{total_ops:,}",
                unit='count',
                subtitle=_(
                    "Aggregated across %(count)s active operational source(s): %(sources)s.",
                    count=len(active_sources),
                    sources=", ".join(source_names),
                ),
                contributing_sources=source_names,
                action=drilldown_for('all'),
            ),
            self._make_kpi_card(
                key='completed_operations',
                title=_("Completed Operations"),
                icon='fa-check-circle',
                fa_icon='fa-check-circle',
                ui_icon='fa-check-circle',
                state=STATE_AVAILABLE,
                value=completed_ops,
                formatted_value=f"{completed_ops:,}",
                unit='count',
                subtitle=_("Won opportunities, completed tasks, confirmed orders, and done transfers."),
                contributing_sources=source_names,
                action=drilldown_for('completed'),
            ),
            self._make_kpi_card(
                key='in_progress_operations',
                title=_("In Progress"),
                icon='fa-refresh',
                fa_icon='fa-refresh',
                ui_icon='fa-refresh',
                state=STATE_AVAILABLE,
                value=in_progress_ops,
                formatted_value=f"{in_progress_ops:,}",
                unit='count',
                subtitle=_("Operations actively advancing through qualified stages, sent quotes, or ready transfers."),
                contributing_sources=source_names,
                action=drilldown_for('in_progress'),
            ),
            self._make_kpi_card(
                key='pending_operations',
                title=_("Pending"),
                icon='fa-hourglass-half',
                fa_icon='fa-hourglass-half',
                ui_icon='fa-hourglass-half',
                state=STATE_AVAILABLE,
                value=pending_ops,
                formatted_value=f"{pending_ops:,}",
                unit='count',
                subtitle=_("Draft quotations/RFQs, waiting tasks, unreserved transfers, and approval queues."),
                contributing_sources=source_names,
                action=drilldown_for('pending'),
            ),
            self._make_kpi_card(
                key='delayed_operations',
                title=_("Delayed Operations"),
                icon='fa-exclamation-triangle',
                fa_icon='fa-exclamation-triangle',
                ui_icon='fa-exclamation-triangle',
                state=delayed_state,
                value=delayed_val,
                formatted_value=delayed_fmt,
                unit='count',
                subtitle=delayed_sub,
                contributing_sources=source_names,
                action=drilldown_for('delayed') if delayed_state == STATE_AVAILABLE else None,
            ),
            self._make_kpi_card(
                key='completion_rate',
                title=_("Completion Rate"),
                icon='fa-line-chart',
                fa_icon='fa-line-chart',
                ui_icon='fa-line-chart',
                state=rate_state,
                value=rate_val,
                formatted_value=rate_fmt,
                unit='percentage',
                subtitle=rate_sub,
                contributing_sources=source_names,
            ),
        ]

    @api.model
    def _make_kpi_card(
        self,
        key,
        title,
        icon,
        fa_icon,
        ui_icon,
        state,
        value,
        formatted_value,
        unit,
        subtitle,
        contributing_sources,
        action=None,
    ):
        return {
            'key': key,
            'title': title,
            'icon': ui_icon or fa_icon or icon,
            'state': state,
            'state_label': self._get_state_labels()[state],
            'value': value,
            'formatted_value': formatted_value,
            'unit': unit,
            'subtitle': subtitle,
            'contributing_sources': contributing_sources,
            'action': action,
        }

    # -------------------------------------------------------------------------
    # Charts Builder (Rendered ONLY When Real Verified Data Exists)
    # -------------------------------------------------------------------------

    @api.model
    def _build_charts(self, operational_results, normalized_filters):
        active_sources = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]
        if not active_sources:
            unavail_state, unavail_reason = self._resolve_aggregate_unavailable_state(
                operational_results
            )
            return {
                'workflow_distribution': {
                    'state': unavail_state,
                    'state_label': self._get_state_labels()[unavail_state],
                    'reason': unavail_reason,
                    'lifecycle_series': [],
                    'stage_rows': [],
                },
                'module_volume': {
                    'state': unavail_state,
                    'state_label': self._get_state_labels()[unavail_state],
                    'reason': unavail_reason,
                    'items': [],
                },
            }

        completed = sum(s['metrics']['completed'] for s in active_sources)
        in_progress = sum(s['metrics']['in_progress'] for s in active_sources)
        pending = sum(s['metrics']['pending'] for s in active_sources)
        cancelled = sum(s['metrics']['cancelled'] for s in active_sources)
        total = sum(s['metrics']['total'] for s in active_sources)

        lifecycle_series = [
            {'key': 'completed', 'label': _("Completed"), 'count': completed, 'color': '#059669'},
            {'key': 'in_progress', 'label': _("In Progress"), 'count': in_progress, 'color': '#2563eb'},
            {'key': 'pending', 'label': _("Pending"), 'count': pending, 'color': '#d97706'},
        ]
        if cancelled > 0:
            lifecycle_series.append(
                {'key': 'cancelled', 'label': _("Cancelled"), 'count': cancelled, 'color': '#64748b'}
            )

        stage_rows = []
        for src in active_sources:
            for st in src['stages']:
                pct = round((st['count'] / total) * 100.0, 1) if total else 0.0
                stage_rows.append({
                    'source_label': src['label'],
                    'model': src['model'],
                    'stage_name': st['stage_name'],
                    'count': st['count'],
                    'share_pct': pct,
                    'domain': st['domain'],
                })
        stage_rows.sort(key=lambda r: (-r['count'], r['source_label'], r['stage_name']))

        module_items = []
        for src in active_sources:
            m = src['metrics']
            module_items.append({
                'model': src['model'],
                'label': src['label'],
                'total': m['total'],
                'completed': m['completed'],
                'in_progress': m['in_progress'],
                'pending': m['pending'],
                'delayed': m['delayed'],
                'cancelled': m['cancelled'],
                'domain': src['domains']['all'],
            })
        module_items.sort(key=lambda item: (-item['total'], item['model']))

        return {
            'workflow_distribution': {
                'state': STATE_AVAILABLE,
                'state_label': self._get_state_labels()[STATE_AVAILABLE],
                'reason': _(
                    "Verified workflow distribution across %(total)s real record(s).",
                    total=total,
                ),
                'total': total,
                'lifecycle_series': lifecycle_series,
                'stage_rows': stage_rows[:12],
            },
            'module_volume': {
                'state': STATE_AVAILABLE,
                'state_label': self._get_state_labels()[STATE_AVAILABLE],
                'reason': _(
                    "Real operational volume across %(count)s active business module(s).",
                    count=len(module_items),
                ),
                'items': module_items,
            },
        }

    # -------------------------------------------------------------------------
    # Operational Alerts Builder
    # -------------------------------------------------------------------------

    @api.model
    def _build_operational_alerts(
        self, operational_results, supporting_results, companies, today_str, now_str
    ):
        active_ops = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]
        mail_info = supporting_results.get('mail.activity')
        mail_ready = mail_info and mail_info['state'] == STATE_AVAILABLE

        if not active_ops and not mail_ready:
            unavail_state, unavail_reason = self._resolve_aggregate_unavailable_state(
                operational_results
            )
            if (
                unavail_state == STATE_NOT_INSTALLED
                and mail_info
                and mail_info['state'] == STATE_NO_RECORDS
            ):
                unavail_state = STATE_NO_RECORDS
                unavail_reason = _(
                    "Scheduled Activities is installed with 0 records, and no operational modules have records."
                )
            return {
                'state': unavail_state,
                'state_label': self._get_state_labels()[unavail_state],
                'reason': unavail_reason,
                'items': [],
                'coverage_warnings': [],
            }

        alert_items = []
        coverage_warnings = []

        # 1. Overdue Scheduled Activities (mail.activity)
        if mail_ready:
            Activity = self.env['mail.activity']
            overdue_act_dom = Domain('active', '=', True) & Domain('date_deadline', '<', today_str)
            overdue_act_count = Activity.search_count(overdue_act_dom)
            if overdue_act_count > 0:
                alert_items.append({
                    'id': 'mail_activity_overdue',
                    'severity': 'critical',
                    'severity_label': _("Overdue"),
                    'title': _("Overdue Scheduled Activities"),
                    'description': _(
                        "%(count)s scheduled follow-up activity(ies) are past their due date.",
                        count=overdue_act_count,
                    ),
                    'count': overdue_act_count,
                    'source_label': _("Discuss / Mail"),
                    'action': {
                        'name': _("Overdue Activities"),
                        'res_model': 'mail.activity',
                        'domain': list(overdue_act_dom),
                    },
                })

        # 2. Per-module Delayed Operations & Executive Approval Queues
        for src in active_ops:
            m = src['metrics']
            model_key = src['model']
            model_obj = self.env[src['readiness']['resolved_model']]

            if m['open'] > 0 and not m['deadline_supported']:
                coverage_warnings.append(
                    _(
                        "%(label)s: deadline field is unavailable; overdue check skipped.",
                        label=src['label'],
                    )
                )
            elif m['open'] > 0 and m['scheduled_open'] == 0:
                coverage_warnings.append(
                    _(
                        "%(label)s: %(open)s open record(s) have no deadline date set.",
                        label=src['label'],
                        open=m['open'],
                    )
                )

            if m['delayed'] > 0:
                alert_items.append({
                    'id': f"{model_key}_delayed",
                    'severity': 'critical',
                    'severity_label': _("Overdue"),
                    'title': _(
                        "Delayed %(label)s",
                        label=src['label'],
                    ),
                    'description': _(
                        "%(count)s open record(s) in %(label)s have exceeded their scheduled deadline.",
                        count=m['delayed'],
                        label=src['label'],
                    ),
                    'count': m['delayed'],
                    'source_label': src['app_name'],
                    'action': {
                        'name': _("Delayed %(label)s", label=src['label']),
                        'res_model': model_key,
                        'domain': src['domains']['delayed'],
                    },
                })

            # Specific executive bottlenecks: Purchase Orders awaiting approval
            if model_key == 'purchase.order':
                approve_dom = Domain(src['domains']['all']) & Domain('state', '=', 'to approve')
                to_approve_count = model_obj.search_count(approve_dom)
                if to_approve_count > 0:
                    alert_items.append({
                        'id': 'purchase_to_approve',
                        'severity': 'warning',
                        'severity_label': _("Approval Needed"),
                        'title': _("Purchase Orders Awaiting Approval"),
                        'description': _(
                            "%(count)s purchase order(s) require management approval before confirmation.",
                            count=to_approve_count,
                        ),
                        'count': to_approve_count,
                        'source_label': src['app_name'],
                        'action': {
                            'name': _("Purchase Orders to Approve"),
                            'res_model': 'purchase.order',
                            'domain': list(approve_dom),
                        },
                    })

            # Project Tasks with Changes Requested
            if model_key == 'project.task':
                changes_dom = Domain(src['domains']['all']) & Domain(
                    'state', '=', '02_changes_requested'
                )
                changes_count = model_obj.search_count(changes_dom)
                if changes_count > 0:
                    alert_items.append({
                        'id': 'project_changes_requested',
                        'severity': 'warning',
                        'severity_label': _("Attention"),
                        'title': _("Tasks With Changes Requested"),
                        'description': _(
                            "%(count)s project task(s) are flagged with changes requested.",
                            count=changes_count,
                        ),
                        'count': changes_count,
                        'source_label': src['app_name'],
                        'action': {
                            'name': _("Tasks — Changes Requested"),
                            'res_model': 'project.task',
                            'domain': list(changes_dom),
                        },
                    })

            # Inventory Transfers Waiting Availability
            if model_key == 'stock.picking':
                waiting_dom = Domain(src['domains']['all']) & Domain(
                    'state', 'in', ['waiting', 'confirmed']
                )
                waiting_count = model_obj.search_count(waiting_dom)
                if waiting_count > 0:
                    alert_items.append({
                        'id': 'stock_waiting_availability',
                        'severity': 'info',
                        'severity_label': _("Pending Stock"),
                        'title': _("Transfers Waiting on Availability"),
                        'description': _(
                            "%(count)s inventory transfer(s) are waiting on stock or upstream operations.",
                            count=waiting_count,
                        ),
                        'count': waiting_count,
                        'source_label': src['app_name'],
                        'action': {
                            'name': _("Waiting Transfers"),
                            'res_model': 'stock.picking',
                            'domain': list(waiting_dom),
                        },
                    })

        severity_rank = {'critical': 0, 'warning': 1, 'info': 2}
        alert_items.sort(key=lambda a: (severity_rank.get(a['severity'], 9), -a['count'], a['id']))

        # If zero alerts triggered ONLY because open records lacked deadlines, flag not_reliable!
        total_scheduled_open = sum(s['metrics']['scheduled_open'] for s in active_ops)
        total_open = sum(s['metrics']['open'] for s in active_ops)
        if not alert_items and total_open > 0 and total_scheduled_open == 0 and not mail_ready:
            return {
                'state': STATE_NOT_RELIABLE,
                'state_label': self._get_state_labels()[STATE_NOT_RELIABLE],
                'reason': _(
                    "Open operational records exist, but none have deadline dates configured to evaluate overdue alerts reliably."
                ),
                'items': [],
                'coverage_warnings': coverage_warnings,
            }

        return {
            'state': STATE_AVAILABLE,
            'state_label': self._get_state_labels()[STATE_AVAILABLE],
            'reason': (
                _("%(count)s active operational alert condition(s) detected.", count=len(alert_items))
                if alert_items
                else _("All evaluated scheduled operations and approval queues are clear.")
            ),
            'items': alert_items,
            'coverage_warnings': coverage_warnings,
        }

    # -------------------------------------------------------------------------
    # Recent Activities Builder
    # -------------------------------------------------------------------------

    @api.model
    def _build_recent_activities(
        self, operational_results, supporting_results, companies, today_date
    ):
        mail_info = supporting_results.get('mail.activity')
        active_ops = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]

        # Prefer mail.activity when installed & holding records
        if mail_info and mail_info['state'] == STATE_AVAILABLE:
            Activity = self.env['mail.activity'].with_context(active_test=False)
            fetch_fields = ['res_name', 'date_deadline', 'user_id', 'active', 'write_date']
            opt = set(mail_info['available_optional_fields'])
            for extra in ('summary', 'activity_type_id', 'res_model', 'res_id', 'date_done'):
                if extra in opt:
                    fetch_fields.append(extra)

            records = Activity.search_fetch(
                Domain.TRUE,
                fetch_fields,
                order='write_date desc, id desc',
                limit=8,
            )
            items = []
            for rec in records:
                is_done = not rec.active
                deadline = rec.date_deadline
                if is_done:
                    act_status = 'completed'
                    act_status_label = _("Completed")
                elif deadline and deadline < today_date:
                    act_status = 'overdue'
                    act_status_label = _("Overdue")
                elif deadline and deadline == today_date:
                    act_status = 'today'
                    act_status_label = _("Due Today")
                else:
                    act_status = 'planned'
                    act_status_label = _("Planned")

                type_name = (
                    rec.activity_type_id.display_name
                    if 'activity_type_id' in opt and rec.activity_type_id
                    else _("Activity")
                )
                summary = rec.summary if 'summary' in opt and rec.summary else type_name
                res_model = rec.res_model if 'res_model' in opt else False
                res_id = rec.res_id if 'res_id' in opt else False
                can_navigate = bool(
                    res_model
                    and res_id
                    and res_model in self.env
                    and self.env[res_model].has_access('read')
                )

                items.append({
                    'id': f"activity_{rec.id}",
                    'kind': 'mail.activity',
                    'title': summary,
                    'record_name': rec.res_name or _("Linked Document"),
                    'model_label': type_name,
                    'user_name': rec.user_id.display_name if rec.user_id else _("Unassigned"),
                    'date_display': fields.Date.to_string(
                        rec.date_done if is_done and 'date_done' in opt and rec.date_done else deadline
                    ) or '',
                    'status': act_status,
                    'status_label': act_status_label,
                    'target': (
                        {'res_model': res_model, 'res_id': res_id}
                        if can_navigate
                        else None
                    ),
                })

            return {
                'state': STATE_AVAILABLE,
                'state_label': self._get_state_labels()[STATE_AVAILABLE],
                'source_type': 'mail.activity',
                'reason': _("Showing recent scheduled and completed follow-up activities."),
                'items': items,
            }

        # Fallback to verified operational record updates ONLY when real operational records exist
        if active_ops:
            items = []
            for src in active_ops:
                model_key = src['model']
                model_obj = self.env[src['readiness']['resolved_model']]
                recs = model_obj.search_fetch(
                    Domain(src['domains']['all']),
                    ['name', 'write_date'],
                    order='write_date desc, id desc',
                    limit=4,
                )
                for rec in recs:
                    items.append({
                        'id': f"{model_key}_{rec.id}",
                        'kind': 'operational_record',
                        'title': rec.display_name or rec.name or f"{src['label']} #{rec.id}",
                        'record_name': src['label'],
                        'model_label': src['app_name'],
                        'user_name': _("Operational Update"),
                        'date_display': fields.Datetime.to_string(rec.write_date) if rec.write_date else '',
                        'status': 'updated',
                        'status_label': _("Updated"),
                        'target': {'res_model': model_key, 'res_id': rec.id},
                    })
            items.sort(key=lambda x: (x['date_display'], x['id']), reverse=True)
            return {
                'state': STATE_AVAILABLE,
                'state_label': self._get_state_labels()[STATE_AVAILABLE],
                'source_type': 'operational_updates',
                'reason': _(
                    "No scheduled mail.activity records found; showing recent verified operational record updates."
                ),
                'items': items[:8],
            }

        # Honest unavailable state
        if not mail_info or mail_info['state'] == STATE_NOT_INSTALLED:
            return {
                'state': STATE_NOT_INSTALLED,
                'state_label': self._get_state_labels()[STATE_NOT_INSTALLED],
                'source_type': None,
                'reason': _(
                    "Neither Discuss / Mail (mail.activity) nor operational business apps are installed."
                ),
                'items': [],
            }

        if mail_info['state'] in (STATE_MISSING_FIELDS, STATE_NOT_RELIABLE):
            return {
                'state': mail_info['state'],
                'state_label': self._get_state_labels()[mail_info['state']],
                'source_type': None,
                'reason': mail_info['status_message'],
                'items': [],
            }

        return {
            'state': STATE_NO_RECORDS,
            'state_label': self._get_state_labels()[STATE_NO_RECORDS],
            'source_type': None,
            'reason': _("No scheduled activities or operational records exist yet."),
            'items': [],
        }

    # -------------------------------------------------------------------------
    # Department Performance Builder (Strictly Data-Backed)
    # -------------------------------------------------------------------------

    @api.model
    def _build_department_performance(
        self,
        operational_results,
        supporting_results,
        companies,
        date_window,
        status_filter,
        today_str,
        now_str,
    ):
        dept_info = supporting_results.get('hr.department')
        emp_info = supporting_results.get('hr.employee')
        active_ops = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]

        # 1. Not Installed check
        if (
            not dept_info
            or dept_info['state'] == STATE_NOT_INSTALLED
            or not emp_info
            or emp_info['state'] == STATE_NOT_INSTALLED
        ):
            return {
                'state': STATE_NOT_INSTALLED,
                'state_label': self._get_state_labels()[STATE_NOT_INSTALLED],
                'reason': _(
                    "Employees / HR Departments module (hr) is not installed; department performance cannot be evaluated."
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        if not operational_results or all(
            r['state'] == STATE_NOT_INSTALLED for r in operational_results.values()
        ):
            return {
                'state': STATE_NOT_INSTALLED,
                'state_label': self._get_state_labels()[STATE_NOT_INSTALLED],
                'reason': _(
                    "HR is installed, but no operational workflow modules (CRM, Project, Sales, Purchase, Inventory) are installed."
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        # 2. Access / Missing Fields check on HR
        for hr_src in (dept_info, emp_info):
            if hr_src['state'] in (STATE_NOT_RELIABLE, STATE_MISSING_FIELDS):
                return {
                    'state': hr_src['state'],
                    'state_label': self._get_state_labels()[hr_src['state']],
                    'reason': hr_src['status_message'],
                    'departments': [],
                    'unattributed_operations': None,
                }

        # 3. No Records check on Departments, Employees, or Operations
        if dept_info['state'] == STATE_NO_RECORDS:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': self._get_state_labels()[STATE_NO_RECORDS],
                'reason': _("No HR department records exist in the active company scope."),
                'departments': [],
                'unattributed_operations': None,
            }

        if emp_info['state'] == STATE_NO_RECORDS:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': self._get_state_labels()[STATE_NO_RECORDS],
                'reason': _("HR departments exist, but no employee records exist to link operational users."),
                'departments': [],
                'unattributed_operations': None,
            }

        if not active_ops:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': self._get_state_labels()[STATE_NO_RECORDS],
                'reason': _(
                    "HR departments exist, but zero operational records are available in the selected scope."
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        # Verify employee linkage fields (user_id & department_id)
        emp_opt = set(emp_info['available_optional_fields'])
        missing_link_fields = [f for f in ('user_id', 'department_id') if f not in emp_opt]
        if missing_link_fields:
            return {
                'state': STATE_MISSING_FIELDS,
                'state_label': self._get_state_labels()[STATE_MISSING_FIELDS],
                'reason': _(
                    "Employee directory is missing readable linkage fields required for department attribution: %(fields)s.",
                    fields=", ".join(missing_link_fields),
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        Dept = self.env[dept_info['resolved_model']]
        Emp = self.env[emp_info['resolved_model']]
        dept_comp_dom = self._build_company_domain(Dept, companies, company_optional=True)
        emp_comp_dom = self._build_company_domain(Emp, companies, company_optional=True)

        departments = Dept.search_fetch(dept_comp_dom, ['name'], order='name, id')
        if not departments:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': self._get_state_labels()[STATE_NO_RECORDS],
                'reason': _("No active HR departments found."),
                'departments': [],
                'unattributed_operations': None,
            }

        dept_map = {
            dept.id: {
                'id': dept.id,
                'name': dept.name,
                'employee_count': 0,
                'total': 0,
                'completed': 0,
                'in_progress': 0,
                'pending': 0,
                'cancelled': 0,
                'delayed': 0,
            }
            for dept in departments
        }

        # Single batched _read_group for headcount per department
        for dept_rec, emp_count in Emp._read_group(
            emp_comp_dom & Domain('department_id', 'in', list(dept_map)),
            ['department_id'],
            ['__count'],
        ):
            if dept_rec and dept_rec.id in dept_map:
                dept_map[dept_rec.id]['employee_count'] = emp_count

        # Map res.users -> department_id for employees linked to both a user and a department
        linked_emps = Emp.search_fetch(
            emp_comp_dom
            & Domain('user_id', '!=', False)
            & Domain('department_id', 'in', list(dept_map)),
            ['user_id', 'department_id'],
            order='id',
        )
        user_to_dept = {}
        for emp in linked_emps:
            if emp.user_id and emp.department_id and emp.user_id.id not in user_to_dept:
                user_to_dept[emp.user_id.id] = emp.department_id.id

        if not user_to_dept:
            return {
                'state': STATE_NOT_RELIABLE,
                'state_label': self._get_state_labels()[STATE_NOT_RELIABLE],
                'reason': _(
                    "Departments and operations exist, but no employees link an Odoo User (user_id) to a Department — department KPI attribution is not reliable."
                ),
                'departments': [],
                'unattributed_operations': sum(s['metrics']['total'] for s in active_ops),
            }

        attributed_total = 0
        unattributed_total = 0

        for src in active_ops:
            model_key = src['model']
            model_obj = self.env[src['readiness']['resolved_model']]
            opt_fields = set(src['readiness']['available_optional_fields'])
            user_field = 'user_ids' if model_key == 'project.task' else 'user_id'
            if user_field not in opt_fields:
                unattributed_total += src['metrics']['total']
                continue

            active_scope = Domain(src['domains']['all'])
            sdoms = self._get_source_status_domains(
                model_key,
                model_obj,
                src['readiness']['available_optional_fields'],
                today_str=today_str,
                now_str=now_str,
            )

            for bucket in ('completed', 'in_progress', 'pending', 'cancelled'):
                bucket_dom = active_scope & sdoms[bucket]
                for user_rec, cnt in model_obj._read_group(bucket_dom, [user_field], ['__count']):
                    if not cnt:
                        continue
                    uid = user_rec.id if user_rec else None
                    dept_id = user_to_dept.get(uid) if uid else None
                    if dept_id and dept_id in dept_map:
                        dept_map[dept_id][bucket] += cnt
                        dept_map[dept_id]['total'] += cnt
                        attributed_total += cnt
                    else:
                        unattributed_total += cnt

            if src['metrics']['delayed'] > 0:
                delayed_dom = active_scope & sdoms['delayed']
                for user_rec, cnt in model_obj._read_group(delayed_dom, [user_field], ['__count']):
                    if not cnt:
                        continue
                    uid = user_rec.id if user_rec else None
                    dept_id = user_to_dept.get(uid) if uid else None
                    if dept_id and dept_id in dept_map:
                        dept_map[dept_id]['delayed'] += cnt

        if attributed_total == 0:
            return {
                'state': STATE_NOT_RELIABLE,
                'state_label': self._get_state_labels()[STATE_NOT_RELIABLE],
                'reason': _(
                    "Operational records exist, none are assigned to users mapped to HR departments — department performance cannot be reliably calculated."
                ),
                'departments': [],
                'unattributed_operations': unattributed_total,
            }

        dept_rows = []
        for d in dept_map.values():
            if d['total'] == 0:
                # Only report performance metrics for departments backed by actual operational records,
                # or show explicit N/A completion rate without fabricating 0%.
                continue
            evaluable = d['total'] - d['cancelled']
            comp_rate = round((d['completed'] / evaluable) * 100.0, 1) if evaluable > 0 else None
            dept_rows.append({
                'id': d['id'],
                'name': d['name'],
                'employee_count': d['employee_count'],
                'total': d['total'],
                'completed': d['completed'],
                'in_progress': d['in_progress'],
                'pending': d['pending'],
                'delayed': d['delayed'],
                'completion_rate': comp_rate,
                'completion_rate_formatted': f"{comp_rate:.1f}%" if comp_rate is not None else _("N/A"),
                'action': {
                    'name': d['name'],
                    'res_model': 'hr.department',
                    'res_id': d['id'],
                },
            })

        dept_rows.sort(key=lambda r: (-r['total'], r['name'], r['id']))

        return {
            'state': STATE_AVAILABLE,
            'state_label': self._get_state_labels()[STATE_AVAILABLE],
            'reason': _(
                "Verified attribution of %(attr)s operational assignment(s) across %(depts)s department(s).",
                attr=attributed_total,
                depts=len(dept_rows),
            ),
            'departments': dept_rows,
            'unattributed_operations': unattributed_total,
        }

    # -------------------------------------------------------------------------
    # Readiness Summary
    # -------------------------------------------------------------------------

    @api.model
    def _summarize_readiness(self, sources_report):
        counts = {
            STATE_AVAILABLE: 0,
            STATE_NO_RECORDS: 0,
            STATE_NOT_INSTALLED: 0,
            STATE_MISSING_FIELDS: 0,
            STATE_NOT_RELIABLE: 0,
        }
        operational_installed = 0
        operational_with_records = 0

        for src in sources_report:
            st = src['state']
            counts[st] = counts.get(st, 0) + 1
            if src['category'] == 'operational':
                if src['installed']:
                    operational_installed += 1
                if st == STATE_AVAILABLE and not src.get('excluded_by_source_filter'):
                    operational_with_records += 1

        if operational_installed == 0:
            headline_state = STATE_NOT_INSTALLED
            headline = _("No Operational Applications Installed")
            explanation = _(
                "Base Odoo is active, but optional operational apps (CRM, Project, Sales, Purchase, Inventory) "
                "are not installed yet. Indicators are shown as unavailable rather than misleading zeros."
            )
        elif operational_with_records == 0:
            headline_state = STATE_NO_RECORDS
            headline = _("Operational Modules Installed — Awaiting Business Records")
            explanation = _(
                "One or more operational modules are installed, but zero matching operational records exist in the current scope. "
                "KPIs remain marked unavailable until real records are created."
            )
        else:
            headline_state = STATE_AVAILABLE
            headline = _("Live Operational Telemetry Active")
            explanation = _(
                "%(ready)s of %(installed)s installed operational workflow module(s) are actively supplying verified ORM metrics.",
                ready=operational_with_records,
                installed=operational_installed,
            )

        return {
            'total_sources': len(sources_report),
            'counts_by_state': counts,
            'operational_installed': operational_installed,
            'operational_with_records': operational_with_records,
            'headline_state': headline_state,
            'headline': headline,
            'explanation': explanation,
        }
