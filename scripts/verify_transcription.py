"""Generates real speech audio with macOS `say`, then runs it through the
actual faster-whisper model and the extraction pipeline end to end. Prints
what was measured. Not part of the pytest suite (it downloads/loads a real
model and takes tens of seconds) — run manually:

    ./venv/bin/python scripts/verify_transcription.py
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.extraction import extract_entry
from app.transcription import transcribe

SENTENCES = [
    "Paid three thousand five hundred rupees to Reliance Digital for office supplies with 18 percent GST",
    "I spent two lakh fifty thousand rupees on raw materials from Bansal Traders including GST",
    "gave two hundred rupees to the cab driver",
]


def synthesize(text: str, wav_path: str) -> None:
    aiff_path = wav_path.replace(".wav", ".aiff")
    subprocess.run(["say", "-o", aiff_path, text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", aiff_path, wav_path], check=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for i, sentence in enumerate(SENTENCES):
            wav_path = f"{tmp}/sample_{i}.wav"
            synthesize(sentence, wav_path)

            start = time.perf_counter()
            result = transcribe(wav_path)
            elapsed = time.perf_counter() - start

            entry = extract_entry(result.text)

            print(f"\n--- sample {i} ---")
            print(f"spoken (say input):   {sentence}")
            print(f"transcribed (whisper): {result.text}")
            print(f"confidence: {result.confidence}  low_confidence: {result.low_confidence}")
            print(f"transcription time: {elapsed:.2f}s  audio duration: {result.duration:.2f}s")
            print(f"extracted: amount={entry.amount} vendor={entry.vendor!r} "
                  f"category={entry.category!r} gst_rate={entry.gst_rate} needs_review={entry.needs_review}")


if __name__ == "__main__":
    main()
