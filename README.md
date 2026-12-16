# Darzi
**Speak. Save. Retrieve.**

A tailor can dictate an order while holding a measuring tape, then ask about a previous fitting without paging through a notebook. Darzi reads back the proposal and stores it only after confirmation. SQLite calculates balances from individual payments. The app can run without Gemini, a cloud account or a GPU.

## Run locally on Windows

Use Python 3.12 and Node 24. Run from this repository in PowerShell. Dependencies are already installed in this workspace. For a fresh checkout, run these once.

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.lock
npm.cmd ci --prefix frontend
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

## Choose how to speak

Set `VOICE_PROVIDER` in the ignored `backend/.env` and start a fresh conversation after a change. Select the language in the interface before speaking. Use fictional records.

| Value | How it works | Requirements |
| --- | --- | --- |
| `browser` | Browser speech recognition and spoken replies with local interpretation | Default for new checkouts. No API key. Recognition may send audio to a browser vendor and can fail depending on browser, language and network. |
| `whisper` | Local multilingual Whisper large-v3-turbo on CPU, local interpretation and browser spoken replies | No API key. Install the optional model once using the commands below. |
| `sarvam` | Saaras v4 streaming recognition, optional Groq extraction and Bulbul v3 speech | Set SARVAM_API_KEY from [Sarvam](https://dashboard.sarvam.ai/). Check credits first. Requests consume usage and may incur charges on a billed account. |
| `gemini_live` | Original streaming Gemini Live adapter | Optional. Requires an eligible Google project and GEMINI_API_KEY. |

For streaming, set `VOICE_PROVIDER=sarvam` and save separate `SARVAM_API_KEY` and `GROQ_API_KEY` entries in backend/.env. Start a new microphone session after changing them. Saaras v4 receives mono 16 kHz PCM and returns interim text. Only final transcripts reach the order parser. If streaming fails, Darzi retries the same audio via Sarvam REST. If credentials are missing or rejected, installed local Whisper can take over. Groq is optional and independent of speech recognition. With a Groq key, free-form text and unfinished order context go to Groq for structured extraction, including when using local Whisper. Simple lookups stay local. On Groq failure the session falls back to Sarvam chat or local interpretation. To keep interpretation local, clear the Groq key and select Whisper.

For local Whisper, run once from the repository root, then set `VOICE_PROVIDER=whisper`. Use the optional `--base` flag for a smaller, less accurate model. Turbo takes priority when both are installed. Restart the backend after installation. Model files are cached outside the repository under the user's local application data folder.

```powershell
backend/.venv/Scripts/python -m pip install -r backend/requirements-whisper.txt
backend/.venv/Scripts/python backend/setup_whisper.py
```

On machines with a compatible NVIDIA GPU, set `WHISPER_DEVICE=cuda` and optionally `WHISPER_CUDA_PATH` to the CUDA runtime directory in backend/.env. CPU is the default and is retried on CUDA runtime errors. Local English recognition uses recent customer first names as spelling hints. For ambiguous Indic audio with an English interface, auto mode favors Telugu. Choose a speech language to override this.

For freeform dictation with Whisper or browser recognition, install [Ollama](https://ollama.com/) and run `ollama pull qwen3:4b` once. Keep Ollama running on localhost port 11434. The download is about 2.5 GB. DARZI_MODEL defaults to qwen3:4b. Set it to off to use only the limited command parser. If Ollama is unavailable, Darzi falls back to that parser.

Start FastAPI in terminal one. The optional seed command adds six fictional customers only to an empty book. Starting the server creates missing tables automatically. Always run from backend so the relative SQLite URL points to the same darzi.db.

```powershell
cd backend
.venv/Scripts/python seed.py
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In terminal two from the repository root run

```powershell
npm.cmd run dev --prefix frontend
```

Vite normally proxies to port 8000. For an alternate backend on the same computer, set DARZI_DEV_PORT in frontend/.env.local and start that backend before Vite. Vite checks its health on startup and otherwise uses 8000.

Open [Darzi](http://localhost:5173) in Chrome or Edge. Use localhost to match FRONTEND_ORIGIN. Select English, తెలుగు or हिन्दी as the initial language. The Whisper path uses this as a hint for short or uncertain speech. Allow microphone access and wait for the brief opening prompt.

Use the **Speech** selector independently of the interface language. For Telugu mixed with English, select **Tenglish**. This locks recognition to Telugu, keeps recognized Telugu and English in their original scripts and replies in Telugu. Hinglish works similarly for Hindi. Auto detect uses the provider’s language detection. For short phrases or regional accents, explicitly select a language. The browser remembers your choice. Confirmed voice orders keep the recognized text under **Original transcript** alongside structured fields. Review names, amounts and measurements before confirming. Existing orders without transcripts are unchanged.

Speak in any order, pausing as needed. Finish each order or question by saying **stop**, **over**, **ఆపు** or **स्टॉप**, or tap **Finish**. A pause only updates the transcript. Stop, Over and Finish release the microphone. Tap **Speak again** to continue with the same customer or draft. **End** exits and discards unconfirmed work. Typed input is submitted immediately. After a preview, use Confirm or Cancel, or tap Speak again and say yes or no. Check the name, date, amount and units before approving. Correct misheard words using **Edit transcript**. If the assistant asks for missing information, give it and finish the new turn.

The same microphone handles questions. Try “Who needs their clothes tomorrow? Over.” or “Ravi ka kitna baaki hai? Stop.” Mixed-language recognition, replies and names depend on the model and device voices. Use the manual editor for ambiguous orders. The original optional Gemini adapter still uses automatic turns.

## Demonstration under five minutes

Use fictional records, obtain recording consent and keep the key and terminal out of view. Say over after each question or order description. Tap Speak again for each follow-up.

1. 0:00–1:15. Start voice. Say “New customer Nanda, Hyderabad. One shirt and one pant. In inches, shirt length 28, chest 38, shoulder 17, sleeve 24. Full sleeves and one pocket. Pant length 40 and waist 32. Total 1,500 rupees, 500 advance, delivery tomorrow. Over.” Check the date, units and ₹1,000 due before saying yes.
2. 1:15–2:00. End, refresh and start another session. Ask “Show Nanda’s last order. When is his delivery? What is his waist?” Expect 32 inches.
3. 2:00–3:00. Say “Change his shirt chest to 40 inches.” Inspect both values and confirm. Say “Nanda paid another 300 rupees.” Confirm once. Check ₹700 due and two transactions.
4. 3:00–4:00. Switch to Telugu in a fresh session. Ask “నందా ఇంకా ఎంత ఇవ్వాలి?” and “రేపు ఎవరి బట్టలు ఇవ్వాలి?” Compare answers with the order book.
5. 4:00–4:40. Show a repeat order with the same measurements, cancel the preview and verify history. Stop recording.

## Privacy and scope

Keep both servers on loopback. This single-shop MVP has no login. Never forward ports or publish the database. Use fictional data only. Whisper transcribes locally. Browser speech synthesis can use network voices. Browser recognition may send speech to a vendor. Sarvam receives audio, transcript text, unfinished order context and the reply for synthesis. Database lookup and confirmation stay in FastAPI. The optional Gemini integration may receive the whole order book for broad queries. The app does not save recordings. SQLite and audit snapshots contain unencrypted personal data. This OneDrive workspace may sync local files even when Git ignores them.

Google's [unpaid service terms](https://ai.google.dev/gemini-api/terms) describe product improvement and possible human review. Its [abuse monitoring policy](https://ai.google.dev/gemini-api/docs/usage-policies) describes 55-day retention for abuse monitoring. This is not a deletion guarantee for all uses. Review current terms before any real deployment.

See [architecture](docs/architecture.md), [testing](docs/testing.md) and [limitations](docs/failure-log.md).

## Real-user feedback

Pending a consented trial. Record the date, language, task, expected and actual result, and anonymized feedback here.

