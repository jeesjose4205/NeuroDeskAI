# Installation and packaging

## Prerequisites

Use Windows x64 and full CPython 3.12. For an existing checkout verify `.\.venv\Scripts\python.exe -V` before running any installation commands. The selected interpreter must have access to its original base executable, DLLs and standard library.

On first setup only, use `scripts/setup.ps1` with a full CPython 3.12 installation and the optional `-Wheelhouse` path. When scripts are unavailable, provision the venv from a full installation and use `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` with an approved package source. Keep the environment local.

## Optional integrations

Tesseract can be on PATH or in its normal Program Files directory. Install the required language data. Voice recognition looks up the chosen Systran Faster-Whisper Tiny or Base model in the existing Hugging Face cache. TTS uses installed Windows voices. Enable desktop microphone access under Windows Privacy settings if needed. Ollama must expose its local API at 127.0.0.1 port 11434. The application does not start a server. Optional model downloads require explicit actions. Keep personal model caches outside the installation tree.

## Release procedure

1. From the root, run `.\.venv\Scripts\python.exe -m tools.release all`. No change to PowerShell policy is needed. Start with a clean output directory and preserve any previous release separately.
2. The runner checks package requirements and imports, runs pytest and a temporary-profile source smoke, generates the icon and collects notices. Review native redistribution terms and the resulting notices before distribution.
3. PyInstaller creates `dist/NeuroDeskAI/NeuroDeskAI.exe`. Keep its entire directory together. The runner starts the packaged program with `--smoke`, checks the exit status and completion report, and measures peak working set. Test a second account without Python separately.
4. The runner locates ISCC on PATH or in common Inno Setup 7 or 6 locations and builds `dist/NeuroDeskAI-Setup.exe`. Use Inno Setup 6.3 or later. Stage `build` stops after packaged testing. Stage `installer` checks an existing executable or builds if missing. Use `all` after editing source to avoid packaging an old build.
5. Test per-user installation, Start menu and optional desktop shortcuts, upgrade and uninstall. Close the app completely first. Disable Start with Windows before uninstalling. User data lives outside the program directory and is retained. No signing keys are included.


## JARVIS helper and verification

In normal Windows PowerShell at the project root, reuse the provisioned environment. Compile the Windows Framework helper before source use. The helper uses System.Speech, UIAutomationClient, UIAutomationTypes and WindowsBase from the installed Windows Framework.

```powershell
.\.venv\Scripts\python.exe -V
.\.venv\Scripts\python.exe -m tools.bridge
.\build\JarvisBridge.exe test
.\.venv\Scripts\python.exe -m tools.release test
.\.venv\Scripts\python.exe -m tools.check_local --microphone
.\.venv\Scripts\python.exe -m tools.release all
Get-Item .\dist\NeuroDeskAI\NeuroDeskAI.exe, .\dist\NeuroDeskAI-Setup.exe
.\dist\NeuroDeskAI\NeuroDeskAI.exe --smoke
```

The local microphone check plays speech and asks for “hello world”. The helper test uses synthetic voice. It does not prove wake accuracy. Build includes the helper and browser folder. For optional YouTube selection, load the browser directory as an unpacked Chromium extension after reviewing its permissions, then enable it under Settings → JARVIS. Verify on a clean Windows account outside the source tree before distribution.
