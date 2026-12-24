"""Turns a raw transcript string into structured expense-entry fields:
amount, vendor, category, and GST rate/inclusivity.

Category matching is a flat, case-insensitive substring rule table in the
same spirit as a bank-statement categorizer: cheap, auditable, and explicit
about what it doesn't know. A transcript that matches no category rule is
left uncategorized and flagged `needs_review` rather than guessed at.
"""
import re
from dataclasses import dataclass
from typing import Optional

from app.amount_parser import extract_amount

_VENDOR_STOP_WORDS = r"(?:for|towards|regarding|on|including|incl|with|plus)"
# Whisper output is frequently all-lowercase (proper-noun capitalization
# isn't reliable), so this doesn't require a capital letter — it's
# normalized to title case afterwards instead.
_VENDOR_PATTERN = re.compile(
    rf"\b(?:to|from)\s+([a-zA-Z][a-zA-Z0-9&.'\- ]{{1,60}}?)(?=\s+{_VENDOR_STOP_WORDS}\b|[,.]|$)",
    re.IGNORECASE,
)

_GST_RATE_PATTERN = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*(?:%|percent)\s*(?:gst)?", re.IGNORECASE)
_GST_KEYWORD_RATE_PATTERN = re.compile(r"gst\s*(?:at|@|of)?\s*(\d{1,2}(?:\.\d+)?)\s*(?:%|percent)?", re.IGNORECASE)
_INCLUSIVE_HINTS = ("including gst", "gst inclusive", "inclusive of gst", "incl. gst", "incl gst")
_EXCLUSIVE_HINTS = ("plus gst", "excluding gst", "gst exclusive", "exclusive of gst", "+ gst", "extra")

CATEGORY_RULES = {
    "Office Supplies": ["office supplies", "stationery", "printer ink", "paper", "office equipment"],
    "Travel": ["taxi", "cab", "uber", "ola", "flight", "airfare", "fuel", "diesel", "petrol", "toll", "parking"],
    "Meals & Entertainment": ["lunch", "dinner", "breakfast", "coffee", "client meeting", "restaurant", "catering"],
    "Utilities": ["electricity", "water bill", "internet bill", "broadband", "phone bill", "gas bill"],
    "Rent": ["office rent", "rent for", "monthly rent", "warehouse rent"],
    "Software & Subscriptions": ["software", "subscription", "saas", "license", "cloud hosting", "server hosting"],
    "Professional Fees": ["consulting fee", "consultant fee", "legal fee", "audit fee", "professional fee", "ca fee"],
    "Marketing & Advertising": ["advertisement", "advertising", "marketing", "ad spend", "promotion", "campaign"],
    "Repairs & Maintenance": ["repair", "maintenance", "servicing", "amc"],
    "Logistics & Freight": ["freight", "shipping", "courier", "logistics", "delivery charge"],
    "Raw Materials": ["raw material", "raw materials", "inventory purchase", "stock purchase", "spare parts"],
    "Salaries & Wages": ["salary", "salaries", "wages", "payroll"],
    "Bank Charges": ["bank charge", "processing fee", "transaction fee", "convenience fee"],
    "Insurance": ["insurance premium", "insurance policy"],
}


@dataclass
class ExtractedEntry:
    amount: Optional[float]
    vendor: Optional[str]
    category: Optional[str]
    gst_rate: Optional[float]
    gst_inclusive: bool
    needs_review: bool


def extract_vendor(text: str) -> Optional[str]:
    m = _VENDOR_PATTERN.search(text)
    if not m:
        return None
    vendor = m.group(1).strip().rstrip(".")
    # Normalize an all-lowercase ASR transcript ("reliance digital") into a
    # readable vendor name; leave already-cased input alone.
    if vendor == vendor.lower():
        vendor = vendor.title()
    return vendor


def extract_category(text: str) -> Optional[str]:
    lowered = text.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(keyword in lowered for keyword in keywords):
            return category
    return None


def extract_gst(text: str) -> tuple:
    """Returns (rate, inclusive). rate is None if no GST was mentioned."""
    lowered = text.lower()
    rate: Optional[float] = None

    m = _GST_KEYWORD_RATE_PATTERN.search(lowered)
    if m:
        rate = float(m.group(1))
    else:
        m = _GST_RATE_PATTERN.search(lowered)
        if m and "gst" in lowered:
            rate = float(m.group(1))

    inclusive = True
    if any(hint in lowered for hint in _EXCLUSIVE_HINTS):
        inclusive = False
    elif any(hint in lowered for hint in _INCLUSIVE_HINTS):
        inclusive = True
    elif rate is not None:
        # No explicit inclusive/exclusive wording: default to exclusive,
        # matching how a supplier invoice normally states GST (added on
        # top of the taxable value) rather than baked into a round total.
        inclusive = False

    return rate, inclusive


def extract_entry(text: str) -> ExtractedEntry:
    amount = extract_amount(text)
    vendor = extract_vendor(text)
    category = extract_category(text)
    gst_rate, gst_inclusive = extract_gst(text)

    needs_review = amount is None or vendor is None or category is None

    return ExtractedEntry(
        amount=amount,
        vendor=vendor,
        category=category,
        gst_rate=gst_rate,
        gst_inclusive=gst_inclusive,
        needs_review=needs_review,
    )
