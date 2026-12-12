import re

import frappe
from frappe import _
from frappe.utils import get_link_to_form


def strip_email_spaces(doc, method=None):
	"""Runs before ERPNext's own validation:
	1. removes leading/trailing whitespace from the Lead's email, so
	   " a@b.com" can't bypass the unique-email check;
	2. rejects a duplicate email with a clear message (also matching older
	   leads that were saved with stray spaces/tabs around their email)."""
	if not doc.email_id:
		return

	doc.email_id = doc.email_id.strip()
	if not doc.email_id:
		return

	if frappe.db.get_single_value("CRM Settings", "allow_lead_duplication_based_on_emails"):
		return

	existing = frappe.db.sql(
		"""
		select name, lead_name, lead_owner
		from `tabLead`
		where trim(both ' \t\r\n' from email_id) = %(email)s
			and name != %(name)s
		limit 1
		""",
		{"email": doc.email_id, "name": doc.name or ""},
		as_dict=True,
	)
	if existing:
		lead = existing[0]
		owner = f" (Lead Owner: {lead.lead_owner})" if lead.lead_owner else ""
		frappe.throw(
			_("A Lead with the email <b>{0}</b> already exists: {1}{2}.<br>Please open that Lead instead of creating a new one.").format(
				doc.email_id,
				frappe.bold(get_link_to_form("Lead", lead.name, lead.lead_name or lead.name)),
				owner,
			),
			frappe.ValidationError,
			title=_("Duplicate Lead"),
		)


def validate_mobile_no(doc, method=None):
	"""Normalise and validate Lead.mobile_no.

	- Stored as "+<country code>-<number>", e.g. "+91-9876543210".
	- Indian numbers (+91, or no code when the Lead's country is India/empty)
	  must have exactly 10 digits; a leading 0 or 91 typed without "+" is dropped.
	- Any other country: the number must be typed with its "+<country code>".
	- Must be unique across Leads (older leads stored in other formats are
	  matched too).
	Only checked for new Leads or when the mobile number is changed, so old
	Leads with legacy numbers can still be edited."""
	raw = (doc.mobile_no or "").strip()
	if not raw:
		return

	if not doc.is_new():
		old = frappe.db.get_value("Lead", doc.name, "mobile_no")
		if (old or "").strip() == raw:
			return

	has_plus = raw.startswith("+")
	digits = re.sub(r"\D", "", raw)
	if raw.startswith("00") and not has_plus:
		digits, has_plus = digits[2:], True

	country = (doc.country or "").strip()
	is_india_country = country in ("", "India")

	if has_plus:
		if digits.startswith("91"):
			cc, number = "91", digits[2:]
		else:
			if not 8 <= len(digits) <= 15:
				frappe.throw(
					_("Mobile No <b>{0}</b> is not valid. Use the format +<country code>-<number>.").format(raw),
					title=_("Invalid Mobile No"),
				)
			cc, number = None, digits
	else:
		if not is_india_country:
			frappe.throw(
				_("Please type the country code with the Mobile No for {0}, e.g. +971-501234567.").format(country),
				title=_("Country Code Required"),
			)
		cc, number = "91", digits
		if len(number) == 12 and number.startswith("91"):
			number = number[2:]
		elif len(number) == 11 and number.startswith("0"):
			number = number[1:]

	if cc == "91":
		if len(number) != 10:
			frappe.throw(
				_("An Indian Mobile No must have exactly 10 digits. You entered {0} digits (<b>{1}</b>).").format(len(number), raw),
				title=_("Invalid Mobile No"),
			)
		if number[0] not in "6789":
			frappe.throw(
				_("An Indian Mobile No must start with 6, 7, 8 or 9 (<b>{0}</b>).").format(raw),
				title=_("Invalid Mobile No"),
			)
		doc.mobile_no = f"+91-{number}"
		candidates = [number, "91" + number, "0" + number, "0091" + number, "910" + number]
	else:
		doc.mobile_no = f"+{number}"
		candidates = [number]

	existing = frappe.db.sql(
		"""
		select name, lead_name, lead_owner
		from `tabLead`
		where regexp_replace(ifnull(mobile_no, ''), '[^0-9]', '') in %(c)s
			and name != %(name)s
		limit 1
		""",
		{"c": tuple(candidates), "name": doc.name or ""},
		as_dict=True,
	)
	if existing:
		lead = existing[0]
		owner = f" (Lead Owner: {lead.lead_owner})" if lead.lead_owner else ""
		frappe.throw(
			_("A Lead with the Mobile No <b>{0}</b> already exists: {1}{2}.<br>Please open that Lead instead of creating a new one.").format(
				doc.mobile_no,
				frappe.bold(get_link_to_form("Lead", lead.name, lead.lead_name or lead.name)),
				owner,
			),
			frappe.ValidationError,
			title=_("Duplicate Lead"),
		)
