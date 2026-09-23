import logging
import os
import tempfile
from typing import List, Optional

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db import Base, engine, get_db
from app.extraction import extract_entry
from app.gst import split_gst
from app.invoice_parsing import extract_invoice_text, OcrDependencyError
from app.logging_middleware import RequestLoggingMiddleware
from app.models import LedgerEntry
from app.reconciliation import reconcile
from app.schemas import LedgerEntryOut
from app.transcription import transcribe

logging.basicConfig(level=settings.log_level)

os.makedirs(os.path.dirname(settings.database_url.replace("sqlite:///", "")) or ".", exist_ok=True)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Voice-to-Ledger", version="1.0.0")
app.add_middleware(RequestLoggingMiddleware)


def _spooled_copy(upload: UploadFile, suffix: str) -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(upload.file.read())
    return path


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/entries/transcribe", response_model=LedgerEntryOut)
def create_entry_from_audio(audio: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = os.path.splitext(audio.filename or "")[1] or ".wav"
    path = _spooled_copy(audio, suffix)
    try:
        result = transcribe(path)
    finally:
        os.remove(path)

    extracted = extract_entry(result.text)

    entry = LedgerEntry(
        raw_transcript=result.text,
        transcription_confidence=result.confidence,
        amount=extracted.amount,
        vendor=extracted.vendor,
        category=extracted.category,
        gst_rate=extracted.gst_rate,
        gst_inclusive=extracted.gst_inclusive,
    )

    if extracted.amount is not None and extracted.gst_rate is not None:
        split = split_gst(extracted.amount, extracted.gst_rate, extracted.gst_inclusive)
        entry.taxable_value = split.taxable_value
        entry.gst_amount = split.gst_amount
        entry.total = split.total
    elif extracted.amount is not None:
        entry.total = extracted.amount

    if result.low_confidence:
        entry.status = "flagged"
        entry.flag_reason = "low_confidence_transcription"
    elif extracted.needs_review:
        entry.status = "flagged"
        entry.flag_reason = "incomplete_extraction"
    else:
        entry.status = "draft"

    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@app.post("/api/entries/{entry_id}/reconcile", response_model=LedgerEntryOut)
def reconcile_entry(entry_id: int, invoice: UploadFile = File(...), db: Session = Depends(get_db)):
    entry = db.get(LedgerEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="entry not found")
    if entry.total is None:
        raise HTTPException(status_code=409, detail="entry has no total to reconcile against")

    suffix = os.path.splitext(invoice.filename or "")[1] or ".pdf"
    path = _spooled_copy(invoice, suffix)
    try:
        invoice_text = extract_invoice_text(path)
    except OcrDependencyError as exc:
        raise HTTPException(status_code=503, detail=f"OCR unavailable: {exc}") from exc
    finally:
        os.remove(path)

    result = reconcile(entry.total, entry.gst_rate, invoice_text)
    entry.status = result.status
    entry.flag_reason = result.reason
    entry.invoice_total = result.invoice_total
    entry.invoice_gst_rate = result.invoice_gst_rate

    db.commit()
    db.refresh(entry)
    return entry


@app.post("/api/entries/{entry_id}/post", response_model=LedgerEntryOut)
def post_entry(entry_id: int, db: Session = Depends(get_db)):
    entry = db.get(LedgerEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="entry not found")
    if entry.status != "reconciled":
        raise HTTPException(
            status_code=409,
            detail=f"entry must be reconciled before posting (current status: {entry.status})",
        )
    entry.status = "posted"
    db.commit()
    db.refresh(entry)
    return entry


@app.get("/api/entries", response_model=List[LedgerEntryOut])
def list_entries(status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(LedgerEntry)
    if status:
        query = query.filter(LedgerEntry.status == status)
    return query.order_by(LedgerEntry.id.desc()).all()


@app.get("/api/entries/{entry_id}", response_model=LedgerEntryOut)
def get_entry(entry_id: int, db: Session = Depends(get_db)):
    entry = db.get(LedgerEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="entry not found")
    return entry
