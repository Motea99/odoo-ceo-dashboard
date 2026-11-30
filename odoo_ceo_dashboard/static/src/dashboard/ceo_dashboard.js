/** @odoo-module **/

import * as owl from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";

const {
    Component,
    onWillStart,
    proxy,
    signal,
    types: t,
    untrack,
    useEffect,
} = owl;

// Cross-revision Owl 3 props helper (supports both owl.useProps and earlier owl.props)
const defineProps = owl.useProps || owl.props;

const LANG_STORAGE_KEY = "aln_ceo_dashboard_lang";

// Self-contained Owl 3 prop schema tolerant of dev-mode validation and actionId=false
const CEO_ACTION_PROPS = {
    action: t.object(),
    actionId: t.or([t.number(), t.boolean()]).optional(),
    updateActionState: t.function().optional(),
    className: t.string().optional(),
    globalState: t.object().optional(),
};

const UI_TRANSLATIONS = {
    ar: {
        brandName: "شركة النافذة للتقنية",
        brandSecondary: "Al-Nafitha Technology",
        eyebrow: "شركة النافذة للتقنية • منظومة المتابعة التنفيذية",
        dashboardTitle: "لوحة متابعة الأداء التنفيذي",
        companyScopeLabel: "الشركة:",
        multiCompanyCount: "نطاق متعدد الشركات",
        currencyLabel: "العملة:",
        lastVerifiedLabel: "آخر تحقق فوري",
        refreshBtn: "تحديث المؤشرات",
        langAr: "العربية",
        langEn: "English",
        periodLabel: "الفترة الزمنية",
        fromLabel: "من تاريخ",
        toLabel: "إلى تاريخ",
        statusLabel: "حالة سير العمل",
        sourceLabel: "المصدر التشغيلي",
        allOperationalApps: "جميع القطاعات التشغيلية",
        resetBtn: "إعادة الضبط",
        openAppsBtn: "استعراض التطبيقات",
        loadingText: "جاري التحقق من نماذج الأعمال واحتساب المؤشرات الفعلية...",
        errorTitle: "تعذر تحميل المؤشرات التنفيذية",
        retryBtn: "إعادة المحاولة",
        unauthorizedTitle: "صلاحية وصول مقيدة — لوحة القيادة التنفيذية",
        unauthorizedDesc:
            "هذه اللوحة مخصصة للقيادة التنفيذية والمستخدمين المخولين فقط في شركة النافذة للتقنية. يرجى التواصل مع مسؤول النظام لمنح صلاحية «مشاهد لوحة القيادة» أو «تنفيذي».",
        kpiSectionTitle: "مؤشرات الأداء التنفيذي الرئيسية",
        kpiSectionSubtitle:
            "تُحتسب المؤشرات مباشرة من السجلات الفعلية الموثقة ضمن صلاحيات المستخدم ونطاق الشركة النشطة دون أي تقديرات افتراضية.",
        viewMatchingRecords: "عرض السجلات المطابقة",
        domainSectionTitle: "ملخص القطاعات التجارية والمخزنية والمشاريع",
        domainSectionSubtitle:
            "نظرة تنفيذية موحدة على المبيعات، المشتريات، حركة وتوفر المخزون، الفرص البيعية، والمشاريع.",
        openModuleRecords: "استعراض السجلات",
        workflowPanelTitle: "توزيع حالات ومراحل سير العمل",
        stageBreakdownTitle: "تفصيل المراحل الفعلية (اضغط للاستعراض)",
        chartUnavailableTitle: "الرسم البياني غير متاح",
        volumePanelTitle: "حجم العمليات حسب القطاع التشغيلي",
        alertsPanelTitle: "التنبيهات التشغيلية وطوابير المتابعة",
        noActiveAlertsTitle: "لا توجد تنبيهات تشغيلية حرجة",
        inspectRecordsBtn: "فحص السجلات",
        coverageNoteTitle: "ملاحظة تغطية مواعيد الاستحقاق:",
        activitiesPanelTitle: "أحدث الأنشطة والتحديثات التشغيلية",
        deptPanelTitle: "مؤشرات أداء الإدارات والأقسام",
        colDepartment: "القسم / الإدارة",
        colEmployees: "الموظفون",
        colAssignedOps: "العمليات المسندة",
        colCompleted: "المكتملة",
        colInProgress: "قيد التنفيذ",
        colDelayed: "المتأخرة",
        colCompletionRate: "معدل الإنجاز",
        unattributedNotePrefix: "ملاحظة شفافية الإسناد:",
        unattributedNoteSuffix:
            "عملية تشغيلية غير مسندة لموظف مرتبط بقسم، وبالتالي لم تُحتسب ضمن إجماليات الأقسام أعلاه.",
        readinessPanelTitle: "جاهزية مصادر البيانات وحوكمة الصلاحيات",
        readinessPanelSubtitle:
            "فحص فوري لتوفر النماذج، صلاحيات القراءة، اكتمال الحقول، وعدد السجلات الفعلية.",
        pillReady: "جاهز",
        pillEmpty: "بدون سجلات",
        pillNotInstalled: "غير مثبت",
        colDataSource: "مصدر البيانات",
        colModel: "النموذج التقني",
        colStatus: "الحالة",
        colAccessibleRecords: "السجلات المتاحة",
        colVerificationDetails: "تفاصيل التحقق والجاهزية",
        inFilterLabel: "ضمن التصفية",
        chartCompleted: "مكتمل",
        chartInProgress: "قيد التنفيذ",
        chartPending: "بانتظار الإجراء",
        dateRanges: [
            { value: "all", label: "كافة الفترات" },
            { value: "today", label: "اليوم" },
            { value: "7d", label: "آخر 7 أيام" },
            { value: "30d", label: "آخر 30 يوماً" },
            { value: "90d", label: "آخر 90 يوماً" },
            { value: "ytd", label: "منذ بداية العام" },
            { value: "custom", label: "فترة مخصصة" },
        ],
        statuses: [
            { value: "all", label: "جميع الحالات" },
            { value: "completed", label: "المكتملة" },
            { value: "in_progress", label: "قيد التنفيذ" },
            { value: "pending", label: "بانتظار الإجراء" },
            { value: "delayed", label: "المتأخرة / المتجاوزة" },
        ],
    },
    en: {
        brandName: "Al-Nafitha Technology",
        brandSecondary: "شركة النافذة للتقنية",
        eyebrow: "AL-NAFITHA TECHNOLOGY • EXECUTIVE MONITORING SUITE",
        dashboardTitle: "CEO Executive Monitoring Dashboard",
        companyScopeLabel: "Company:",
        multiCompanyCount: "multi-company scope",
        currencyLabel: "Currency:",
        lastVerifiedLabel: "Last Verified",
        refreshBtn: "Refresh",
        langAr: "العربية",
        langEn: "English",
        periodLabel: "Period",
        fromLabel: "From",
        toLabel: "To",
        statusLabel: "Workflow Status",
        sourceLabel: "Operational Source",
        allOperationalApps: "All Operational Sectors",
        resetBtn: "Reset",
        openAppsBtn: "Open Apps",
        loadingText: "Verifying installed business models and aggregating live records...",
        errorTitle: "Unable to Load Executive Telemetry",
        retryBtn: "Retry",
        unauthorizedTitle: "Restricted Access — Executive Monitoring Dashboard",
        unauthorizedDesc:
            "This dashboard is restricted to explicitly authorized leadership and viewers at Al-Nafitha Technology. Please contact an administrator to assign the Dashboard Viewer or Executive role.",
        kpiSectionTitle: "Executive Key Performance Indicators",
        kpiSectionSubtitle:
            "Calculated directly from verified operational records within your authorized company and user permissions — never from placeholder estimates.",
        viewMatchingRecords: "View matching records",
        domainSectionTitle: "Commercial, Inventory & Project Sector Highlights",
        domainSectionSubtitle:
            "Unified executive view across Sales, Procurement, Inventory Movements & Product Availability, CRM Pipeline, and Projects.",
        openModuleRecords: "Open records",
        workflowPanelTitle: "Workflow Status & Stage Distribution",
        stageBreakdownTitle: "Verified Stage Breakdown (Click to Inspect)",
        chartUnavailableTitle: "Chart Unavailable",
        volumePanelTitle: "Operational Volume by Sector",
        alertsPanelTitle: "Operational Alerts & Follow-Up Queues",
        noActiveAlertsTitle: "No Active Operational Alerts",
        inspectRecordsBtn: "Inspect",
        coverageNoteTitle: "Deadline Coverage Note:",
        activitiesPanelTitle: "Recent Scheduled Activities & Updates",
        deptPanelTitle: "Department & Workforce Performance",
        colDepartment: "Department",
        colEmployees: "Employees",
        colAssignedOps: "Assigned Ops",
        colCompleted: "Completed",
        colInProgress: "In Progress",
        colDelayed: "Delayed",
        colCompletionRate: "Completion Rate",
        unattributedNotePrefix: "Attribution Transparency:",
        unattributedNoteSuffix:
            "operational assignment(s) have no user mapped to an HR department and are excluded from department totals above.",
        readinessPanelTitle: "Data Source Readiness & Governance",
        readinessPanelSubtitle:
            "Real-time inspection of model availability, ACL read permissions, required fields, and accessible record counts.",
        pillReady: "Ready",
        pillEmpty: "Empty",
        pillNotInstalled: "Not Installed",
        colDataSource: "Data Source",
        colModel: "Technical Model",
        colStatus: "Status",
        colAccessibleRecords: "Accessible Records",
        colVerificationDetails: "Verification Details",
        inFilterLabel: "in filter",
        chartCompleted: "Completed",
        chartInProgress: "In Progress",
        chartPending: "Pending",
        dateRanges: [
            { value: "all", label: "All Time" },
            { value: "today", label: "Today" },
            { value: "7d", label: "Last 7 Days" },
            { value: "30d", label: "Last 30 Days" },
            { value: "90d", label: "Last 90 Days" },
            { value: "ytd", label: "Year to Date" },
            { value: "custom", label: "Custom Range" },
        ],
        statuses: [
            { value: "all", label: "All Statuses" },
            { value: "completed", label: "Completed" },
            { value: "in_progress", label: "In Progress" },
            { value: "pending", label: "Pending" },
            { value: "delayed", label: "Delayed / Overdue" },
        ],
    },
};

