# NeuroDesk AI testing report

December 20, 2026 · Windows source preview

## Findings

The original spoken Desktop request matched neither the old registry's “create a folder called …” pattern nor the legacy “create folder …” syntax. The next fallback called ask_ai. Chat submit also had a direct model path. Push-to-talk ended the conversation before each manual recording. An isolated replay observed the original call to local chat. Chat without attachments, the command bar, floating input and both speech paths now dispatch via Window.command. Manual listening retains pending context.

PDFium reported zero text characters in the source PDF before any merging. Offscreen Qt listed zero font families. Registering the installed Segoe UI font restored searchable text. Export now tries Segoe UI and Arial if no font resolves, and fails explicitly if neither is available. The original tests/test_buttons.py assertion is unchanged. A new test checks two distinct exports, merged contents and the second page in isolation.

## Final preview result

99 passed, 573 subtests passed, 1 failed in 107.92 seconds. The run included 82 passing pre-existing tests, all 17 new action tests and one pre-existing failure in tests/test_buttons.py::test_voice. The device mock could not load sounddevice because the preview lacks a compatible _cffi_backend. No assertions were removed and no test was skipped. The 573 subtests include the 567 routing examples. The production result is unknown.

## What ran

- **Functionally verified** in the existing Python 3.11.14 preview with offscreen Qt, temporary profiles and a restricted import path for pytest tooling from the existing venv. The 17 tests in tests/test_actions.py passed. The original PDF button test passed. The production interpreter did not run.
- **Parsing** covered 567 distinct example phrases across 75 handler families. These include navigation and clarification. The command count is not a count of successful operations. The 151-control audit covers the default enabled buttons only. See [coverage](voice_command_coverage.md).
- **Filesystem** tested temporary redirected Desktop and Downloads locations, name and location follow-up, exact spoken response passed to the speech service, verified creation, literal contents, non-overwriting edits, rename, copy, move, batch approval, collisions, invalid names, mock permission denial and cancelled or expired requests. The actual Known Folder API resolved Desktop, Downloads, Documents, Music and Videos. Pictures was unavailable. No personal files were used for these tests.
- **Documents** exercised PDF export, text extraction, merge and split, DOCX extraction and XLSX header XML. Generated draft content used a fixture. Opening in Microsoft Office remains unverified.
- **Local AI** used the installed Qwen2.5 1.5B via loopback to convert an unfamiliar Campus request into a folder proposal with Desktop location. This probe performed no write. The test rejects incorrect action IDs, invented names, invalid paths and extra fields. Read-only SQLite inspection found schema version 1 and 13 profile records. Tests wrote separate databases.
- **Application discovery** counted 55 distinct targets in this session, including 45 shortcut targets and zero Store IDs. This is a filtered inventory, not the total installed program count. Launch, app choice, alias and window behavior used controlled fixtures. Neither live Notepad editing nor all application launches were verified.
- **GUI** compiled the native speech and accessibility helper. Verified all 13 pages in source smoke. A hidden Qt window answered injected battery and RAM questions with actual readings and remained hidden. Snapshot values were 100% battery, 79% memory usage and 1.60 GB available. With a temporary Desktop, the hidden window also resumed a three-step request after asking for a name. It created Group Project and main.py. The Explorer launch was intercepted.
- **Voice** tested synthetic frame gating, the confidence threshold, transcript dispatch and speech callbacks. The existing incomplete 3.12.11 diagnostic runtime enumerated 11 inputs, two voices and a cached Base model. It lacks unittest and cannot load the production Qt binding. The Windows grammar helper test reported unavailable speech recognition. No live microphone, successful playback, wake accuracy or simultaneous interruption was demonstrated.
- **Browser** verified URL construction for YouTube including the search query. Node syntax checks passed for both extension scripts. Real result selection, advertisement filtering, tab control and playback still require a live browser.
- **Performance** measured a 3.524 s first show and 90.6 MiB working set with low RAM mode, temporary data and offscreen Qt. After visiting the pages the process used 95.1 MiB. The dashboard consumed 0.094 CPU seconds over 5.009 elapsed seconds. A separate smoke run completed in 3.287 s. These short process measurements exclude launching the interpreter, wake monitoring, loaded AI models and sustained idle behavior.

## Source changes

| Files | Responsibility |
|---|---|
| app/commands.py, router.py, window.py, conversation.py, intelligence.py | Dispatch, clarification, command chains, context, voice and chat integration, status and speech error reporting |
| app/action_files.py, desktop.py, ai_docs.py, sheet.py | Named and scoped paths, creation and edits, archive requests, file verification, PDF font handling and XLSX output |
| app/app_index.py, jarvis_settings.py, store.py | Windows inventory, user aliases, directories, vocabulary, refresh controls and preferences |
| app/interaction.py, native/Interaction.cs, native/JarvisBridge.cs | Foreground UI Automation and dictation |
| app/design.py, page_actions.py | Microphone level history and reuse of selected Qt actions |
| app/proposals.py | Local constrained creation proposal and review |
| tools/bridge.py, release.py, audit_actions.py | Helper compilation, bundled examples and source audits |
| tests/test_actions.py, voice_commands.tsv | Execution and regression tests and expanded examples |

## Remaining acceptance work

The release command stopped before initialization because this session cannot access the base interpreter referenced by .venv. No installer or standalone executable exists. No dependencies or models were downloaded. See [local verification commands](installation.md#jarvis-helper-and-verification).

Run the seven acceptance scenarios with disposable files and windows. Confirm Notepad target selection, use a trusted test project and review its run command, try the optional browser extension, verify the tray stays hidden and validate the actual microphone, speaker, stop shortcut, sleep recovery and clean-account packaging. Use the Windows account that owns the existing Python installation.

Remaining limitations include manual dialogs, incomplete application-specific UI support, unsupported multi-step combinations, limited parameter follow-ups, no general OCR clicking, and legacy results with no verified postcondition. Large copies and some archive operations still require File Manager. Language model interpretation is limited to reviewed folder and file proposals. Generated document types are limited. No claim of full voice coverage or production readiness is made.
