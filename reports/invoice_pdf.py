"""Create a PDF invoice with reportlab."""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from core.supabase_client import supabase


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
        Paragraph(f"<b>Customer:</b> {customer.get('name', '')}", styles["Normal"]),
        Paragraph(f"<b>Phone:</b> {customer.get('phone') or '-'}", styles["Normal"]),
        Paragraph(f"<b>Address:</b> {customer.get('address') or '-'}", styles["Normal"]),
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

    discount = float(invoice.get("discount") or 0)
    total = float(invoice["total"])
    data += [
        ["", "", "", "", "Subtotal", f"{subtotal:,.2f}"],
        ["", "", "", "", "Discount", f"{discount:,.2f}"],
        ["", "", "", "", "Total", f"{total:,.2f}"],
    ]
    table = Table(data, colWidths=[10 * mm, 62 * mm, 18 * mm, 28 * mm, 24 * mm, 32 * mm],
                  repeatRows=1)
    last = len(data) - 1
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b3a4a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, last - 3), 0.4, colors.grey),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (4, last), (-1, last), "Helvetica-Bold"),
        ("LINEABOVE", (4, last - 2), (-1, last - 2), 0.6, colors.black),
    ]))
    story.append(table)
    payments = (supabase.table("payments").select("amount,status")
                .eq("invoice_id", invoice["id"]).execute().data or [])
    if payments:
        paid = sum(float(x["amount"]) for x in payments if x["status"] == "confirmed")
        left = max(total - paid, 0)
        state = "PAID IN FULL" if left < 0.01 else "PARTIALLY PAID" if paid else "UNPAID"
        story += [Spacer(1, 10), Paragraph(
            f"<b>Paid:</b> PKR {paid:,.2f}<br/><b>Remaining:</b> PKR {left:,.2f}<br/>"
            f"<b>Status:</b> {state}", styles["Normal"])]
    story += [Spacer(1, 18), Paragraph("Thank you for your business.", styles["Italic"])]
    doc.build(story)