function resolveInitialLang(savedLang) {
    if (savedLang === "ar" || savedLang === "en") {
        return savedLang;
    }
    try {
        const stored = window.localStorage?.getItem(LANG_STORAGE_KEY);
        if (stored === "ar" || stored === "en") {
            return stored;
        }
    } catch {
        // Ignore storage errors in restricted browser contexts
    }
    return "ar";
}

export class CeoChartCanvas extends Component {
    static template = "odoo_ceo_dashboard.CeoChartCanvas";

    props = defineProps({
        config: t.object(),
        lang: t.string().optional(),
    });

    setup() {
        this.canvasRef = signal.ref();

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
        });

        useEffect(() => {
            const canvas = this.canvasRef();
            const cfg = this.props.config;
            // Track active language so RTL/LTR transitions cleanly re-instantiate Chart.js
            void this.props.lang;
            if (!canvas || !cfg || !window.Chart) {
                return;
            }
            let chartInstance = null;
            untrack(() => {
                chartInstance = new window.Chart(canvas, cfg);
            });
            return () => {
                if (chartInstance) {
                    chartInstance.destroy();
                }
            };
        });
    }
}

export class CeoDashboard extends Component {
    static template = "odoo_ceo_dashboard.CeoDashboard";
    static path = "ceo-dashboard";
    static components = { CeoChartCanvas };

