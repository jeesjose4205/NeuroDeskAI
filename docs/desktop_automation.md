# Desktop automation in NeuroDesk AI

## Target selection

Start Menu and Desktop shortcuts with direct EXE targets and no arguments, App Paths, eligible Store identifiers, configured directories and registered applications feed the index. Entries are deduplicated by launch target. Fixed launchers and registered project profiles have priority. Partial and fuzzy matches require a numbered choice. Discovery is local and can vary with account permissions. Indexing does not verify launchability. Only approve trusted directories.

## Desktop editing

Interaction.cs uses Windows UI Automation for focused fields and named controls. It checks the window, process, focus, password flag and common sensitive titles. The supported process list covers Notepad, WordPad, Word, VS Code, Brave, Edge, Chrome and Firefox. Actual controls must expose compatible patterns. Native Notepad editing uses a bounded replace-selection message and rejects an existing selection. Other compatible value fields append to their current contents. Dictation binds to the window and runtime control ID. Read-back can be inconclusive, so never repeat an uncertain insertion automatically.

Click commands recognize Save, Next, Cancel, Search and File. They require review. Multiple matching controls stop the request. Keyboard commands send fixed shortcuts and cannot prove the application accepted them. No coordinate guessing or automatic elevation is implemented. Keep the target in front. Never use dictation in a terminal, payment form or authentication flow. Live cross-app behavior is pending validation.

## Limits

There is no general-purpose autonomous desktop agent. OCR is for on-demand reading. It does not click controls. Generated document text is data. Bulk creation and recycling require explicit dialog review. The project runner accepts predefined recipes and only manages owned processes. The browser extension selects candidate IDs and cannot guarantee autoplay. A process request or URL dispatch is weaker evidence than a verified foreground window or visible playback.
