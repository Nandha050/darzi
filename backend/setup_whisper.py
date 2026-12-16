"""Install multilingual CPU recognition once, outside the repository."""

import argparse

from huggingface_hub import snapshot_download

from app import offline

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--base", action="store_true", help="Install the smaller fallback"
    )
    base = parser.parse_args().base
    target = offline.BASE if base else offline.TURBO
    snapshot_download(
        "Systran/faster-whisper-base"
        if base
        else "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
        local_dir=target,
        allow_patterns=[
            "config.json",
            "tokenizer.json",
            "vocabulary.txt",
            "vocabulary.json",
            "preprocessor_config.json",
            "model.bin",
        ],
    )
    offline.MODEL = target
    offline.load()
    print("Local speech ready", target)
