=======================
CEO Executive Dashboard
=======================

A standalone executive operations dashboard for **Odoo Community 20.0**
(``odoo_ceo_dashboard``).

Features
========

* **Dynamic Data-Source Discovery:** Automatically inspects whether ``crm.lead``,
  ``project.task``, ``sale.order``, ``purchase.order``, ``stock.picking``,
  ``hr.employee``, ``hr.department``, and ``mail.activity`` are installed,
  accessible, schema-complete, and populated.
* **Five-State Honest Telemetry:** Explicitly distinguishes between:

  1. Business application or model not installed (``not_installed``)
  2. Model installed but no records available (``no_records``)
  3. Records available and KPI reliably calculated (``available``)
  4. Records available but required fields missing or restricted (``missing_fields``)
  5. KPI calculation not reliable or not applicable (``not_reliable``)

* **Zero Synthetic Data:** Never displays dummy records, invented department
  percentages, artificial charts, or misleading zero KPIs.
* **Strict Odoo ORM & Security:** Respects ``ir.access`` rules, field-level
  security groups, and multi-company context without raw SQL or ``sudo()``.
