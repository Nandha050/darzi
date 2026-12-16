"""Download the optional multilingual model into the user's cache once."""

from huggingface_hub import snapshot_download

from app.offline import MODEL, load

if __name__ == "__main__":
    snapshot_download(
        "Systran/faster-whisper-base",
        local_dir=MODEL,
        allow_patterns=["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"],
    )
    load()
    print("Local speech ready", MODEL)
