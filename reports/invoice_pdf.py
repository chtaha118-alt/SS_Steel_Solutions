"""Create a PDF invoice with reportlab."""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from core.supabase_client import supabase
from xml.sax.saxutils import escape


def payment_totals(total, advance_due, payments, order_status=None):
    paid = round(
        sum(float(payment["amount"]) for payment in payments
            if payment["status"] == "confirmed"),
        2,
    )
    refunded = round(
        sum(float(payment["amount"]) for payment in payments
            if payment["status"] == "refunded"),
        2,
    )
    closed = order_status in ("cancelled", "rejected")
    remaining = 0 if closed else round(max(float(total) - paid, 0), 2)
    advance_paid = round(
        sum(float(payment["amount"]) for payment in payments
            if payment["status"] == "confirmed"
            and payment["payment_stage"] == "advance"),
        2,
    )
    balance_paid = round(
        sum(float(payment["amount"]) for payment in payments
            if payment["status"] == "confirmed"
            and payment["payment_stage"] == "balance"),
        2,
    )
    if closed:
        status = "REFUNDED" if refunded > 0 else "CANCELLED"
    elif remaining < 0.01:
        status = "PAID IN FULL"
    elif paid < 0.01:
        status = "UNPAID"
    elif (float(advance_due or 0) > 0
          and advance_paid >= float(advance_due) - 0.01
          and balance_paid <= 0.01):
        status = "ADVANCE-PAID"
    else:
        status = "PARTIALLY PAID"
    return paid, remaining, status, refunded


def _text(value, fallback="-"):
    """Escape user-entered text so reportlab never reads it as markup."""
    return escape(str(value or fallback)).replace("\n", "<br/>")


def build_invoice_pdf(invoice, path):
    """invoice: dict from core.invoices.get_invoice(). Saves the PDF at path."""
    styles = getSampleStyleSheet()
    customer = invoice.get("customers") or {}
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm)
    story = [
        Paragraph("<b>STEEL SOLUTIONS</b>", styles["Title"]),
        Paragraph(f"Invoice # {invoice['id']} &nbsp;&nbsp; Date: "
                  f"{str(invoice.get('created_at', ''))[:10]}", styles["Normal"]),
        Spacer(1, 6),
        Paragraph(
            f"Dear {_text(customer.get('name'), 'Valued Customer')},",
            styles["Normal"],
        ),
        Spacer(1, 6),
        Paragraph(
            f"<b>Customer:</b> {_text(customer.get('name'))}",
            styles["Normal"],
        ),
        Paragraph(f"<b>Phone:</b> {_text(customer.get('phone'))}", styles["Normal"]),
        Paragraph(f"<b>Address:</b> {_text(customer.get('address'))}", styles["Normal"]),
        Spacer(1, 12),
    ]

    data = [["#", "Item", "Pieces", "Weight (kg)", "Rate", "Amount (PKR)"]]
    subtotal = 0.0
    for n, item in enumerate(invoice.get("invoice_items") or [], start=1):
        product = item.get("products") or {}
        label = product.get("name", "")
        if product.get("size_label"):
            label += f" ({product['size_label']})"
        amount = float(item["amount"])
        subtotal += amount
        data.append([n, label, item.get("pieces") or "-",
                     f"{float(item['weight_kg']):,.3f}",
                     f"{float(item['rate']):,.2f}", f"{amount:,.2f}"])

    total = float(invoice["total"])
    data += [
        ["", "", "", "", "Subtotal", f"{subtotal:,.2f}"],
        ["", "", "", "", "Total", f"{total:,.2f}"],
    ]
    table = Table(data, colWidths=[10 * mm, 62 * mm, 18 * mm, 28 * mm, 24 * mm, 32 * mm],
                  repeatRows=1)
    last = len(data) - 1
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b3a4a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (4, last), (-1, last), "Helvetica-Bold"),
        ("LINEABOVE", (4, last - 1), (-1, last - 1), 0.6, colors.black),
    ]))
    story.append(table)
    payments = (supabase.table("payments").select("amount,status,payment_stage")
                .eq("invoice_id", invoice["id"]).execute().data or [])
    order_status = None
    if invoice.get("order_id") is not None:
        order_rows = (
            supabase.table("orders").select("status")
            .eq("id", invoice["order_id"]).limit(1).execute().data or []
        )
        order_status = order_rows[0]["status"] if order_rows else None
    paid, remaining, state, refunded = payment_totals(
        total, invoice.get("advance_due"), payments, order_status
    )
    story += [Spacer(1, 10), Paragraph(
        f"<b>Paid:</b> PKR {paid:,.2f}<br/>"
        f"<b>Refunded:</b> PKR {refunded:,.2f}<br/>"
        f"<b>Remaining:</b> PKR {remaining:,.2f}<br/>"
        f"<b>Status:</b> {state}", styles["Normal"])]
    story += [Spacer(1, 18), Paragraph(
        "Thank you for choosing Steel Solutions. We appreciate your business.",
        styles["Italic"],
    )]
    doc.build(story)
