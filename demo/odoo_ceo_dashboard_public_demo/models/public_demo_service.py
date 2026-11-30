# Part of Al-Nafitha Technology Executive Suite — Isolated Showcase Companion.

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .public_demo_readonly_guard import (
    DEMO_READONLY_CTX_KEY,
    DEMO_READONLY_USER_LOGIN,
)

ALLOWED_DEMO_DBNAME = 'ceo_synthetic_showcase'
DEFAULT_TTL_DAYS = 10
ACTIVATION_CLOCK_SKEW_LIMIT_SECONDS = 60

PARAM_ENABLED = 'ceo_public_demo.enabled'
PARAM_DEPLOYED_AT = 'ceo_public_demo.deployed_at'
PARAM_TTL_DAYS = 'ceo_public_demo.ttl_days'
PARAM_EXPIRES_AT = 'ceo_public_demo.expires_at'

ALLOWED_QUERY_KEYS = frozenset({
    'lang',
    'date_range',
    'date_from',
    'date_to',
    'status',
    'source',
})
ALLOWED_LANGS = frozenset({'ar', 'en'})
ALLOWED_DATE_RANGES = frozenset({'all', 'today', '7d', '30d', '90d', 'ytd', 'custom'})
ALLOWED_STATUSES = frozenset({'all', 'completed', 'in_progress', 'pending', 'delayed'})
ALLOWED_SOURCES = frozenset({
    'all',
    'crm.lead',
    'project.task',
    'sale.order',
    'purchase.order',
    'stock.picking',
})

ISO_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
MIN_ALLOWED_DATE = date(2000, 1, 1)
MAX_ALLOWED_DATE = date(2100, 12, 31)
MAX_CUSTOM_SPAN_DAYS = 3660

# Models granted explicit read-only (`operation='r'`) access for the dedicated
# showcase service user — never granted write/create/unlink permissions.
READONLY_DASHBOARD_MODELS = (
    'crm.lead',
    'crm.stage',
    'project.project',
    'project.task',
    'project.task.type',
    'sale.order',
    'purchase.order',
    'stock.picking',
    'stock.move',
    'stock.quant',
    'stock.location',
    'product.product',
    'product.template',
    'hr.employee.public',
    'hr.department',
    'mail.activity',
    'mail.activity.type',
    'ir.module.module',
    'res.company',
    'res.currency',
    'res.currency.rate',
    'res.partner',
    'res.users',
)


class PublicDemoError(Exception):
    """Base error for isolated public demonstration endpoint."""
    http_status = 400
    error_code = 'public_demo_error'


class PublicDemoDatabaseForbiddenError(PublicDemoError):
    http_status = 403
    error_code = 'database_forbidden'


class PublicDemoExpiredError(PublicDemoError):
    http_status = 410
    error_code = 'demo_expired'


class PublicDemoClockSkewError(PublicDemoError):
    http_status = 503
    error_code = 'clock_skew'


class PublicDemoFilterValidationError(PublicDemoError):
    http_status = 400
    error_code = 'invalid_filter_parameter'


