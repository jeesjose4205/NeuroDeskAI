# Current status · NeuroDesk AI / JARVIS

December 20, 2026. [Testing report](docs/testing_report.md) · [Command examples](docs/JARVIS_VOICE_COMMANDS.md) · [Control audit](docs/voice_command_coverage.md) · [Release steps](docs/installation.md#jarvis-helper-and-verification)

**Implemented and preview-tested.** The Desktop folder command now collects missing details and performs a verified filesystem operation. Chat without attachments and both voice entry points share the dispatcher. The unchanged PDF button test passes in preview after fixing font selection. All 17 new action tests passed. The preview registry has 75 handler families and 567 example utterances.

**Partially implemented.** Windows discovery returned 55 distinct targets. The button inventory identified 63 direct or review-gated controls and 20 more that require parameters out of 151. Desktop interaction, dictation, browser automation, project launch and hands-free operation need interactive verification. The helper compiled, but the Windows speech recognizer would not initialize. The production venv failed before Python startup. Neither requested release artifact exists.

**Final preview run.** 99 tests passed, 573 subtests passed and one test failed in 107.92 seconds. The remaining failure was tests/test_buttons.py::test_voice because sounddevice could not import a Python 3.11-compatible _cffi_backend. The 3.12 diagnostic probe enumerated devices independently. No test was removed or skipped. First show was 3.524 seconds with 90.6 MiB working set. See the testing report for measurement conditions.

Earlier checkpoints below are historical observations. Current results take precedence over previous counts and earlier reports of unavailable pytest tooling.

# Implementation checkpoints
[x] denotes a source milestone with targeted checks only. Release acceptance tracked separately.
- [x] 01 Environment, storage and configuration
- [x] 02 Shell and dashboard
- [x] 03 Monitor
- [x] 04 Router and files
- [x] 05 Tasks and utilities
- [x] 06 Voice
- [x] 07 Chat
- [x] 08 Documents
- [x] 09 Workflows and developer tools
- [x] 10 ML
- [x] 11 Integration and settings
- [x] 12 QA
- [x] 13 Packaging configuration, icon, five PowerShell scripts and documentation
- [ ] 13 Release binaries and clean-machine verification

## Action-first development

Reproduced the Desktop request reaching local chat and found a separate chat submit bypass. Offscreen Qt exposed zero font families and exported a PDF with zero text characters before merge. Explicit registration of the existing Windows font restored selectable text in the preview. Production verification remains pending.

The preview passed the unchanged documents button test and seven new execution tests using temporary folders. A read-only inventory returned 55 targets, including 45 shortcut targets and zero Store IDs in this session. Registered applications and Windows Known Folder locations are resolved on demand.

## JARVIS integration in progress

The Python 3.11 preview passed four targeted tests in tests/test_voice_commands.py. All 232 written examples matched their expected commands across 62 registry entries. Additional checks cover command chains, literal content, cancelling pending notes and mocked audio device discovery. These tests do not exercise speech recognition or physical devices.

The existing Qt shell, SQLite store, scoped files, Windows services and local AI remain in use. The production launcher still fails before Python initialization. The compiled .NET speech helper found the Windows English engine in inventory, but recognition initialization failed in this session. Wake and hardware behavior remain unverified. No microphone or startup preference was enabled.

## Production verification, December 20, 2026

**Release blocked.** This session cannot read or execute the full Python base referenced by the project venv. The base may work normally in the interactive Windows account. No alternate Python runtime was used.

### Current evidence

- The project venv points to CPython 3.12.10 x64 in `C:\Users\Jees\AppData\Local\Programs\Python\Python312`. Direct inspection returns Access denied. The venv launcher reports “No Python at” before even `-V` runs. Attempts to run pip check, pytest, PyInstaller, tools.check_local and tools.release therefore stopped before Python code ran.
- All 16 direct requirements including development packages have installed metadata. All 11,565 SHA-256 entries checked against RECORD across 55 distributions matched. The declared Python ranges permit 3.12. File integrity and static version inspection do not establish successful native imports.
- The local Ollama endpoint listed the existing qwen2.5:1.5b Q4_K_M model (986,061,892 bytes). A streaming POST to /api/chat with 2,048 context tokens returned 42 for 19 + 23 in 2.450 seconds, including 2.058 seconds of loading. The server unloaded after a 10-second keep-alive. A second stream was interrupted after two content chunks. With a five-second keep-alive, /api/ps was empty eight seconds later.
- Windows working sets during the second stream were 1,115,287,552 bytes for llama-server, 59,297,792 for ollama and 55,259,136 for ollama app. These are individual snapshots. NeuroDesk process memory remains unmeasured.
- The Whisper Base cache contains a readable 145,217,532-byte model plus config, vocabulary and tokenizer. SAPI listed David and Zira. Playback failed with 0x80070005 (access denied). No microphone recording or production recognition occurred.
- The stored confusion matrix has 57 correct predictions out of 60 across 20 classes. This confirms the saved report only. Production intent retraining, similarity, random forest ranking and isolation forest analysis await execution.
- All five PowerShell files parsed without syntax errors. Inno Setup 7 is installed in Program Files. Its output-disabled check reached installer.iss line 23 and failed because the PyInstaller folder was absent. Neither `dist\NeuroDeskAI\NeuroDeskAI.exe` nor `dist\NeuroDeskAI-Setup.exe` was produced. Sizes, packaged launch and installation remain unverified.

### Source changes awaiting runtime tests

- Run-local.cmd and scripts use the production venv. Speech uses direct production imports. No embedded speech worker is selected. Source project Python commands prefer the running environment.
- Selection prompts stay in the status bar and clear on navigation. The dashboard and floating reply are independent of these prompts.
- Chat checks installed Qwen before requesting a download, avoids concurrent downloads, rejects blank replies and cancels generation when deleting the active conversation. Low RAM mode defaults to 30 seconds of Ollama idle retention, limits context and output to 2,048 and 512 tokens, and releases idle Whisper weights before chat or summary generation.
- tests/test_buttons.py targets all 145 default page buttons using isolated data and controlled external effects. Functional execution in this session was **0 of 145**. No production pytest cases ran.
- tools.release consolidates dependency checks, import probes, pytest, source smoke, PyInstaller, packaged smoke, working-set reporting and Inno Setup. tools.check_local provides a separate interactive AI check. See [installation](docs/installation.md) and [developer guide](docs/developer.md).

### Remaining verification

Use a session with read and execute access to the original Python base. Run the following from the project root without changing execution policy.

```powershell
.\.venv\Scripts\python.exe -m tools.release test
.\.venv\Scripts\python.exe -m tools.check_local --microphone
.\.venv\Scripts\python.exe -m tools.release all
```

The microphone check plays a voice test and prompts for “hello world”. Verify the results, review native redistribution notices and check the installer on a clean account. Physical display, sustained idle, hotkeys, sleep/resume, tray, startup and approved external integrations still need interactive checks.

## Historical preview record

The following earlier results used other environments. They do not establish production acceptance.

### Completed in the continuation

- [x] Rechecked prior scripts, environment, installed packages and cached models. Preserved unrelated environments and the existing trained classifier.
- [x] Assembled a local .runtime312 from the available embedded CPython 3.12.11 and a verified signed 3.12 launcher. Created .check312 with pip 24.0 from an existing wheel. Verified the interpreter and pip and compiled all 30 Python files. The embedded standard library is incomplete.
- [x] Created .preview with read-only access to the existing Python 3.11.14 and Qt 6.8.3 installation. Reused compatible psutil 7.2.2, PDFium 5.13.0, python-docx 1.2.0 and typing-extensions locally. Verified live CPU, RAM, battery, storage, process and network counters. No packages or model files were downloaded.
- [x] Added a separate offline speech worker using locally copied Python 3.13 packages and the existing MySQL Workbench embedded 3.13 runtime. Enumerated 19 input endpoints. Loaded the cached 145,217,532-byte Whisper Base weights with CPU INT8 and transcribed 2 seconds of synthetic silence with no text returned. Added Tiny/Base selection, pause/resume, SAPI fallback, cancellation and offline status. Windows enumerated two SAPI voices.
- [x] Added real PDFium text extraction, scanned PDF OCR, PDF merge, validated page ranges, Qt PDF export and atomic document output. Verified PDF generation and round trip, merging and splitting, cancellation, invalid inputs, Tesseract, DOCX and TXT on temporary files.
- [x] Added QR generation fallback using the installed Node.js QR encoder, recent files, scoped natural file commands, routine scripts and recipes, progress history, separate mute/unmute, protected window control, owned-child force-close confirmation, and expanded preference reset.
- [x] Verified native Windows Job Object execution and cancellation on app-owned test children. Verified Core Audio mute query without changing audio. Script approvals include working folder and content digest. No personal-file deletion, real shutdown, restart, unrelated application termination or security policy change was tested.
- [x] Tested portable intent retraining, similarity, time-weighted usage recommendations and median absolute deviation anomaly detection. The full dependency set still selects scikit-learn first. The bundled baseline remains unchanged. 300 training and 60 held-out phrases, 20 categories, 57 correct. Accuracy 95%, macro precision 96.25%, macro recall 95%, macro F1 94.86%. No personal training data was seeded.
- [x] Fixed clipped audio selectors and organized workflows into tabs. Stopped the process sampler on page changes and deferred psutil import. Captured 13 pages at two Qt scales. All five PowerShell scripts parsed without syntax errors.
- [x] Final unittest discovery in .preview ran 65 tests in 27.767 seconds. All passed, zero skips and exit code 0. The earlier PDF and model skips are replaced with real supported implementations and tests. External integrations use controlled fixtures where appropriate. The production pytest runner and scikit-learn backends were unavailable.
- [x] Both python.exe and windowed pythonw.exe ran main.py --smoke successfully under .preview. The latest native module-entry-to-page-traversal smoke took 3.728 seconds. An earlier native smoke took 8.272 seconds. Startup varies. These checks do not include interpreter process creation, AI loading or normal onboarding.
- [x] At 100% and 125% scaling the final offscreen first shows took 3.671 and 3.667 seconds. Windows working sets were 87.4 and 89.1 MiB initially, 105.1 and 104.8 MiB after navigation. CPU time was 0.125 and 0.156 seconds over about four seconds on the dashboard. Both simulated 1366 x 768 and 1920 x 1080 checks reported no page-level horizontal overflow. Each run found 145 enabled page buttons and zero missing click connections. Controls that launch external actions have not all been exercised live.

