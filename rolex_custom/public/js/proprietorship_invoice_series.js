(() => {
    const proprietorCompany = "ROLEX-INDIA(PROP)";
    const seriesField = "naming_series";
    const placeholder = "Assigned on submission";

    async function updateSeriesVisibility(frm) {
        if (
            frm.doc.company !== proprietorCompany &&
            frm.is_new() &&
            frm.doc[seriesField] === placeholder
        ) {
            // The user still needs to choose a real series after switching companies.
            await frm.set_value(seriesField, "");
        }

        frm.toggle_display(seriesField, frm.doc.company !== proprietorCompany);
    }

    // Desk evaluates this file as part of each invoice DocType's own form script.
    frappe.ui.form.on(cur_frm.doctype, {
        refresh: updateSeriesVisibility,
        company: updateSeriesVisibility,
        async before_save(frm) {
            await updateSeriesVisibility(frm);

            // Frappe requires the hidden field to have a value before it sends the draft.
            if (frm.doc.company === proprietorCompany && frm.doc.docstatus === 0 && !frm.doc[seriesField]) {
                await frm.set_value(seriesField, placeholder);
            }
        },
    });
})();
