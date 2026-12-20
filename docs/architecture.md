# Architecture

The process starts in main.py. Qt owns the event loop. A local QLockFile prevents accidental duplicate launches. Window constructs 13 page containers and injects shared services. The dashboard and floating view use the same command router and independent visibility-aware orb timers.

## Data flow

1. A user sends text or presses a microphone control. The audio worker collects mono PCM in memory until silence, cancellation or the time cap. CPU INT8 transcription returns text through Qt.
2. The router checks explicit commands, workflow aliases, local task and utility grammars and deterministic Windows handlers. Optional classification can select a narrow read-only response. Ambiguous actions route to clarification or a picker.
3. Unknown questions can reach the local model. Chat, documents and explanations receive text only. Free-form model responses never become commands. A separate schema-limited creator proposal can reach the file service after explicit review.
4. The main thread applies worker progress and results. Each job owns a cancellation event. The job map limits outstanding operations to five. A shared lock serializes transcription, local generation, similarity and summarization. Some external work only checks cancellation between operations.
5. Activity, reminders, settings and feature state use Store. Data is stored per Windows user. Native resource counters supply dashboard readings even when psutil is unavailable.

## Modules

| Files under app | Purpose |
| --- | --- |
| design, window, preferences | Qt shell, orb, event dispatch, hotkeys, settings, tray and onboarding |
| router, desktop, windows_controls | Structured dispatch, routine editor, Windows actions and region capture |
| desk_files, search, desk_dev | Path checks, file operations, recursive search and owned process control |
| tasks, utilities | Reminder scheduling, notes, calculators, weather and private utilities |
| intelligence, ai_local, ai_voice, ai_docs | Assistant views, loopback HTTP, SAPI, transcription, extraction and export |
| monitor, ml, store | Live measurements, training and prediction, SQLite and diagnostic logging |

## Performance

The assistant defers model imports until requested. The graph retains 90 samples. The voice engine expires after two idle minutes. Low RAM mode limits context to 2,048 tokens and output to 512, reduces idle animation frequency and slows background resource sampling when proactive alerts are enabled. Model context uses an approximate text budget. The window caps preview and history sizes in several views, though persisted chat and task collections can still grow. For large collections, split SQLite records by conversation and task in a future migration.

Low RAM mode defaults to a 30-second Ollama keep-alive and releases idle Whisper weights before chat or summarization. Saved unload preferences take precedence. Ollama runs outside the NeuroDesk process. Measure its runner separately.

## Runtime boundaries

The application uses the production environment for speech and imports Faster-Whisper after detecting audio. PDFium calls are serialized and the renderer releases each page after use. Qt writes PDF exports. File exports commit through a temporary file beside the target. The Windows job runner assigns the suspended child to a kill-on-close job before resuming its thread.

## JARVIS action path

Window.command sends user input to commands.execute. Voice corrections apply before command parsing except for pending answers and dictation. Conversation owns short-lived state. A pending callback accepts one literal answer for 60 seconds. A chain carries its remaining steps through that callback. The default hands-free idle window is 15 seconds and ending a session clears pending work. Explicit cancellation invalidates the plan token.

The registry uses ordered full matches. Quoted input and text payloads limit splitting. Plans accept up to six steps and check elapsed time before subsequent steps. The 90-second budget is not a hard kill for a blocking API. Results carry status, verification, action ID, intent, response, parameters, error and target. Older handlers often return strings, classified conservatively at dispatch. Asynchronous completion and cancellation vary by handler. See [the generated registry](action_registry.md).

The Windows grammar runs in a local Framework helper. Whisper transcribes accepted audio segments. The helper also exposes one-shot accessibility operations over stdin. App discovery uses a fixed PowerShell inventory plus App Paths. Per-process application metadata is refreshed on demand. SQLite retains configuration and usage statistics.

Regenerate inventories from the project root with `python -m tools.audit_actions` in the project environment. Review control mappings whenever Qt ordering changes.
