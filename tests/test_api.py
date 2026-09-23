import io
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.transcription import TranscriptionResult
from tests.helpers import make_digital_invoice_pdf

client = TestClient(app)


def _create_entry(monkeypatch, text: str, confidence: float = 0.9):
    monkeypatch.setattr(
        "app.main.transcribe",
        lambda path: TranscriptionResult(
            text=text, confidence=confidence, low_confidence=confidence < 0.55,
            language="en", duration=3.2,
        ),
    )
    response = client.post(
        "/api/entries/transcribe",
        files={"audio": ("note.wav", io.BytesIO(b"fake-audio-bytes"), "audio/wav")},
    )
    assert response.status_code == 200
    return response.json()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_full_sentence_creates_draft_entry_with_gst_split(monkeypatch):
    entry = _create_entry(
        monkeypatch,
        "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST",
    )
    assert entry["status"] == "draft"
    assert entry["vendor"] == "Reliance Digital"
    assert entry["category"] == "Office Supplies"
    assert entry["taxable_value"] == 3500.0
    assert entry["gst_amount"] == 630.0
    assert entry["total"] == 4130.0


def test_low_confidence_transcription_is_flagged_not_auto_posted(monkeypatch):
    entry = _create_entry(monkeypatch, "paid rupees to for something", confidence=0.2)
    assert entry["status"] == "flagged"
    assert entry["flag_reason"] == "low_confidence_transcription"


def test_reconciliation_end_to_end_with_real_pdf_extraction(monkeypatch, tmp_path):
    entry = _create_entry(
        monkeypatch,
        "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST",
    )
    pdf_path = tmp_path / "invoice.pdf"
    make_digital_invoice_pdf(str(pdf_path), vendor="Reliance Digital", total=entry["total"], gst_rate=18)

    with open(pdf_path, "rb") as f:
        response = client.post(
            f"/api/entries/{entry['id']}/reconcile",
            files={"invoice": ("invoice.pdf", f, "application/pdf")},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "reconciled"
    assert body["invoice_total"] == entry["total"]


def test_reconciliation_flags_mismatched_invoice(monkeypatch, tmp_path):
    entry = _create_entry(
        monkeypatch,
        "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST",
    )
    pdf_path = tmp_path / "invoice.pdf"
    make_digital_invoice_pdf(str(pdf_path), vendor="Reliance Digital", total=entry["total"] + 500, gst_rate=18)

    with open(pdf_path, "rb") as f:
        response = client.post(
            f"/api/entries/{entry['id']}/reconcile",
            files={"invoice": ("invoice.pdf", f, "application/pdf")},
        )
    body = response.json()
    assert body["status"] == "flagged"
    assert "amount_mismatch" in body["flag_reason"]


def test_post_requires_reconciled_status(monkeypatch):
    entry = _create_entry(
        monkeypatch,
        "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST",
    )
    response = client.post(f"/api/entries/{entry['id']}/post")
    assert response.status_code == 409
