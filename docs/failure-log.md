# Limitations and failure log

- Live connection testing identified an HTTP 404 on the SDK default v1 endpoint. The adapter now selects v1beta. Google then rejected the configured project with code 1008 because the free tier was unavailable. An eligible project is required. No paid fallback is enabled. Replacing a key within the same ineligible project may leave this unchanged. The error display was verified in Edge. Gemini speech remains unverified.
- The initial browser test used an overly strict garment selector and an ambiguous balance locator. Scoping the selectors fixed both failures. The subsequent rehearsal passed.
- The first SDK test assumed camelCase serialization throughout. The installed SDK uses mixed field conventions. The test now parses messages through the SDK's typed model.
- Vite reports unused use-client directives in Lucide modules. The production build completes.
- Language selection covers the main interface. Some validation messages, payment types, measurement keys and saved free text stay in their original language. Speech interpretation, date resolution, disambiguation and recognition of consent depend on the model. Verify each preview. Fuzzy search never merges records automatically. Cross-script matches depend on aliases or phone numbers.
- Unconfirmed drafts do not survive disconnection. Confirmation replay protection is per proposal. A newly proposed identical payment can still be authorized separately. Check history before retrying after network loss.
- This is a local small-book build. Broad reports return full matching orders. No authentication, schema migrations, encrypted storage, background backups or automatic reconnection are included. Session rows store timing and language. Only committed changes have audit snapshots. Avoid real personal data.

## Keyless and Sarvam checks

- Chrome's built-in recognition detected speech but returned no transcript in the automated audio trial. Whisper Base running locally on CPU transcribed a generated English delivery query and an order through Chrome, with the expected database results and preview. The order was cancelled. These were synthetic voices, not a real-user trial.
- Audio is converted directly from mono PCM16 to floating-point samples because the installed PyAV version rejected the decoder's metadata option. The local model is an optional download, approximately 145 MB plus runtime dependencies. CPU speed affects response time.
- Browser and Whisper command handling uses recognizable phrases, explicit field labels, one unit at a time and limited spoken-number vocabulary. Cross-language lookup depends on aliases. Background noise, accents, regional names and real Telugu and Hindi audio need manual testing. Speech synthesis depends on installed browser voices. Use the typed field or manual editor for missing or incorrect details.
- Sarvam SDK request formats and tool processing passed an offline transport test. No Sarvam key was configured, so service access, credit eligibility and live recognition remain unverified.
