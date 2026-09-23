"""Parses spoken/transcribed rupee amounts, including the Indian numbering
system (thousand / lakh / crore), into a plain float value.

Whisper transcripts land in one of two shapes depending on how clearly the
number was spoken: digits ("2.5 lakh", "45,000 rupees") or fully spelled-out
words ("two lakh fifty thousand rupees"). Both are handled here.
"""
import re
from typing import Optional

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SCALES = {
    "hundred": 100,
    "thousand": 1_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
}

# Every numeric group below requires a leading digit (not just `[\d,]+`,
# which can match a lone stray comma and produce an empty value once commas
# are stripped).
_NUM = r"\d[\d,]*(?:\.\d+)?"

_CURRENCY_PREFIX = re.compile(
    rf"(?:rs\.?|inr|₹)\s*({_NUM})\s*(lakh|lakhs|crore|crores|k)?",
    re.IGNORECASE,
)
_CURRENCY_SUFFIX = re.compile(
    rf"({_NUM})\s*(lakh|lakhs|crore|crores|k)?\s*rupees",
    re.IGNORECASE,
)
_BARE_SCALED_NUMBER = re.compile(
    rf"({_NUM})\s*(lakh|lakhs|crore|crores)",
    re.IGNORECASE,
)
_PERCENT = re.compile(r"[\d.]+\s*(?:%|percent)", re.IGNORECASE)
_PLAIN_NUMBER = re.compile(_NUM)


def _apply_scale(raw_number: str, scale_word: Optional[str]) -> float:
    value = float(raw_number.replace(",", ""))
    scale_word = (scale_word or "").lower()
    if scale_word in ("lakh", "lakhs"):
        value *= 100_000
    elif scale_word in ("crore", "crores"):
        value *= 10_000_000
    elif scale_word == "k":
        value *= 1_000
    return value


def _integer_words_to_number(text: str) -> Optional[float]:
    tokens = re.findall(r"[a-z]+|\d+", text.lower())
    total = 0.0
    current = 0.0
    found = False
    for tok in tokens:
        if tok in _ONES:
            found = True
            current += _ONES[tok]
        elif tok in _TENS:
            found = True
            current += _TENS[tok]
        elif tok in _SCALES:
            found = True
            scale = _SCALES[tok]
            if current == 0:
                current = 1
            if scale == 100:
                current *= scale
            else:
                total += current * scale
                current = 0
        elif tok.isdigit():
            found = True
            current += float(tok)
    total += current
    return total if found else None


def _words_to_number(text: str) -> Optional[float]:
    text = text.lower()
    if "point" in text:
        int_part_text, _, frac_part_text = text.partition("point")
        int_value = _integer_words_to_number(int_part_text) or 0.0
        frac_digits = []
        scale_word = None
        for tok in re.findall(r"[a-z]+", frac_part_text):
            if tok in _ONES and _ONES[tok] < 10:
                frac_digits.append(str(_ONES[tok]))
            elif tok in _SCALES:
                scale_word = tok
        if not frac_digits and not int_value:
            return None
        value = int_value + (float("0." + "".join(frac_digits)) if frac_digits else 0.0)
        if scale_word:
            value *= _SCALES[scale_word]
        return value
    return _integer_words_to_number(text)


def _strip_percentages(text: str) -> str:
    return _PERCENT.sub(" ", text)


def extract_amount(text: str) -> Optional[float]:
    """Best-effort extraction of the principal rupee amount from free text.

    Returns None if no amount could be confidently identified.
    """
    cleaned = _strip_percentages(text)

    for pattern in (_CURRENCY_PREFIX, _CURRENCY_SUFFIX, _BARE_SCALED_NUMBER):
        m = pattern.search(cleaned)
        if m:
            return round(_apply_scale(m.group(1), m.group(2)), 2)

    word_value = _words_to_number(cleaned)
    if word_value:
        return round(word_value, 2)

    m = _PLAIN_NUMBER.search(cleaned)
    if m:
        return round(float(m.group(0).replace(",", "")), 2)

    return None
