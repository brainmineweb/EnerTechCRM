import frappe

def validate(doc, method=None):
    if doc.status == "Converted":
        doc.custom_latest_inquiry_status = "Converted"

    if doc.status == "Lost":
        doc.custom_latest_inquiry_status = "Lost"

def sync_from_quotation(doc, method=None):
    if not doc.get("opportunity"):
        return
    status = frappe.db.get_value("Opportunity", doc.opportunity, "status")
    if status in ("Lost", "Converted"):
        frappe.db.set_value("Opportunity", doc.opportunity,
            "custom_latest_inquiry_status", status, update_modified=False)