# Privacy

NeuroDesk AI is designed for local desktop use. Its settings, reminders, notes, activity and memory are stored in a local SQLite database under the app data directory. Diagnostics are written to a rotating local log.

The local AI chat uses Ollama at `127.0.0.1:11434`. Model downloads require network access unless disabled in Settings. Weather or model download features may also use network access when enabled. Voice transcription uses a local Whisper model. If its model is not already present, downloading it requires network access unless offline mode is selected.

Push-to-talk captures on request. Enabling wake detection permits background microphone capture even while minimized. A bounded in-memory buffer feeds the local Windows grammar and accepted speech reaches Whisper. Disable wake detection or enter deep sleep to stop background capture. Speech output uses Windows SAPI. Documents and files are processed from paths selected on the computer. Exported notes and documents are written to the destination the user chooses.

Private mode suspends activity logging, voice and chat history, memory and learning. Existing database records are not thereby erased. Use the app's clear controls to remove supported stored records. Deleting the database removes local app data and settings.

Clipboard history and usage learning are opt-in. Clipboard filtering is heuristic. Keep it disabled when handling sensitive material. The local database and user backups are unencrypted. Private mode still permits explicit changes such as saving tasks, notes or settings. Private conversations can remain in the current process until exit. Do not paste passwords or tokens into any assistant field.

Browser navigation sends a user-selected address or query to the browser. Weather lookup sends a manually entered city and its resolved coordinates to Open-Meteo. Offline mode blocks in-app weather refresh and model download buttons. It does not block the browser or network access by independently launched tools. Keep Ollama configured for local models. Model output is displayed as data and is never executed as a command.

Only run project commands in trusted repositories. A familiar command such as npm start can run arbitrary code supplied by the project. The execution confirmation is a trust decision. Read the program and working directory carefully. Screen and audio input are initiated on request. No raw recordings are saved by the capture code.

## Preview implementation notes

Approved scripts are local trust decisions. The application records path, working directory, file identity and a SHA-256 digest. It checks the script again before launch. Dependencies imported by a script and project files can still change. Production speech uses Windows SAPI. The fixed PowerShell fallback receives speech data through a private pipe if pywin32 is missing. No system policy changes are made.

## JARVIS data and permissions

Hands-free transcript history is optional. Manual voice input retains recent non-private transcripts. Dictation segments are excluded from both histories. Actions and prompts can still be visible on the dashboard, overlay and desktop. Use mute around other people. A wake phrase does not authenticate a speaker.

Naming a Windows personal folder authorizes a scoped creation or opening there without enrolling it for recursive search. Search and organization use approved roots. Recent paths live in session memory. File creation refuses existing targets. Deletion requires a timed dialog and uses the Windows Recycle Bin.

The app index reads Start Menu, desktop shortcut, registry and configured app metadata. Discovered launch targets are cached in memory. Outside Private mode, dynamic launch counts and timestamps are stored by target in SQLite. URLs and search terms go to the selected browser and provider. The optional extension sends candidate YouTube video IDs and the matching query to a one-use loopback listener. Enable it only if you want that behavior.

Accessibility actions inspect the foreground control on demand. Password flags and title checks are imperfect. Avoid private windows, payments and credentials. OCR can see sensitive visible content. Hide it before granting screen access. Explicit speech output can be audible to others.
