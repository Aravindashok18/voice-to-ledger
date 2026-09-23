from reportlab.pdfgen import canvas


def make_digital_invoice_pdf(path: str, vendor: str, total: float, gst_rate: float) -> None:
    """Builds a real digital-text PDF (not an image) so pdfminer.six can
    extract it without OCR, the same way an accounting-software invoice
    export would look."""
    c = canvas.Canvas(path)
    c.drawString(72, 760, f"INVOICE - {vendor}")
    c.drawString(72, 740, "GSTIN: 27AAAAA0000A1Z5")
    c.drawString(72, 700, f"CGST {gst_rate / 2:.1f}%")
    c.drawString(72, 685, f"SGST {gst_rate / 2:.1f}%")
    c.drawString(72, 660, f"Grand Total: Rs {total:,.2f}")
    c.save()
