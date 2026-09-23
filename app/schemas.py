import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class LedgerEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime.datetime

    raw_transcript: str
    transcription_confidence: float

    amount: Optional[float] = None
    vendor: Optional[str] = None
    category: Optional[str] = None

    gst_rate: Optional[float] = None
    gst_inclusive: Optional[bool] = None
    taxable_value: Optional[float] = None
    gst_amount: Optional[float] = None
    total: Optional[float] = None

    status: str
    flag_reason: Optional[str] = None

    invoice_total: Optional[float] = None
    invoice_gst_rate: Optional[float] = None