class CeoPublicDemoService(models.AbstractModel):
    _name = 'ceo.public.demo.service'
    _description = 'Isolated Public Read-Only Showcase Service'

    # -------------------------------------------------------------------------
    # Initialization & Dedicated Least-Privilege Service Identity
    # -------------------------------------------------------------------------

    @api.model
    def _initialize_public_demo_environment(self):
        """Provision the isolated read-only identity and leave the fixed TTL disabled."""
        self._assert_showcase_database()
        self._ensure_public_user_unprivileged()
        service_user = self._ensure_readonly_service_user()
        self._sync_readonly_model_permissions()
        self._ensure_expiration_parameters()
        return service_user

    @api.model
    def _assert_showcase_database(self):
        if self.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            raise PublicDemoDatabaseForbiddenError(
                f"Public demo endpoint is strictly isolated to '{ALLOWED_DEMO_DBNAME}'."
            )

    @api.model
    def _ensure_public_user_unprivileged(self):
        """Verify base.public_user is never granted internal or dashboard viewer groups."""
        public_user = self.env.ref('base.public_user', raise_if_not_found=False)
        if not public_user:
            return
        viewer_group = self.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer')
        exec_group = self.env.ref('odoo_ceo_dashboard.odoo_ceo_dashboard_group_executive')
        ro_group = self.env.ref(
            'odoo_ceo_dashboard_public_demo.group_public_demo_readonly_service'
        )
        forbidden = (viewer_group | exec_group | ro_group) & public_user.group_ids
        if forbidden:
            public_user.sudo().write({
                'group_ids': [(3, gid) for gid in forbidden.ids],
            })

    @api.model
    def _ensure_readonly_service_user(self):
        """Create or reconcile the dedicated non-interactive least-privilege service user."""
        Users = self.env['res.users'].sudo().with_context(active_test=False)
        main_company = self.env.ref('base.main_company').sudo()
        internal_group = self.env.ref('base.group_user').sudo()
        viewer_group = self.env.ref(
            'odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer'
        ).sudo()
        ro_group = self.env.ref(
            'odoo_ceo_dashboard_public_demo.group_public_demo_readonly_service'
        ).sudo()

        exact_groups = internal_group | viewer_group | ro_group
        user = Users.search([('login', '=', DEMO_READONLY_USER_LOGIN)], limit=1)
        vals = {
            'name': 'CEO Showcase Read-Only Service',
            'login': DEMO_READONLY_USER_LOGIN,
            'active': True,
            'company_id': main_company.id,
            'company_ids': [(6, 0, [main_company.id])],
            'group_ids': [(6, 0, exact_groups.ids)],
        }
        if not user:
            user = Users.create(vals)
        else:
            user.write(vals)

        # Ensure interactive password login is impossible (password = NULL in SQL)
        self.env.cr.execute(
            "UPDATE res_users SET password = NULL WHERE id = %s",
            (user.id,),
        )
        user.invalidate_recordset(['password'])
        return user

    @api.model
    def _sync_readonly_model_permissions(self):
        """Grant explicit Read-Only (`operation='r'`) ir.access entries on dashboard models."""
        ro_group = self.env.ref(
            'odoo_ceo_dashboard_public_demo.group_public_demo_readonly_service'
        ).sudo()
        IrModel = self.env['ir.model'].sudo()
        IrAccess = self.env['ir.access'].sudo()

        existing = {
            acc.model_id.model: acc
            for acc in IrAccess.search([('group_id', '=', ro_group.id)])
        }

        allowed_set = set(READONLY_DASHBOARD_MODELS)
        for model_name, acc in list(existing.items()):
            if model_name not in allowed_set:
                acc.unlink()
                del existing[model_name]

        to_create = []
        for model_name in READONLY_DASHBOARD_MODELS:
            model_rec = IrModel.search([('model', '=', model_name)], limit=1)
            if not model_rec:
                continue
            acc = existing.get(model_name)
            if acc:
                if acc.operation != 'r' or acc.domain or not acc.active:
                    acc.write({'operation': 'r', 'domain': False, 'active': True})
            else:
                to_create.append({
                    'name': f'CEO Public Demo Read-Only: {model_name}',
                    'model_id': model_rec.id,
                    'group_id': ro_group.id,
                    'operation': 'r',
                    'domain': False,
                    'active': True,
                })
        if to_create:
            IrAccess.create(to_create)

    @api.model
    def _ensure_expiration_parameters(self):
        """Provision a disabled endpoint; installation and restart never start the TTL."""
        ICP = self.env['ir.config_parameter'].sudo()
        if not ICP.get_str(PARAM_ENABLED):
            ICP.set_str(PARAM_ENABLED, '0')
        if not ICP.get_str(PARAM_TTL_DAYS):
            ICP.set_str(PARAM_TTL_DAYS, str(DEFAULT_TTL_DAYS))
        ICP.flush_model(['key', 'value'])

    @api.model
    def _clock_skew_seconds(self, app_time_utc, db_time_utc):
        """Return absolute Odoo/PostgreSQL clock drift, or None for non-aware values."""
        if (
            not isinstance(app_time_utc, datetime)
            or not isinstance(db_time_utc, datetime)
            or app_time_utc.tzinfo is None
            or db_time_utc.tzinfo is None
        ):
            return None
        return abs(
            (
                app_time_utc.astimezone(timezone.utc)
                - db_time_utc.astimezone(timezone.utc)
            ).total_seconds()
        )

    @api.model
    def _assert_activation_clocks_synced(self, app_time_utc, db_time_utc):
        """Fail closed if Odoo and PostgreSQL clocks differ by over one minute."""
        skew = self._clock_skew_seconds(app_time_utc, db_time_utc)
        if skew is None:
            raise UserError('Activation requires timezone-aware UTC clocks.')
        if skew > ACTIVATION_CLOCK_SKEW_LIMIT_SECONDS:
            raise UserError(
                'Activation denied: Odoo and PostgreSQL UTC clocks differ by more than '
                f'{ACTIVATION_CLOCK_SKEW_LIMIT_SECONDS} seconds.'
            )
        return skew

    @api.model
    def _activate_public_demo(self, confirmation):
        """Start the single 10-day period from a local superuser shell only.

        The leading underscore intentionally prevents invocation through Odoo's
        external model-method RPC dispatcher. Operators run this from `odoo shell`
        after connecting to the local showcase database.
        """
        self._assert_showcase_database()
        if not self.env.su:
            raise AccessError('Only a local Odoo superuser may activate the public demonstration.')
        if confirmation != ALLOWED_DEMO_DBNAME:
            raise UserError(f"Type '{ALLOWED_DEMO_DBNAME}' to confirm activation.")

        self.env.cr.execute('SHOW transaction_read_only')
        if self.env.cr.fetchone()[0] == 'on':
            raise AccessError('Activation requires a writable Odoo administration transaction.')

        # Serialize activation attempts so concurrent operators cannot establish competing TTLs.
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended('ceo.public.demo.activation', 0))"
        )
        ICP = self.env['ir.config_parameter'].sudo()
        self.env.cr.execute(
            "SELECT key, value FROM ir_config_parameter WHERE key IN %s FOR UPDATE",
            ((PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT),),
        )
        params = dict(self.env.cr.fetchall())

        if (params.get(PARAM_ENABLED) or '0').strip() not in ('0', 'false', 'False', ''):
            raise UserError('This demonstration has already been activated; the timer cannot be reset.')
        if params.get(PARAM_DEPLOYED_AT) or params.get(PARAM_EXPIRES_AT):
            raise UserError('Activation timestamps already exist; the timer cannot be reset.')
        if (params.get(PARAM_TTL_DAYS) or str(DEFAULT_TTL_DAYS)).strip() != str(DEFAULT_TTL_DAYS):
            raise UserError('Activation is fixed at exactly 10 days; correct the TTL before activation.')

        activated_at = datetime.now(timezone.utc).replace(microsecond=0)
        self.env.cr.execute('SELECT clock_timestamp()')
        database_now = self.env.cr.fetchone()[0]
        self._assert_activation_clocks_synced(activated_at, database_now)
        expires_at = activated_at + timedelta(days=DEFAULT_TTL_DAYS)
        activated_value = activated_at.isoformat(timespec='seconds').replace('+00:00', 'Z')
        expires_value = expires_at.isoformat(timespec='seconds').replace('+00:00', 'Z')

        ICP.set_str(PARAM_DEPLOYED_AT, activated_value)
        ICP.set_str(PARAM_TTL_DAYS, str(DEFAULT_TTL_DAYS))
        ICP.set_str(PARAM_EXPIRES_AT, expires_value)
        ICP.set_str(PARAM_ENABLED, '1')
        ICP.flush_model(['key', 'value'])
        return {
            'enabled': '1',
            'deployed_at': activated_value,
            'ttl_days': str(DEFAULT_TTL_DAYS),
            'expires_at': expires_value,
        }

    # -------------------------------------------------------------------------
    # Runtime Expiration Check (Server-Side, Unbypassable)
    # -------------------------------------------------------------------------

    @api.model
    def _parse_utc_timestamp(self, raw_value):
        if not raw_value or not isinstance(raw_value, str):
            return None
        cleaned = raw_value.strip()
        if cleaned.endswith(' UTC'):
            cleaned = cleaned[:-4].strip()
        if cleaned.endswith('Z'):
            cleaned = cleaned[:-1] + '+00:00'
        try:
            dt = datetime.fromisoformat(cleaned)
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    @api.model
    def check_demo_active_and_unexpired(self):
        """Read activation state directly so this check remains safe inside read-only transactions."""
        self._assert_showcase_database()
        self.env.cr.execute(
            "SELECT key, value FROM ir_config_parameter WHERE key IN %s",
            ((PARAM_ENABLED, PARAM_DEPLOYED_AT, PARAM_TTL_DAYS, PARAM_EXPIRES_AT),),
        )
        params = dict(self.env.cr.fetchall())

        if (params.get(PARAM_ENABLED) or '0').strip() != '1':
            raise PublicDemoExpiredError(
                'This temporary CEO dashboard demonstration has not been activated or has been disabled.'
            )

        deployed_at = self._parse_utc_timestamp(params.get(PARAM_DEPLOYED_AT, ''))
        expires_at = self._parse_utc_timestamp(params.get(PARAM_EXPIRES_AT, ''))
        try:
            ttl_days = int(params.get(PARAM_TTL_DAYS, ''))
        except (TypeError, ValueError):
            ttl_days = 0
        if (
            deployed_at is None
            or expires_at is None
            or ttl_days != DEFAULT_TTL_DAYS
            or expires_at - deployed_at != timedelta(days=DEFAULT_TTL_DAYS)
        ):
            raise PublicDemoExpiredError(
                'Demonstration activation configuration is missing or invalid; access is denied.'
            )

        now_utc = datetime.now(timezone.utc)
        self.env.cr.execute('SELECT clock_timestamp()')
        database_now = self.env.cr.fetchone()[0]
        clock_skew = self._clock_skew_seconds(now_utc, database_now)
        if clock_skew is None or clock_skew > ACTIVATION_CLOCK_SKEW_LIMIT_SECONDS:
            raise PublicDemoClockSkewError(
                'Odoo and PostgreSQL UTC clocks are not synchronized; access is temporarily blocked.'
            )
        if deployed_at > now_utc:
            raise PublicDemoExpiredError(
                'Demonstration activation time is in the future; access is denied pending clock review.'
            )
        if now_utc >= expires_at:
            raise PublicDemoExpiredError(
                'This temporary 10-day CEO dashboard demonstration link has expired.'
            )

        return {
            'deployed_at': params[PARAM_DEPLOYED_AT],
            'expires_at': expires_at.strftime('%Y-%m-%d %H:%M:%S UTC'),
            'ttl_days': str(ttl_days),
        }

    # -------------------------------------------------------------------------
    # Strict Filter Validation & Bounding
    # -------------------------------------------------------------------------

    @api.model
    def validate_query_args(self, multi_args):
        """Validate HTTP query parameters strictly; reject unknown, duplicate, or out-of-bounds inputs."""
        if multi_args is None:
            raw_items = {}
        elif hasattr(multi_args, 'lists'):
            raw_items = {}
            for key, values in multi_args.lists():
                if key == 'db':
                    raise PublicDemoDatabaseForbiddenError(
                        "Alternative database selection is strictly forbidden."
                    )
                if key not in ALLOWED_QUERY_KEYS:
                    raise PublicDemoFilterValidationError(
                        f"Unsupported filter parameter: '{key}'."
                    )
                if len(values) != 1:
                    raise PublicDemoFilterValidationError(
                        f"Duplicate filter parameter '{key}' is not allowed."
                    )
                val = values[0]
                if not isinstance(val, str) or len(val) > 64:
                    raise PublicDemoFilterValidationError(
                        f"Parameter '{key}' exceeds bounds."
                    )
                raw_items[key] = val.strip()
        elif isinstance(multi_args, dict):
            raw_items = {}
            for key, val in multi_args.items():
                if key == 'db':
                    raise PublicDemoDatabaseForbiddenError(
                        "Alternative database selection is strictly forbidden."
                    )
                if key not in ALLOWED_QUERY_KEYS:
                    raise PublicDemoFilterValidationError(
                        f"Unsupported filter parameter: '{key}'."
                    )
                if val is None or val is False:
                    raw_items[key] = ''
                    continue
                if not isinstance(val, str) or len(val) > 64:
                    raise PublicDemoFilterValidationError(
                        f"Invalid type or length for filter parameter '{key}'."
                    )
                raw_items[key] = val.strip()
        else:
            raise PublicDemoFilterValidationError("Malformed filter parameters.")

        lang = raw_items.get('lang') or 'ar'
        if lang not in ALLOWED_LANGS:
            raise PublicDemoFilterValidationError(
                f"Invalid language '{lang}'. Allowed values: ar, en."
            )

        date_range = raw_items.get('date_range') or 'all'
        if date_range not in ALLOWED_DATE_RANGES:
            raise PublicDemoFilterValidationError(
                f"Invalid date_range '{date_range}'."
            )

        status = raw_items.get('status') or 'all'
        if status not in ALLOWED_STATUSES:
            raise PublicDemoFilterValidationError(
                f"Invalid status '{status}'."
            )

        source = raw_items.get('source') or 'all'
        if source not in ALLOWED_SOURCES:
            raise PublicDemoFilterValidationError(
                f"Invalid operational source '{source}'."
            )

        date_from_str = raw_items.get('date_from', '')
        date_to_str = raw_items.get('date_to', '')

        if date_range != 'custom' and (date_from_str or date_to_str):
            raise PublicDemoFilterValidationError(
                "date_from and date_to are only permitted when date_range='custom'."
            )

        parsed_from = self._validate_bounded_iso_date('date_from', date_from_str) if date_from_str else None
        parsed_to = self._validate_bounded_iso_date('date_to', date_to_str) if date_to_str else None

        if parsed_from and parsed_to:
            if parsed_from > parsed_to:
                raise PublicDemoFilterValidationError(
                    "date_from cannot be later than date_to."
                )
            if (parsed_to - parsed_from).days > MAX_CUSTOM_SPAN_DAYS:
                raise PublicDemoFilterValidationError(
                    f"Custom date span cannot exceed {MAX_CUSTOM_SPAN_DAYS} days."
                )

        return {
            'lang': lang,
            'date_range': date_range,
            'date_from': parsed_from.isoformat() if parsed_from else '',
            'date_to': parsed_to.isoformat() if parsed_to else '',
            'status': status,
            'source': source,
        }

    @api.model
    def _validate_bounded_iso_date(self, param_name, raw_str):
        if not ISO_DATE_RE.match(raw_str):
            raise PublicDemoFilterValidationError(
                f"Parameter '{param_name}' must follow YYYY-MM-DD format."
            )
        try:
            parsed = date.fromisoformat(raw_str)
        except ValueError as exc:
            raise PublicDemoFilterValidationError(
                f"Parameter '{param_name}' is not a valid calendar date."
            ) from exc
        if parsed < MIN_ALLOWED_DATE or parsed > MAX_ALLOWED_DATE:
            raise PublicDemoFilterValidationError(
                f"Parameter '{param_name}' must fall between {MIN_ALLOWED_DATE} and {MAX_ALLOWED_DATE}."
            )
        return parsed

    # -------------------------------------------------------------------------
    # Read-Only Execution Context (PostgreSQL + Dedicated Service User + ORM Guard)
    # -------------------------------------------------------------------------

    @contextmanager
    def _open_readonly_demo_env(self):
        """Yield an Odoo Environment bound to the dedicated read-only service user on a PG read-only tx."""
        self._assert_showcase_database()

        self.env.cr.execute(
            "SELECT id FROM res_users WHERE login = %s AND active = TRUE",
            (DEMO_READONLY_USER_LOGIN,),
        )
        row = self.env.cr.fetchone()
        if not row:
            raise AccessError("Dedicated public demo read-only service user is not provisioned.")
        demo_uid = row[0]

        # Check if current cursor already has an XID assigned (e.g., inside an uncommitted test setup).
        # If clean, enforce SET LOCAL transaction_read_only = on directly on current cursor;
        # otherwise open a dedicated read-only PostgreSQL cursor from the registry.
        self.env.cr.execute("SHOW transaction_read_only")
        already_ro = self.env.cr.fetchone()[0] == 'on'

        if already_ro:
            ro_env = api.Environment(
                self.env.cr,
                demo_uid,
                {DEMO_READONLY_CTX_KEY: True},
            )
            allowed_cids = ro_env.user.company_ids.ids
            yield ro_env(context={**ro_env.context, 'allowed_company_ids': allowed_cids})
            return

        self.env.cr.execute("SELECT pg_current_xact_id_if_assigned()")
        has_xid = self.env.cr.fetchone()[0] is not None

        if not has_xid:
            self.env.cr.execute("SET LOCAL transaction_read_only = on")
            self.env.cr.execute("SHOW transaction_read_only")
            if self.env.cr.fetchone()[0] != 'on':
                raise AccessError("Failed to activate PostgreSQL transaction_read_only protection.")
            ro_env = api.Environment(
                self.env.cr,
                demo_uid,
                {DEMO_READONLY_CTX_KEY: True},
            )
            allowed_cids = ro_env.user.company_ids.ids
            yield ro_env(context={**ro_env.context, 'allowed_company_ids': allowed_cids})
            return

        # Fallback when enclosing caller already dirtied its cursor: use a dedicated PG readonly=True cursor
        with self.env.registry.cursor(readonly=True) as dedicated_ro_cr:
            dedicated_ro_cr.execute("SHOW transaction_read_only")
            if dedicated_ro_cr.fetchone()[0] != 'on':
                dedicated_ro_cr.execute("SET LOCAL transaction_read_only = on")
            ro_env = api.Environment(
                dedicated_ro_cr,
                demo_uid,
                {DEMO_READONLY_CTX_KEY: True},
            )
            allowed_cids = ro_env.user.company_ids.ids
            yield ro_env(context={**ro_env.context, 'allowed_company_ids': allowed_cids})

    # -------------------------------------------------------------------------
    # Public Read-Only Payload Execution & Explicit Output Allowlist Sanitization
    # -------------------------------------------------------------------------

    @api.model
    def get_public_demo_payload(self, multi_args=None):
        """Validate request, enforce expiration & PG read-only execution, and return sanitized payload."""
        expiry_meta = self.check_demo_active_and_unexpired()
        validated_filters = self.validate_query_args(multi_args)

        with self._open_readonly_demo_env() as ro_env:
            raw_payload = ro_env['ceo.dashboard.service'].get_dashboard_payload(validated_filters)

        return self._sanitize_payload(
            raw_payload=raw_payload,
            lang=validated_filters['lang'],
            expiry_meta=expiry_meta,
        )

    @api.model
    def _sanitize_payload(self, raw_payload, lang, expiry_meta):
        """Construct a brand-new response dictionary using strict output-field allowlisting.

        Guarantees:
        - Zero internal database record IDs (`id`, `res_id`, `activity_<id>`).
        - Zero ORM domains (`domain`, `action_domain`).
        - Zero window action descriptors (`action` = None, `target` = None, `can_open` = False).
        - Neutral read-only visitor identity (`is_system` = False).
        - Mandatory synthetic demonstration environment banner (`is_demo_showcase` = True).
        """
        is_ar = lang == 'ar'
        raw_meta = raw_payload.get('meta') or {}
        raw_brand = raw_meta.get('brand') or {}
        raw_company = raw_meta.get('company') or {}
        raw_env = raw_meta.get('environment') or {}
        raw_filters = raw_meta.get('filters') or {}
        raw_state_labels = raw_meta.get('state_labels') or {}

        showcase_company_name = (
            'بيئة العرض التجريبية (بيانات اصطناعية)'
            if is_ar
            else 'Synthetic Showcase Company (Demo)'
        )
        visitor_label = (
            'زائر عرض تنفيذي (للقراءة فقط)'
            if is_ar
            else 'Read-Only Demo Visitor'
        )

        sanitized_meta = {
            'brand': {
                'ar': str(raw_brand.get('ar') or ''),
                'en': str(raw_brand.get('en') or ''),
                'active': str(raw_brand.get('active') or ''),
                'subtitle': str(raw_brand.get('subtitle') or ''),
            },
            'lang': 'ar' if is_ar else 'en',
            'direction': 'rtl' if is_ar else 'ltr',
            'environment': {
                'is_demo_showcase': True,
                'demo_modules_count': int(raw_env.get('demo_modules_count') or 0),
                'badge': str(
                    raw_env.get('badge')
                    or ('بيئة عرض تدريبية' if is_ar else 'Demonstration Environment')
                ),
                'title': str(
                    raw_env.get('title')
                    or (
                        'تنبيه بيئة العرض التدريبية — بيانات استعراضية غير إنتاجية'
                        if is_ar
                        else 'Demonstration & Training Data Notice — Non-Production Showcase'
                    )
                ),
                'message': str(
                    raw_env.get('message')
                    or (
                        'هذه نسخة عرض عامة للقراءة فقط تعمل على قاعدة بيانات استعراضية اصطناعية معزولة تماماً دون أي بيانات حقيقية.'
                        if is_ar
                        else 'This public read-only showcase runs on a strictly isolated synthetic demonstration database containing zero real company data.'
                    )
                ),
                'expires_at': str(expiry_meta.get('expires_at') or ''),
            },
            'generated_at': str(raw_meta.get('generated_at') or ''),
            'today': str(raw_meta.get('today') or ''),
            'user_name': visitor_label,
            'is_system': False,
            'company': {
                'name': showcase_company_name,
                'currency_name': str(raw_company.get('currency_name') or ''),
                'currency_symbol': str(raw_company.get('currency_symbol') or ''),
                'selected_companies': [{'name': showcase_company_name}],
            },
            'filters': {
                'lang': str(raw_filters.get('lang') or lang),
                'date_range': str(raw_filters.get('date_range') or 'all'),
                'date_from': str(raw_filters.get('date_from') or ''),
                'date_to': str(raw_filters.get('date_to') or ''),
                'status': str(raw_filters.get('status') or 'all'),
                'source': str(raw_filters.get('source') or 'all'),
                'resolved_from': raw_filters.get('resolved_from') or False,
                'resolved_to': raw_filters.get('resolved_to') or False,
            },
            'state_labels': {
                str(k): str(v) for k, v in raw_state_labels.items()
            },
        }

        raw_rs = raw_payload.get('readiness_summary') or {}
        sanitized_readiness = {
            'total_sources': int(raw_rs.get('total_sources') or 0),
            'counts_by_state': {
                str(k): int(v)
                for k, v in (raw_rs.get('counts_by_state') or {}).items()
            },
            'operational_installed': int(raw_rs.get('operational_installed') or 0),
            'operational_with_records': int(raw_rs.get('operational_with_records') or 0),
            'headline_state': str(raw_rs.get('headline_state') or 'not_installed'),
            'headline': str(raw_rs.get('headline') or ''),
            'explanation': str(raw_rs.get('explanation') or ''),
        }

        sanitized_kpis = [
            {
                'key': str(kpi.get('key') or ''),
                'title': str(kpi.get('title') or ''),
                'icon': str(kpi.get('icon') or ''),
                'state': str(kpi.get('state') or ''),
                'state_label': str(kpi.get('state_label') or ''),
                'value': kpi.get('value'),
                'formatted_value': kpi.get('formatted_value'),
                'unit': str(kpi.get('unit') or ''),
                'subtitle': str(kpi.get('subtitle') or ''),
                'contributing_sources': [str(s) for s in (kpi.get('contributing_sources') or [])],
                'action': None,
            }
            for kpi in (raw_payload.get('kpis') or [])
        ]

        sanitized_domains = [
            {
                'key': str(dom.get('key') or ''),
                'title': str(dom.get('title') or ''),
                'icon': str(dom.get('icon') or ''),
                'state': str(dom.get('state') or ''),
                'state_label': str(dom.get('state_label') or ''),
                'headline_value': dom.get('headline_value'),
                'headline_label': str(dom.get('headline_label') or ''),
                'metrics': [
                    {
                        'label': str(m.get('label') or ''),
                        'value': str(m.get('value') or ''),
                    }
                    for m in (dom.get('metrics') or [])
                ],
                'action': None,
            }
            for dom in (raw_payload.get('domain_highlights') or [])
        ]

        raw_charts = raw_payload.get('charts') or {}
        raw_wf = raw_charts.get('workflow_distribution') or {}
        raw_mv = raw_charts.get('module_volume') or {}

        sanitized_charts = {
            'workflow_distribution': {
                'state': str(raw_wf.get('state') or ''),
                'state_label': str(raw_wf.get('state_label') or ''),
                'reason': str(raw_wf.get('reason') or ''),
                'total': int(raw_wf.get('total') or 0),
                'lifecycle_series': [
                    {
                        'key': str(s.get('key') or ''),
                        'label': str(s.get('label') or ''),
                        'count': int(s.get('count') or 0),
                        'color': str(s.get('color') or ''),
                    }
                    for s in (raw_wf.get('lifecycle_series') or [])
                ],
                'stage_rows': [
                    {
                        'source_label': str(st.get('source_label') or ''),
                        'model': str(st.get('model') or ''),
                        'stage_name': str(st.get('stage_name') or ''),
                        'count': int(st.get('count') or 0),
                        'share_pct': float(st.get('share_pct') or 0.0),
                    }
                    for st in (raw_wf.get('stage_rows') or [])
                ],
            },
            'module_volume': {
                'state': str(raw_mv.get('state') or ''),
                'state_label': str(raw_mv.get('state_label') or ''),
                'reason': str(raw_mv.get('reason') or ''),
                'items': [
                    {
                        'model': str(item.get('model') or ''),
                        'label': str(item.get('label') or ''),
                        'total': int(item.get('total') or 0),
                        'completed': int(item.get('completed') or 0),
                        'in_progress': int(item.get('in_progress') or 0),
                        'pending': int(item.get('pending') or 0),
                        'delayed': int(item.get('delayed') or 0),
                        'cancelled': int(item.get('cancelled') or 0),
                    }
                    for item in (raw_mv.get('items') or [])
                ],
            },
        }

        raw_alerts = raw_payload.get('alerts') or {}
        sanitized_alerts = {
            'state': str(raw_alerts.get('state') or ''),
            'state_label': str(raw_alerts.get('state_label') or ''),
            'reason': str(raw_alerts.get('reason') or ''),
            'items': [
                {
                    'id': f"alert_{idx + 1}",
                    'severity': str(al.get('severity') or 'info'),
                    'severity_label': str(al.get('severity_label') or ''),
                    'title': str(al.get('title') or ''),
                    'description': str(al.get('description') or ''),
                    'count': int(al.get('count') or 0),
                    'source_label': str(al.get('source_label') or ''),
                    'action': None,
                }
                for idx, al in enumerate(raw_alerts.get('items') or [])
            ],
            'coverage_warnings': [
                str(w) for w in (raw_alerts.get('coverage_warnings') or [])
            ],
        }

        raw_acts = raw_payload.get('recent_activities') or {}
        demo_team_label = 'فريق العرض التجريبي' if is_ar else 'Demo Showcase Team'
        sanitized_activities = {
            'state': str(raw_acts.get('state') or ''),
            'state_label': str(raw_acts.get('state_label') or ''),
            'source_type': raw_acts.get('source_type'),
            'reason': str(raw_acts.get('reason') or ''),
            'items': [
                {
                    'id': f"item_{idx + 1}",
                    'kind': str(act.get('kind') or ''),
                    'title': re.sub(r'#\d+\b', '', str(act.get('title') or '')).strip(),
                    'record_name': re.sub(r'#\d+\b', '', str(act.get('record_name') or '')).strip(),
                    'model_label': str(act.get('model_label') or ''),
                    'user_name': demo_team_label,
                    'date_display': str(act.get('date_display') or ''),
                    'status': str(act.get('status') or ''),
                    'status_label': str(act.get('status_label') or ''),
                    'target': None,
                }
                for idx, act in enumerate(raw_acts.get('items') or [])
            ],
        }

        raw_dept = raw_payload.get('department_performance') or {}
        sanitized_departments = {
            'state': str(raw_dept.get('state') or ''),
            'state_label': str(raw_dept.get('state_label') or ''),
            'reason': str(raw_dept.get('reason') or ''),
            'departments': [
                {
                    'id': f"dept_{idx + 1}",
                    'name': str(d.get('name') or ''),
                    'employee_count': int(d.get('employee_count') or 0),
                    'total': int(d.get('total') or 0),
                    'completed': int(d.get('completed') or 0),
                    'in_progress': int(d.get('in_progress') or 0),
                    'pending': int(d.get('pending') or 0),
                    'delayed': int(d.get('delayed') or 0),
                    'completion_rate': d.get('completion_rate'),
                    'completion_rate_formatted': str(d.get('completion_rate_formatted') or ''),
                    'action': None,
                }
                for idx, d in enumerate(raw_dept.get('departments') or [])
            ],
            'unattributed_operations': raw_dept.get('unattributed_operations'),
        }

        sanitized_sources = [
            {
                'model': str(src.get('model') or ''),
                'resolved_model': str(src.get('resolved_model') or ''),
                'label': str(src.get('label') or ''),
                'app_name': str(src.get('app_name') or ''),
                'category': str(src.get('category') or ''),
                'icon': str(src.get('icon') or ''),
                'installed': bool(src.get('installed')),
                'accessible': bool(src.get('accessible')),
                'state': str(src.get('state') or ''),
                'total_records': src.get('total_records'),
                'filtered_records': src.get('filtered_records'),
                'can_open': False,
                'status_message': str(src.get('status_message') or ''),
            }
            for src in (raw_payload.get('data_sources') or [])
        ]

        return {
            'meta': sanitized_meta,
            'readiness_summary': sanitized_readiness,
            'kpis': sanitized_kpis,
            'domain_highlights': sanitized_domains,
            'charts': sanitized_charts,
            'alerts': sanitized_alerts,
            'recent_activities': sanitized_activities,
            'department_performance': sanitized_departments,
            'data_sources': sanitized_sources,
        }
