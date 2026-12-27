"""Settings for Guruvu, read from the environment (or a local .env file)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Tiny .env reader so the project needs no extra dependency."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(ROOT / ".env")


def _flag(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)).strip())
    except ValueError:
        return default


class Settings:
    api_key: str = os.environ.get("SARVAM_API_KEY", "").strip()
    base_url: str = os.environ.get("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")

    stt_model: str = os.environ.get("STT_MODEL", "saaras:v4")
    tts_model: str = os.environ.get("TTS_MODEL", "bulbul:v4-flash")
    llm_model: str = os.environ.get("LLM_MODEL", "sarvam-105b-conversations")
    docai_model: str = os.environ.get("DOCAI_MODEL", "sarvam-vision-v1")

    data_dir: Path = Path(os.environ.get("GURUVU_DATA_DIR", ROOT / "data" / "chapters"))

    # Spending guards. The key is what a shared live link carries; the caps are
    # hard stops on paid model calls (see app/guard.py).
    access_key: str = os.environ.get("GURUVU_ACCESS_KEY", "").strip()
    ip_hourly_cap: int = _int("GURUVU_IP_HOURLY_CAP", 20)
    daily_cap: int = _int("GURUVU_DAILY_CAP", 400)

    # Mock mode never calls Sarvam. It exists so the UI can be built offline,
    # and it is always labelled as mock in the API response and on screen.
    mock: bool = _flag("SARVAM_MOCK")

    # Voices, one per language. Bulbul v4 Flash personas.
    voices: dict = {
        "te-IN": os.environ.get("TTS_SPEAKER_TE", "kavitha_te_conversation"),
        "hi-IN": os.environ.get("TTS_SPEAKER_HI", "aditya_hi_conversational"),
        "en-IN": os.environ.get("TTS_SPEAKER_EN", "amelia_en_conversational"),
    }

    languages: tuple = ("te-IN", "hi-IN", "en-IN")


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
