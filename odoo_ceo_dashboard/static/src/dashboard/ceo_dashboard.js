import { Component, computed, onWillStart, proxy, t, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { userBus } from "@web/core/user";
import { useChart } from "@web/core/utils/chart_hook";
import { KeepLast } from "@web/core/utils/concurrency";
import { useBus, useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class CeoLifecycleChart extends Component {
    static template = "odoo_ceo_dashboard.LifecycleChart";

    props = useProps({
        series: t.array(),
        total: t.number(),
    });

    chart = useChart(() => this.buildChartConfig());

    buildChartConfig() {
        const labels = this.props.series.map((item) => item.label);
        const values = this.props.series.map((item) => item.count);
        const colors = this.props.series.map((item) => item.color);
        const total = this.props.total || 1;

        return {
            type: "doughnut",
            data: {
                labels,
                datasets: [
                    {
                        data: values,
                        backgroundColor: colors,
                        borderColor: "#ffffff",
                        borderWidth: 2,
                        hoverOffset: 6,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: {
                            boxWidth: 12,
                            padding: 14,
                            usePointStyle: true,
                        },
                    },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => {
                                const val = Number(ctx.raw) || 0;
                                const pct = ((val / total) * 100).toFixed(1);
                                return `${ctx.label}: ${val.toLocaleString()} (${pct}%)`;
                            },
                        },
                    },
                },
            },
        };
    }
}

export class CeoModuleVolumeChart extends Component {
    static template = "odoo_ceo_dashboard.ModuleVolumeChart";

    props = useProps({
        items: t.array(),
    });

    chart = useChart(() => this.buildChartConfig());

    buildChartConfig() {
        const labels = this.props.items.map((item) => item.label);
        return {
            type: "bar",
            data: {
                labels,
                datasets: [
                    {
                        label: _t("Completed"),
                        data: this.props.items.map((item) => item.completed),
                        backgroundColor: "#059669",
                        borderRadius: 4,
                    },
                    {
                        label: _t("In Progress"),
                        data: this.props.items.map((item) => item.in_progress),
                        backgroundColor: "#2563eb",
                        borderRadius: 4,
                    },
                    {
                        label: _t("Pending"),
                        data: this.props.items.map((item) => item.pending),
                        backgroundColor: "#d97706",
                        borderRadius: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        stacked: true,
                        grid: { display: false },
                    },
                    y: {
                        stacked: true,
                        beginAtZero: true,
                        ticks: { precision: 0 },
                    },
                },
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: {
                            boxWidth: 12,
                            padding: 14,
                            usePointStyle: true,
                        },
                    },
                },
            },
        };
    }
}

export class CeoExecutiveDashboard extends Component {
    static template = "odoo_ceo_dashboard.Dashboard";
    static components = {
        CeoLifecycleChart,
        CeoModuleVolumeChart,
    };

    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.notification = useService("notification");
        this.keepLast = new KeepLast();

        this.state = proxy({
            isLoading: true,
            isRefreshing: false,
            errorMessage: "",
            payload: null,
            filters: {
                date_range: "all",
                date_from: "",
                date_to: "",
                status: "all",
                source: "all",
            },
        });

        this.hasActiveFilters = computed(
            () =>
                this.state.filters.date_range !== "all" ||
                this.state.filters.status !== "all" ||
                this.state.filters.source !== "all"
        );

        this.installedOperationalSources = computed(() => {
            const sources = this.state.payload ? this.state.payload.data_sources : [];
            return sources.filter((src) => src.category === "operational" && src.installed);
        });

        onWillStart(async () => {
            await this.fetchDashboardData(true);
        });

