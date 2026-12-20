# NeuroDesk AI voice control audit

The offscreen default profile exposes 151 enabled, labelled page buttons including JARVIS tool buttons.
63 of 151 (41.7%) have a direct or confirmation-gated route. Including 20 parameter-dependent routes gives 83 of 151 (55.0%). 64 require manual interaction and 4 are input triggers. The denominator includes input triggers. This measures command reachability by source inspection, not microphone accuracy or successful live execution.

The inventory comes from Qt widget order. Review mappings after page changes. A route can require an existing selection, configured project, active job or enabled preference. A phrase next to a manual control opens a dialog or requires mouse or keyboard work. Monitoring is listed separately with no button count. Navigation, form fields, tray, onboarding, dynamic menus and custom routines are outside this button metric. The registry audit covers additional command families.

## Dashboard

Control | Classification | Example or starting command
---|---|---
Activate Jarvis | Not applicable | —
Send | Not applicable | —
Stop | Voice accessible | stop
Customize | Requires manual interaction | customize dashboard
Open VS Code | Voice accessible | open VS Code
Open Browser | Voice accessible | open browser
Take Screenshot | Voice accessible | take screenshot
Find File | Requires clarification | find my resume
System Check | Voice accessible | system check
Create Reminder | Requires clarification | create reminder
Read PDF | Requires manual interaction | read PDF
Start Coding | Voice accessible | start coding mode
Open Downloads | Voice accessible | open downloads
New Note | Requires clarification | create a new note

## JARVIS

Control | Classification | Example or starting command
---|---|---
Refresh | Voice accessible | refresh models
Unload | Voice accessible | unload model
Get Qwen | Requires manual interaction | —
New | Voice accessible | new conversation
Rename | Requires manual interaction | rename chat
Delete | Requires manual interaction | —
Export | Requires manual interaction | export chat
Find | Requires manual interaction | —
Regenerate | Voice accessible | regenerate
Copy last | Voice accessible | copy last answer
Read last | Voice accessible | read last answer
Attach | Requires manual interaction | attach files
Remove attachment | Voice accessible | remove attachment
Copy | Requires manual interaction | —
Send | Not applicable | —
Stop | Voice accessible | stop

## JARVIS Voice

Control | Classification | Example or starting command
---|---|---
Activate Jarvis | Not applicable | —
Stop | Voice accessible | stop
Test voice | Voice accessible | test voice
Pause speech | Voice accessible | pause speaking
Resume | Voice accessible | resume
Download | Requires manual interaction | —
Find devices | Voice accessible | find devices
Clear | Requires manual interaction | —

## File Manager

Control | Classification | Example or starting command
---|---|---
Search | Requires clarification | find my resume
Stop | Voice accessible | stop
Open containing folder | Requires manual interaction | open containing folder
Approve folder | Requires manual interaction | approve folder
Approved folders | Requires manual interaction | approved folders
Up | Voice accessible | up one folder
Open | Requires clarification | open the first one
Recent files | Requires manual interaction | recent files
Refresh | Voice accessible | refresh files
Preview organization | Voice accessible with confirmation | organize my downloads folder
Undo | Voice accessible with confirmation | undo organization
Find duplicates | Voice accessible | find duplicate files
Stop duplicate scan | Voice accessible | stop
Recycle | Voice accessible with confirmation | delete this file
New folder | Requires clarification | create a folder
Rename | Requires clarification | rename it
Bulk rename | Requires manual interaction | bulk rename
Copy files | Requires clarification | copy this file to Desktop
Move files | Requires clarification | move this file to Documents
Create ZIP | Requires manual interaction | create zip
Extract ZIP | Requires manual interaction | extract this zip file
Screenshot folder | Requires manual interaction | choose screenshot folder

## Documents

Control | Classification | Example or starting command
---|---|---
Read screen region | Requires manual interaction | read screen region
Save screen region | Requires manual interaction | capture region
Open | Requires manual interaction | open a document
Next | Voice accessible | next document
Read aloud | Voice accessible | read aloud
Stop | Voice accessible | stop
Summarize | Voice accessible | summarize document
Compare files | Requires manual interaction | compare files
Merge PDFs | Requires manual interaction | merge these PDFs
Split PDF | Requires manual interaction | split PDF
Export | Requires manual interaction | export document

## System Monitor

Control | Classification | Example or starting command
---|---|---
Live counters | Voice accessible | Check RAM, check CPU, check battery

## Tasks & Reminders

