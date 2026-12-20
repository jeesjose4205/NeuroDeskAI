# NeuroDesk AI

An Intelligent Voice-Controlled Desktop Assistant with Machine Learning and Personalized Task Automation.

NeuroDesk AI is a native Windows 11 application. It combines a local command bar, optional Ollama chat and push-to-talk dictation with task management, desktop automation, document processing and system monitoring. This checkout is a **source preview**. No packaged executable or installer has been validated. See [current status](PROJECT_STATUS.md) before deployment.

![Live dashboard captured by Qt](docs/screenshots/0-1.0.png)

## JARVIS action preview

Try **Create a folder on my desktop** in the dashboard, floating input or chat without attachments. Answer with a name, then say **Create a file inside it called Notes**. **How do I create a folder?** goes to local chat. The file actions work without Ollama. Windows may redirect your Desktop.

See [commands](docs/JARVIS_VOICE_COMMANDS.md), [control coverage](docs/voice_command_coverage.md), [desktop safety](docs/desktop_automation.md) and [test evidence](docs/testing_report.md). The optional wake detector requires an accessible Windows English recognizer and explicit permission in Settings.

## Start from source

Use the existing project-local x64 Python 3.12 environment on Windows. From the project root run

```powershell
.\.venv\Scripts\python.exe -V
.\.venv\Scripts\python.exe -m tools.release imports
.\.venv\Scripts\python.exe main.py
```

Double-click **Run-local.cmd** to use the same interpreter with console diagnostics. If the launcher reports “No Python at”, check access to the full installation named by `.venv\pyvenv.cfg`. A venv still needs its base interpreter. The launcher does not switch to another Python environment.

For a new checkout only, use `scripts/setup.ps1` with full Python 3.12 x64 and an approved package source. See [installation](docs/installation.md). Skip setup when the environment is already provisioned. The first-run wizard is optional. Try `check RAM`, `calculate 15% of 240` or `remind me to stretch in 20 minutes`.

## Features and components

- PySide6 Widgets, custom Qt painting, two dark themes, animated orb, floating assistant, system tray and global shortcuts.
- SQLite settings, local conversations, explicit memory, tasks, notes, approved folders and backups.
- Allowlisted Windows actions, scoped file operations, editable routines, project launchers, Git and live command output. Use trusted projects only.
- Windows API resource counters and psutil, bounded graphs, utilization warnings and optional local learning.
- CPU INT8 Faster-Whisper Tiny or Base, SoundDevice and Windows SAPI. Use **Voice Assistant → Find devices**. Whisper first uses the Hugging Face cache. **Download** requests roughly 75 MB for Tiny or 150 MB for Base in a full installation.
- Install [Ollama](https://ollama.com/) separately. Start it, choose **AI Assistant → Refresh** and select the installed model. Use **Get Qwen** only if missing. Allow roughly 1 GB if uncached. Chat uses only the local loopback endpoint. No model loads on startup.
- Tesseract and Pillow for OCR, PDFium for PDF reading and page operations, python-docx and Qt PDF export. Tools include calculator, converter, stopwatch, timer, QR and password generators, optional clipboard history and opt-in city weather.

## Development commands

```powershell
.\.venv\Scripts\python.exe -m tools.release test
.\.venv\Scripts\python.exe -m tools.check_local
.\.venv\Scripts\python.exe -m tools.release all
```

The local check uses existing models, plays a test phrase and runs synthetic speech inference. Add `--microphone` to check a spoken phrase instead. The release command runs tests, builds the PyInstaller folder, checks the packaged startup and compiles the installer with Inno Setup. These direct commands work without enabling PowerShell scripts. See [current results](PROJECT_STATUS.md).

## Documentation

[Installation and packaging](docs/installation.md) · [User guide](docs/user_guide.md) · [Commands](docs/command_reference.md) · [Privacy](docs/privacy.md) · [Troubleshooting](docs/troubleshooting.md) · [Architecture](docs/architecture.md) · [Database](docs/database.md) · [ML training](docs/machine_learning.md) · [Development](docs/developer.md) · [License review](LICENSES.md)

The [screenshots](docs/screenshots) use a temporary empty profile and live resource counters. They are Qt renders at two simulated display scales. The [status checklist](PROJECT_STATUS.md) records missing dependencies, unverified hardware integrations and remaining gaps.
