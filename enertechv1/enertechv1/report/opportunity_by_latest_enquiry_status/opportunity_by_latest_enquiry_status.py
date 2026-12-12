import frappe

STATUSES = ["Hot", "Cold", "Warm", "Lost", "Converted"]


def execute(filters=None):
	filters = filters or {}
	return get_columns(), get_data(filters)


def get_columns():
	cols = [
		{"label": "Sales Person", "fieldname": "sales_person", "fieldtype": "Data", "width": 220},
	]
	for s in STATUSES:
		cols.append({"label": s, "fieldname": s.lower(), "fieldtype": "Int", "width": 90})
	cols.append({"label": "Quotation Value", "fieldname": "quotation_value", "fieldtype": "Currency", "width": 170})
	return cols


def get_data(filters):
	conditions = ["IFNULL(opp.custom_latest_inquiry_status, '') IN %(statuses)s"]
	values = {"statuses": tuple(STATUSES)}

	if filters.get("from_date"):
		conditions.append("opp.transaction_date >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conditions.append("opp.transaction_date <= %(to_date)s")
		values["to_date"] = filters["to_date"]
	if filters.get("sales_person"):
		conditions.append("opp.opportunity_owner = %(sales_person)s")
		values["sales_person"] = filters["sales_person"]

	status_columns = ",\n".join(
		f"COUNT(DISTINCT CASE WHEN opp.custom_latest_inquiry_status = '{s}' THEN opp.name END) AS `{s.lower()}`"
		for s in STATUSES
	)

	# Quotation value per opportunity (cancelled quotations excluded), using the
	# same amount the other funnel reports show: total including GST.
	return frappe.db.sql(
		f"""
		SELECT
			COALESCE(NULLIF(u.full_name, ''), opp.opportunity_owner, 'Not Assigned') AS sales_person,
			{status_columns},
			IFNULL(SUM(qv.value), 0) AS quotation_value
		FROM `tabOpportunity` opp
		LEFT JOIN (
			SELECT
				COALESCE(NULLIF(q.opportunity, ''), q.custom_opportunity_reference) AS opportunity,
				SUM(COALESCE(NULLIF(q.custom_total_with_gst, 0), q.grand_total, 0)) AS value
			FROM `tabQuotation` q
			WHERE q.docstatus != 2
			GROUP BY 1
		) qv ON qv.opportunity = opp.name
		LEFT JOIN `tabUser` u ON u.name = opp.opportunity_owner
		WHERE {" AND ".join(conditions)}
		GROUP BY opp.opportunity_owner, u.full_name
		ORDER BY quotation_value DESC, sales_person ASC
		""",
		values,
		as_dict=True,
	)
