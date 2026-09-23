from app.reconciliation import reconcile


def test_reconcile_matches_within_tolerance():
    invoice_text = "INVOICE\nCGST 9.0%\nSGST 9.0%\nGrand Total: Rs 3,500.00"
    result = reconcile(entry_total=3500.0, entry_gst_rate=18, invoice_text=invoice_text)
    assert result.status == "reconciled"
    assert result.invoice_total == 3500.0


def test_reconcile_flags_amount_mismatch():
    invoice_text = "INVOICE\nGrand Total: Rs 4,200.00"
    result = reconcile(entry_total=3500.0, entry_gst_rate=18, invoice_text=invoice_text)
    assert result.status == "flagged"
    assert "amount_mismatch" in result.reason


def test_reconcile_flags_invalid_gst_slab_without_reading_invoice_total():
    invoice_text = "INVOICE\nGrand Total: Rs 3,500.00"
    result = reconcile(entry_total=3500.0, entry_gst_rate=15, invoice_text=invoice_text)
    assert result.status == "flagged"
    assert "invalid_gst_slab" in result.reason
