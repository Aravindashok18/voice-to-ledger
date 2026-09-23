import datetime

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime

from app.db import Base


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    raw_transcript = Column(String, nullable=False)
    transcription_confidence = Column(Float, nullable=False)

    amount = Column(Float, nullable=True)
    vendor = Column(String, nullable=True)
    category = Column(String, nullable=True)

    gst_rate = Column(Float, nullable=True)
    gst_inclusive = Column(Boolean, nullable=True)
    taxable_value = Column(Float, nullable=True)
    gst_amount = Column(Float, nullable=True)
    total = Column(Float, nullable=True)

    status = Column(String, nullable=False, default="draft")  # draft | reconciled | flagged | posted
    flag_reason = Column(String, nullable=True)

    invoice_total = Column(Float, nullable=True)
    invoice_gst_rate = Column(Float, nullable=True)
