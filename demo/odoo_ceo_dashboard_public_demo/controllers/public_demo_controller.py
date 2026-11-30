# Part of Al-Nafitha Technology Executive Suite — Isolated Showcase Companion.

import json

from werkzeug.wrappers import Response

from odoo import http
from odoo.http import request

from ..models.public_demo_service import (
    ALLOWED_DEMO_DBNAME,
    ALLOWED_LANGS,
    PublicDemoDatabaseForbiddenError,
    PublicDemoError,
    PublicDemoExpiredError,
    PublicDemoFilterValidationError,
)

SECURITY_HEADERS = {
    'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
    'Pragma': 'no-cache',
    'Expires': '0',
    'Referrer-Policy': 'no-referrer',
    'X-Robots-Tag': 'noindex, nofollow, noarchive, nosnippet',
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=()',
    'Content-Security-Policy': (
        "default-src 'none'; "
        "script-src 'self' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "base-uri 'none'; "
        "form-action 'none'; "
        "frame-ancestors 'none'"
    ),
}


def _apply_security_headers(response):
    for header_name, header_val in SECURITY_HEADERS.items():
        response.headers[header_name] = header_val
    return response


def _json_response(payload, status=200):
    body = json.dumps(payload, ensure_ascii=False)
    resp = Response(
        body,
        status=status,
        content_type='application/json; charset=utf-8',
    )
    return _apply_security_headers(resp)


class CeoPublicDemoController(http.Controller):
    """Isolated anonymous read-only demonstration endpoints for ceo_synthetic_showcase."""

    def _verify_request_method_and_db(self):
        if request.httprequest.method not in ('GET', 'HEAD'):
            resp = _json_response(
                {
                    'error': 'method_not_allowed',
                    'message': 'Only GET and HEAD requests are permitted.',
                },
                status=405,
            )
            resp.headers['Allow'] = 'GET, HEAD'
            return resp

        if 'db' in request.httprequest.args:
            return _json_response(
                {
                    'error': 'database_forbidden',
                    'message': 'Alternative database selection is strictly forbidden.',
                },
                status=403,
            )

        if request.env.cr.dbname != ALLOWED_DEMO_DBNAME:
            return _json_response(
                {
                    'error': 'not_found',
                    'message': 'Endpoint is not available on this database.',
                },
                status=404,
            )

        return None

    @http.route(
        '/ceo-demo',
        type='http',
        auth='public',
        methods=['GET', 'HEAD'],
        csrf=False,
        readonly=True,
        save_session=False,
    )
    def render_public_demo_page(self, **_kw):
        precheck_error = self._verify_request_method_and_db()
        if precheck_error is not None:
            return precheck_error

        # Validate HTML page query parameters strictly (only optional lang=ar|en allowed)
        for key, values in request.httprequest.args.lists():
            if key != 'lang' or len(values) != 1 or values[0] not in ALLOWED_LANGS:
                return _json_response(
                    {
                        'error': 'invalid_filter_parameter',
                        'message': f"Unsupported or invalid query parameter '{key}'.",
                    },
                    status=400,
                )

        initial_lang = request.httprequest.args.get('lang', '')
        demo_svc = request.env['ceo.public.demo.service']

        try:
            demo_svc.check_demo_active_and_unexpired()
        except PublicDemoExpiredError as exc:
            expired_html = (
                "<!DOCTYPE html><html lang='ar' dir='rtl'><head><meta charset='utf-8'/>"
                "<meta name='robots' content='noindex, nofollow, noarchive'/>"
                "<title>انتهت صلاحية رابط العرض التنفيذي | Demo Link Expired</title>"
                "<style>body{font-family:sans-serif;background:#f8fafc;color:#0f172a;"
                "display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:1.5rem;}"
                ".card{max-width:560px;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:2rem;text-align:center;}"
                "h1{font-size:1.25rem;margin:0 0 .75rem;color:#991b1b;}p{color:#475569;line-height:1.6;margin:.4rem 0;}</style>"
                "</head><body><div class='card'>"
                "<h1>انتهت فترة العرض التجريبي المؤقت</h1>"
                "<p>انتهت صلاحية رابط العرض المؤقت للوحة متابعة الأداء التنفيذي لشركة النافذة للتقنية.</p>"
                f"<p dir='ltr'>{exc}</p>"
                "</div></body></html>"
            )
            resp = Response(
                expired_html,
                status=410,
                content_type='text/html; charset=utf-8',
            )
            return _apply_security_headers(resp)
        except PublicDemoDatabaseForbiddenError as exc:
            return _json_response({'error': exc.error_code, 'message': str(exc)}, status=403)
        except PublicDemoError as exc:
            return _json_response(
                {'error': exc.error_code, 'message': str(exc)},
                status=exc.http_status,
            )

        rendered = request.env['ir.qweb'].sudo()._render(
            'odoo_ceo_dashboard_public_demo.public_demo_page',
            {
                'initial_lang': initial_lang if initial_lang in ALLOWED_LANGS else '',
            },
        )
        html_str = rendered.decode('utf-8') if isinstance(rendered, bytes) else str(rendered)
        html_str = html_str.replace(' onerror="__odooAssetError=1"', '')
        resp = Response(
            html_str,
            status=200,
            content_type='text/html; charset=utf-8',
        )
        return _apply_security_headers(resp)

    @http.route(
        '/ceo-demo/api/payload',
        type='http',
        auth='public',
        methods=['GET', 'HEAD'],
        csrf=False,
        readonly=True,
        save_session=False,
    )
    def get_public_demo_payload(self, **_kw):
        precheck_error = self._verify_request_method_and_db()
        if precheck_error is not None:
            return precheck_error

        if len(request.httprequest.query_string or b'') > 256:
            return _json_response(
                {
                    'error': 'invalid_filter_parameter',
                    'message': 'Query string exceeds maximum permitted length.',
                },
                status=400,
            )

        demo_svc = request.env['ceo.public.demo.service']
        try:
            payload = demo_svc.get_public_demo_payload(request.httprequest.args)
            return _json_response(payload, status=200)
        except PublicDemoExpiredError as exc:
            return _json_response({'error': exc.error_code, 'message': str(exc)}, status=410)
        except PublicDemoDatabaseForbiddenError as exc:
            return _json_response({'error': exc.error_code, 'message': str(exc)}, status=403)
        except PublicDemoFilterValidationError as exc:
            return _json_response({'error': exc.error_code, 'message': str(exc)}, status=400)
        except PublicDemoError as exc:
            return _json_response({'error': exc.error_code, 'message': str(exc)}, status=exc.http_status)
        except Exception:
            return _json_response(
                {
                    'error': 'internal_error',
                    'message': 'Unable to retrieve demonstration telemetry.',
                },
                status=500,
            )
