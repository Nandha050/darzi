# Verification

From backend run `.venv/Scripts/python -m pytest -q`. Tests use a temporary database and offline SDK transport. From frontend run `npm.cmd run build`.

For browser tests use Edge with Vite on localhost port 5173. In a separate backend terminal start an isolated instance with these PowerShell commands.

```powershell
$env:DATABASE_URL='sqlite:///./browser-test.db'
.venv/Scripts/python -m uvicorn app.main:app --port 8011
```

Run `node smoke.mjs` from frontend with the isolated server running. Each run writes a fictional order to browser-test.db. Run `node audio-test.mjs` for synthetic audio capture, playback, interruption, mute and shutdown. Neither test measures actual speech accuracy.

## Keyless audio checks

Run `node commands-test.mjs` with the seeded book and browser or Whisper mode. It injects recognition events, checks a preview, cancels and looks up Ravi. The tests use fictional data.

With Whisper configured and Chrome installed, run `node whisper-test.mjs path-to-query.wav` using a spoken recording of ?Who has a delivery tomorrow?? followed by quiet. The script sends it through Chrome's synthetic microphone and compares the response against SQLite. Run `node whisper-test.mjs path-to-order.wav order` with the exact English example displayed in the app for a ?900 shirt and ?200 advance. This test cancels the preview. Do not use real customer recordings.

## Live checklist

- [ ] Follow the full English README demo. Verify all measurements and dates from the screen, including after a restart.
- [ ] Start in Telugu. Say “నందా ఒక షర్టు, ఒక ప్యాంటు ఇచ్చాడు. ఐదు వందలు అడ్వాన్స్ ఇచ్చాడు.” Check that missing total and date are requested in Telugu.
- [ ] Try “Nanda ki shirt length 28, chest 38, full hands undali.” Confirm the unit before saving. Try “नंदा का कितना पैसा बाकी है?” and Hindi-English follow-ups.
- [ ] Pause between measurements, add background noise, interrupt a reply, correct the date before saving and decline the first preview. Verify no write.
- [ ] Create two fictional customers with identical names and different phones. Ask for the name alone. Expect clarification. Repeat with two open orders for one person.
- [ ] Ask for tomorrow, overdue, ready, remaining shirt count, customer history and total receivables. Compare the database results.
- [ ] Test an excessive payment, repeat a confirmation, and disconnect before consent. Check history for unexpected changes.
- [ ] Deny microphone permission, retry, mute, end and check the browser microphone indicator. Test connection loss and actual quota errors when available.
- [ ] Have a second person try these flows with consent. Record only observed results.
