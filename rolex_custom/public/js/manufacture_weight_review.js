frappe.ui.form.on("Stock Entry", {
	async before_submit(frm) {
		if (frm.doc.purpose !== "Manufacture") return;

		const { message: review } = await frappe.call({
			method: "rolex_custom.manufacture_weight_review.preview_stock_entry",
			args: { document: JSON.stringify(frm.doc) },
		});
		const escape = frappe.utils.escape_html;
		const qty = (value) => Number(value).toLocaleString(undefined, {
			maximumFractionDigits: review.precision,
		});
		const columns = [
			["uom", __("UOM")],
			["input", __("Raw Material Input")],
			["finished", __("Finished Goods")],
			["scrap", __("Metal Scrap")],
			["process_loss", __("Process Loss")],
			["other", __("Other Output")],
			["output", __("Accounted Output")],
			["difference", __("Input Minus Output")],
		];
		const headers = columns.map(([, label]) => `<th>${escape(label)}</th>`).join("");
		const rows = review.rows.map((row) => `<tr>${columns.map(([key]) =>
			`<td>${escape(key === "uom" ? row.uom : qty(row[key]))}</td>`
		).join("")}</tr>`).join("");
		const reviewHtml = `<div class="table-responsive"><table class="table table-bordered"><thead><tr>${headers}</tr></thead><tbody>${rows}</tbody></table></div>`;
		const note = review.unassigned_loss
			? `<p>${escape(__("Header Process Loss Qty {0} has no single finished-goods UOM.", [qty(review.unassigned_loss)]))}</p>`
			: "";
		if (review.error) {
			frappe.validated = false;
			frappe.msgprint({
				title: __("Manufacture Weight Difference"),
				indicator: "red",
				message: `${reviewHtml}${note}<p>${escape(review.error)}</p>`,
			});
			return;
		}
		await new Promise((resolve) => {
			frappe.confirm(reviewHtml + note, resolve, () => {
				frappe.validated = false;
				resolve();
			}, __("Confirm and Submit"), __("Go Back"));
		});
	},
});