Control | Classification | Example or starting command
---|---|---
Load selected note | Requires manual interaction | load selected note
Save changes | Requires manual interaction | —
Toggle pin | Requires manual interaction | toggle pin
Export notes | Requires manual interaction | export notes
Delete selected note | Voice accessible with confirmation | delete note abcdef12
New task | Requires clarification | remind me to study at 7 PM
Edit | Requires manual interaction | edit selected task
Snooze 10 min | Voice accessible | snooze for 10 minutes
Complete | Requires clarification | mark my assignment as completed
Cancel | Requires manual interaction | —
Delete | Voice accessible with confirmation | delete reminder abcdef12

## Automations

Control | Classification | Example or starting command
---|---|---
Approve script | Requires manual interaction | approve script
Remove script approval | Requires manual interaction | —
Register app | Requires manual interaction | register app
Launch app | Requires clarification | open Notepad
Remove app | Requires manual interaction | —
Add or edit favorite | Requires manual interaction | add favorite
Open favorite | Requires clarification | open favorite Portfolio
Copy link | Requires manual interaction | copy favorite link
Remove favorite | Requires manual interaction | —
Search browser | Requires clarification | search google for AI
New routine | Requires manual interaction | new routine
Edit | Requires manual interaction | edit routine
Run | Requires clarification | run routine Morning Routine
Cancel routine | Voice accessible | cancel routine
Remove routine | Requires manual interaction | —
Routine preferences | Requires manual interaction | routine preferences

## Developer Tools

Control | Classification | Example or starting command
---|---|---
Add project | Requires manual interaction | register project
Remove project | Requires manual interaction | —
Open folder | Voice accessible | open the project folder
Git | Voice accessible | check git status
Run command | Voice accessible with confirmation | run my project
Stop command | Voice accessible | stop the server
Open in VS Code | Requires clarification | open VisionPath AI in VS Code
Open PowerShell | Voice accessible | open powershell here
Open Codex CLI | Voice accessible with confirmation | open Codex in this project
Copy output | Voice accessible | copy project output
Explain output | Voice accessible with confirmation | explain this terminal error

## JARVIS Memory

Control | Classification | Example or starting command
---|---|---
Add memory | Requires clarification | remember my name is Jees
Edit | Requires manual interaction | edit memory
Forget | Voice accessible with confirmation | forget my name
Refresh | Voice accessible | refresh memories

## Utilities

Control | Classification | Example or starting command
---|---|---
Get current conditions | Requires manual interaction | —
Clear clipboard history | Requires manual interaction | —
Preview QR | Requires manual interaction | preview qr
Save QR code | Requires manual interaction | save qr code
Generate password | Requires manual interaction | —
Start timer | Requires clarification | start a five-minute timer
Pause or resume timer | Voice accessible | pause timer
Reset timer | Voice accessible | reset timer
Start or pause stopwatch | Voice accessible | start a stopwatch
Reset stopwatch | Voice accessible | reset stopwatch
Record lap | Voice accessible | record lap
Calculate | Requires clarification | calculate 2 + 7
Clear calculation history | Requires manual interaction | —
Convert | Requires clarification | convert 5 km to m

## Activity History

Control | Classification | Example or starting command
---|---|---
Clear | Requires manual interaction | —

## Settings

Control | Classification | Example or starting command
---|---|---
Help | Voice accessible | open help
Troubleshooting | Voice accessible | open troubleshooting
Licenses | Voice accessible | show licenses
Open data and logs | Voice accessible | open data and logs
Train or retrain models | Requires manual interaction | —
Analyze latest resource sample | Voice accessible | analyze resource sample
View intent confusion matrix | Voice accessible | show confusion matrix
Clear learning data | Requires manual interaction | —
Clear chats | Requires manual interaction | —
Clear explicit memories | Requires manual interaction | —
Clear approved roots | Requires manual interaction | —
Windows microphone permissions | Voice accessible | open microphone permissions
Back up database (unencrypted) | Requires manual interaction | —
Show / hide floating assistant | Voice accessible | show the floating assistant
Voice settings | Voice accessible | open voice settings
Local AI settings | Voice accessible | open Jarvis
Reset preferences and exit | Requires manual interaction | —
Refresh application index | Voice accessible | refresh application index
Add trusted app directory | Requires manual interaction | —
Clear conversation context | Requires manual interaction | —
Configure a registered project | Requires manual interaction | —
Test Hey Jarvis | Requires manual interaction | —
Microphone, language, Whisper and voice | Voice accessible | open voice settings
