"""The create, reconcile and post steps of the project's app/main.py, without
FastAPI, speech-to-text and the database. Everything it calls in app/ is the
project's own code, unchanged."""
import json

from app.extraction import extract_entry
from app.gst import split_gst
from app.invoice_parsing import OcrDependencyError, extract_invoice_text
from app.reconciliation import parse_invoice_date, reconcile


def create_entry(note):
    x = extract_entry(note)
    e = {"amount": x.amount, "vendor": x.vendor, "category": x.category,
         "gst_rate": x.gst_rate, "gst_inclusive": x.gst_inclusive,
         "taxable_value": None, "gst_amount": None, "total": None,
         "status": "draft", "flag_reason": None, "invoice_total": None, "invoice_gst_rate": None}
    if x.amount is not None and x.gst_rate is not None:
        s = split_gst(x.amount, x.gst_rate, x.gst_inclusive)
        e.update(taxable_value=s.taxable_value, gst_amount=s.gst_amount, total=s.total)
    elif x.amount is not None:
        e["total"] = x.amount
    if x.needs_review:
        e.update(status="flagged", flag_reason="incomplete_extraction")
    return e


def check(note, pdf_path):
    """Note + invoice PDF -> the entry after reconciliation, as JSON."""
    entry = create_entry(note)
    try:
        text = extract_invoice_text(pdf_path)
    except OcrDependencyError:
        return json.dumps({"entry": entry, "error": "scan"})
    except Exception:
        return json.dumps({"entry": entry, "error": "unreadable"})
    date = parse_invoice_date(text)
    out = {"entry": entry, "text": text, "invoice_date": date.isoformat() if date else None}
    if entry["total"] is None:
        out["error"] = "no_amount"
        return json.dumps(out)
    r = reconcile(entry["total"], entry["gst_rate"], text)
    entry.update(status=r.status, flag_reason=r.reason, invoice_total=r.invoice_total,
                 invoice_gst_rate=r.invoice_gst_rate)
    return json.dumps(out)


def post(status):
    """POST /api/entries/{id}/post"""
    if status != "reconciled":
        return json.dumps({"code": 409, "detail": f"entry must be reconciled before posting (current status: {status})"})
    return json.dumps({"code": 200, "status": "posted"})
