"""Optional CPU speech recognition. Loading never downloads models during a session."""

import io
import os
import wave
from functools import lru_cache
from pathlib import Path
from threading import Lock

from .database import Customer, Session, voice_setting
from .dictation import usable

CACHE = Path(os.getenv("LOCALAPPDATA", Path.home() / ".cache")) / "Darzi"
TURBO = CACHE / "whisper-turbo"
BASE = CACHE / "whisper-base"
MODEL = TURBO if (TURBO / "model.bin").is_file() else BASE
lock = Lock()


PROMPTS = {
    "te": "కస్టమర్ పేరు, ఒక షర్ట్ కావాలి. ఛాతీ, భుజం, పొడవు, అంగుళాలు. మొత్తం, అడ్వాన్స్, డెలివరీ. రేపు ఇవ్వాలి.",
    "hi": "ग्राहक का नाम, शर्ट, पैंट, छाती, कंधा, लंबाई, इंच, कुल, एडवांस, डिलीवरी।",
    "en": "Tailoring orders, delivery, chest, inches, shoulder, balance, advance, shirt, pant.",
}
_device = voice_setting("WHISPER_DEVICE") or "cpu"


@lru_cache(maxsize=1)
def load():
    from faster_whisper import WhisperModel

    if _device == "cuda":
        # Reuse an explicitly configured CUDA runtime on Windows.
        runtime = voice_setting("WHISPER_CUDA_PATH")
        if (
            runtime
            and Path(runtime).is_dir()
            and runtime not in os.environ["PATH"].split(os.pathsep)
        ):
            os.environ["PATH"] = runtime + os.pathsep + os.environ["PATH"]
    return WhisperModel(
        str(MODEL),
        device=_device,
        compute_type="int8_float16" if _device == "cuda" else "int8",
        cpu_threads=4,
        local_files_only=True,
    )


def detect_language(model, samples, default):
    detected, confidence, scores = model.detect_language(audio=samples)
    if detected in PROMPTS and confidence >= 0.45:
        return detected
    supported = [(p, code) for code, p in scores if code in PROMPTS]
    if supported and max(supported)[0] >= 0.2:
        return max(supported)[1]
    # A weak signal for another Indic language is common with code-switching.
    if detected in {"ta", "kn", "ml", "gu", "mr", "bn"} and default == "en":
        return "te"
    return default


def prompt_for(lang):
    if lang != "en":
        return PROMPTS.get(lang)
    # Only the local recognizer sees these spelling hints. Bound context and
    # exclude phone numbers, addresses and other customer data.
    with Session() as db:
        names = db.query(Customer.name).order_by(Customer.id.desc()).limit(24).all()
    hints = list(
        dict.fromkeys(
            name.split()[0]
            for (name,) in names
            if name.strip() and name.split()[0].isalpha()
        )
    )
    if not hints:
        return PROMPTS[lang]
    return (
        ", ".join(hints)[:200] + ". Measurements ivvu, chest, shirt, advance, delivery."
    )


def decode(samples, lang, detect):
    model = load()
    if detect and len(samples) >= 24000:
        lang = detect_language(model, samples, lang)
    # Decode the same audio once more without vocabulary hints if the
    # first pass loops or emits a broken Unicode sequence. Never concatenate
    # partial segments around a failed middle segment.
    for retry in (False, True):
        segments, _ = model.transcribe(
            samples,
            language=lang,
            task="transcribe",
            beam_size=1 if retry else 5,
            condition_on_previous_text=False,
            temperature=0,
            no_repeat_ngram_size=6 if retry else 0,
            initial_prompt=prompt_for(lang)
            if not retry and len(samples) >= 32000
            else None,
        )
        parts = list(segments)
        if not parts or all(s.no_speech_prob >= 0.75 for s in parts):
            return ""
        if any(s.avg_logprob <= -1.2 or s.compression_ratio > 2.4 for s in parts):
            continue
        text = " ".join(s.text.strip() for s in parts).strip()
        if usable(text, lang):
            return text
    return ""


def recognize(audio, lang, detect=True):
    import numpy as np

    with wave.open(io.BytesIO(audio), "rb") as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (16000, 1, 2):
            raise ValueError("Expected mono PCM16 at 16 kHz")
        samples = (
            np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32)
            / 32768
        )
    global _device
    with lock:
        try:
            return decode(samples, lang, detect)
        except RuntimeError:
            if _device != "cuda":
                raise
            _device = "cpu"
            load.cache_clear()
            return decode(samples, lang, detect)
