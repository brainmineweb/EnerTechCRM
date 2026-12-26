import frappe


def lead_query(user=None):
    user = user or frappe.session.user

    # System Manager and Sales Manager see every Lead
    if {"System Manager", "Sales Manager"} & set(frappe.get_roles(user)):
        return ""

    user = frappe.db.escape(user)

    return f"""
        (
            `tabLead`.`lead_owner` = {user}

            OR

            EXISTS (
                SELECT 1
                FROM `tabToDo` lead_todo
                WHERE
                    lead_todo.reference_type = 'Lead'
                    AND lead_todo.reference_name = `tabLead`.name
                    AND lead_todo.allocated_to = {user}
                    AND lead_todo.status != 'Cancelled'
            )

            OR

            EXISTS (
                SELECT 1
                FROM `tabOpportunity` opp
                INNER JOIN `tabToDo` todo
                    ON todo.reference_type = 'Opportunity'
                    AND todo.reference_name = opp.name
                WHERE
                    opp.opportunity_from = 'Lead'
                    AND opp.party_name = `tabLead`.name
                    AND todo.allocated_to = {user}
                    AND todo.status != 'Cancelled'
            )
        )
    """

# Roles that may see every Dish. Anyone else holding the "Sales Person" role
# only sees Dishes whose Sales Order belongs to them.
DISH_FULL_ACCESS_ROLES = {
    "System Manager", "Sales Manager", "Owner",
    "Stock Manager", "Stock User", "Purchase Manager", "Purchase User",
}


def _dish_is_restricted(user):
    if user == "Administrator":
        return False
    roles = set(frappe.get_roles(user))
    return "Sales Person" in roles and not (DISH_FULL_ACCESS_ROLES & roles)


def dish_query(user=None):
    user = user or frappe.session.user
    if not _dish_is_restricted(user):
        return ""

    u = frappe.db.escape(user)
    return f"""
        (
            `tabDish`.`owner` = {u}
            OR EXISTS (
                SELECT 1 FROM `tabSales Order` so
                WHERE so.name = `tabDish`.`sales_order`
                  AND (
                      so.custom_sales_person = {u}
                      OR (IFNULL(so.custom_sales_person, '') = '' AND so.owner = {u})
                  )
            )
        )
    """


def dish_has_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    if not _dish_is_restricted(user):
        return True
    if doc.owner == user:
        return True
    if not doc.sales_order:
        return False
    sales_person, so_owner = frappe.db.get_value(
        "Sales Order", doc.sales_order, ["custom_sales_person", "owner"]
    ) or (None, None)
    return user == (sales_person or so_owner)
