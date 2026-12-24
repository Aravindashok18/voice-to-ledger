import datetime

import pytest

from app.reconciliation import parse_invoice_date, reconcile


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


def test_old_rate_is_accepted_on_an_old_invoice_and_flagged_on_a_new_one():
    text = "INVOICE\nInvoice Date: {}\nGST 12%\nGrand Total: Rs 1,120.00"
    old = reconcile(entry_total=1120.0, entry_gst_rate=12, invoice_text=text.format("05-06-2025"))
    new = reconcile(entry_total=1120.0, entry_gst_rate=12, invoice_text=text.format("05-06-2026"))
    assert old.status == "reconciled"
    assert new.status == "flagged"
    assert "invalid_gst_slab" in new.reason


@pytest.mark.parametrize("text, expected", [
    ("Date: 12-08-2026", datetime.date(2026, 8, 12)),
    ("Invoice Date 5 Jun 2025", datetime.date(2025, 6, 5)),
    ("Dated: 21/09/2025", datetime.date(2025, 9, 21)),
    ("Date: 2026-03-31", datetime.date(2026, 3, 31)),
    ("Due date: 30-09-2026\nInvoice Date: 01-09-2026", datetime.date(2026, 9, 1)),
    ("Invoice No: 12-08-2026-44", None),
    ("Date: 45-13-2026", None),
])
def test_invoice_date_parsing(text, expected):
    assert parse_invoice_date(text) == expected
