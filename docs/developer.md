# Developer guide

Use the project venv and PowerShell commands in the README. For new UI work, keep Qt changes on the main thread. Use Window.run for blocking work. Workers accept a cancellation event and a progress function. Progress and successful results are queued to Qt. Cancellation suppresses pending callbacks. Avoid acquiring UI objects from worker threads.

Add commands in app/router.py and register narrowly scoped handlers. Never dispatch generated text, file contents or transcripts of assistant output as executable code. Keep permission checks adjacent to each sensitive action. Verify negative cases with temporary files and mocked external effects.

## Tests

Run `.\.venv\Scripts\python.exe -m tools.release test` for dependency checks, pytest and a source smoke. The pytest-qt cases in `tests/test_buttons.py` need pytest discovery. Run `main.py --smoke` in a separate process to exercise a temporary profile and visit all pages. Smoke mode suppresses the onboarding wizard, hotkeys and tray. Do not perform shutdown, live deletion or unrelated process termination as a test.

To update screenshots and working-set observations, set QT_QPA_PLATFORM to offscreen in a temporary PowerShell session, set QT_SCALE_FACTOR to 1 or 1.25 and run `.\.venv\Scripts\python.exe -m tools.inspect_ui`. The script reserves 72 physical pixels for window chrome and the taskbar, iterates 1366×768 and 1920×1080 screen scenarios and saves laptop captures in docs/screenshots. It reads local Windows fonts without redistributing them. Review screenshots for personal information before sharing.

Run a second native launch and test on real displays. Record cold startup, idle CPU over several minutes and peak memory with actual local AI. The short synthetic run in this checkout does not characterize sustained performance.

## Functional checks

The button suite targets 145 enabled page buttons using fresh profiles and temporary files. It checks widget state, generated files, dialog requests, validation and dispatch. External launches, destructive confirmations, captured speech, clipboard writes and AI responses use controlled fixtures. The system monitor has no page buttons. Tests in test_ml.py cover the serialized classifier, retraining, usage ranking, anomaly detection and similarity. Keep tools.train separate because it replaces baseline artifacts.

Use `.\.venv\Scripts\python.exe -m tools.check_local` for live Qwen chat, SAPI playback, audio device checks and synthetic Whisper inference. With `--microphone` say “hello world” at the prompt. The recording stays in memory and bypasses command execution. Missing models cause a failed check with no download.
