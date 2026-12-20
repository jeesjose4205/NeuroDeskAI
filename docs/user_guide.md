# User guide

NeuroDesk AI is a Windows desktop app. After source setup run `Run-local.cmd`. It stores settings and app data locally. Keep it open or minimized to the tray for scheduled reminders.

## Main pages

- **Dashboard** shows CPU, memory, battery and storage, quick actions, and a command box. Customize the quick actions there.
- **AI Assistant** chats with a local Ollama model. Ollama and a supported local model must be installed and running. Model downloads are optional.
- **Voice Assistant** captures speech on demand and can speak replies using Windows speech. Microphone and speech dependencies may need setup.
- **File Manager** provides file search and supported file actions. Review the selected path before moving or deleting files.
- **Documents** reads text, Markdown, DOCX, PDF and common image files. Scanned PDFs and images need Tesseract OCR. It can export text and combine PDF pages.
- **System Monitor** shows system readings and processes. Monitoring can be limited by Low RAM mode.
- **Tasks & Reminders** creates, edits, filters, snoozes, completes and deletes reminders, and creates, pins, edits, searches and exports notes.
- **Automations** contains available desktop workflows. Actions depend on Windows permissions and installed applications.
- **Developer Tools** offers local coding utilities.
- **AI Memory** controls the app's stored personalization data.
- **Utilities** exposes local desktop utilities such as the clipboard, a QR generator and timers.
- **Activity History** lists recent app actions unless Private mode is enabled.
- **Settings** controls startup, tray behavior, notifications, monitoring, voice and privacy options.

Use Stop to cancel active work. The floating assistant can be enabled from the Profile menu.

## A first session

1. Choose **Customize** to hide unused dashboard shortcuts. Use the menu icon to collapse the navigation rail. At high display scaling, scroll down for the last actions.
2. In **File Manager**, approve a small working folder. Use **Approved folders** to return to it. Select files and choose an operation. Review the organization preview before confirming. Undo attempts the latest organization only and skips files that have changed. The **Find files** tab searches a chosen root recursively and can filter by minimum size and age.
3. In **Developer Tools**, add a trusted project directory. This does not run the project. Select it and choose Git → Status or review a launch command. The Stop command button only controls the app's own active job. Separately opened editors and interactive consoles remain yours to close.
4. In **Automations**, add favorite websites and choose Routine preferences. Edit Coding Mode to select your preferred project. Use the Add action, Configure and Move controls. Save a distinctive phrase and an optional shortcut, then select Run and inspect the action list. The example in workflow.json shows the stored structure. Recreate it in the editor.
5. Use **Tasks & Reminders → New task** to select a date and recurrence, or enter a natural command. Notes have their own tab. Snooze shifts the due time. Recurring reminders follow local system time.
6. For optional AI, choose Refresh on AI Assistant. Send with Enter and insert line breaks with Shift+Enter. Attach only intended files. To compare documents choose Compare files in Documents. To OCR part of the screen choose Read screen region, drag over the target or press Escape. Long summaries are limited to 32 chunks.
7. Click the floating orb to expand its panel. Drag it to move. Use the tray menu to restore the main window. Exit completely to stop the scheduler. Review permissions, retention and model controls under Settings.

Ctrl+Space starts a single listening session. Pause after speaking. Resolve shortcut conflicts in Settings. Use Stop to interrupt a job. Cancellation does not undo completed steps or close an external application already opened.

## Updated controls

Automations has Routines, Websites, Applications and Scripts tabs. Approve a specific Python or PowerShell file and a working folder before adding it to a routine. A changed file requires fresh approval. Review every path, command and working directory before accepting a run. Existing PowerShell execution restrictions still apply. Project recipes run in a Windows Job Object and display live output. Stop ends the owned job. It cannot reverse already completed steps.

Voice Assistant offers Tiny and Base. Use the cached Base on this computer. Find devices lists microphones and installed speech voices. Pause speech and Resume affect playback. The production environment runs speech directly on demand. It does not install additional speech models.

The Reset preferences button clears folder, application and script permissions as well as general, model and privacy preferences. It retains tasks, notes, conversations and routines. Reapprove dependencies before reusing saved routines.

## Hands-free commands

Enable background wake detection in Settings → JARVIS → Hands-free only after testing the microphone. Use Test Hey Jarvis for a non-executing check. Follow-up listening defaults to 15 seconds. Manual activation can continue a pending request. Say **Never mind** or use the visible Stop control. The default emergency shortcut is Ctrl+Alt+Esc. Check the settings for conflicts.

- Ask **Make a folder** and answer the name and location in order. **Change the name** works at the location prompt. Say **Open it** or **Create main.py inside it** after creating a folder.
- Say **Create a text file called Notes on Desktop**, then **Write Hello World inside it**. Writing requires an empty file. Use **Append more text to it** to retain existing content.
- Say **Refresh application index** after installing software. Under Conversation, add trusted app directories or enter aliases as comma-separated heard=registered pairs. Choose an ambiguous result by number.
- Register a project in Developer Tools. Configure its aliases, editor and approved recipes under JARVIS. Say **Open my VisionPath project**, then **Run it** and review the command.
- Say **Open YouTube and search for Malayalam songs**. **Play the first result** needs the optional extension. Check playback before using media controls.
- Say **Start dictation** with an accessible editor focused. Say **Stop dictation** to return to commands. A changed target stops dictation. Use manual input when a control cannot be verified.

See [supported examples](JARVIS_VOICE_COMMANDS.md) and [limitations](desktop_automation.md).
