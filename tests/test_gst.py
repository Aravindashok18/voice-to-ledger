import datetime

import pytest

from app.gst import split_gst, is_valid_slab, slabs_on, VALID_GST_SLABS


@pytest.mark.parametrize("rate", [5, 12, 18, 28, 40])
def test_exclusive_split_adds_gst_on_top(rate):
    split = split_gst(1000, rate, inclusive=False)
    assert split.taxable_value == 1000
    assert split.gst_amount == round(1000 * rate / 100, 2)
    assert split.total == round(1000 + 1000 * rate / 100, 2)


def test_inclusive_split_backs_out_taxable_value_at_18_percent():
    # 1180 = 1000 taxable + 180 GST at 18% inclusive
    split = split_gst(1180, 18, inclusive=True)
    assert split.taxable_value == 1000.0
    assert split.gst_amount == 180.0
    assert split.total == 1180


def test_invalid_gst_slab_is_rejected():
    assert is_valid_slab(18) is True
    assert is_valid_slab(15) is False
    assert 15 not in VALID_GST_SLABS


@pytest.mark.parametrize("rate, before, after", [(12, True, False), (28, True, False), (40, False, True), (18, True, True)])
def test_slabs_depend_on_the_invoice_date(rate, before, after):
    # The main slabs changed from 0/5/12/18/28 to 0/5/18/40 on 22 September 2025.
    assert is_valid_slab(rate, datetime.date(2025, 9, 21)) is before
    assert is_valid_slab(rate, datetime.date(2025, 9, 22)) is after


def test_no_date_means_the_current_slabs():
    assert slabs_on() == VALID_GST_SLABS
    assert is_valid_slab(28) is False
