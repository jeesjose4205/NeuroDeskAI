# Troubleshooting

- **Python is missing or access is denied.** Run `py -0p` and `py -3.12 -V`. Use an accessible, full x64 CPython 3.12 installation. The embedded interpreters in other applications are unsuitable as venv bases.
- **Scripts are disabled.** Use the direct commands in README. Leave machine execution policy untouched. For managed devices use your approved software installation channel.
- **pip cannot fetch packages.** Check authorized network access, your normal cache or an approved offline wheel directory. A wheel for a different Python ABI may be unusable. Use pip check after installation.
- **No chat response.** Verify the Ollama service is running locally and use Refresh. Select an installed local model. Reduce output and context or close other large applications. Check Settings → Diagnostics for missing features.
- **No speech.** Check desktop microphone permissions and device availability. Use Find devices, select the input, clear the language for auto-detection and check the Base cache. Resolve shortcut conflicts under General. Unmute speech and test the selected SAPI voice.
- **No OCR.** Check `tesseract --version`, English language data and source resolution. Scanned PDF pages also need PDFium. Decrypt password-protected documents using their authorized source application first.
- **No reminder.** Confirm the application is still running, tray monitoring is unpaused, Windows notifications are allowed and the system clock is correct.
- **Folder refused.** Choose a local working directory explicitly. Roots, system locations, links and reparse points are restricted. Use a different name for conflicting files.
- **Build or installer fails.** Check dependency imports, the Qt platform plugin, packaged data and ISCC availability. See installation.md. Do not publish a failed or unreviewed build.

The rotating diagnostics log is available under Settings → Diagnostics. Error reports omit full tracebacks from normal dialogs. Remove personal paths and content before sharing logs.

## Production launcher

If the venv reports “No Python at”, inspect `.venv\pyvenv.cfg`. The launcher delegates to the full Python installation in that directory. A restricted session may fail even when the same command works in the interactive account. Use a session with ordinary read and execute access to the verified base. Do not change Windows security policy.

SAPI may enumerate voices while denying synthesis. A successful voice list alone does not verify playback.

## JARVIS diagnostics

- **The assistant explains a command.** Use the current build with no chat attachments. If the status says Waiting for input, answer or cancel before starting a new request. Check the recognized transcript and speech corrections.
- **No wake response.** Run the helper test in [Installation](installation.md). Check Windows English speech support, microphone privacy settings, the selected device, mute and deep sleep. An installed voice alone cannot establish recognition support.
- **No audio.** Check Windows default output, select it again under Conversation and try Test voice. Speech failures appear on the voice panel and status bar. The last text result stays visible.
- **Blank or unsearchable PDF.** The offscreen Qt platform may enumerate no fonts. Export registers an installed Windows font when needed. Verify access to Segoe UI or Arial and rerun the original Documents button test.
- **A folder is unavailable.** Check the named Windows location, file permissions and redirection. The path guard rejects links and reparse points including some cloud placeholders. Use an approved local folder.
- **Typing fails.** Refocus a supported non-password editor. Check the actual text before retrying because some controls accept an edit but deny read-back.
