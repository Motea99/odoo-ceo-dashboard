// @odoo-module ignore

(function () {
    "use strict";

    // Minimal template store compatible with Odoo 20 assetsbundle XML output and Owl 3 getRawTemplate
    odoo.define("@web/core/templates", [], function () {
        const rawTemplates = Object.create(null);
        const parsedCache = Object.create(null);
        const parser = new DOMParser();

        function getRawTemplate(name) {
            if (parsedCache[name]) {
                return parsedCache[name];
            }
            const xmlStr = rawTemplates[name];
            if (!xmlStr) {
                return undefined;
            }
            const doc = parser.parseFromString(xmlStr, "text/xml");
            parsedCache[name] = doc.firstChild;
            return parsedCache[name];
        }

        return {
            registerTemplate(name, _url, templateString) {
                rawTemplates[name] = templateString;
                delete parsedCache[name];
            },
            registerTemplateExtension() {},
            checkPrimaryTemplateParents() {},
            getRawTemplate,
            getTemplate: getRawTemplate,
        };
    });

    // Chart.js is bundled directly into assets_public_demo; no backend dynamic bundle fetch required
    odoo.define("@web/core/assets", [], function () {
        return {
            async loadBundle() {
                return;
            },
        };
    });

    // Minimal action registry shim so CeoDashboard registers itself without Odoo backend webclient
    odoo.define("@web/core/registry", [], function () {
        const categories = new Map();
        class SimpleRegistryCategory {
            constructor() {
                this.entries = new Map();
            }
            add(key, value) {
                this.entries.set(key, value);
                return this;
            }
            get(key) {
                return this.entries.get(key);
            }
        }
        return {
            registry: {
                category(name) {
                    if (!categories.has(name)) {
                        categories.set(name, new SimpleRegistryCategory());
                    }
                    return categories.get(name);
                },
            },
        };
    });

    // Dedicated public showcase viewer shim (actual read-only ACL & DB enforcement run server-side)
    odoo.define("@web/core/user", [], function () {
        return {
            user: {
                async hasGroup(groupXmlId) {
                    return groupXmlId === "odoo_ceo_dashboard.odoo_ceo_dashboard_group_viewer";
                },
            },
        };
    });

    // Read-only ORM & disabled backend action service shims
    odoo.define("@web/core/utils/hooks", [], function () {
        const ALLOWED_KEYS = ["lang", "date_range", "date_from", "date_to", "status", "source"];

        const services = {
            orm: {
                async call(model, method, args) {
                    if (model !== "ceo.dashboard.service" || method !== "get_dashboard_payload") {
                        throw new Error("Operation is forbidden in read-only public showcase mode.");
                    }
                    const rawFilters = (Array.isArray(args) && args[0]) || {};
                    const params = new URLSearchParams();
                    for (const key of ALLOWED_KEYS) {
                        const val = rawFilters[key];
                        if (typeof val === "string" && val.length > 0) {
                            params.set(key, val);
                        }
                    }
                    const qs = params.toString();
                    const endpoint = qs ? `/ceo-demo/api/payload?${qs}` : "/ceo-demo/api/payload";
                    const response = await fetch(endpoint, {
                        method: "GET",
                        credentials: "omit",
                        cache: "no-store",
                        headers: {
                            Accept: "application/json",
                        },
                    });
                    if (!response.ok) {
                        let errorMessage = `HTTP ${response.status}`;
                        try {
                            const errJson = await response.json();
                            if (errJson && errJson.message) {
                                errorMessage = errJson.message;
                            }
                        } catch {
                            // Ignore non-JSON error payloads
                        }
                        throw new Error(errorMessage);
                    }
                    return await response.json();
                },
            },
            action: {
                async doAction() {
                    // Record-level backend navigation is intentionally disabled on the public endpoint.
                    return false;
                },
            },
        };

        return {
            useService(serviceName) {
                const svc = services[serviceName];
                if (!svc) {
                    throw new Error(`Service '${serviceName}' is disabled in public showcase mode.`);
                }
                return svc;
            },
        };
    });
})();
