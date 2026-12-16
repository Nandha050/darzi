# Limitations and failure log

- No Gemini credential was available during development. The SDK connection setup, audio encoding and tool response were exercised against a test transport. Real provider acceptance, quota, microphone hardware, Telugu, Hindi, mixed speech, latency and regional accents remain unverified.
- The initial browser test used an overly strict garment selector and an ambiguous balance locator. Scoping the selectors fixed both failures. The subsequent rehearsal passed.
- The first SDK test assumed camelCase serialization throughout. The installed SDK uses mixed field conventions. The test now parses messages through the SDK's typed model.
- Vite reports unused use-client directives in Lucide modules. The production build completes.
- Language selection covers the main interface. Some validation messages, payment types, measurement keys and saved free text stay in their original language. Speech interpretation, date resolution, disambiguation and recognition of consent depend on the model. Verify each preview. Fuzzy search never merges records automatically. Cross-script matches depend on aliases or phone numbers.
- Unconfirmed drafts do not survive disconnection. Confirmation replay protection is per proposal. A newly proposed identical payment can still be authorized separately. Check history before retrying after network loss.
- This is a local small-book build. Broad reports return full matching orders. No authentication, schema migrations, encrypted storage, background backups or automatic reconnection are included. Session rows store timing and language. Only committed changes have audit snapshots. Avoid real personal data.
