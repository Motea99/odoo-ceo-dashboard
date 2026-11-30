===================================================================
شركة النافذة للتقنية | Al-Nafitha CEO Monitoring Dashboard (v20.0)
===================================================================

A standalone bilingual executive monitoring dashboard addon
(``odoo_ceo_dashboard`` ``20.0.2.0.0``) built for **Odoo Community 20.0**
under the independent identity of **شركة النافذة للتقنية / Al-Nafitha Technology**.

Key Capabilities
================

* **Independent Bilingual Identity (Arabic Default + English Support):**
  Opens in Arabic (``dir="rtl"``) by default with bundled ``Tajawal`` typography
  and an instant in-dashboard ``العربية | English`` switcher that toggles layout
  direction (RTL/LTR), Chart.js axes/legends, and server-side telemetry labels.
* **Strict Executive Access Governance:**
  Dashboard access is restricted to explicitly assigned ``Dashboard Viewer`` and
  ``Executive`` groups — **never** automatically granted to every internal
  ``base.group_user`` employee. Enforced at menu visibility, Owl client action,
  and backend ORM ``AccessError`` layers with zero ``sudo()`` and zero raw SQL.
* **Dynamic ORM Data-Source & Sector Discovery:**
  Automatically inspects ``crm.lead``, ``project.task``, ``project.project``,
  ``sale.order``, ``purchase.order``, ``stock.picking``, ``stock.move``,
  ``product.product``, ``stock.quant``, ``hr.employee`` (with
  ``hr.employee.public`` fallback), ``hr.department``, and ``mail.activity``
  while keeping ``depends: ['web']``.
* **Five-State Honest Telemetry & Demonstration Safeguard:**
  Distinguishes ``not_installed``, ``no_records``, ``available``,
  ``missing_fields``, and ``not_reliable`` (``value = None``, never fabricated
  zeros), and displays an unmistakable warning banner whenever demonstration or
  training data is detected in the active database.
