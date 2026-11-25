import frappe

FALLBACK_SENDER = "sales@enertechups.com"


def send_quotation_email(quotation):
    doc = frappe.get_doc("Quotation", quotation)
    try:
        _send(doc)
    except Exception:
        frappe.log_error(title=f"Quotation email failed: {doc.name}"[:140],
                         message=frappe.get_traceback())
        doc.add_comment("Info", "Quotation email could NOT be sent. See Error Log.")


def _send(doc):
    # ---- client email ----
    client_email = doc.email_id
    if not client_email and doc.party_name:
        client_email = frappe.db.get_value("Lead", doc.party_name, "email_id")
    if not client_email and doc.party_name:
        client_email = frappe.db.get_value("Opportunity", {"party_name": doc.party_name}, "contact_email")
    if not client_email:
        doc.add_comment("Info", "Quotation email not sent: no client email found.")
        return

    # ---- sender ----
    owner = frappe.get_doc("User", doc.owner)
    owner_email = owner.email or ""
    if owner_email == "admin@example.com":
        owner_email = ""

    sender_email = None
    if owner_email and doc.owner != "Administrator" and frappe.db.get_value(
        "Email Account", {"email_id": owner_email, "enable_outgoing": 1}, "name"
    ):
        sender_email = owner_email
    if not sender_email:
        if not frappe.db.get_value("Email Account", {"email_id": FALLBACK_SENDER, "enable_outgoing": 1}, "name"):
            raise Exception("No outgoing Email Account configured for " + FALLBACK_SENDER)
        sender_email = FALLBACK_SENDER

    owner_name = owner.full_name or doc.owner
    owner_mobile = owner.mobile_no or ""
    owner_designation = frappe.db.get_value("Employee", {"user_id": doc.owner}, "designation") or ""

    cc_emails = ["sales@enertechups.com", "marketing@enertechups.com"]
    if sender_email == FALLBACK_SENDER and owner_email and owner_email not in cc_emails:
        cc_emails.append(owner_email)
    reply_to_email = owner_email or sender_email

    subject = f"Quotation from {doc.company} - {doc.name}"

    # ---- message ----
    if doc.custom_email_type == "Custom":
        if not doc.custom_email_body:
            raise Exception("Custom Email Body is empty")
        body = doc.custom_email_body
        if "<p" in body or "<br" in body or "<div" in body:
            message = body
        else:
            body = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            body = body.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
            message = "<div style='font-family:Arial, sans-serif; font-size:14px;'>" + body + "</div>"
    else:
        message = f"""
        <p>Dear Sir/Madam,</p>
        <p>Greetings from EnerTech UPS!</p>
        <p>Thank you for sharing your requirements and for your interest in our products.</p>
        <p>We are pleased to introduce ourselves as a leading manufacturer of:</p>
        <p>
        👉 Solar Hybrid Inverter – 5kVA to 300kVA<br>
        👉 HF Solar Hybrid Inverter – 3kW to 125kW<br>
        👉 Ongrid Solar Inverter – 2kW to 6kW<br>
        👉 BESS Solutions – 3kVA to MWh<br>
        👉 Online UPS – 5kVA to 600kVA<br>
        👉 Industrial Bidirectional Inverter – 5kVA to 300kVA<br>
        👉 Industrial Battery Charger – 48V/110V/220V up to 1000A<br>
        👉 Static Frequency Converter – 1kVA to 300kVA | 50/60/400 Hz<br>
        👉 Servo Voltage Stabilizer – 30kVA to 1000kVA
        </p>
        <p>With reference to your requirement, please find attached our offer, including:</p>
        <p>1. Quotation Offer<br>2. Product Catalogue</p>
        <p>Products are certified by BIS, TUV, UL, and NISE labs approved under NABL policy.</p>
        <p>With over 35+ years of manufacturing experience and expert knowledge of energy conversion.</p>
        <p>Thank you for your time and consideration. We look forward to your valuable response and assure you of our best services at all times.
        Kindly feel free to reach out for any further clarification or technical discussion.</p>
        <br>
        <p>Warm Regards,<br><b>M/S EnerTech UPS Pvt. Ltd.</b><br><br>
        {owner_name}<br>{owner_designation}<br>{owner_mobile}<br>{owner_email}</p>
        """

    # ---- attachments ----
    attachments = [{
        "fname": doc.name + ".pdf",
        "fcontent": frappe.get_print(doc.doctype, doc.name, print_format="Enertech Quotation", as_pdf=True),
    }]
    for f in frappe.get_all("File",
                            filters={"attached_to_doctype": doc.doctype, "attached_to_name": doc.name},
                            fields=["name", "file_name"]):
        try:
            attachments.append({"fname": f.file_name,
                                "fcontent": frappe.get_doc("File", f.name).get_content()})
        except Exception:
            frappe.log_error(title=("Attachment fetch failed: " + str(f.file_name))[:140],
                             message=frappe.get_traceback())

    # ---- send (we're already in a worker, so send immediately) ----
    frappe.sendmail(
        recipients=[client_email],
        cc=cc_emails,
        sender=sender_email,
        reply_to=reply_to_email,
        subject=subject,
        expose_recipients="header",
        message=message,
        attachments=attachments,
        reference_doctype=doc.doctype,
        reference_name=doc.name,
        now=True,
        send_priority=0,
    )
    doc.add_comment("Info", f"Quotation email sent to {client_email} from {sender_email}")