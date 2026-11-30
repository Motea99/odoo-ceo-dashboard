/** @odoo-module **/

import * as owl from "@odoo/owl";
import { registry } from "@web/core/registry";
import { getRawTemplate } from "@web/core/templates";

async function mountPublicCeoDemo() {
    await owl.whenReady();
    const target = document.getElementById("ceo_public_demo_root");
    if (!target) {
        return;
    }
    const CeoDashboard = registry.category("actions").get("odoo_ceo_dashboard.main");
    if (!CeoDashboard) {
        throw new Error("CeoDashboard component was not registered.");
    }

    // Keep the protected dashboard template unchanged while tailoring its public credit.
    const dashboardTemplate = getRawTemplate("odoo_ceo_dashboard.CeoDashboard");
    const publicCredit = dashboardTemplate?.querySelector(".o_odoo_ceo_dashboard_credit");
    if (publicCredit) {
        publicCredit.textContent = "تطوير : د. مطيع السماوي";
    }

    const initialLangAttr = target.getAttribute("data-initial-lang") || "";
    const globalState =
        initialLangAttr === "ar" || initialLangAttr === "en"
            ? { lang: initialLangAttr }
            : {};

    const env = {
        services: {},
        isPublicReadOnlyDemo: true,
    };

    const app = new owl.App({
        name: "Al-Nafitha CEO Public Read-Only Showcase",
        config: { env },
        getTemplate: getRawTemplate,
        getRawTemplate,
    });
    if (app.pluginManager && app.pluginManager.ready) {
        await app.pluginManager.ready;
    }
    const root = app.createRoot(CeoDashboard, {
        env,
        props: {
            action: { tag: "odoo_ceo_dashboard.main" },
            actionId: false,
            globalState,
            updateActionState: () => {},
        },
    });
    await root.mount(target);
}

mountPublicCeoDemo();