    props = defineProps(CEO_ACTION_PROPS);

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");

        const savedFilters = this.props.globalState?.filters || {};
        const initialLang = resolveInitialLang(this.props.globalState?.lang || savedFilters.lang);

        this.state = proxy({
            loading: true,
            refreshing: false,
            unauthorized: false,
            error: null,
            payload: null,
            lang: initialLang,
            filters: {
                date_range: savedFilters.date_range || "all",
                date_from: savedFilters.date_from || "",
                date_to: savedFilters.date_to || "",
                status: savedFilters.status || "all",
                source: savedFilters.source || "all",
            },
        });

        onWillStart(async () => {
            await this._loadDashboard(true);
        });
    }

    get ui() {
        return UI_TRANSLATIONS[this.state.lang] || UI_TRANSLATIONS.ar;
    }

    get direction() {
        return this.state.lang === "ar" ? "rtl" : "ltr";
    }

    get isRtl() {
        return this.state.lang === "ar";
    }

    get operationalSourceOptions() {
        const sources = this.state.payload?.data_sources || [];
        return sources.filter((s) => s.category === "operational");
    }

    get hasCustomFilterActive() {
        const f = this.state.filters;
        return (
            f.date_range !== "all" ||
            f.status !== "all" ||
            f.source !== "all" ||
            Boolean(f.date_from) ||
            Boolean(f.date_to)
        );
    }

    get workflowChartConfig() {
        const wf = this.state.payload?.charts?.workflow_distribution;
        if (!wf || wf.state !== "available") {
            return null;
        }
        const series = (wf.lifecycle_series || []).filter((item) => item.count > 0);
        if (!series.length) {
            return null;
        }
        const rtl = this.isRtl;
        return {
            type: "doughnut",
            data: {
                labels: series.map((s) => s.label),
                datasets: [
                    {
                        data: series.map((s) => s.count),
                        backgroundColor: series.map((s) => s.color),
                        borderWidth: 2,
                        borderColor: "#ffffff",
                        hoverOffset: 6,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                locale: rtl ? "ar-SA" : "en-US",
                font: {
                    family: '"Tajawal", "DejaVu Sans", sans-serif',
                },
                plugins: {
                    legend: {
                        position: "bottom",
                        rtl,
                        textDirection: rtl ? "rtl" : "ltr",
                        labels: {
                            usePointStyle: true,
                            padding: 16,
                            font: {
                                size: 12,
                                family: '"Tajawal", "DejaVu Sans", sans-serif',
                            },
                        },
                    },
                    tooltip: {
                        rtl,
                        textDirection: rtl ? "rtl" : "ltr",
                    },
                },
            },
        };
    }

    get moduleVolumeChartConfig() {
        const mv = this.state.payload?.charts?.module_volume;
        if (!mv || mv.state !== "available" || !mv.items?.length) {
            return null;
        }
        const items = mv.items;
        const rtl = this.isRtl;
        const ui = this.ui;
        return {
            type: "bar",
            data: {
                labels: items.map((i) => i.label),
                datasets: [
                    {
                        label: ui.chartCompleted,
                        data: items.map((i) => i.completed),
                        backgroundColor: "#059669",
                        borderRadius: 4,
                    },
                    {
                        label: ui.chartInProgress,
                        data: items.map((i) => i.in_progress),
                        backgroundColor: "#2563eb",
                        borderRadius: 4,
                    },
                    {
                        label: ui.chartPending,
                        data: items.map((i) => i.pending),
                        backgroundColor: "#d97706",
                        borderRadius: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: "y",
                locale: rtl ? "ar-SA" : "en-US",
                font: {
                    family: '"Tajawal", "DejaVu Sans", sans-serif',
                },
                scales: {
                    x: {
                        stacked: true,
                        reverse: rtl,
                        beginAtZero: true,
                        ticks: {
                            precision: 0,
                            font: { family: '"Tajawal", "DejaVu Sans", sans-serif' },
                        },
                        grid: { color: "rgba(148, 163, 184, 0.2)" },
                    },
                    y: {
                        stacked: true,
                        position: rtl ? "right" : "left",
                        ticks: {
                            font: {
                                size: 12,
                                family: '"Tajawal", "DejaVu Sans", sans-serif',
                            },
                        },
                        grid: { display: false },
                    },
                },
                plugins: {
                    legend: {
                        position: "bottom",
                        rtl,
                        textDirection: rtl ? "rtl" : "ltr",
                        labels: {
                            usePointStyle: true,
                            padding: 16,
                            font: {
                                size: 12,
                                family: '"Tajawal", "DejaVu Sans", sans-serif',
                            },
                        },
                    },
                    tooltip: {
                        rtl,
                        textDirection: rtl ? "rtl" : "ltr",
                    },
                },
            },
        };
    }

    stateBadgeClass(stateCode) {
        const map = {
            available: "o_odoo_ceo_dashboard_badge_available",
            not_installed: "o_odoo_ceo_dashboard_badge_not_installed",
            no_records: "o_odoo_ceo_dashboard_badge_no_records",
            missing_fields: "o_odoo_ceo_dashboard_badge_missing_fields",
            not_reliable: "o_odoo_ceo_dashboard_badge_not_reliable",
        };
        return map[stateCode] || "o_odoo_ceo_dashboard_badge_not_reliable";
    }

    alertSeverityClass(severity) {
        const map = {
            critical: "o_odoo_ceo_dashboard_alert_critical",
            warning: "o_odoo_ceo_dashboard_alert_warning",
            info: "o_odoo_ceo_dashboard_alert_info",
        };
        return map[severity] || "o_odoo_ceo_dashboard_alert_info";
    }

    activityStatusClass(status) {
        const map = {
            overdue: "o_odoo_ceo_dashboard_activity_overdue",
            today: "o_odoo_ceo_dashboard_activity_today",
            planned: "o_odoo_ceo_dashboard_activity_planned",
            completed: "o_odoo_ceo_dashboard_activity_completed",
            updated: "o_odoo_ceo_dashboard_activity_planned",
        };
        return map[status] || "o_odoo_ceo_dashboard_activity_planned";
    }

    clampPercent(val) {
        const num = Number(val) || 0;
        return Math.min(100, Math.max(0, num));
    }

    _persistActionState() {
        this.props.updateActionState?.({
            globalState: {
                lang: this.state.lang,
                filters: { ...this.state.filters },
            },
        });
    }

    async _loadDashboard(isInitial = false) {
        if (isInitial) {
            this.state.loading = true;
        } else {
            this.state.refreshing = true;
        }
        this.state.error = null;

        try {
            const canView = await user.hasGroup("odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer");
            if (!canView) {
                this.state.unauthorized = true;
                this.state.payload = null;
                return;
            }
            this.state.unauthorized = false;
            const requestFilters = {
                ...this.state.filters,
                lang: this.state.lang,
            };
            const payload = await this.orm.call(
                "ceo.dashboard.service",
                "get_dashboard_payload",
                [requestFilters]
            );
            this.state.payload = payload;
            this._persistActionState();
        } catch (err) {
            const errName = err?.exceptionName || err?.data?.name || "";
            if (String(errName).includes("AccessError")) {
                this.state.unauthorized = true;
                this.state.payload = null;
            } else {
                this.state.error =
                    err?.data?.message ||
                    err?.message ||
                    this.ui.errorTitle;
            }
        } finally {
            this.state.loading = false;
            this.state.refreshing = false;
        }
    }

    async onSwitchLanguage(lang) {
        if (lang !== "ar" && lang !== "en") {
            return;
        }
        if (this.state.lang === lang) {
            return;
        }
        this.state.lang = lang;
        try {
            window.localStorage?.setItem(LANG_STORAGE_KEY, lang);
        } catch {
            // Ignore storage write errors
        }
        if (this.state.unauthorized) {
            this._persistActionState();
            return;
        }
        await this._loadDashboard(false);
    }

    async onRefresh() {
        await this._loadDashboard(false);
    }

    async onChangeDateRange(ev) {
        const nextRange = ev.target.value;
        this.state.filters.date_range = nextRange;
        if (nextRange !== "custom") {
            this.state.filters.date_from = "";
            this.state.filters.date_to = "";
            await this._loadDashboard(false);
        }
    }

    async onChangeCustomDate(field, ev) {
        this.state.filters[field] = ev.target.value || "";
        if (this.state.filters.date_from || this.state.filters.date_to) {
            this.state.filters.date_range = "custom";
            await this._loadDashboard(false);
        }
    }

    async onChangeFilter(field, ev) {
        this.state.filters[field] = ev.target.value;
        await this._loadDashboard(false);
    }

    async onResetFilters() {
        this.state.filters.date_range = "all";
        this.state.filters.date_from = "";
        this.state.filters.date_to = "";
        this.state.filters.status = "all";
        this.state.filters.source = "all";
        await this._loadDashboard(false);
    }

    async openActionDescriptor(descriptor) {
        if (!descriptor || !descriptor.res_model) {
            return;
        }
        if (descriptor.res_id) {
            await this.actionService.doAction({
                type: "ir.actions.act_window",
                name: descriptor.name || descriptor.res_model,
                res_model: descriptor.res_model,
                res_id: descriptor.res_id,
                views: [[false, "form"]],
                target: "current",
            });
            return;
        }
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: descriptor.name || descriptor.res_model,
            res_model: descriptor.res_model,
            domain: descriptor.domain || [],
            views: [
                [false, "list"],
                [false, "form"],
            ],
            target: "current",
        });
    }

    async openSourceRecords(src) {
        if (!src?.can_open) {
            return;
        }
        await this.openActionDescriptor({
            name: src.label,
            res_model: src.resolved_model || src.model,
            domain: src.action_domain || [],
        });
    }

    async openAppsMenu() {
        await this.actionService.doAction("base.open_module_tree");
    }
}

registry.category("actions").add("odoo_ceo_dashboard.main", CeoDashboard);
