"""GST (Goods & Services Tax) split and slab validation.

India's standard GST slabs are 0%, 5%, 12%, 18% and 28%. A couple of
niche slabs exist (0.25% on rough precious stones, 3% on gold) but they
don't apply to the general small-business expense entries this service
handles, so they're deliberately excluded — a rate outside the standard
five is treated as a data-entry error and flagged for review rather than
silently accepted.
"""
from dataclasses import dataclass

VALID_GST_SLABS = (0, 5, 12, 18, 28)


class InvalidGstSlabError(ValueError):
    pass


def is_valid_slab(rate: float) -> bool:
    return rate in VALID_GST_SLABS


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
