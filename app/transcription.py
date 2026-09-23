"""faster-whisper wrapper: loads the model once, transcribes with beam
search + voice-activity detection, and derives a 0-1 confidence score from
each segment's average log-probability so low-confidence entries can be
routed to manual review instead of posted straight to the ledger.
"""
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import List

from faster_whisper import WhisperModel

from app.config import settings


@dataclass
class TranscriptionResult:
    text: str
    confidence: float
    low_confidence: bool
    language: str
    duration: float


@lru_cache(maxsize=1)
def _get_model() -> WhisperModel:
    return WhisperModel(
        settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def transcribe(audio_path: str) -> TranscriptionResult:
    model = _get_model()
    segments, info = model.transcribe(
        audio_path,
        beam_size=settings.whisper_beam_size,
        vad_filter=settings.whisper_vad_filter,
    )

    texts: List[str] = []
    log_probs: List[float] = []
    for segment in segments:
        texts.append(segment.text.strip())
        log_probs.append(segment.avg_logprob)

    full_text = " ".join(t for t in texts if t).strip()

    if log_probs:
        avg_log_prob = sum(log_probs) / len(log_probs)
        confidence = max(0.0, min(1.0, math.exp(avg_log_prob)))
    else:
        confidence = 0.0

    return TranscriptionResult(
        text=full_text,
        confidence=round(confidence, 4),
        low_confidence=(confidence < settings.low_confidence_threshold) or not full_text,
        language=info.language,
        duration=info.duration,
    )
