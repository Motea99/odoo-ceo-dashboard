# CEO Executive Dashboard | لوحة متابعة الأداء التنفيذي

**Al-Nafitha Technology | شركة النافذة للتقنية**

<kbd>Odoo Community 20.0</kbd> <kbd>Addon 20.0.2.0.0</kbd> <kbd>العربية RTL / English LTR</kbd>

[Open the live demo · فتح العرض المباشر](https://obscure-space-engine-7vqj96vxwvvr2x9g4-8080.app.github.dev/ceo-demo) · [Download the installable addon · تنزيل الإضافة](packages/odoo_ceo_dashboard.zip?raw=true) · [Screenshot gallery · معرض الصور](docs/SCREENSHOTS.md)

**[▶ فيديو يستعرض الواجهة التنفيذية · Executive dashboard walkthrough](https://raw.githubusercontent.com/Motea99/odoo-ceo-dashboard/refs/heads/arena/b6ab6e00-odoo-ceo-dashboard/docs/Odoo%20M%20Alsamawi.mp4)**

[![معاينة فيديو لوحة متابعة الأداء التنفيذي · Executive dashboard video preview](docs/screenshots/public-demo/arabic-overview.jpg)](https://raw.githubusercontent.com/Motea99/odoo-ceo-dashboard/refs/heads/arena/b6ab6e00-odoo-ceo-dashboard/docs/Odoo%20M%20Alsamawi.mp4)

*Anonymous Codespaces demo, captured 30 November 2026 · لقطة من العرض العام في ٣٠ نوفمبر ٢٠٢٦*

## Executive overview | الملخص التنفيذي

The dashboard brings operational indicators from Odoo into one executive view. Leadership can see where work is progressing, where deadlines are slipping, and which departments or sectors need follow-up. A data-readiness panel explains when an indicator cannot be calculated from the records and permissions available to the viewer.

تجمع اللوحة مؤشرات العمليات من أودو في واجهة واحدة تساعد الإدارة على متابعة الإنجاز والتأخر، وتحديد القطاعات والأقسام التي تحتاج إلى متابعة. وتوضح لوحة جاهزية البيانات أسباب تعذّر احتساب أي مؤشر بحسب السجلات المتاحة وصلاحيات المستخدم.

> **Public demo:** All demonstration records are synthetic training fixtures. The link is temporary and subject to Codespaces availability and the demo's activation window. GitHub may show a forwarded-port notice before the dashboard opens.
>
> **العرض العام:** جميع سجلات العرض اصطناعية ومخصصة للتدريب. الرابط مؤقت ويعتمد على توفر Codespaces وسريان مدة العرض. قد تظهر رسالة من GitHub قبل فتح اللوحة.

## What the dashboard shows | ما تعرضه اللوحة

| Executive KPIs · المؤشرات التنفيذية | Operational sectors · القطاعات التشغيلية |
| --- | --- |
| Total Operations · إجمالي العمليات | Sales · المبيعات |
| Completed Operations · العمليات المكتملة | Purchasing · المشتريات |
| In Progress · قيد التنفيذ | Inventory · المخزون |
| Pending · بانتظار الإجراء | CRM · إدارة علاقات العملاء |
| Delayed Operations · العمليات المتأخرة | Projects · المشاريع |
| Completion Rate · معدل الإنجاز | |

- **Workflow and trends · سير العمل:** Interactive workflow-distribution and sector-volume charts with period, workflow status, and source filters.
- **Management follow-up · المتابعة الإدارية:** Department performance, operational alerts, recent activities, and source readiness. Department attribution depends on configured user and employee links.
- **Bilingual and responsive · ثنائية اللغة ومتجاوبة:** Switch between Arabic RTL and English LTR on desktop and mobile.
- **Odoo data and permissions · البيانات والصلاحيات:** The authenticated addon reads through the Odoo ORM and scopes results to the viewer's roles, company access, and record rules. Drill-down is available where supported by the authenticated addon and the viewer's access.
- **Technology · التقنية:** Odoo Community 20.0, Python and PostgreSQL, Owl 3, QWeb/XML, JavaScript, SCSS, Chart.js through Odoo's web bundle, and bundled Tajawal fonts. The anonymous demo uses a separate Odoo companion addon behind Nginx.

## Screenshots | لقطات الواجهة

| Anonymous public demo · العرض العام | Authenticated addon · الإضافة الداخلية |
| --- | --- |
| [Arabic KPIs](docs/screenshots/public-demo/arabic-overview.jpg) · [English KPIs](docs/screenshots/public-demo/english-overview.jpg) | [Arabic overview](docs/screenshots/03_ceo_demo_populated_overview.png) · [English overview](docs/screenshots/05_ceo_demo_english_ltr_overview.png) |
| [Sectors and charts](docs/screenshots/public-demo/sectors-and-charts.jpg) · [Alerts and activities](docs/screenshots/public-demo/alerts-and-activities.jpg) · [Departments and readiness](docs/screenshots/public-demo/departments-and-readiness.jpg) | [Mobile](docs/screenshots/04_mobile_responsive_view.png) · [Access denied](docs/screenshots/06_unauthorized_internal_user_denied.png) |
| [Mobile overview](docs/screenshots/public-demo/arabic-mobile.png) · [Earlier public captures](docs/SCREENSHOTS.md#historical-arena-anonymous-demo) | [Historical capture details and empty states](docs/SCREENSHOTS.md#historical-arena-authenticated-addon) |

## Installation | التثبيت

1. Download the [verified addon ZIP](packages/odoo_ceo_dashboard.zip?raw=true) and confirm its SHA-256 in the [installation guide](docs/INSTALLATION.md).
2. Extract `odoo_ceo_dashboard/` into a configured custom addons directory. Install or upgrade it first on a staging database.
3. Grant **Dashboard Viewer** or **Executive** to approved internal users. Review their Odoo app and company access before rollout.

**Company databases use the standalone addon. Never install the public-demo companion on a real company database.**

**لقواعد بيانات الشركات، ثبّت الإضافة المستقلة فقط. إضافة العرض العام مخصصة لبيئة تدريبية معزولة.**

## Documentation | التوثيق

| Executive users · الإدارة | Technical delivery · التسليم التقني |
| --- | --- |
| [دليل استخدام اللوحة التنفيذية](docs/EXECUTIVE_USER_GUIDE_AR.md) | [Installation and upgrade](docs/INSTALLATION.md) · [Deployment](docs/DEPLOYMENT.md) |
| [CEO demonstration guide](docs/CEO_DEMO_SCENARIO.md) | [Architecture](docs/ARCHITECTURE.md) · [KPI and data-source mapping](docs/KPI_AND_DATA_MAPPING.md) |
| [Screenshot gallery and evidence](docs/SCREENSHOTS.md) | [Security and roles](docs/SECURITY.md) · [Compatibility and limitations](docs/COMPATIBILITY.md) · [Test and verification report](docs/TEST_REPORT.md) |
| [Product video brief](docs/CEO_DEMO_SCENARIO.md#planned-6090-second-video) | [Changelog](CHANGELOG.md) · [Proposed release notes and integration plan](docs/RELEASE_20.0.2.0.0.md) · [Recovery record](docs/PROJECT_RECOVERY_REPORT.md) |

## Media | الوسائط

[فيديو يستعرض الواجهة التنفيذية · Executive dashboard walkthrough](https://raw.githubusercontent.com/Motea99/odoo-ceo-dashboard/refs/heads/arena/b6ab6e00-odoo-ceo-dashboard/docs/Odoo%20M%20Alsamawi.mp4) (MP4).

**تطوير: د. مطيع السماوي**
