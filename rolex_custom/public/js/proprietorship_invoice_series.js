(() => {
    const proprietorCompany = "ROLEX-INDIA(PROP)";
    const seriesField = "naming_series";
    const placeholder = "Assigned on submission";
    const showSeries = (doc) => doc.company !== proprietorCompany;

    function applySeriesDependency(frm) {
        // Let the layout enforce company visibility even when ERPNext refreshes the field.
        frm.set_df_property(seriesField, "depends_on", showSeries);
    }

    function clearTemporarySeries(frm) {
        if (showSeries(frm.doc) && frm.is_new() && frm.doc[seriesField] === placeholder) {
            return frm.set_value(seriesField, "");
        }
    }

    // Desk evaluates this file as part of each invoice DocType's own form script.
    frappe.ui.form.on(cur_frm.doctype, {
        onload: applySeriesDependency,
        refresh: applySeriesDependency,
        company: clearTemporarySeries,
        before_save(frm) {
            // Frappe requires a value even when the dependency hides the field.
            if (!showSeries(frm.doc) && frm.doc.docstatus === 0 && !frm.doc[seriesField]) {
                return frm.set_value(seriesField, placeholder);
            }
            return clearTemporarySeries(frm);
        },
    });
})();
