# Architecture

React, Vite, Tailwind, Lucide and react-i18next serve the local interface. Vite proxies /api requests including WebSockets to FastAPI. The frontend never receives a Gemini key.

## Live path

MediaDevices requests mono capture with echo cancellation and noise suppression. A 16 kHz AudioContext handles device resampling. An AudioWorklet batches 640 samples into 40 ms signed PCM16 frames. FastAPI streams these over the official google-genai asynchronous client. Gemini handles voice activity detection with 1.2 seconds of silence configured. The browser schedules returned 24 kHz buffers on its audio clock and clears queued sources on interruptions. End closes the context, tracks and socket. The bridge times out after approximately 150 seconds without transcripts. Start a new session to recover after a disconnect.

The provider adapter and system instructions are in backend/app/voice.py. See [Live capabilities](https://ai.google.dev/gemini-api/docs/live-guide) and [tool calling](https://ai.google.dev/gemini-api/docs/live-tools). The model holds conversational context. Search returns normalized names, aliases, mobile matches and RapidFuzz candidates. The assistant asks for disambiguation. read_book accepts validated customer, order and period filters. It returns history, balances, counts and pending garment quantities. show_draft displays incomplete information. prepare accepts a JSON-encoded Pydantic Change. Correction replaces the current proposal. confirm needs its opaque token and a later model turn. Another lookup or cancellation invalidates the proposal. Buttons bypass model interpretation for confirmation.

## Storage and writes

Both interfaces call book.py. POST /api/preview executes the proposed operation in a transaction rolled back on session close. POST /api/decision consumes its single-use token within five minutes. The WebSocket keeps its own pending action. Use one backend process because preview state lives in memory. Confirm uses BEGIN IMMEDIATE, checks the previous record, applies changes and writes the audit snapshot atomically. Generated IDs in previews are provisional.

SQLAlchemy enables SQLite foreign keys. Customer → orders → garments → flexible measurements. A customer has multiple aliases. Each order has an append-only payment history in integer paise. Pydantic parses decimal rupee strings. Balance equals total less every payment. Cancelled orders are excluded from shop receivables. Ready orders count toward open deliveries but not stitching work. Dates use Asia/Kolkata, with week defined as today through Sunday. A repeat order copies the measurement values into separate rows.

All changes use four operations, create, edit, customer and payment. An edit supplies the complete order including unchanged garment data. The read routes and shared two-step write endpoints replace separate mutation endpoints for each field. See /docs on FastAPI for details.
