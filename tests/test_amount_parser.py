import pytest

from app.amount_parser import extract_amount


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Paid 2.5 lakh rupees to the contractor", 250_000.0),
        ("two lakh fifty thousand rupees for the deposit", 250_000.0),
        ("one lakh twenty five thousand rupees", 125_000.0),
        ("three thousand five hundred rupees to Reliance Digital", 3_500.0),
        ("Rs 45,000 for office rent", 45_000.0),
        ("paid one crore rupees for the property", 10_000_000.0),
    ],
)
def test_extract_amount(text, expected):
    assert extract_amount(text) == expected


def test_extract_amount_ignores_gst_percentage():
    # The "18 percent" here must not be picked up as the amount.
    amount = extract_amount("Paid 1500 rupees to XYZ Traders plus 18 percent GST")
    assert amount == 1500.0


def test_extract_amount_returns_none_for_no_number():
    assert extract_amount("bought some snacks from the store") is None


def test_extract_amount_does_not_crash_on_stray_comma():
    # Regression: a lone "," (no adjacent digits) elsewhere in the text
    # used to match `[\d,]+` and crash on float("").
    assert extract_amount("paid, roughly, 900 rupees to the vendor") == 900.0
