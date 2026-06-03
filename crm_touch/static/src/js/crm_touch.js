/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { FormController } from "@web/views/form/form_controller";
import { onWillDestroy } from "@odoo/owl";

patch(FormController.prototype, {
    setup() {
        super.setup(...arguments);

        const busService = useService("bus_service");
        const actionService = useService("action");

        // ── Reload form record (attachment upload + SO create) ────── //
        const onReloadForm = (payload) => {
            if (
                this.model.root.resModel === payload.res_model &&
                this.model.root.resId === payload.res_id
            ) {
                this.model.root.load();
            }
        };

        // ── Contract: reload form first, THEN open SO popup ────────── //
        // Note: doAction({target:'new'}) resolves immediately in Odoo 18
        // (does NOT wait for the dialog to close), so we rely on
        // onReloadForm triggered by sale.order.create to update to Won.
        const onOpenSaleOrder = async (payload) => {
            if (
                this.model.root.resModel !== "crm.lead" ||
                this.model.root.resId !== payload.lead_id
            ) {
                return;
            }
            // Fetch Contract stage from DB before popup opens
            await this.model.root.load();
            // Open SO form as popup
            actionService.doAction({
                type: "ir.actions.act_window",
                name: "New Sales Order",
                res_model: "sale.order",
                view_mode: "form",
                views: [[false, "form"]],
                target: "new",
                context: payload.context,
            });
        };

        busService.subscribe("crm_touch/reload_form", onReloadForm);
        busService.subscribe("crm_touch/open_sale_order", onOpenSaleOrder);

        onWillDestroy(() => {
            busService.unsubscribe("crm_touch/reload_form", onReloadForm);
            busService.unsubscribe("crm_touch/open_sale_order", onOpenSaleOrder);
        });
    },
});
