"""Build a customer quotation PDF."""
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_quotation_pdf(query, quotation, customer_name, path):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
    )
    request_text = escape(str(query.get("request_text") or "")).replace("\n", "<br/>")
    story = [
        Paragraph("<b>STEEL SOLUTIONS</b>", styles["Title"]),
        Paragraph(
            f"Quotation # {quotation['id']} &nbsp;&nbsp; Date: "
            f"{str(quotation.get('created_at') or '')[:10]}",
            styles["Normal"],
        ),
        Spacer(1, 8),
        Paragraph(f"<b>Customer:</b> {escape(str(customer_name or 'Customer'))}", styles["Normal"]),
        Paragraph(f"<b>Project request:</b><br/>{request_text}", styles["BodyText"]),
        Spacer(1, 12),
    ]

    data = [["Material", "Quantity", "Rate (PKR/unit)", "Amount (PKR)"]]
    for item in quotation.get("items") or []:
        data.append([
            Paragraph(escape(str(item["material_name"])), styles["BodyText"]),
            f"{float(item['quantity']):,.3f} {escape(str(item['unit']))}",
            f"{float(item['rate']):,.2f}",
            f"{float(item['amount']):,.2f}",
        ])
    data.append(["", "", "Quotation total", f"{float(quotation['total']):,.2f}"])
    table = Table(data, colWidths=[70 * mm, 34 * mm, 35 * mm, 35 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b3a4a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (2, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (2, -1), (-1, -1), 0.6, colors.black),
    ]))
    story.extend([table, Spacer(1, 12)])
    notes = str(quotation.get("notes") or "").strip()
    if notes:
        safe_notes = escape(notes).replace("\n", "<br/>")
        story.append(Paragraph(f"<b>Notes:</b><br/>{safe_notes}", styles["BodyText"]))
    story.append(Spacer(1, 18))
    story.append(Paragraph(
        "Thank you for considering Steel Solutions. Please contact us with any questions "
        "about this quotation.",
        styles["Italic"],
    ))
    doc.build(story)
