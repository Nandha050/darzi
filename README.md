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
| `browser` | Browser speech recognition and spoken replies with a local command parser | Default for new checkouts. No API key. Recognition may send audio to a browser vendor and can fail depending on browser, language and network. |
| `whisper` | Local multilingual Whisper Base on CPU, the same parser and browser spoken replies | No API key. Install the optional model once using the commands below. |
| `sarvam` | Saaras v4 recognition, Sarvam 105B Conversations with database tools, and Bulbul v3 speech | Set SARVAM_API_KEY from [Sarvam](https://dashboard.sarvam.ai/). Check credits first. Requests consume usage and may incur charges on a billed account. |
| `gemini_live` | Original streaming Gemini Live adapter | Optional. Requires an eligible Google project and GEMINI_API_KEY. |

For local Whisper, run once from the repository root, then set `VOICE_PROVIDER=whisper`. Model files are cached outside the repository under the user's local application data folder.

```powershell
backend/.venv/Scripts/python -m pip install -r backend/requirements-whisper.txt
backend/.venv/Scripts/python backend/setup_whisper.py
```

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

Open [Darzi](http://localhost:5173) in Chrome or Edge. Use localhost exactly to match FRONTEND_ORIGIN. Choose English, తెలుగు or हिन्दी. Select **Start speaking**, allow microphone access and wait for listening. End the session before changing language or using manual controls. Use the command field in browser or Whisper mode if recognition is unavailable. Wait for the reply before speaking again. The keyless parser recognizes labelled fields, common dates and simple follow-ups. Use the example wording below and say units explicitly. Sarvam handles more open-ended phrasing. No provider switches automatically. You can also use **New order**, **Customers** and **Orders**. Select an order to edit, reuse measurements or post a payment. API schemas are at [local FastAPI docs](http://127.0.0.1:8000/docs).

## Demonstration under five minutes

Use fictional records, obtain recording consent and keep the key and terminal out of view.

1. 0:00–1:15. Start voice. Say “New customer Nanda, Hyderabad. One shirt and one pant. In inches, shirt length 28, chest 38, shoulder 17, sleeve 24. Full sleeves and one pocket. Pant length 40 and waist 32. Total 1,500 rupees, 500 advance, delivery January fifth 2027.” Check the date, units and ₹1,000 due before saying yes.
2. 1:15–2:00. End, refresh and start another session. Ask “Show Nanda’s last order. When is his delivery? What is his waist?” Expect 32 inches.
3. 2:00–3:00. Say “Change his shirt chest to 40 inches.” Inspect both values and confirm. Say “Nanda paid another 300 rupees.” Confirm once. Check ₹700 due and two transactions.
4. 3:00–4:00. Switch to Telugu in a fresh session. Ask “నందా ఇంకా ఎంత ఇవ్వాలి?” and “రేపు ఎవరి బట్టలు ఇవ్వాలి?” Compare answers with the order book.
5. 4:00–4:40. Show a repeat order with the same measurements, cancel the preview and verify history. Stop recording.

## Privacy and scope

Keep both servers on loopback. This single-shop MVP has no login. Never forward ports or publish the database. Use fictional data only. Whisper transcribes locally. Browser speech synthesis can use network voices. Browser recognition may send speech to a vendor. Sarvam and Gemini receive speech and relevant tool results, potentially the whole order book for broad queries. The app does not save recordings. SQLite and audit snapshots contain unencrypted personal data. This OneDrive workspace may sync local files even when Git ignores them.

Google's [unpaid service terms](https://ai.google.dev/gemini-api/terms) describe product improvement and possible human review. Its [abuse monitoring policy](https://ai.google.dev/gemini-api/docs/usage-policies) describes 55-day retention for abuse monitoring. This is not a deletion guarantee for all uses. Review current terms before any real deployment.

See [architecture](docs/architecture.md), [testing](docs/testing.md) and [limitations](docs/failure-log.md).

## Real-user feedback

Pending a consented trial. Record the date, language, task, expected and actual result, and anonymized feedback here.

