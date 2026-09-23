from app.extraction import extract_entry, extract_vendor, extract_category, extract_gst


def test_extract_entry_full_sentence():
    text = "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST"
    entry = extract_entry(text)

    assert entry.amount == 3_500.0
    assert entry.vendor == "Reliance Digital"
    assert entry.category == "Office Supplies"
    assert entry.gst_rate == 18.0
    assert entry.needs_review is False


def test_extract_vendor_stops_before_for():
    assert extract_vendor("gave 500 rupees to Sharma Stationers for printer ink") == "Sharma Stationers"


def test_extract_vendor_handles_from_phrasing_and_lowercase_asr_output():
    # Matches real faster-whisper output observed in manual testing
    # (scripts/verify_transcription.py): lowercase, "from <vendor>" phrasing.
    text = "i spent 250,000 rupees on raw materials from bansal traders, including gst."
    assert extract_vendor(text) == "Bansal Traders"


def test_extract_category_defaults_to_none_when_unmatched():
    assert extract_category("gave some money to a friend") is None


def test_extract_gst_defaults_to_exclusive_when_unstated():
    rate, inclusive = extract_gst("paid 1000 rupees with 12 percent gst")
    assert rate == 12.0
    assert inclusive is False


def test_extract_gst_detects_inclusive_wording():
    rate, inclusive = extract_gst("paid 1180 rupees including gst at 18 percent")
    assert rate == 18.0
    assert inclusive is True


def test_extract_entry_flags_incomplete_data_for_review():
    entry = extract_entry("bought something")
    assert entry.needs_review is True
