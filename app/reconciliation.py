"""Compares a voice-entered expense against its supporting invoice and
decides whether it's safe to post: totals must agree within tolerance and
the GST rate must be a real slab. Anything else is flagged for a human
instead of being posted automatically.
"""
import re
from dataclasses import dataclass
from typing import Optional

from app.config import settings
from app.gst import VALID_GST_SLABS, is_valid_slab

_TOTAL_PATTERN = re.compile(
    r"(?:grand\s+total|total\s+amount|amount\s+payable|total)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
_GST_RATE_PATTERN = re.compile(r"(?:gst|cgst|sgst|igst)\D{0,10}?(\d{1,2}(?:\.\d+)?)\s*%", re.IGNORECASE)


@dataclass
class InvoiceFields:
    total: Optional[float]
    gst_rate: Optional[float]


@dataclass
class ReconciliationResult:
    status: str  # "reconciled" or "flagged"
    reason: Optional[str]
    invoice_total: Optional[float]
    invoice_gst_rate: Optional[float]


def parse_invoice_fields(invoice_text: str) -> InvoiceFields:
    total = None
    for m in _TOTAL_PATTERN.finditer(invoice_text):
        total = float(m.group(1).replace(",", ""))  # last match wins: "grand total" usually comes last

    rate = None
    m = _GST_RATE_PATTERN.search(invoice_text)
    if m:
        rate = float(m.group(1))

    return InvoiceFields(total=total, gst_rate=rate)


def reconcile(entry_total: float, entry_gst_rate: Optional[float], invoice_text: str) -> ReconciliationResult:
    if entry_gst_rate is not None and not is_valid_slab(entry_gst_rate):
        fields = parse_invoice_fields(invoice_text)
        return ReconciliationResult(
            status="flagged",
            reason=f"invalid_gst_slab: {entry_gst_rate}% is not one of {VALID_GST_SLABS}",
            invoice_total=fields.total,
            invoice_gst_rate=fields.gst_rate,
        )

    fields = parse_invoice_fields(invoice_text)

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
