# Part of Al-Nafitha Technology Executive Suite. See LICENSE file for details.

from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

STATE_NOT_INSTALLED = 'not_installed'
STATE_NO_RECORDS = 'no_records'
STATE_AVAILABLE = 'available'
STATE_MISSING_FIELDS = 'missing_fields'
STATE_NOT_RELIABLE = 'not_reliable'

BRAND_AR = 'شركة النافذة للتقنية'
BRAND_EN = 'Al-Nafitha Technology'

VALID_LANGS = {'ar', 'en'}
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
    _description = 'Al-Nafitha CEO Executive Monitoring Service'

    # -------------------------------------------------------------------------
    # Bilingual Text Helper (Arabic Default + English Support)
    # -------------------------------------------------------------------------

    @api.model
    def _txt(self, lang, ar_template, en_template, **kwargs):
        template = ar_template if lang == 'ar' else en_template
        if kwargs:
            return template % kwargs
        return template

    @api.model
    def _format_money(self, amount, currency, lang):
        if amount is None:
            return None
        decimals = currency.decimal_places if currency and currency.decimal_places is not None else 2
        formatted_num = f"{amount:,.{decimals}f}"
        if not currency:
            return formatted_num
        symbol = currency.symbol or currency.name or ''
        if currency.position == 'before':
            return f"{symbol} {formatted_num}"
        return f"{formatted_num} {symbol}"

    # -------------------------------------------------------------------------
    # Public RPC Entry Point
    # -------------------------------------------------------------------------

    @api.model
    def get_dashboard_payload(self, filters=None):
        """Return verified executive KPIs, domain highlights, charts, alerts, and readiness.

        Enforces strict access control:
        1. Caller must be an internal user explicitly granted
           `odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer`.
        2. All ORM queries execute under the caller's own environment, ACLs,
           record rules, field groups, and authorized `self.env.companies`.
        3. Never uses elevated privileges or raw SQL.
        4. Never fabricates figures or displays misleading zeros for unavailable sources.
        """
        normalized_filters = self._normalize_filters(filters)
        lang = normalized_filters['lang']

        if not (
            self.env.user._is_internal()
            and self.env.user.has_group('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        ):
            raise AccessError(
                self._txt(
                    lang,
                    'غير مصرح لك بالوصول إلى لوحة متابعة الأداء التنفيذي لشركة النافذة للتقنية.',
                    'You are not authorized to access the Al-Nafitha Technology CEO Monitoring Dashboard.',
                )
            )

        # Accessing env.companies & env.company validates allowed_company_ids against user.company_ids
        companies = self.env.companies
        active_company = self.env.company

        now_dt = fields.Datetime.now()
        today_date = fields.Date.context_today(self)
        now_str = fields.Datetime.to_string(now_dt)
        today_str = fields.Date.to_string(today_date)
        today_start_str = fields.Datetime.to_string(datetime.combine(today_date, time.min))

        date_window = self._resolve_date_window(normalized_filters, today_date)

        source_defs = self._get_source_definitions(lang)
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
                    readiness_only = self._inspect_source_readiness(sdef, companies, lang)
                    readiness_only['excluded_by_source_filter'] = True
                    sources_report.append(readiness_only)
                    continue

                op_eval = self._evaluate_operational_source(
                    sdef,
                    companies=companies,
                    date_window=date_window,
                    status_filter=normalized_filters['status'],
                    today_str=today_str,
                    today_start_str=today_start_str,
                    now_str=now_str,
                    lang=lang,
                )
                operational_results[model_key] = op_eval
                sources_report.append(op_eval['readiness'])
            else:
                sup_eval = self._inspect_source_readiness(sdef, companies, lang)
                supporting_results[model_key] = sup_eval
                sources_report.append(sup_eval)

        kpis = self._build_executive_kpis(
            operational_results=operational_results,
            normalized_filters=normalized_filters,
            lang=lang,
        )
        domain_highlights = self._build_domain_highlights(
            operational_results=operational_results,
            companies=companies,
            active_company=active_company,
            date_window=date_window,
            today_date=today_date,
            today_str=today_str,
            today_start_str=today_start_str,
            now_str=now_str,
            lang=lang,
        )
        charts = self._build_charts(
            operational_results=operational_results,
            normalized_filters=normalized_filters,
            lang=lang,
        )
        alerts = self._build_operational_alerts(
            operational_results=operational_results,
            supporting_results=supporting_results,
            companies=companies,
            today_str=today_str,
            now_str=now_str,
            lang=lang,
        )
        recent_activities = self._build_recent_activities(
            operational_results=operational_results,
            supporting_results=supporting_results,
            companies=companies,
            today_date=today_date,
            lang=lang,
        )
        department_performance = self._build_department_performance(
            operational_results=operational_results,
            supporting_results=supporting_results,
            companies=companies,
            today_str=today_str,
            today_start_str=today_start_str,
            now_str=now_str,
            lang=lang,
        )
        readiness_summary = self._summarize_readiness(sources_report, lang)
        environment_info = self._detect_environment_mode(lang)

        return {
            'meta': {
                'brand': {
                    'ar': BRAND_AR,
                    'en': BRAND_EN,
                    'active': BRAND_AR if lang == 'ar' else BRAND_EN,
                    'subtitle': self._txt(
                        lang,
                        'منظومة المتابعة التنفيذية ومؤشرات الأداء التشغيلي',
                        'Executive Operations & Performance Monitoring Suite',
                    ),
                },
                'lang': lang,
                'direction': 'rtl' if lang == 'ar' else 'ltr',
                'environment': environment_info,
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
                'state_labels': self._get_state_labels(lang),
            },
            'readiness_summary': readiness_summary,
            'kpis': kpis,
            'domain_highlights': domain_highlights,
            'charts': charts,
            'alerts': alerts,
            'recent_activities': recent_activities,
            'department_performance': department_performance,
            'data_sources': sources_report,
        }

    # -------------------------------------------------------------------------
    # Environment Mode Detection (Demo / Synthetic vs Clean Database)
    # -------------------------------------------------------------------------

    @api.model
    def _detect_environment_mode(self, lang):
        demo_modules_count = 0
        if 'ir.module.module' in self.env and self.env['ir.module.module'].has_access('read'):
            demo_modules_count = self.env['ir.module.module'].search_count([
                ('state', '=', 'installed'),
                ('demo', '=', True),
            ])

        dbname = (self.env.cr.dbname or '').lower()
        name_indicates_synthetic = any(
            token in dbname for token in ('synthetic', 'showcase', 'training')
        )
        has_base_demo_data = bool(
            self.env['ir.model.data']._xmlid_to_res_id('base.user_demo', raise_if_not_found=False)
        )
        is_demo_showcase = bool(
            demo_modules_count > 0 or has_base_demo_data or name_indicates_synthetic
        )

        if not is_demo_showcase:
            return {
                'is_demo_showcase': False,
                'demo_modules_count': 0,
                'badge': '',
                'title': '',
                'message': '',
            }

        return {
            'is_demo_showcase': True,
            'demo_modules_count': demo_modules_count,
            'badge': self._txt(lang, 'بيئة عرض تدريبية', 'Demonstration Environment'),
            'title': self._txt(
                lang,
                'تنبيه بيئة العرض التدريبية — بيانات استعراضية غير إنتاجية',
                'Demonstration & Training Data Notice — Non-Production Showcase',
            ),
            'message': self._txt(
                lang,
                'تحتوي قاعدة البيانات الحالية على بيانات تدريبية/تجريبية محمّلة لأغراض استعراض المؤشرات والرسوم البيانية، ويجب عدم الخلط بينها وبين البيانات التشغيلية الفعلية لشركة النافذة للتقنية.',
                'This database contains loaded training/demonstration records for showcasing KPIs and charts. It must not be confused with live operational company data of Al-Nafitha Technology.',
            ),
        }

    # -------------------------------------------------------------------------
    # Configuration & Input Normalization
    # -------------------------------------------------------------------------

    @api.model
    def _get_state_labels(self, lang='ar'):
        return {
            STATE_AVAILABLE: self._txt(lang, 'متاح وموثق', 'Available'),
            STATE_NOT_INSTALLED: self._txt(lang, 'التطبيق غير مثبت', 'App Not Installed'),
            STATE_NO_RECORDS: self._txt(lang, 'لا توجد سجلات', 'No Records'),
            STATE_MISSING_FIELDS: self._txt(lang, 'حقول مطلوبة مفقودة', 'Missing Fields'),
            STATE_NOT_RELIABLE: self._txt(lang, 'غير قابل للاحتساب', 'Not Reliable'),
        }

    @api.model
    def _get_source_definitions(self, lang='ar'):
        return [
            {
                'model': 'crm.lead',
                'label': self._txt(lang, 'فرص المبيعات والعلاقات', 'CRM Pipeline'),
                'app_name': self._txt(lang, 'إدارة علاقات العملاء', 'CRM'),
                'module': 'crm',
                'category': 'operational',
                'icon': 'crisis_alert',
                'required_fields': ['name', 'stage_id', 'probability', 'active', 'create_date'],
                'optional_fields': [
                    'type', 'date_deadline', 'user_id', 'company_id',
                    'expected_revenue', 'company_currency',
                ],
                'date_field': 'create_date',
                'date_type': 'datetime',
                'company_optional': True,
            },
            {
                'model': 'project.task',
                'label': self._txt(lang, 'مهام المشاريع', 'Project Tasks'),
                'app_name': self._txt(lang, 'المشاريع', 'Project'),
                'module': 'project',
                'category': 'operational',
                'icon': 'checklist',
                'required_fields': ['name', 'state', 'create_date'],
                'optional_fields': ['stage_id', 'project_id', 'date_deadline', 'user_ids', 'company_id'],
                'date_field': 'create_date',
                'date_type': 'datetime',
                'company_optional': True,
            },
            {
                'model': 'sale.order',
                'label': self._txt(lang, 'أوامر وعروض المبيعات', 'Sales Orders'),
                'app_name': self._txt(lang, 'المبيعات', 'Sales'),
                'module': 'sale',
                'category': 'operational',
                'icon': 'shopping_cart',
                'required_fields': ['name', 'state', 'date_order'],
                'optional_fields': [
                    'validity_date', 'commitment_date', 'user_id',
                    'company_id', 'amount_total', 'currency_id',
                ],
                'date_field': 'date_order',
                'date_type': 'datetime',
                'company_optional': False,
            },
            {
                'model': 'purchase.order',
                'label': self._txt(lang, 'أوامر وطلبات الشراء', 'Purchase Orders'),
                'app_name': self._txt(lang, 'المشتريات', 'Purchase'),
                'module': 'purchase',
                'category': 'operational',
                'icon': 'local_shipping',
                'required_fields': ['name', 'state', 'date_order'],
                'optional_fields': [
                    'date_planned', 'date_approve', 'user_id',
                    'company_id', 'amount_total', 'currency_id',
                ],
                'date_field': 'date_order',
                'date_type': 'datetime',
                'company_optional': False,
            },
            {
                'model': 'stock.picking',
                'label': self._txt(lang, 'تحويلات وحركات المخزون', 'Inventory Transfers'),
                'app_name': self._txt(lang, 'المخزون', 'Inventory'),
                'module': 'stock',
                'category': 'operational',
                'icon': 'inventory_2',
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
                'label': self._txt(lang, 'دليل القوى العاملة', 'Workforce Directory'),
                'app_name': self._txt(lang, 'الموارد البشرية', 'Employees'),
                'module': 'hr',
                'category': 'supporting',
                'icon': 'badge',
                'required_fields': ['name', 'active'],
                'optional_fields': ['department_id', 'user_id', 'company_id'],
                'company_optional': True,
            },
            {
                'model': 'hr.department',
                'label': self._txt(lang, 'الأقسام والإدارات', 'HR Departments'),
                'app_name': self._txt(lang, 'الموارد البشرية', 'Employees'),
                'module': 'hr',
                'category': 'supporting',
                'icon': 'account_tree',
                'required_fields': ['name', 'active'],
                'optional_fields': ['company_id'],
                'company_optional': True,
            },
            {
                'model': 'mail.activity',
                'label': self._txt(lang, 'الأنشطة والمتابعات المجدولة', 'Scheduled Activities'),
                'app_name': self._txt(lang, 'المتابعات والتنبيهات', 'Activities'),
                'module': 'mail',
                'category': 'supporting',
                'icon': 'schedule',
                'required_fields': ['res_name', 'date_deadline', 'user_id', 'active'],
                'optional_fields': ['summary', 'activity_type_id', 'res_model', 'res_id', 'date_done'],
                'company_optional': True,
                'include_archived_in_readiness': True,
            },
        ]

    @api.model
    def _normalize_filters(self, filters):
        raw = filters if isinstance(filters, dict) else {}

        lang = raw.get('lang')
        if lang not in VALID_LANGS:
            lang = 'ar'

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
            'lang': lang,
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
        """Resolve installed model and verify read access under current user ACLs."""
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
    def _sum_monetary_by_currency(
        self, model_obj, domain, amount_field, currency_field, target_currency, active_company, ref_date
    ):
        """Aggregate monetary totals grouped by currency and convert cleanly to company currency."""
        amt_f = model_obj._fields.get(amount_field)
        if amt_f is None or not model_obj.has_field_access(amt_f, 'read'):
            return None

        curr_f = model_obj._fields.get(currency_field) if currency_field else None
        if curr_f is not None and model_obj.has_field_access(curr_f, 'read') and target_currency:
            total = 0.0
            for curr_rec, raw_sum in model_obj._read_group(
                domain, [currency_field], [f'{amount_field}:sum']
            ):
                val = raw_sum or 0.0
                if not val:
                    continue
                if curr_rec and curr_rec.id != target_currency.id:
                    total += curr_rec._convert(
                        val, target_currency, active_company, ref_date, round=False
                    )
                else:
                    total += val
            return round(total, target_currency.decimal_places if target_currency else 2)

        rows = model_obj._read_group(domain, [], [f'{amount_field}:sum'])
        raw_total = rows[0][0] if rows and rows[0][0] else 0.0
        return round(raw_total, target_currency.decimal_places if target_currency else 2)

    @api.model
    def _inspect_source_readiness(self, sdef, companies, lang='ar'):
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
                'status_message': self._txt(
                    lang,
                    "تطبيق '%(app)s' (%(model)s) غير مثبت في النظام حالياً.",
                    "Application '%(app)s' (%(model)s) is not installed.",
                    app=sdef['app_name'],
                    model=sdef['model'],
                ),
            })
            return base_info

        if err_state == STATE_NOT_RELIABLE or model_obj is None:
            base_info.update({
                'state': STATE_NOT_RELIABLE,
                'status_message': self._txt(
                    lang,
                    "النموذج '%(model)s' مثبت، لكن حساب المستخدم الحالي لا يملك صلاحية القراءة.",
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

        # For polymorphic mail.activity, scope readiness count to readable records in active companies
        if sdef['model'] == 'mail.activity':
            total_count = len(
                self._filter_accessible_company_activities(
                    search_model, Domain.TRUE, companies, limit=None
                )
            )
        else:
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

        fallback_note = ''
        if resolved_name != sdef['model']:
            fallback_note = self._txt(
                lang,
                ' (عبر الدليل العام %(fallback)s)',
                ' (via %(fallback)s directory view)',
                fallback=resolved_name,
            )

        if total_count == 0:
            base_info.update({
                'state': STATE_NO_RECORDS,
                'status_message': self._txt(
                    lang,
                    'النموذج مثبت%(note)s — لا توجد سجلات ضمن نطاق الشركة النشطة.',
                    'Model installed%(note)s — no records available in the active company scope.',
                    note=fallback_note,
                ),
            })
        elif missing_req:
            base_info.update({
                'state': STATE_MISSING_FIELDS,
                'status_message': self._txt(
                    lang,
                    'توجد سجلات (%(count)s)، لكن بعض الحقول المطلوبة مفقودة أو مقيدة: %(fields)s.',
                    'Records exist (%(count)s), but required fields are missing or restricted: %(fields)s.',
                    count=total_count,
                    fields=', '.join(missing_req),
                ),
            })
        else:
            base_info.update({
                'state': STATE_AVAILABLE,
                'status_message': self._txt(
                    lang,
                    'جاهز وموثق%(note)s — تم التحقق من %(count)s سجل متاح.',
                    'Ready%(note)s — %(count)s accessible record(s) verified.',
                    note=fallback_note,
                    count=total_count,
                ),
            })
        return base_info

    # -------------------------------------------------------------------------
    # Polymorphic Activity Multi-Company & ACL Filter
    # -------------------------------------------------------------------------

    @api.model
    def _filter_accessible_company_activities(self, activity_model, domain, companies, limit=None):
        """Return mail.activity records whose target documents belong to allowed companies and are readable."""
        has_res_model = 'res_model' in activity_model._fields and activity_model.has_field_access(
            activity_model._fields['res_model'], 'read'
        )
        has_res_id = 'res_id' in activity_model._fields and activity_model.has_field_access(
            activity_model._fields['res_id'], 'read'
        )
        fetch_fields = ['id', 'user_id', 'active', 'date_deadline', 'write_date']
        if has_res_model:
            fetch_fields.append('res_model')
        if has_res_id:
            fetch_fields.append('res_id')

        candidates = activity_model.search_fetch(
            domain,
            fetch_fields,
            order='write_date desc, id desc',
            limit=max(limit * 4, 80) if limit else None,
        )
        if not candidates:
            return activity_model.browse()

        if not (has_res_model and has_res_id):
            return candidates[:limit] if limit else candidates

        ids_by_model = {}
        for act in candidates:
            if act.res_model and act.res_id:
                ids_by_model.setdefault(act.res_model, set()).add(act.res_id)

        allowed_targets = set()
        for rmodel, rids in ids_by_model.items():
            if rmodel not in self.env:
                continue
            target_env = self.env[rmodel]
            if not target_env.has_access('read'):
                continue
            comp_dom = self._build_company_domain(target_env, companies, company_optional=True)
            # Include archived target documents if readable, while enforcing record rules & company domain
            valid_recs = target_env.with_context(active_test=False).search(
                Domain('id', 'in', list(rids)) & comp_dom
            )
            for vid in valid_recs.ids:
                allowed_targets.add((rmodel, vid))

        kept_ids = []
        for act in candidates:
            if not act.res_model or not act.res_id:
                # Standalone activity without target document: keep if assigned to a user in allowed companies
                if not act.user_id or bool(act.user_id.company_ids & companies):
                    kept_ids.append(act.id)
            elif (act.res_model, act.res_id) in allowed_targets:
                kept_ids.append(act.id)
            if limit and len(kept_ids) >= limit:
                break

        return activity_model.browse(kept_ids)

    # -------------------------------------------------------------------------
    # Operational Source Classification & ORM Aggregation
    # -------------------------------------------------------------------------

    @api.model
    def _get_source_status_domains(
        self, model_key, model_obj, available_optional, today_str, today_start_str, now_str
    ):
        """Return exact NULL-safe ORM Domain definitions for lifecycle buckets per model."""
        has_opt = set(available_optional)

        if model_key == 'crm.lead':
            stage_model = self.env.get('crm.stage')
            has_is_won = (
                stage_model is not None
                and 'is_won' in stage_model._fields
                and stage_model.has_access('read')
            )
            low_or_null_prob = Domain('probability', '=', False) | Domain('probability', '<', 100)
            if has_is_won:
                completed_dom = Domain('stage_id.is_won', '=', True) | Domain('probability', '>=', 100)
                not_won_stage = Domain('stage_id', '=', False) | Domain('stage_id.is_won', '=', False)
                open_base = not_won_stage & low_or_null_prob
            else:
                completed_dom = Domain('probability', '>=', 100)
                open_base = low_or_null_prob

            pending_dom = open_base & (
                Domain('stage_id', '=', False)
                | Domain('probability', '=', False)
                | Domain('probability', '<=', 10)
            )
            in_progress_dom = (
                open_base & Domain('stage_id', '!=', False) & Domain('probability', '>', 10)
            )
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
            deadline_supported = 'date_order' in model_obj._fields
            scheduled_open_dom = (
                open_base & Domain('date_order', '!=', False)
                if deadline_supported
                else Domain.FALSE
            )
            # Compare RFQ Order Deadline against start of today so RFQs created today are not falsely overdue
            if 'date_planned' in has_opt:
                delayed_cond = (
                    (Domain('date_order', '!=', False) & Domain('date_order', '<', today_start_str))
                    | (Domain('date_planned', '!=', False) & Domain('date_planned', '<', now_str))
                )
            else:
                delayed_cond = Domain('date_order', '!=', False) & Domain('date_order', '<', today_start_str)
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
        self, sdef, companies, date_window, status_filter, today_str, today_start_str, now_str, lang='ar'
    ):
        readiness = self._inspect_source_readiness(sdef, companies, lang)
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
            today_start_str=today_start_str,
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

        if model_key in ('sale.order', 'purchase.order', 'stock.picking', 'project.task'):
            grouped_states = {
                state_val: count
                for state_val, count in model_obj._read_group(active_scope, ['state'], ['__count'])
            }
            completed, in_progress, pending, cancelled = self._map_grouped_states(
                model_key, grouped_states
            )
        else:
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
            lang=lang,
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
            'base_scope': list(base_scope),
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
    def _translate_selection_state(self, model_key, raw_val, fallback_label, lang):
        if lang != 'ar':
            return fallback_label
        ar_map = {
            'sale.order': {
                'draft': 'عرض سعر مبدئي',
                'sent': 'عرض سعر مرسل',
                'sale': 'أمر بيع مؤكد',
                'cancel': 'ملغى',
            },
            'purchase.order': {
                'draft': 'طلب عرض سعر',
                'sent': 'طلب مرسل للمورد',
                'to approve': 'بانتظار الاعتماد',
                'purchase': 'أمر شراء مؤكد',
                'cancel': 'ملغى',
            },
            'stock.picking': {
                'draft': 'مسودة تحويل',
                'waiting': 'بانتظار عملية مرتبطة',
                'confirmed': 'بانتظار توفر المخزون',
                'assigned': 'جاهز للتنفيذ',
                'done': 'منفذ ومكتمل',
                'cancel': 'ملغى',
            },
            'project.task': {
                '01_in_progress': 'قيد التنفيذ',
                '02_changes_requested': 'مطلوب تعديلات',
                '03_approved': 'معتمد',
                '04_waiting_normal': 'بانتظار إجراء',
                '1_done': 'مكتمل',
                '1_canceled': 'ملغى',
            },
        }
        return ar_map.get(model_key, {}).get(raw_val, fallback_label)

    @api.model
    def _collect_stage_distribution(self, model_obj, model_key, active_scope, groupby_field, lang='ar'):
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
                    stage_label = self._txt(lang, 'غير مصنف بمرحلة', 'Unstaged')
                    stage_dom = active_scope & Domain(groupby_field, '=', False)
                    sort_key = 0
            else:
                raw_label = selection_labels.get(
                    group_val,
                    str(group_val or self._txt(lang, 'غير محدد', 'Unspecified')),
                )
                stage_label = self._translate_selection_state(
                    model_key, group_val, raw_label, lang
                )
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
    def _resolve_aggregate_unavailable_state(self, operational_results, lang='ar'):
        if not operational_results:
            return (
                STATE_NOT_INSTALLED,
                self._txt(
                    lang,
                    'لا توجد تطبيقات أعمال تشغيلية مثبتة حالياً.',
                    'No operational business applications are currently installed.',
                ),
            )

        states = [res['state'] for res in operational_results.values()]
        if all(st == STATE_NOT_INSTALLED for st in states):
            return (
                STATE_NOT_INSTALLED,
                self._txt(
                    lang,
                    'تطبيقات العمليات (المبيعات، المشتريات، المخزون، المشاريع، علاقات العملاء) غير مثبتة في قاعدة البيانات الحالية.',
                    'Operational applications (CRM, Project, Sales, Purchase, Inventory) are not installed in this database.',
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
                self._txt(
                    lang,
                    'توجد سجلات في %(models)s، لكن الحقول المطلوبة مفقودة أو مقيدة الصلاحية.',
                    'Records exist in %(models)s, but required fields are missing or restricted.',
                    models='، '.join(missing_models) if lang == 'ar' else ', '.join(missing_models),
                ),
            )
        if any(st == STATE_NOT_RELIABLE for st in states) and not any(
            st == STATE_NO_RECORDS for st in states
        ):
            return (
                STATE_NOT_RELIABLE,
                self._txt(
                    lang,
                    'حساب المستخدم الحالي لا يملك صلاحية قراءة النماذج التشغيلية المثبتة.',
                    'Your user account does not have read permission on installed operational models.',
                ),
            )

        any_scope_empty = any(res.get('scope_empty') for res in operational_results.values())
        if any_scope_empty:
            return (
                STATE_NO_RECORDS,
                self._txt(
                    lang,
                    'لا توجد سجلات تشغيلية تطابق محددات التصفية المختارة حالياً.',
                    'No operational records match the currently selected filter criteria.',
                ),
            )

        installed_labels = [
            res['app_name']
            for res in operational_results.values()
            if res['readiness']['installed'] and res['readiness']['accessible']
        ]
        sep = '، ' if lang == 'ar' else ', '
        return (
            STATE_NO_RECORDS,
            self._txt(
                lang,
                'التطبيقات المثبتة (%(apps)s) لا تحتوي على أي سجلات تشغيلية حتى الآن.',
                'Installed module(s) (%(apps)s) currently contain zero operational records.',
                apps=sep.join(dict.fromkeys(installed_labels)),
            ),
        )

    @api.model
    def _build_executive_kpis(self, operational_results, normalized_filters, lang='ar'):
        active_sources = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]

        kpi_titles = {
            'total_operations': self._txt(lang, 'إجمالي العمليات', 'Total Operations'),
            'completed_operations': self._txt(lang, 'العمليات المكتملة', 'Completed Operations'),
            'in_progress_operations': self._txt(lang, 'قيد التنفيذ', 'In Progress'),
            'pending_operations': self._txt(lang, 'بانتظار الإجراء', 'Pending'),
            'delayed_operations': self._txt(lang, 'العمليات المتأخرة', 'Delayed Operations'),
            'completion_rate': self._txt(lang, 'معدل الإنجاز', 'Completion Rate'),
        }

        if not active_sources:
            unavail_state, unavail_reason = self._resolve_aggregate_unavailable_state(
                operational_results, lang
            )
            return [
                self._make_kpi_card(
                    key='total_operations',
                    title=kpi_titles['total_operations'],
                    icon='deployed_code',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                    lang=lang,
                ),
                self._make_kpi_card(
                    key='completed_operations',
                    title=kpi_titles['completed_operations'],
                    icon='check_circle',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                    lang=lang,
                ),
                self._make_kpi_card(
                    key='in_progress_operations',
                    title=kpi_titles['in_progress_operations'],
                    icon='autorenew',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                    lang=lang,
                ),
                self._make_kpi_card(
                    key='pending_operations',
                    title=kpi_titles['pending_operations'],
                    icon='hourglass_empty',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                    lang=lang,
                ),
                self._make_kpi_card(
                    key='delayed_operations',
                    title=kpi_titles['delayed_operations'],
                    icon='warning',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='count',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                    lang=lang,
                ),
                self._make_kpi_card(
                    key='completion_rate',
                    title=kpi_titles['completion_rate'],
                    icon='pie_chart',
                    state=unavail_state,
                    value=None,
                    formatted_value=None,
                    unit='percentage',
                    subtitle=unavail_reason,
                    contributing_sources=[],
                    lang=lang,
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
        sep = '، ' if lang == 'ar' else ', '

        bucket_titles = {
            'all': self._txt(lang, 'كافة السجلات', 'All'),
            'completed': self._txt(lang, 'المكتملة', 'Completed'),
            'in_progress': self._txt(lang, 'قيد التنفيذ', 'In Progress'),
            'pending': self._txt(lang, 'بانتظار الإجراء', 'Pending'),
            'delayed': self._txt(lang, 'المتأخرة', 'Delayed'),
        }

        def drilldown_for(bucket):
            if not single_source:
                return None
            return {
                'name': f"{single_source['label']} — {bucket_titles.get(bucket, bucket)}",
                'res_model': single_source['model'],
                'domain': single_source['domains'].get(bucket, []),
            }

        if not any_deadline_field:
            delayed_state = STATE_MISSING_FIELDS
            delayed_val = None
            delayed_fmt = None
            delayed_sub = self._txt(
                lang,
                'النماذج التشغيلية النشطة لا توفر حقل موعد استحقاق قابل للقراءة.',
                'Active operational model(s) do not expose a readable deadline field.',
            )
        elif open_ops > 0 and scheduled_open_ops == 0:
            delayed_state = STATE_NOT_RELIABLE
            delayed_val = None
            delayed_fmt = None
            delayed_sub = self._txt(
                lang,
                'يوجد %(open)s سجل مفتوح، ولكن لم يتم تحديد تاريخ استحقاق لأي منها.',
                '%(open)s open record(s) exist, but none have a deadline date populated.',
                open=open_ops,
            )
        else:
            delayed_state = STATE_AVAILABLE
            delayed_val = delayed_ops
            delayed_fmt = f"{delayed_ops:,}"
            if open_ops == 0:
                delayed_sub = self._txt(
                    lang,
                    'جميع السجلات النشطة مغلقة — لا توجد عناصر مفتوحة متأخرة.',
                    'All active records are closed — 0 open items overdue.',
                )
            else:
                delayed_sub = self._txt(
                    lang,
                    '%(delayed)s سجل متأخر من أصل %(sched)s سجل مفتوح مرتبط بموعد استحقاق.',
                    '%(delayed)s overdue out of %(sched)s deadline-scheduled open record(s).',
                    delayed=delayed_ops,
                    sched=scheduled_open_ops,
                )

        if normalized_filters['status'] != 'all':
            rate_state = STATE_NOT_RELIABLE
            rate_val = None
            rate_fmt = None
            rate_sub = self._txt(
                lang,
                'معدل الإنجاز غير قابل للتطبيق عند التصفية بحالة منفردة.',
                'Completion rate is not applicable while filtering by a single status.',
            )
        elif evaluable_ops <= 0:
            rate_state = STATE_NOT_RELIABLE
            rate_val = None
            rate_fmt = None
            rate_sub = self._txt(
                lang,
                'جميع السجلات المطابقة (%(total)s) ملغاة؛ لا يمكن احتساب معدل الإنجاز.',
                'All %(total)s matching record(s) are cancelled; completion rate cannot be calculated.',
                total=total_ops,
            )
        else:
            rate_state = STATE_AVAILABLE
            rate_val = round((completed_ops / evaluable_ops) * 100.0, 1)
            rate_fmt = f"{rate_val:.1f}%"
            excl_note = (
                self._txt(
                    lang,
                    ' (باستثناء %(canc)s ملغى)',
                    ' (excluding %(canc)s cancelled)',
                    canc=cancelled_ops,
                )
                if cancelled_ops
                else ''
            )
            rate_sub = self._txt(
                lang,
                '%(comp)s مكتمل من أصل %(eval)s سجل تشغيلي فعلي%(note)s.',
                '%(comp)s completed of %(eval)s active/closed record(s)%(note)s.',
                comp=completed_ops,
                eval=evaluable_ops,
                note=excl_note,
            )

        return [
            self._make_kpi_card(
                key='total_operations',
                title=kpi_titles['total_operations'],
                icon='deployed_code',
                state=STATE_AVAILABLE,
                value=total_ops,
                formatted_value=f"{total_ops:,}",
                unit='count',
                subtitle=self._txt(
                    lang,
                    'مجمّع من %(count)s مصدر تشغيلي نشط: %(sources)s.',
                    'Aggregated across %(count)s active operational source(s): %(sources)s.',
                    count=len(active_sources),
                    sources=sep.join(source_names),
                ),
                contributing_sources=source_names,
                action=drilldown_for('all'),
                lang=lang,
            ),
            self._make_kpi_card(
                key='completed_operations',
                title=kpi_titles['completed_operations'],
                icon='check_circle',
                state=STATE_AVAILABLE,
                value=completed_ops,
                formatted_value=f"{completed_ops:,}",
                unit='count',
                subtitle=self._txt(
                    lang,
                    'الفرص الرابحة، المهام المنجزة، الأوامر المؤكدة، والتحويلات المنفذة.',
                    'Won opportunities, completed tasks, confirmed orders, and done transfers.',
                ),
                contributing_sources=source_names,
                action=drilldown_for('completed'),
                lang=lang,
            ),
            self._make_kpi_card(
                key='in_progress_operations',
                title=kpi_titles['in_progress_operations'],
                icon='autorenew',
                state=STATE_AVAILABLE,
                value=in_progress_ops,
                formatted_value=f"{in_progress_ops:,}",
                unit='count',
                subtitle=self._txt(
                    lang,
                    'العمليات الجارية عبر المراحل المؤهلة، العروض المرسلة، والتحويلات الجاهزة.',
                    'Operations actively advancing through qualified stages, sent quotes, or ready transfers.',
                ),
                contributing_sources=source_names,
                action=drilldown_for('in_progress'),
                lang=lang,
            ),
            self._make_kpi_card(
                key='pending_operations',
                title=kpi_titles['pending_operations'],
                icon='hourglass_empty',
                state=STATE_AVAILABLE,
                value=pending_ops,
                formatted_value=f"{pending_ops:,}",
                unit='count',
                subtitle=self._txt(
                    lang,
                    'مسودات العروض وطلبات الشراء، المهام بالانتظار، وطوابير الاعتماد.',
                    'Draft quotations/RFQs, waiting tasks, unreserved transfers, and approval queues.',
                ),
                contributing_sources=source_names,
                action=drilldown_for('pending'),
                lang=lang,
            ),
            self._make_kpi_card(
                key='delayed_operations',
                title=kpi_titles['delayed_operations'],
                icon='warning',
                state=delayed_state,
                value=delayed_val,
                formatted_value=delayed_fmt,
                unit='count',
                subtitle=delayed_sub,
                contributing_sources=source_names,
                action=drilldown_for('delayed') if delayed_state == STATE_AVAILABLE else None,
                lang=lang,
            ),
            self._make_kpi_card(
                key='completion_rate',
                title=kpi_titles['completion_rate'],
                icon='pie_chart',
                state=rate_state,
                value=rate_val,
                formatted_value=rate_fmt,
                unit='percentage',
                subtitle=rate_sub,
                contributing_sources=source_names,
                lang=lang,
            ),
        ]

    @api.model
    def _make_kpi_card(
        self,
        key,
        title,
        icon,
        state,
        value,
        formatted_value,
        unit,
        subtitle,
        contributing_sources,
        action=None,
        lang='ar',
    ):
        return {
            'key': key,
            'title': title,
            'icon': icon,
            'state': state,
            'state_label': self._get_state_labels(lang)[state],
            'value': value,
            'formatted_value': formatted_value,
            'unit': unit,
            'subtitle': subtitle,
            'contributing_sources': contributing_sources,
            'action': action,
        }

    # -------------------------------------------------------------------------
    # Business Domain Highlights (Sales, Purchase, Inventory/Stock, CRM, Projects)
    # -------------------------------------------------------------------------

    @api.model
    def _build_domain_highlights(
        self,
        operational_results,
        companies,
        active_company,
        date_window,
        today_date,
        today_str,
        today_start_str,
        now_str,
        lang='ar',
    ):
        state_labels = self._get_state_labels(lang)
        company_currency = active_company.currency_id
        cards = []

        # 1. Sales Totals & Order Counts
        cards.append(
            self._build_sales_highlight(
                companies, active_company, company_currency, date_window, today_date, state_labels, lang
            )
        )
        # 2. Purchase Totals & Order Counts
        cards.append(
            self._build_purchase_highlight(
                companies, active_company, company_currency, date_window, today_date, state_labels, lang
            )
        )
        # 3. Inventory Transfers, Stock Movements & Product Availability
        cards.append(
            self._build_inventory_highlight(
                companies, date_window, state_labels, lang
            )
        )
        # 4. CRM Opportunities & Pipeline
        cards.append(
            self._build_crm_highlight(
                companies, active_company, company_currency, date_window, today_date, state_labels, lang
            )
        )
        # 5. Projects & Tasks
        cards.append(
            self._build_project_highlight(
                companies, date_window, now_str, state_labels, lang
            )
        )
        return cards

    @api.model
    def _build_sales_highlight(
        self, companies, active_company, company_currency, date_window, today_date, state_labels, lang
    ):
        title = self._txt(lang, 'المبيعات والإيرادات المؤكدة', 'Sales & Confirmed Revenue')
        if 'sale.order' not in self.env:
            return {
                'key': 'sales',
                'title': title,
                'icon': 'shopping_cart',
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'headline_value': None,
                'headline_label': self._txt(lang, 'تطبيق المبيعات غير مثبت', 'Sales app not installed'),
                'metrics': [],
                'action': None,
            }
        Sale = self.env['sale.order']
        if not Sale.has_access('read'):
            return {
                'key': 'sales',
                'title': title,
                'icon': 'shopping_cart',
                'state': STATE_NOT_RELIABLE,
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'headline_value': None,
                'headline_label': self._txt(lang, 'صلاحية قراءة المبيعات مقيدة', 'Sales read access restricted'),
                'metrics': [],
                'action': None,
            }

        comp_dom = self._build_company_domain(Sale, companies, company_optional=False)
        date_dom = self._build_date_domain(Sale, 'date_order', date_window)
        scope = comp_dom & date_dom
        total_orders = Sale.search_count(scope)
        if total_orders == 0:
            return {
                'key': 'sales',
                'title': title,
                'icon': 'shopping_cart',
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'headline_value': None,
                'headline_label': self._txt(lang, 'لا توجد أوامر مبيعات في النطاق الحالي', 'No sales orders in active scope'),
                'metrics': [],
                'action': {'name': title, 'res_model': 'sale.order', 'domain': list(scope)},
            }

        grouped = {
            st: cnt for st, cnt in Sale._read_group(scope, ['state'], ['__count'])
        }
        confirmed_cnt = grouped.get('sale', 0)
        quote_cnt = grouped.get('draft', 0) + grouped.get('sent', 0)
        confirmed_dom = scope & Domain('state', '=', 'sale')
        quote_dom = scope & Domain('state', 'in', ['draft', 'sent'])

        confirmed_rev = self._sum_monetary_by_currency(
            Sale, confirmed_dom, 'amount_total', 'currency_id', company_currency, active_company, today_date
        )
        quote_val = self._sum_monetary_by_currency(
            Sale, quote_dom, 'amount_total', 'currency_id', company_currency, active_company, today_date
        )

        metrics = [
            {
                'label': self._txt(lang, 'أوامر مؤكدة', 'Confirmed Orders'),
                'value': f"{confirmed_cnt:,}",
            },
            {
                'label': self._txt(lang, 'عروض أسعار مفتوحة', 'Open Quotations'),
                'value': f"{quote_cnt:,}",
            },
        ]
        if quote_val is not None:
            metrics.append({
                'label': self._txt(lang, 'قيمة العروض المفتوحة', 'Open Quote Value'),
                'value': self._format_money(quote_val, company_currency, lang),
            })

        return {
            'key': 'sales',
            'title': title,
            'icon': 'shopping_cart',
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'raw_amount': confirmed_rev,
            'confirmed_count': confirmed_cnt,
            'quotation_count': quote_cnt,
            'headline_value': (
                self._format_money(confirmed_rev, company_currency, lang)
                if confirmed_rev is not None
                else f"{confirmed_cnt:,}"
            ),
            'headline_label': self._txt(
                lang,
                'إجمالي أوامر البيع المؤكدة بعملة الشركة',
                'Confirmed sales order total in company currency',
            ),
            'metrics': metrics,
            'action': {
                'name': title,
                'res_model': 'sale.order',
                'domain': list(confirmed_dom if confirmed_cnt else scope),
            },
        }

    @api.model
    def _build_purchase_highlight(
        self, companies, active_company, company_currency, date_window, today_date, state_labels, lang
    ):
        title = self._txt(lang, 'المشتريات والتوريد', 'Procurement & Purchases')
        if 'purchase.order' not in self.env:
            return {
                'key': 'purchases',
                'title': title,
                'icon': 'local_shipping',
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'headline_value': None,
                'headline_label': self._txt(lang, 'تطبيق المشتريات غير مثبت', 'Purchase app not installed'),
                'metrics': [],
                'action': None,
            }
        PO = self.env['purchase.order']
        if not PO.has_access('read'):
            return {
                'key': 'purchases',
                'title': title,
                'icon': 'local_shipping',
                'state': STATE_NOT_RELIABLE,
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'headline_value': None,
                'headline_label': self._txt(lang, 'صلاحية قراءة المشتريات مقيدة', 'Purchase read access restricted'),
                'metrics': [],
                'action': None,
            }

        comp_dom = self._build_company_domain(PO, companies, company_optional=False)
        date_dom = self._build_date_domain(PO, 'date_order', date_window)
        scope = comp_dom & date_dom
        total_pos = PO.search_count(scope)
        if total_pos == 0:
            return {
                'key': 'purchases',
                'title': title,
                'icon': 'local_shipping',
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'headline_value': None,
                'headline_label': self._txt(lang, 'لا توجد أوامر شراء في النطاق الحالي', 'No purchase orders in active scope'),
                'metrics': [],
                'action': {'name': title, 'res_model': 'purchase.order', 'domain': list(scope)},
            }

        grouped = {
            st: cnt for st, cnt in PO._read_group(scope, ['state'], ['__count'])
        }
        confirmed_cnt = grouped.get('purchase', 0)
        rfq_cnt = grouped.get('draft', 0) + grouped.get('sent', 0)
        approve_cnt = grouped.get('to approve', 0)
        confirmed_dom = scope & Domain('state', '=', 'purchase')

        confirmed_spend = self._sum_monetary_by_currency(
            PO, confirmed_dom, 'amount_total', 'currency_id', company_currency, active_company, today_date
        )

        metrics = [
            {
                'label': self._txt(lang, 'أوامر شراء مؤكدة', 'Confirmed POs'),
                'value': f"{confirmed_cnt:,}",
            },
            {
                'label': self._txt(lang, 'طلبات عروض أسعار', 'Open RFQs'),
                'value': f"{rfq_cnt:,}",
            },
            {
                'label': self._txt(lang, 'بانتظار الاعتماد', 'Awaiting Approval'),
                'value': f"{approve_cnt:,}",
            },
        ]

        return {
            'key': 'purchases',
            'title': title,
            'icon': 'local_shipping',
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'raw_amount': confirmed_spend,
            'confirmed_count': confirmed_cnt,
            'rfq_count': rfq_cnt,
            'to_approve_count': approve_cnt,
            'headline_value': (
                self._format_money(confirmed_spend, company_currency, lang)
                if confirmed_spend is not None
                else f"{confirmed_cnt:,}"
            ),
            'headline_label': self._txt(
                lang,
                'إجمالي أوامر الشراء المؤكدة بعملة الشركة',
                'Confirmed purchase spend in company currency',
            ),
            'metrics': metrics,
            'action': {
                'name': title,
                'res_model': 'purchase.order',
                'domain': list(confirmed_dom if confirmed_cnt else scope),
            },
        }

    @api.model
    def _build_inventory_highlight(self, companies, date_window, state_labels, lang):
        title = self._txt(lang, 'المخزون وحركة الأصناف وتوفرها', 'Inventory, Movements & Availability')
        if 'stock.picking' not in self.env:
            return {
                'key': 'inventory',
                'title': title,
                'icon': 'inventory_2',
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'headline_value': None,
                'headline_label': self._txt(lang, 'تطبيق المخزون غير مثبت', 'Inventory app not installed'),
                'metrics': [],
                'action': None,
            }

        Picking = self.env['stock.picking']
        if not Picking.has_access('read'):
            return {
                'key': 'inventory',
                'title': title,
                'icon': 'inventory_2',
                'state': STATE_NOT_RELIABLE,
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'headline_value': None,
                'headline_label': self._txt(lang, 'صلاحية قراءة المخزون مقيدة', 'Inventory read access restricted'),
                'metrics': [],
                'action': None,
            }

        pick_comp = self._build_company_domain(Picking, companies, company_optional=True)
        pick_date = self._build_date_domain(Picking, 'scheduled_date', date_window)
        pick_scope = pick_comp & pick_date
        pick_total = Picking.search_count(pick_scope)

        # Stock Movements (stock.move)
        move_done = None
        move_open = None
        if 'stock.move' in self.env and self.env['stock.move'].has_access('read'):
            Move = self.env['stock.move']
            move_comp = self._build_company_domain(Move, companies, company_optional=True)
            move_date = self._build_date_domain(Move, 'date', date_window)
            move_grouped = {
                st: cnt
                for st, cnt in Move._read_group(move_comp & move_date, ['state'], ['__count'])
            }
            move_done = move_grouped.get('done', 0)
            move_open = sum(
                cnt for st, cnt in move_grouped.items() if st not in {'done', 'cancel'}
            )

        # Product Availability (product.product + stock.quant in internal locations)
        storable_total = None
        in_stock_products = None
        out_of_stock_products = None
        if (
            'product.product' in self.env
            and self.env['product.product'].has_access('read')
            and 'stock.quant' in self.env
            and self.env['stock.quant'].has_access('read')
        ):
            Product = self.env['product.product']
            Quant = self.env['stock.quant']
            prod_comp = self._build_company_domain(Product, companies, company_optional=True)
            if 'is_storable' in Product._fields and Product.has_field_access(Product._fields['is_storable'], 'read'):
                storable_dom = prod_comp & Domain('is_storable', '=', True)
            else:
                storable_dom = prod_comp & Domain('type', '=', 'consu')

            storable_ids = Product.search(storable_dom).ids
            storable_total = len(storable_ids)
            if storable_total > 0 and 'quantity' in Quant._fields and Quant.has_field_access(Quant._fields['quantity'], 'read'):
                quant_comp = self._build_company_domain(Quant, companies, company_optional=True)
                quant_dom = (
                    quant_comp
                    & Domain('location_id.usage', '=', 'internal')
                    & Domain('product_id', 'in', storable_ids)
                )
                positive_pids = {
                    prod_rec.id
                    for prod_rec, qty_sum in Quant._read_group(
                        quant_dom, ['product_id'], ['quantity:sum']
                    )
                    if prod_rec and (qty_sum or 0.0) > 0
                }
                in_stock_products = len(positive_pids)
                out_of_stock_products = storable_total - in_stock_products

        if pick_total == 0 and not move_done and not move_open and not storable_total:
            return {
                'key': 'inventory',
                'title': title,
                'icon': 'inventory_2',
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'headline_value': None,
                'headline_label': self._txt(lang, 'لا توجد حركات مخزنية أو أصناف مخزنة بعد', 'No transfers, stock moves, or storable products yet'),
                'metrics': [],
                'action': {'name': title, 'res_model': 'stock.picking', 'domain': list(pick_scope)},
            }

        pick_grouped = {
            st: cnt for st, cnt in Picking._read_group(pick_scope, ['state'], ['__count'])
        }
        ready_cnt = pick_grouped.get('assigned', 0)
        done_cnt = pick_grouped.get('done', 0)

        metrics = [
            {
                'label': self._txt(lang, 'تحويلات منفذة / جاهزة', 'Transfers Done / Ready'),
                'value': f"{done_cnt:,} / {ready_cnt:,}",
            },
        ]
        if move_done is not None:
            metrics.append({
                'label': self._txt(lang, 'حركات أصناف (منفذة / مفتوحة)', 'Stock Moves (Done / Open)'),
                'value': f"{move_done:,} / {move_open:,}",
            })
        if in_stock_products is not None:
            metrics.append({
                'label': self._txt(lang, 'أصناف متوفرة / غير متوفرة', 'Products In-Stock / Out'),
                'value': f"{in_stock_products:,} / {out_of_stock_products:,}",
            })

        return {
            'key': 'inventory',
            'title': title,
            'icon': 'inventory_2',
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'transfers_total': pick_total,
            'moves_done': move_done,
            'moves_open': move_open,
            'storable_products': storable_total,
            'in_stock_products': in_stock_products,
            'out_of_stock_products': out_of_stock_products,
            'headline_value': f"{pick_total:,}",
            'headline_label': self._txt(
                lang,
                'إجمالي أوامر التحويل المخزني في النطاق الحالي',
                'Total inventory transfer orders in active scope',
            ),
            'metrics': metrics,
            'action': {
                'name': title,
                'res_model': 'stock.picking',
                'domain': list(pick_scope),
            },
        }

    @api.model
    def _build_crm_highlight(
        self, companies, active_company, company_currency, date_window, today_date, state_labels, lang
    ):
        title = self._txt(lang, 'فرص الأعمال وتوقعات المبيعات', 'CRM Opportunities & Pipeline')
        if 'crm.lead' not in self.env:
            return {
                'key': 'crm',
                'title': title,
                'icon': 'crisis_alert',
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'headline_value': None,
                'headline_label': self._txt(lang, 'تطبيق إدارة علاقات العملاء غير مثبت', 'CRM app not installed'),
                'metrics': [],
                'action': None,
            }
        Lead = self.env['crm.lead']
        if not Lead.has_access('read'):
            return {
                'key': 'crm',
                'title': title,
                'icon': 'crisis_alert',
                'state': STATE_NOT_RELIABLE,
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'headline_value': None,
                'headline_label': self._txt(lang, 'صلاحية قراءة الفرص البيعية مقيدة', 'CRM read access restricted'),
                'metrics': [],
                'action': None,
            }

        comp_dom = self._build_company_domain(Lead, companies, company_optional=True)
        date_dom = self._build_date_domain(Lead, 'create_date', date_window)
        scope = comp_dom & date_dom
        total_leads = Lead.search_count(scope)
        if total_leads == 0:
            return {
                'key': 'crm',
                'title': title,
                'icon': 'crisis_alert',
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'headline_value': None,
                'headline_label': self._txt(lang, 'لا توجد فرص بيعية مسجلة حالياً', 'No CRM leads or opportunities in scope'),
                'metrics': [],
                'action': {'name': title, 'res_model': 'crm.lead', 'domain': list(scope)},
            }

        sdoms = self._get_source_status_domains(
            'crm.lead', Lead, ['date_deadline'], today_str='', today_start_str='', now_str=''
        )
        won_cnt = Lead.search_count(scope & sdoms['completed'])
        open_dom = scope & sdoms['open']
        open_cnt = Lead.search_count(open_dom)

        expected_rev = self._sum_monetary_by_currency(
            Lead, open_dom, 'expected_revenue', 'company_currency', company_currency, active_company, today_date
        )

        metrics = [
            {
                'label': self._txt(lang, 'فرص مفتوحة قيد المتابعة', 'Open Pipeline Items'),
                'value': f"{open_cnt:,}",
            },
            {
                'label': self._txt(lang, 'فرص رابحة ومغلقة', 'Won Opportunities'),
                'value': f"{won_cnt:,}",
            },
        ]

        return {
            'key': 'crm',
            'title': title,
            'icon': 'crisis_alert',
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'open_count': open_cnt,
            'won_count': won_cnt,
            'expected_pipeline_revenue': expected_rev,
            'headline_value': (
                self._format_money(expected_rev, company_currency, lang)
                if expected_rev is not None
                else f"{open_cnt:,}"
            ),
            'headline_label': self._txt(
                lang,
                'الإيرادات المتوقعة للفرص المفتوحة',
                'Expected revenue across open pipeline',
            ),
            'metrics': metrics,
            'action': {'name': title, 'res_model': 'crm.lead', 'domain': list(scope)},
        }

    @api.model
    def _build_project_highlight(self, companies, date_window, now_str, state_labels, lang):
        title = self._txt(lang, 'المشاريع وتنفيذ المهام', 'Projects & Task Execution')
        if 'project.task' not in self.env:
            return {
                'key': 'projects',
                'title': title,
                'icon': 'checklist',
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'headline_value': None,
                'headline_label': self._txt(lang, 'تطبيق المشاريع غير مثبت', 'Project app not installed'),
                'metrics': [],
                'action': None,
            }
        Task = self.env['project.task']
        if not Task.has_access('read'):
            return {
                'key': 'projects',
                'title': title,
                'icon': 'checklist',
                'state': STATE_NOT_RELIABLE,
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'headline_value': None,
                'headline_label': self._txt(lang, 'صلاحية قراءة المشاريع مقيدة', 'Project read access restricted'),
                'metrics': [],
                'action': None,
            }

        comp_dom = self._build_company_domain(Task, companies, company_optional=True)
        date_dom = self._build_date_domain(Task, 'create_date', date_window)
        scope = comp_dom & date_dom
        total_tasks = Task.search_count(scope)

        active_projects = None
        if 'project.project' in self.env and self.env['project.project'].has_access('read'):
            Proj = self.env['project.project']
            p_comp = self._build_company_domain(Proj, companies, company_optional=True)
            active_projects = Proj.search_count(p_comp)

        if total_tasks == 0 and not active_projects:
            return {
                'key': 'projects',
                'title': title,
                'icon': 'checklist',
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'headline_value': None,
                'headline_label': self._txt(lang, 'لا توجد مشاريع أو مهام مسجلة حالياً', 'No projects or tasks in active scope'),
                'metrics': [],
                'action': {'name': title, 'res_model': 'project.task', 'domain': list(scope)},
            }

        grouped = {st: cnt for st, cnt in Task._read_group(scope, ['state'], ['__count'])}
        done_cnt = grouped.get('1_done', 0)
        open_cnt = sum(cnt for st, cnt in grouped.items() if st not in {'1_done', '1_canceled'})
        overdue_cnt = 0
        if 'date_deadline' in Task._fields and Task.has_field_access(Task._fields['date_deadline'], 'read'):
            overdue_cnt = Task.search_count(
                scope
                & Domain('state', 'not in', ['1_done', '1_canceled'])
                & Domain('date_deadline', '!=', False)
                & Domain('date_deadline', '<', now_str)
            )

        metrics = []
        if active_projects is not None:
            metrics.append({
                'label': self._txt(lang, 'مشاريع نشطة', 'Active Projects'),
                'value': f"{active_projects:,}",
            })
        metrics.extend([
            {
                'label': self._txt(lang, 'مهام منجزة / مفتوحة', 'Tasks Done / Open'),
                'value': f"{done_cnt:,} / {open_cnt:,}",
            },
            {
                'label': self._txt(lang, 'مهام متجاوزة للموعد', 'Overdue Tasks'),
                'value': f"{overdue_cnt:,}",
            },
        ])

        return {
            'key': 'projects',
            'title': title,
            'icon': 'checklist',
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'active_projects': active_projects,
            'tasks_total': total_tasks,
            'tasks_done': done_cnt,
            'tasks_open': open_cnt,
            'tasks_overdue': overdue_cnt,
            'headline_value': f"{total_tasks:,}",
            'headline_label': self._txt(
                lang,
                'إجمالي مهام المشاريع ضمن النطاق النشط',
                'Total project tasks in active scope',
            ),
            'metrics': metrics,
            'action': {'name': title, 'res_model': 'project.task', 'domain': list(scope)},
        }

    # -------------------------------------------------------------------------
    # Charts Builder (Rendered ONLY When Real Verified Data Exists)
    # -------------------------------------------------------------------------

    @api.model
    def _build_charts(self, operational_results, normalized_filters, lang='ar'):
        state_labels = self._get_state_labels(lang)
        active_sources = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]
        if not active_sources:
            unavail_state, unavail_reason = self._resolve_aggregate_unavailable_state(
                operational_results, lang
            )
            return {
                'workflow_distribution': {
                    'state': unavail_state,
                    'state_label': state_labels[unavail_state],
                    'reason': unavail_reason,
                    'lifecycle_series': [],
                    'stage_rows': [],
                },
                'module_volume': {
                    'state': unavail_state,
                    'state_label': state_labels[unavail_state],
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
            {
                'key': 'completed',
                'label': self._txt(lang, 'مكتمل', 'Completed'),
                'count': completed,
                'color': '#059669',
            },
            {
                'key': 'in_progress',
                'label': self._txt(lang, 'قيد التنفيذ', 'In Progress'),
                'count': in_progress,
                'color': '#2563eb',
            },
            {
                'key': 'pending',
                'label': self._txt(lang, 'بانتظار الإجراء', 'Pending'),
                'count': pending,
                'color': '#d97706',
            },
        ]
        if cancelled > 0:
            lifecycle_series.append({
                'key': 'cancelled',
                'label': self._txt(lang, 'ملغى', 'Cancelled'),
                'count': cancelled,
                'color': '#64748b',
            })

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
                'state_label': state_labels[STATE_AVAILABLE],
                'reason': self._txt(
                    lang,
                    'توزيع فعلي لمراحل سير العمل عبر %(total)s سجل موثق.',
                    'Verified workflow distribution across %(total)s real record(s).',
                    total=total,
                ),
                'total': total,
                'lifecycle_series': lifecycle_series,
                'stage_rows': stage_rows[:12],
            },
            'module_volume': {
                'state': STATE_AVAILABLE,
                'state_label': state_labels[STATE_AVAILABLE],
                'reason': self._txt(
                    lang,
                    'حجم العمليات الفعلي عبر %(count)s قطاع تشغيلي نشط.',
                    'Real operational volume across %(count)s active business module(s).',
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
        self, operational_results, supporting_results, companies, today_str, now_str, lang='ar'
    ):
        state_labels = self._get_state_labels(lang)
        active_ops = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]
        mail_info = supporting_results.get('mail.activity')
        mail_ready = mail_info and mail_info['state'] == STATE_AVAILABLE

        if not active_ops and not mail_ready:
            unavail_state, unavail_reason = self._resolve_aggregate_unavailable_state(
                operational_results, lang
            )
            if (
                unavail_state == STATE_NOT_INSTALLED
                and mail_info
                and mail_info['state'] == STATE_NO_RECORDS
            ):
                unavail_state = STATE_NO_RECORDS
                unavail_reason = self._txt(
                    lang,
                    'نظام الأنشطة المجدولة مثبت بدون سجلات، ولا توجد سجلات تشغيلية حالياً.',
                    'Scheduled Activities is installed with 0 records, and no operational modules have records.',
                )
            return {
                'state': unavail_state,
                'state_label': state_labels[unavail_state],
                'reason': unavail_reason,
                'items': [],
                'coverage_warnings': [],
            }

        alert_items = []
        coverage_warnings = []

        if mail_ready:
            Activity = self.env['mail.activity']
            overdue_act_dom = Domain('active', '=', True) & Domain('date_deadline', '<', today_str)
            scoped_overdue = self._filter_accessible_company_activities(
                Activity, overdue_act_dom, companies, limit=None
            )
            overdue_act_count = len(scoped_overdue)
            if overdue_act_count > 0:
                alert_items.append({
                    'id': 'mail_activity_overdue',
                    'severity': 'critical',
                    'severity_label': self._txt(lang, 'متأخر', 'Overdue'),
                    'title': self._txt(
                        lang, 'أنشطة ومتابعات مجدولة متأخرة', 'Overdue Scheduled Activities'
                    ),
                    'description': self._txt(
                        lang,
                        'يوجد %(count)s نشاط متابعة مجدول تجاوز تاريخ الاستحقاق المحدد.',
                        '%(count)s scheduled follow-up activity(ies) are past their due date.',
                        count=overdue_act_count,
                    ),
                    'count': overdue_act_count,
                    'source_label': self._txt(lang, 'الأنشطة المجدولة', 'Activities'),
                    'action': {
                        'name': self._txt(lang, 'الأنشطة المتأخرة', 'Overdue Activities'),
                        'res_model': 'mail.activity',
                        'domain': [('id', 'in', scoped_overdue.ids)],
                    },
                })

        for src in active_ops:
            m = src['metrics']
            model_key = src['model']
            model_obj = self.env[src['readiness']['resolved_model']]

            if m['open'] > 0 and not m['deadline_supported']:
                coverage_warnings.append(
                    self._txt(
                        lang,
                        '%(label)s: حقل موعد الاستحقاق غير متاح؛ تم تخطي فحص التأخير.',
                        '%(label)s: deadline field is unavailable; overdue check skipped.',
                        label=src['label'],
                    )
                )
            elif m['open'] > 0 and m['scheduled_open'] == 0:
                coverage_warnings.append(
                    self._txt(
                        lang,
                        '%(label)s: يوجد %(open)s سجل مفتوح بدون تاريخ استحقاق محدد.',
                        '%(label)s: %(open)s open record(s) have no deadline date set.',
                        label=src['label'],
                        open=m['open'],
                    )
                )

            if m['delayed'] > 0:
                alert_items.append({
                    'id': f"{model_key}_delayed",
                    'severity': 'critical',
                    'severity_label': self._txt(lang, 'متأخر', 'Overdue'),
                    'title': self._txt(
                        lang,
                        'تأخر في %(label)s',
                        'Delayed %(label)s',
                        label=src['label'],
                    ),
                    'description': self._txt(
                        lang,
                        'تجاوز %(count)s سجل مفتوح في %(label)s الموعد المجدول للتنفيذ.',
                        '%(count)s open record(s) in %(label)s have exceeded their scheduled deadline.',
                        count=m['delayed'],
                        label=src['label'],
                    ),
                    'count': m['delayed'],
                    'source_label': src['app_name'],
                    'action': {
                        'name': self._txt(lang, 'السجلات المتأخرة — %(label)s', 'Delayed %(label)s', label=src['label']),
                        'res_model': model_key,
                        'domain': src['domains']['delayed'],
                    },
                })

            if model_key == 'purchase.order':
                approve_dom = Domain(src['domains']['all']) & Domain('state', '=', 'to approve')
                to_approve_count = model_obj.search_count(approve_dom)
                if to_approve_count > 0:
                    alert_items.append({
                        'id': 'purchase_to_approve',
                        'severity': 'warning',
                        'severity_label': self._txt(lang, 'اعتماد مطلوب', 'Approval Needed'),
                        'title': self._txt(
                            lang, 'أوامر شراء بانتظار الاعتماد الإداري', 'Purchase Orders Awaiting Approval'
                        ),
                        'description': self._txt(
                            lang,
                            'يتطلب %(count)s أمر شراء اعتماد الإدارة قبل التأكيد النهائي.',
                            '%(count)s purchase order(s) require management approval before confirmation.',
                            count=to_approve_count,
                        ),
                        'count': to_approve_count,
                        'source_label': src['app_name'],
                        'action': {
                            'name': self._txt(lang, 'أوامر شراء للاعتماد', 'Purchase Orders to Approve'),
                            'res_model': 'purchase.order',
                            'domain': list(approve_dom),
                        },
                    })

            if model_key == 'project.task':
                changes_dom = Domain(src['domains']['all']) & Domain(
                    'state', '=', '02_changes_requested'
                )
                changes_count = model_obj.search_count(changes_dom)
                if changes_count > 0:
                    alert_items.append({
                        'id': 'project_changes_requested',
                        'severity': 'warning',
                        'severity_label': self._txt(lang, 'متابعة', 'Attention'),
                        'title': self._txt(
                            lang, 'مهام مشاريع مطلوب إجراء تعديلات عليها', 'Tasks With Changes Requested'
                        ),
                        'description': self._txt(
                            lang,
                            'تم طلب تعديلات على %(count)s مهمة مشروع نشطة.',
                            '%(count)s project task(s) are flagged with changes requested.',
                            count=changes_count,
                        ),
                        'count': changes_count,
                        'source_label': src['app_name'],
                        'action': {
                            'name': self._txt(lang, 'مهام مطلوبة التعديل', 'Tasks — Changes Requested'),
                            'res_model': 'project.task',
                            'domain': list(changes_dom),
                        },
                    })

            if model_key == 'stock.picking':
                waiting_dom = Domain(src['domains']['all']) & Domain(
                    'state', 'in', ['waiting', 'confirmed']
                )
                waiting_count = model_obj.search_count(waiting_dom)
                if waiting_count > 0:
                    alert_items.append({
                        'id': 'stock_waiting_availability',
                        'severity': 'info',
                        'severity_label': self._txt(lang, 'انتظار توفر', 'Pending Stock'),
                        'title': self._txt(
                            lang, 'تحويلات مخزنية بانتظار توفر الأصناف', 'Transfers Waiting on Availability'
                        ),
                        'description': self._txt(
                            lang,
                            'يوجد %(count)s أمر تحويل مخزني بانتظار توفر الرصيد أو عملية سابقة.',
                            '%(count)s inventory transfer(s) are waiting on stock or upstream operations.',
                            count=waiting_count,
                        ),
                        'count': waiting_count,
                        'source_label': src['app_name'],
                        'action': {
                            'name': self._txt(lang, 'التحويلات المنتظرة', 'Waiting Transfers'),
                            'res_model': 'stock.picking',
                            'domain': list(waiting_dom),
                        },
                    })

        severity_rank = {'critical': 0, 'warning': 1, 'info': 2}
        alert_items.sort(key=lambda a: (severity_rank.get(a['severity'], 9), -a['count'], a['id']))

        total_scheduled_open = sum(s['metrics']['scheduled_open'] for s in active_ops)
        total_open = sum(s['metrics']['open'] for s in active_ops)
        if not alert_items and total_open > 0 and total_scheduled_open == 0 and not mail_ready:
            return {
                'state': STATE_NOT_RELIABLE,
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'reason': self._txt(
                    lang,
                    'توجد سجلات تشغيلية مفتوحة، لكن لم يتم ضبط تواريخ استحقاق لتقييم التنبيهات بدقة.',
                    'Open operational records exist, but none have deadline dates configured to evaluate overdue alerts reliably.',
                ),
                'items': [],
                'coverage_warnings': coverage_warnings,
            }

        return {
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'reason': (
                self._txt(
                    lang,
                    'تم رصد %(count)s حالة تنبيه تشغيلي نشطة تستدعي المتابعة.',
                    '%(count)s active operational alert condition(s) detected.',
                    count=len(alert_items),
                )
                if alert_items
                else self._txt(
                    lang,
                    'جميع العمليات المجدولة وطوابير الاعتماد ضمن المسار الطبيعي دون تأخير.',
                    'All evaluated scheduled operations and approval queues are clear.',
                )
            ),
            'items': alert_items,
            'coverage_warnings': coverage_warnings,
        }

    # -------------------------------------------------------------------------
    # Recent Activities Builder
    # -------------------------------------------------------------------------

    @api.model
    def _build_recent_activities(
        self, operational_results, supporting_results, companies, today_date, lang='ar'
    ):
        state_labels = self._get_state_labels(lang)
        mail_info = supporting_results.get('mail.activity')
        active_ops = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]

        if mail_info and mail_info['state'] == STATE_AVAILABLE:
            Activity = self.env['mail.activity'].with_context(active_test=False)
            opt = set(mail_info['available_optional_fields'])
            records = self._filter_accessible_company_activities(
                Activity, Domain.TRUE, companies, limit=8
            )
            if records:
                items = []
                for rec in records:
                    is_done = not rec.active
                    deadline = fields.Date.to_date(rec.date_deadline) if rec.date_deadline else None
                    if is_done:
                        act_status = 'completed'
                        act_status_label = self._txt(lang, 'منجز', 'Completed')
                    elif deadline and deadline < today_date:
                        act_status = 'overdue'
                        act_status_label = self._txt(lang, 'متأخر', 'Overdue')
                    elif deadline and deadline == today_date:
                        act_status = 'today'
                        act_status_label = self._txt(lang, 'يستحق اليوم', 'Due Today')
                    else:
                        act_status = 'planned'
                        act_status_label = self._txt(lang, 'مجدول', 'Planned')

                    type_name = (
                        rec.activity_type_id.display_name
                        if 'activity_type_id' in opt and rec.activity_type_id
                        else self._txt(lang, 'نشاط متابعة', 'Activity')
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
                        'record_name': rec.res_name or self._txt(lang, 'سجل مرتبط', 'Linked Record'),
                        'model_label': type_name,
                        'user_name': (
                            rec.user_id.display_name
                            if rec.user_id
                            else self._txt(lang, 'غير مسند', 'Unassigned')
                        ),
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
                    'state_label': state_labels[STATE_AVAILABLE],
                    'source_type': 'mail.activity',
                    'reason': self._txt(
                        lang,
                        'أحدث أنشطة المتابعة المجدولة والمنجزة ضمن نطاق الشركة النشطة.',
                        'Recent scheduled and completed follow-up activities in active company scope.',
                    ),
                    'items': items,
                }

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
                        'user_name': self._txt(lang, 'تحديث تشغيلي', 'Operational Update'),
                        'date_display': fields.Datetime.to_string(rec.write_date) if rec.write_date else '',
                        'status': 'updated',
                        'status_label': self._txt(lang, 'محدّث', 'Updated'),
                        'target': {'res_model': model_key, 'res_id': rec.id},
                    })
            items.sort(key=lambda x: (x['date_display'], x['id']), reverse=True)
            return {
                'state': STATE_AVAILABLE,
                'state_label': state_labels[STATE_AVAILABLE],
                'source_type': 'operational_updates',
                'reason': self._txt(
                    lang,
                    'لا توجد أنشطة مجدولة؛ يتم عرض أحدث التحديثات الموثقة على السجلات التشغيلية.',
                    'No scheduled activity records found; showing recent verified operational record updates.',
                ),
                'items': items[:8],
            }

        if not mail_info or mail_info['state'] == STATE_NOT_INSTALLED:
            return {
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'source_type': None,
                'reason': self._txt(
                    lang,
                    'تطبيقات المتابعة المجدولة والعمليات التشغيلية غير مثبتة حالياً.',
                    'Neither Scheduled Activities nor operational business apps are installed.',
                ),
                'items': [],
            }

        if mail_info['state'] in (STATE_MISSING_FIELDS, STATE_NOT_RELIABLE):
            return {
                'state': mail_info['state'],
                'state_label': state_labels[mail_info['state']],
                'source_type': None,
                'reason': mail_info['status_message'],
                'items': [],
            }

        return {
            'state': STATE_NO_RECORDS,
            'state_label': state_labels[STATE_NO_RECORDS],
            'source_type': None,
            'reason': self._txt(
                lang,
                'لا توجد أنشطة متابعة مجدولة أو سجلات تشغيلية حتى الآن.',
                'No scheduled activities or operational records exist yet.',
            ),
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
        today_str,
        today_start_str,
        now_str,
        lang='ar',
    ):
        state_labels = self._get_state_labels(lang)
        dept_info = supporting_results.get('hr.department')
        emp_info = supporting_results.get('hr.employee')
        active_ops = [
            res for res in operational_results.values() if res['state'] == STATE_AVAILABLE
        ]

        if (
            not dept_info
            or dept_info['state'] == STATE_NOT_INSTALLED
            or not emp_info
            or emp_info['state'] == STATE_NOT_INSTALLED
        ):
            return {
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'reason': self._txt(
                    lang,
                    'تطبيق الموارد البشرية والأقسام غير مثبت؛ يتعذر احتساب مؤشرات أداء الإدارات.',
                    'HR / Departments module is not installed; department performance cannot be evaluated.',
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        if not operational_results or all(
            r['state'] == STATE_NOT_INSTALLED for r in operational_results.values()
        ):
            return {
                'state': STATE_NOT_INSTALLED,
                'state_label': state_labels[STATE_NOT_INSTALLED],
                'reason': self._txt(
                    lang,
                    'تطبيق الموارد البشرية مثبت، ولكن لا توجد تطبيقات عمليات تشغيلية مثبتة لربط الأداء.',
                    'HR is installed, but no operational workflow modules are installed.',
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        for hr_src in (dept_info, emp_info):
            if hr_src['state'] in (STATE_NOT_RELIABLE, STATE_MISSING_FIELDS):
                return {
                    'state': hr_src['state'],
                    'state_label': state_labels[hr_src['state']],
                    'reason': hr_src['status_message'],
                    'departments': [],
                    'unattributed_operations': None,
                }

        if dept_info['state'] == STATE_NO_RECORDS:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'reason': self._txt(
                    lang,
                    'لا توجد أقسام أو إدارات مسجلة ضمن نطاق الشركة النشطة.',
                    'No HR department records exist in the active company scope.',
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        if emp_info['state'] == STATE_NO_RECORDS:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'reason': self._txt(
                    lang,
                    'توجد أقسام مسجلة، لكن لا توجد سجلات موظفين لربط مسؤولي العمليات.',
                    'HR departments exist, but no employee records exist to link operational users.',
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        if not active_ops:
            return {
                'state': STATE_NO_RECORDS,
                'state_label': state_labels[STATE_NO_RECORDS],
                'reason': self._txt(
                    lang,
                    'الأقسام مسجلة، لكن لا توجد سجلات تشغيلية نشطة في النطاق المختار حالياً.',
                    'HR departments exist, but zero operational records are available in the selected scope.',
                ),
                'departments': [],
                'unattributed_operations': None,
            }

        emp_opt = set(emp_info['available_optional_fields'])
        missing_link_fields = [f for f in ('user_id', 'department_id') if f not in emp_opt]
        if missing_link_fields:
            return {
                'state': STATE_MISSING_FIELDS,
                'state_label': state_labels[STATE_MISSING_FIELDS],
                'reason': self._txt(
                    lang,
                    'دليل الموظفين يفتقر إلى حقول الربط المطلوبة لاحتساب أداء الأقسام: %(fields)s.',
                    'Employee directory is missing readable linkage fields required for department attribution: %(fields)s.',
                    fields=', '.join(missing_link_fields),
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
                'state_label': state_labels[STATE_NO_RECORDS],
                'reason': self._txt(lang, 'لا توجد أقسام نشطة.', 'No active HR departments found.'),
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

        for dept_rec, emp_count in Emp._read_group(
            emp_comp_dom & Domain('department_id', 'in', list(dept_map)),
            ['department_id'],
            ['__count'],
        ):
            if dept_rec and dept_rec.id in dept_map:
                dept_map[dept_rec.id]['employee_count'] = emp_count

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
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'reason': self._txt(
                    lang,
                    'توجد أقسام وعمليات، لكن لا يوجد موظفون مرتبطون بحسابات مستخدمين وأقسام معاً؛ يتعذر احتساب الأداء بدقة.',
                    'Departments and operations exist, but no employees link a system user to a department — attribution is not reliable.',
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
                today_start_str=today_start_str,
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
                'state_label': state_labels[STATE_NOT_RELIABLE],
                'reason': self._txt(
                    lang,
                    'توجد سجلات تشغيلية، لكنها غير مسندة إلى مستخدمين مرتبطين بأقسام؛ يتعذر احتساب أداء الأقسام بدقة.',
                    'Operational records exist, none are assigned to users mapped to HR departments — department performance cannot be reliably calculated.',
                ),
                'departments': [],
                'unattributed_operations': unattributed_total,
            }

        na_label = self._txt(lang, 'غير متاح', 'N/A')
        dept_rows = []
        for d in dept_map.values():
            if d['total'] == 0:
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
                'completion_rate_formatted': f"{comp_rate:.1f}%" if comp_rate is not None else na_label,
                'action': {
                    'name': d['name'],
                    'res_model': 'hr.department',
                    'res_id': d['id'],
                },
            })

        dept_rows.sort(key=lambda r: (-r['total'], r['name'], r['id']))

        return {
            'state': STATE_AVAILABLE,
            'state_label': state_labels[STATE_AVAILABLE],
            'reason': self._txt(
                lang,
                'تم التحقق من إسناد %(attr)s عملية تشغيلية عبر %(depts)s قسم/إدارة نشطة.',
                'Verified attribution of %(attr)s operational assignment(s) across %(depts)s department(s).',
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
    def _summarize_readiness(self, sources_report, lang='ar'):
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
            headline = self._txt(
                lang,
                'لا توجد تطبيقات تشغيلية مثبتة بعد',
                'No Operational Applications Installed',
            )
            explanation = self._txt(
                lang,
                'النظام الأساسي نشط، ولكن تطبيقات الأعمال الاختيارية (المبيعات، المشتريات، المخزون، المشاريع، علاقات العملاء) غير مثبتة حالياً. تُعرض المؤشرات كغير متاحة بدلاً من أصفار مضللة.',
                'Core platform is active, while optional business modules (Sales, Purchase, Inventory, Project, CRM) are not installed yet. Indicators are shown as unavailable rather than misleading zeros.',
            )
        elif operational_with_records == 0:
            headline_state = STATE_NO_RECORDS
            headline = self._txt(
                lang,
                'التطبيقات التشغيلية مثبتة — بانتظار تسجيل البيانات الفعلية',
                'Operational Modules Installed — Awaiting Business Records',
            )
            explanation = self._txt(
                lang,
                'تم تثبيت تطبيق تشغيلي واحد أو أكثر، لكن لا توجد سجلات مطابقة ضمن النطاق الحالي. تبقى المؤشرات محددة كـ «لا توجد سجلات» حتى إدخال عمليات حقيقية.',
                'One or more operational modules are installed, with zero matching records in the active scope. KPIs remain marked unavailable until real records exist.',
            )
        else:
            headline_state = STATE_AVAILABLE
            headline = self._txt(
                lang,
                'المتابعة التشغيلية الفورية نشطة وموثقة',
                'Live Operational Monitoring Active',
            )
            explanation = self._txt(
                lang,
                'يقوم %(ready)s من أصل %(installed)s قطاع تشغيلي مثبت بتغذية لوحة شركة النافذة للتقنية ببيانات فعلية موثقة.',
                '%(ready)s of %(installed)s installed operational module(s) are actively supplying verified metrics.',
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
