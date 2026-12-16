# Architecture

React, Vite, Tailwind, Lucide and react-i18next serve the local interface. Vite proxies /api requests including WebSockets to FastAPI. The frontend never receives a Gemini key.

## Voice paths

The frontend reads /api/health at session start. Browser, Whisper and Sarvam use /api/assistant. Gemini uses /api/live. FastAPI checks the browser origin and accepts one session per WebSocket. Ending closes audio capture and clears the pending proposal.

Browser mode uses Web Speech recognition in the selected locale and combines final fragments after a pause. It pauses recognition during synthesis. Browser, Whisper and Sarvam send partial transcripts to a session buffer. A terminal stop word or Finish releases the full turn. Standalone approval and cancellation are accepted when a proposal is pending.

The browser and Whisper paths call app/understand.py, which sends the current turn and unfinished draft to the local Ollama chat endpoint with a Pydantic output schema. The model classifies questions and extracts fields. Python resolves customer and order references, validates the proposals, reads SQLite and formats factual replies. The model has no direct write tool. The limited app/commands.py parser is the fallback. Use manual selection when more than one active order could match.

Whisper and Sarvam use mono PCM16 from a 16 kHz AudioWorklet. A lightweight energy detector keeps pre-roll and ends each utterance after about 0.84 seconds of quiet or about 30 seconds of speech. Whisper runs on a worker thread and caches one model. Replies use browser speech synthesis. These providers take turns and do not support Gemini-style barge-in.

The Sarvam adapter sends WAV chunks to Saaras v4 in codemix mode. Auto uses the provider’s unknown-language option. Tenglish and Hinglish lock the audio language and transliterate Indic words locally, preserving numerals. Repetition and script checks run before fragments enter the conversation. Sarvam 105B Conversations returns a structured intent for complex requests. FastAPI validates it and runs the same database queries and preview logic as the local adapter. Bulbul v3 speaks the reply at 24 kHz. Browser synthesis is the fallback.

When a user finishes, the browser stops its microphone tracks and the server ignores queued fragments until a resume event. A fresh track starts on Speak again. End closes the connection and clears the proposal. See [speech recognition](https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe), [chat](https://docs.sarvam.ai/api-reference-docs/chat/chat-completions) and [synthesis](https://docs.sarvam.ai/api-reference-docs/text-to-speech/convert).

Gemini Live streams 40 ms PCM frames, uses server voice activity detection and plays 24 kHz audio with interruption cancellation. The Gemini and Sarvam adapters share search, read_book, show_draft, prepare and cancel. Gemini can additionally confirm a token on a later turn. The original Google project was rejected for free-tier access.

## Storage and writes

Both interfaces call book.py. POST /api/preview executes the proposed operation in a transaction rolled back on session close. POST /api/decision consumes its single-use token within five minutes. The WebSocket keeps its own pending action. Use one backend process because preview state lives in memory. Confirm uses BEGIN IMMEDIATE, checks the previous record, applies changes and writes the audit snapshot atomically. Generated IDs in previews are provisional.

SQLAlchemy enables SQLite foreign keys. Customer → orders → garments → flexible measurements. A customer has multiple aliases. Each order has an append-only payment history in integer paise. Pydantic parses decimal rupee strings. Balance equals total less every payment. Cancelled orders are excluded from shop receivables. Ready orders count toward open deliveries but not stitching work. Dates use Asia/Kolkata, with week defined as today through Sunday. A repeat order copies the measurement values into separate rows.

All changes use four operations, create, edit, customer and payment. An edit supplies the complete order including unchanged garment data. The read routes and shared two-step write endpoints replace separate mutation endpoints for each field. See /docs on FastAPI for details.