        useBus(userBus, "ACTIVE_COMPANIES_CHANGED", () => {
            this.fetchDashboardData(false);
        });
    }

    async fetchDashboardData(initial = false) {
        if (initial) {
            this.state.isLoading = true;
        } else {
            this.state.isRefreshing = true;
        }
        this.state.errorMessage = "";

        const filterSnapshot = {
            date_range: this.state.filters.date_range,
            date_from: this.state.filters.date_from,
            date_to: this.state.filters.date_to,
            status: this.state.filters.status,
            source: this.state.filters.source,
        };

        try {
            const data = await this.keepLast.add(
                this.orm.call("ceo.dashboard.service", "get_dashboard_payload", [filterSnapshot])
            );
            this.state.payload = data;
        } catch (error) {
            const message =
                (error && error.data && error.data.message) ||
                (error && error.message) ||
                _t("Unable to load dashboard telemetry.");
            this.state.errorMessage = message;
            this.notification.add(message, { type: "danger" });
        } finally {
            this.state.isLoading = false;
            this.state.isRefreshing = false;
        }
    }

    async onRefreshClick() {
        await this.fetchDashboardData(false);
    }

    async onDateRangeChange(ev) {
        const nextRange = ev.target.value;
        this.state.filters.date_range = nextRange;
        if (nextRange !== "custom") {
            this.state.filters.date_from = "";
            this.state.filters.date_to = "";
            await this.fetchDashboardData(false);
        }
    }

    async onCustomDateChange(field, ev) {
        this.state.filters[field] = ev.target.value || "";
        if (this.state.filters.date_from || this.state.filters.date_to) {
            this.state.filters.date_range = "custom";
            await this.fetchDashboardData(false);
        }
    }

    async onStatusFilterChange(ev) {
        this.state.filters.status = ev.target.value;
        await this.fetchDashboardData(false);
    }

    async onSourceFilterChange(ev) {
        this.state.filters.source = ev.target.value;
        await this.fetchDashboardData(false);
    }

    async onResetFilters() {
        this.state.filters.date_range = "all";
        this.state.filters.date_from = "";
        this.state.filters.date_to = "";
        this.state.filters.status = "all";
        this.state.filters.source = "all";
        await this.fetchDashboardData(false);
    }

    formatStateBadgeClass(stateCode) {
        const map = {
            available: "o_odoo_ceo_dashboard_badge_available",
            not_installed: "o_odoo_ceo_dashboard_badge_not_installed",
            no_records: "o_odoo_ceo_dashboard_badge_no_records",
            missing_fields: "o_odoo_ceo_dashboard_badge_missing_fields",
            not_reliable: "o_odoo_ceo_dashboard_badge_not_reliable",
        };
        return map[stateCode] || "o_odoo_ceo_dashboard_badge_not_installed";
    }

    formatAlertSeverityClass(severity) {
        const map = {
            critical: "o_odoo_ceo_dashboard_alert_critical",
            warning: "o_odoo_ceo_dashboard_alert_warning",
            info: "o_odoo_ceo_dashboard_alert_info",
        };
        return map[severity] || "o_odoo_ceo_dashboard_alert_info";
    }

    formatActivityStatusClass(status) {
        const map = {
            overdue: "o_odoo_ceo_dashboard_activity_overdue",
            today: "o_odoo_ceo_dashboard_activity_today",
            planned: "o_odoo_ceo_dashboard_activity_planned",
            completed: "o_odoo_ceo_dashboard_activity_completed",
            updated: "o_odoo_ceo_dashboard_activity_planned",
        };
        return map[status] || "o_odoo_ceo_dashboard_activity_planned";
    }

    formatUnavailablePlaceholder(stateCode) {
        const labels = {
            not_installed: _t("Not Installed"),
            no_records: _t("No Records"),
            missing_fields: _t("Missing Fields"),
            not_reliable: _t("Not Applicable"),
        };
        return labels[stateCode] || _t("Unavailable");
    }

    openWindowAction(title, resModel, domain = [], resId = null) {
        if (!resModel) {
            return;
        }
        if (resId) {
            this.actionService.doAction({
                type: "ir.actions.act_window",
                name: title,
                res_model: resModel,
                res_id: resId,
                views: [[false, "form"]],
                target: "current",
            });
            return;
        }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: resModel,
            domain: domain || [],
            views: [
                [false, "list"],
                [false, "form"],
            ],
            target: "current",
        });
    }

    onKpiActionClick(kpi) {
        if (!kpi || kpi.state !== "available" || !kpi.action) {
            return;
        }
        this.openWindowAction(kpi.action.name, kpi.action.res_model, kpi.action.domain);
    }

    onStageRowClick(row) {
        if (!row || !row.model) {
            return;
        }
        this.openWindowAction(
            `${row.source_label}: ${row.stage_name}`,
            row.model,
            row.domain || []
        );
    }

    onModuleVolumeClick(item) {
        if (!item || !item.model) {
            return;
        }
        this.openWindowAction(item.label, item.model, item.domain || []);
    }

    onAlertActionClick(alertItem) {
        if (!alertItem || !alertItem.action) {
            return;
        }
        this.openWindowAction(
            alertItem.action.name,
            alertItem.action.res_model,
            alertItem.action.domain || []
        );
    }

    onActivityClick(activity) {
        if (!activity || !activity.target) {
            return;
        }
        this.openWindowAction(
            activity.record_name,
            activity.target.res_model,
            [],
            activity.target.res_id
        );
    }

    onDepartmentClick(dept) {
        if (!dept || !dept.action) {
            return;
        }
        this.openWindowAction(
            dept.action.name,
            dept.action.res_model,
            [],
            dept.action.res_id
        );
    }

    onOpenSourceClick(source) {
        if (!source || !source.can_open) {
            return;
        }
        this.openWindowAction(
            source.label,
            source.resolved_model || source.model,
            source.action_domain || []
        );
    }

    onOpenAppsMenu() {
        this.actionService.doAction("base.open_module_tree");
    }
}

registry.category("actions").add("odoo_ceo_dashboard.main", CeoExecutiveDashboard);
