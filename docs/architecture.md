# Architecture

React, Vite, Tailwind, Lucide and react-i18next serve the local interface. Vite proxies /api requests including WebSockets to FastAPI. The frontend never receives a Gemini key.

## Voice paths

The frontend reads /api/health at session start. Browser, Whisper and Sarvam use /api/assistant. Gemini uses /api/live. FastAPI checks the browser origin and accepts one session per WebSocket. Ending closes audio capture and clears the pending proposal.

Browser mode uses Web Speech recognition in the selected locale and combines final fragments after a pause. It pauses recognition during synthesis. Browser and Whisper transcripts and typed commands go to app/commands.py. The parser resolves simple customer references, fields, measurements, dates and payments. It accepts a restricted vocabulary, uses exact names and aliases, and asks for a phone when multiple customers match. It requires one active order to edit by voice. Use the order page for ambiguous records.

Whisper and Sarvam use mono PCM16 from a 16 kHz AudioWorklet. A lightweight energy detector keeps pre-roll and ends each utterance after 1.2 seconds of quiet or about 30 seconds of speech. Whisper runs on a worker thread and caches one model. Replies use browser speech synthesis. These providers take turns and do not support Gemini-style barge-in.

The optional Sarvam adapter sends one WAV per turn to Saaras, uses the Sarvam chat SDK with validated database tools and plays 24 kHz Bulbul audio. Browser synthesis is the fallback for speech output. The model cannot call confirm. An explicit recognized affirmative or a confirmation button applies the current preview. See [speech recognition](https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe), [chat](https://docs.sarvam.ai/api-reference-docs/chat/chat-completions) and [synthesis](https://docs.sarvam.ai/api-reference-docs/text-to-speech/convert).

Gemini Live streams 40 ms PCM frames, uses server voice activity detection and plays 24 kHz audio with interruption cancellation. The Gemini and Sarvam adapters share search, read_book, show_draft, prepare and cancel. Gemini can additionally confirm a token on a later turn. The original Google project was rejected for free-tier access.

## Storage and writes

Both interfaces call book.py. POST /api/preview executes the proposed operation in a transaction rolled back on session close. POST /api/decision consumes its single-use token within five minutes. The WebSocket keeps its own pending action. Use one backend process because preview state lives in memory. Confirm uses BEGIN IMMEDIATE, checks the previous record, applies changes and writes the audit snapshot atomically. Generated IDs in previews are provisional.

SQLAlchemy enables SQLite foreign keys. Customer → orders → garments → flexible measurements. A customer has multiple aliases. Each order has an append-only payment history in integer paise. Pydantic parses decimal rupee strings. Balance equals total less every payment. Cancelled orders are excluded from shop receivables. Ready orders count toward open deliveries but not stitching work. Dates use Asia/Kolkata, with week defined as today through Sunday. A repeat order copies the measurement values into separate rows.

All changes use four operations, create, edit, customer and payment. An edit supplies the complete order including unchanged garment data. The read routes and shared two-step write endpoints replace separate mutation endpoints for each field. See /docs on FastAPI for details.
