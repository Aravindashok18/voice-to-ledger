"""Compares a voice-entered expense against its supporting invoice and
decides whether it's safe to post: totals must agree within tolerance and
the GST rate must be a slab that applied on the invoice date. Anything else
is flagged for a human instead of being posted automatically.
"""
import datetime
import re
from dataclasses import dataclass
from typing import Optional

from app.config import settings
from app.gst import is_valid_slab, slabs_on

_TOTAL_PATTERN = re.compile(
    r"(?:grand\s+total|total\s+amount|amount\s+payable|total)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
_GST_RATE_PATTERN = re.compile(r"(?:gst|cgst|sgst|igst)\D{0,10}?(\d{1,2}(?:\.\d+)?)\s*%", re.IGNORECASE)
# Only a labelled date counts ("Date: 12-08-2026", "Invoice Date 5 Jun 2025"), so an
# invoice number or phone number is never mistaken for one. "Due date" is skipped.
_DATE_PATTERN = re.compile(
    r"(?<!due )(?<!delivery )\bdated?\s*[:\-]?\s*(\d{1,2}[-/. ](?:\d{1,2}|[a-z]{3,9})[-/., ]+\d{4}|\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)
_DATE_FORMATS = ("%d-%m-%Y", "%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d")


@dataclass
class InvoiceFields:
    total: Optional[float]
    gst_rate: Optional[float]
    date: Optional[datetime.date] = None


@dataclass
class ReconciliationResult:
    status: str  # "reconciled" or "flagged"
    reason: Optional[str]
    invoice_total: Optional[float]
    invoice_gst_rate: Optional[float]


def parse_invoice_date(invoice_text: str) -> Optional[datetime.date]:
    """Day-first, as Indian invoices print it. None if there's no readable date."""
    m = _DATE_PATTERN.search(invoice_text)
    if not m:
        return None
    raw = re.sub(r"[-/., ]+", "-", m.group(1))
    for fmt in _DATE_FORMATS:
        try:
            return datetime.datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def parse_invoice_fields(invoice_text: str) -> InvoiceFields:
    total = None
    for m in _TOTAL_PATTERN.finditer(invoice_text):
        total = float(m.group(1).replace(",", ""))  # last match wins: "grand total" usually comes last

    rate = None
    m = _GST_RATE_PATTERN.search(invoice_text)
    if m:
        rate = float(m.group(1))

    return InvoiceFields(total=total, gst_rate=rate, date=parse_invoice_date(invoice_text))


def reconcile(entry_total: float, entry_gst_rate: Optional[float], invoice_text: str) -> ReconciliationResult:
    fields = parse_invoice_fields(invoice_text)

    if entry_gst_rate is not None and not is_valid_slab(entry_gst_rate, fields.date):
        return ReconciliationResult(
            status="flagged",
            reason=f"invalid_gst_slab: {entry_gst_rate}% is not one of {slabs_on(fields.date)}",
            invoice_total=fields.total,
            invoice_gst_rate=fields.gst_rate,
        )

    if fields.total is None:
        return ReconciliationResult(
            status="flagged",
            reason="invoice_total_not_found",
            invoice_total=None,
            invoice_gst_rate=fields.gst_rate,
        )

    if abs(entry_total - fields.total) > settings.reconciliation_tolerance_rupees:
        return ReconciliationResult(
            status="flagged",
            reason=f"amount_mismatch: entry={entry_total} invoice={fields.total}",
            invoice_total=fields.total,
            invoice_gst_rate=fields.gst_rate,
        )

    return ReconciliationResult(
        status="reconciled",
        reason=None,
        invoice_total=fields.total,
        invoice_gst_rate=fields.gst_rate,
    )
