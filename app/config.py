import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/voice_to_ledger.db")
    env: str = os.getenv("ENV", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    whisper_model_size: str = os.getenv("WHISPER_MODEL_SIZE", "small")
    whisper_device: str = os.getenv("WHISPER_DEVICE", "cpu")
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
    whisper_beam_size: int = int(os.getenv("WHISPER_BEAM_SIZE", "5"))
    whisper_vad_filter: bool = os.getenv("WHISPER_VAD_FILTER", "true").lower() == "true"

    # Below this average per-segment confidence, an entry is flagged
    # low_confidence instead of being auto-posted.
    low_confidence_threshold: float = float(os.getenv("LOW_CONFIDENCE_THRESHOLD", "0.55"))

    # Reconciliation tolerance: an entry vs. invoice total is still
    # considered a match within this many rupees (covers rounding).
    reconciliation_tolerance_rupees: float = float(os.getenv("RECONCILIATION_TOLERANCE_RUPEES", "1.0"))


settings = Settings()
