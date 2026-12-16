"""Optional CPU speech recognition. Loading never downloads models during a session."""

import io
import os
import wave
from functools import lru_cache
from pathlib import Path
from threading import Lock

MODEL = (
    Path(os.getenv("LOCALAPPDATA", Path.home() / ".cache")) / "Darzi" / "whisper-base"
)
lock = Lock()


@lru_cache(maxsize=1)
def load():
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(MODEL),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        local_files_only=True,
    )


def recognize(audio, lang, detect=True):
    import numpy as np

    with wave.open(io.BytesIO(audio), "rb") as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (16000, 1, 2):
            raise ValueError("Expected mono PCM16 at 16 kHz")
        samples = (
            np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32)
            / 32768
        )
    with lock:
        # Short acknowledgements and code-switches are ambiguous. Use the
        # established language unless a longer segment gives a confident signal.
        if detect and len(samples) >= 32000:
            detected, confidence, _ = load().detect_language(audio=samples)
            if detected in {"en", "hi", "te"} and confidence >= 0.6:
                lang = detected
        segments, _ = load().transcribe(
            samples,
            language=lang,
            beam_size=3,
            condition_on_previous_text=False,
            temperature=0,
            initial_prompt="Tailoring orders, delivery, chest, inches, shoulder, balance, advance, shirt, pant."
            if lang == "en"
            else None,
        )
        return " ".join(
            s.text.strip()
            for s in segments
            if s.no_speech_prob < 0.75 and s.avg_logprob > -1.2
        ).strip()
