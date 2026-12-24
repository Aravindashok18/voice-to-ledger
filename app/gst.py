"""GST (Goods & Services Tax) split and slab validation.

India's GST slabs changed on 22 September 2025. The main slabs went from
0 / 5 / 12 / 18 / 28% to 0 / 5 / 18 / 40%, so a rate has to be checked
against the slabs that applied on the invoice date: 12% is correct on a
June 2025 invoice and a mistake on a June 2026 one.

Niche rates (0.25% on rough precious stones, 3% on gold) don't apply to the
general small-business expense entries this service handles, so they're
deliberately excluded: a rate outside the main slabs is treated as a
data-entry error and flagged for review rather than silently accepted.
"""
import datetime
from dataclasses import dataclass
from typing import Optional, Tuple

NEW_SLABS_FROM = datetime.date(2025, 9, 22)
OLD_GST_SLABS = (0, 5, 12, 18, 28)
VALID_GST_SLABS = (0, 5, 18, 40)


class InvalidGstSlabError(ValueError):
    pass


def slabs_on(date: Optional[datetime.date] = None) -> Tuple[int, ...]:
    """The slabs in force on `date`. No date means today's slabs."""
    if date is not None and date < NEW_SLABS_FROM:
        return OLD_GST_SLABS
    return VALID_GST_SLABS


def is_valid_slab(rate: float, date: Optional[datetime.date] = None) -> bool:
    return rate in slabs_on(date)


@dataclass(frozen=True)
class GstSplit:
    taxable_value: float
    gst_amount: float
    total: float
    rate: float
    inclusive: bool


def split_gst(amount: float, rate: float, inclusive: bool) -> GstSplit:
    """Split `amount` into taxable value + GST at `rate`.

    If `inclusive` is True, `amount` is the final total and the taxable
    value is backed out of it. If False, `amount` is the pre-tax taxable
    value and GST is added on top.
    """
    if amount < 0:
        raise ValueError("amount must be non-negative")

    if inclusive:
        taxable_value = amount / (1 + rate / 100)
        gst_amount = amount - taxable_value
        total = amount
    else:
        taxable_value = amount
        gst_amount = amount * rate / 100
        total = taxable_value + gst_amount

    return GstSplit(
        taxable_value=round(taxable_value, 2),
        gst_amount=round(gst_amount, 2),
        total=round(total, 2),
        rate=rate,
        inclusive=inclusive,
    )
