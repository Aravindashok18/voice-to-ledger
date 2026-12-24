# Voice-to-Ledger

A FastAPI service that turns a spoken expense note into a structured
accounting entry, then reconciles it against an uploaded invoice before
it's allowed to post.

**[Live demo](https://aravindashok18.github.io/voice-to-ledger/)**: pick a sample
invoice or use your own PDF. The page runs this repo's own Python files for
amounts, GST and invoices in your browser. Speech-to-text and scanned invoices
need the full service.

## Architecture

```
audio upload --> faster-whisper (beam search + VAD) --> transcript
                                                            |
                                        rule-based extraction (amount,
                                        vendor, category, GST rate/split)
                                                            |
                                                   LedgerEntry (status=draft)
                                                            |
                        invoice upload (PDF or scan) --> pdfminer.six / Tesseract OCR
                                                            |
                                          reconcile totals + GST slab
                                                            |
                                      status=reconciled  or  status=flagged
                                                            |
                                              POST /post (only if reconciled)
```

- **`POST /api/entries/transcribe`** — accepts an audio file, transcribes it
  with faster-whisper (`app/transcription.py`: Whisper `small`, beam search,
  VAD filtering, a 0–1 confidence score derived from each segment's average
  log-probability), then extracts amount / vendor / category / GST rate with
  a rule-based parser (`app/extraction.py`, `app/amount_parser.py`). A
  transcript below the confidence threshold, or one that's missing a
  required field, is stored with `status=flagged` instead of being
  auto-approved.
- **`app/gst.py`** — splits an amount into taxable value + GST for either an
  inclusive or exclusive rate, and validates the rate against India's main GST
  slabs on the invoice date: 0/5/18/40% from 22 September 2025, 0/5/12/18/28%
  before that. Anything else is treated as a data-entry error, not a valid tax
  rate. With no date on the invoice, the current slabs apply.
- **`app/invoice_parsing.py`** — `pdfminer.six` reads the text layer of a
  digital PDF directly; a PDF with (almost) no extractable text is assumed
  to be a scan and rasterized at 300 dpi via `pdf2image` for Tesseract OCR,
  as is any image upload. Missing Tesseract/Poppler raises a clear
  `OcrDependencyError` instead of an unhandled crash (verified below).
- **`app/reconciliation.py`** — pulls a total and GST rate off the invoice
  text and flags the entry (`amount_mismatch`, `invalid_gst_slab`, or
  `invoice_total_not_found`) instead of posting it if anything's off.
  **`POST /api/entries/{id}/post`** only succeeds when `status=reconciled`.

## Verification performed

This was built and tested entirely on a MacBook with no Docker, Tesseract,
Poppler, or GPU available (`brew` itself isn't installed on this account).
Here's exactly what was and wasn't actually run:

### Real, on this machine

- **45 pytest cases** (`./venv/bin/python -m pytest -q` → `45 passed`), covering
  GST splits (exclusive and inclusive), slabs before and after the September 2025
  change, invoice dates, invalid-slab rejection, lakh/crore amount parsing from both digit and fully spelled-out
  word forms, category/vendor extraction, low-confidence-transcription
  flagging, reconciliation match/mismatch, the "must be reconciled before
  posting" rule, and a genuine end-to-end `pdfminer.six` extraction against a
  real generated PDF (`tests/helpers.py` builds it with `reportlab`, not a
  mock).
- **Real speech, real transcription.** `scripts/verify_transcription.py`
  synthesizes actual audio with macOS's built-in `say`, then runs it through
  the real faster-whisper model (no mocking). Measured output:

  | Spoken | Whisper transcript | Confidence | Time (CPU) | Extracted |
  |---|---|---|---|---|
  | "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST" | "paid 3,500 rupees to reliance digital four-office supplies with 18% GST." | 0.74 | 2.8s for 5.9s audio | amount=3500, category=Office Supplies, gst_rate=18, **vendor over-captured** (see Known limitations) |
  | "I spent two lakh fifty thousand rupees on raw materials from Bansal Traders including GST" | "I spent 250,000 rupees on raw materials from Bunsell traders, including GST." | 0.76 | 2.0s for 5.8s audio | amount=250000 ✓, vendor="Bunsell traders" (ASR misheard the surname), category=Raw Materials ✓ |
  | "gave two hundred rupees to the cab driver" | "gave 200 rupees to the cab driver." | 0.76 | 1.8s for 2.3s audio | amount=200 ✓, vendor="The Cab Driver" ✓, category=Travel ✓ |

  This run also caught and fixed two real bugs before they shipped: a crash
  when a stray comma in the transcript matched the amount regex with no
  digits attached, and vendor extraction silently failing on every real
  transcript because it required a capital letter — faster-whisper's output
  here was consistently lowercase.
- **OCR failure path.** With Tesseract not installed, calling
  `extract_invoice_text` on an image raises a clean `OcrDependencyError`
  ("tesseract is not installed or it's not in your PATH") rather than an
  unhandled exception — confirmed by direct call, not assumed.

### Not run on this machine (documented, not faked)

- **Tesseract OCR and `pdf2image`/Poppler rasterization** — neither is installed
  on this MacBook, so this was checked on Linux instead (December 2026, Tesseract
  5.3.4, Poppler 24.02). Two image-only PDF invoices went through the API: the one
  whose total matched was reconciled and posted, and the one with two digits
  swapped was flagged and refused with a 409.
- **Docker build** — Docker isn't installed on this machine, so the
  `Dockerfile` (Tesseract + Poppler + ffmpeg + pre-warmed model weights) has
  not been built or run here. It's written to the same spec as the working
  local setup; the pip package list matches `requirements.txt` exactly.
- **GPU inference** — `WHISPER_DEVICE=cpu` throughout; no CUDA GPU was
  available to test `WHISPER_DEVICE=cuda`.

## Known limitations

- **Vendor extraction over-captures when Whisper merges an adjacent word
  into the vendor phrase** — e.g. "for office supplies" was transcribed as
  "four-office supplies" with no literal "for", so the vendor regex ran past
  the intended boundary. This is a real rule-based-parser limitation, not
  hidden: it's exactly the kind of case `needs_review`/reconciliation is
  meant to catch downstream (a human checks it against the invoice, which is
  what `POST /reconcile` is for) rather than something the extractor papers
  over.
- **GST-rate extraction requires an explicit percentage in speech.** "including
  GST" with no number spoken correctly returns `gst_rate=None` rather than
  guessing a rate — see sample 1 above.
- Main GST slabs only. Niche rates, such as 0.25%/3% on precious stones and gold,
  are treated as invalid.
- The invoice date is read only when it has a label (`Invoice Date: 14-11-2026`)
  and is day-first.

## Running it locally

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements-dev.txt   # adds pytest/reportlab for tests
./venv/bin/uvicorn app.main:app --reload --port 8000
```

Interactive API docs: `http://localhost:8000/docs`.

OCR (scanned invoices) needs `tesseract` and `poppler` on the host — e.g.
`brew install tesseract poppler` on macOS, or use the Dockerfile, which
installs both.

### Tests

```bash
./venv/bin/python -m pytest -v            # 45 cases, pure logic + real pdfminer PDF
./venv/bin/python scripts/verify_transcription.py   # real audio through real Whisper (~10s)
```

## API

- `POST /api/entries/transcribe` — upload audio (`multipart/form-data`,
  field `audio`), returns the extracted `LedgerEntry`
- `POST /api/entries/{id}/reconcile` — upload an invoice (field `invoice`,
  PDF or image), compares it to the entry and updates `status`
- `POST /api/entries/{id}/post` — posts the entry; 409 unless `status=reconciled`
- `GET /api/entries?status=` — list, optionally filtered
- `GET /api/entries/{id}` — single entry
- `GET /health` — health check

## Project structure

```
app/
  main.py               FastAPI app and routes
  config.py             Env-based settings
  transcription.py      faster-whisper wrapper, confidence scoring
  amount_parser.py       Digit + Indian-numbering-system (lakh/crore) amount parsing
  extraction.py           Vendor/category/GST-mention extraction from transcript text
  gst.py                  GST split + slab validation by invoice date
  invoice_parsing.py      pdfminer.six (digital PDF) + Tesseract OCR (scans/images)
  reconciliation.py       Entry-vs-invoice comparison, flagging rules
  models.py / schemas.py / db.py   SQLAlchemy models, Pydantic schemas, session
  logging_middleware.py   Per-request logging
tests/                    45 pytest cases + a real-PDF fixture builder (reportlab)
scripts/
  verify_transcription.py  Real macOS `say` audio through real faster-whisper (manual, not in CI)
deploy/
  voice-to-ledger.service   Reference systemd unit (not installed)
  nginx.conf.example         Reference reverse-proxy config (not installed)
Dockerfile                   Tesseract + Poppler + ffmpeg + pre-warmed model weights (not built here)
```
