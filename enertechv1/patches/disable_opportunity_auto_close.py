import frappe


def execute():
    """Stop ERPNext's daily auto_close_opportunity job (closes 'Replied' opportunities after 15 days)."""
    name = frappe.db.get_value(
        "Scheduled Job Type",
        {"method": "erpnext.crm.doctype.opportunity.opportunity.auto_close_opportunity"},
    )
    if name:
        frappe.db.set_value("Scheduled Job Type", name, "stopped", 1)
