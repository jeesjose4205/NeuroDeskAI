# Local database

The application creates %LOCALAPPDATA%\NeuroDeskAI\desk.sqlite on first use. SQLite schema version 1 uses WAL journaling and a records table. A text primary key identifies each document and a JSON value holds its state. The store uses parameterized SQL, a reentrant lock and transactions on writes. The schema version is stored in PRAGMA user_version. A newer schema refuses to open with older code.

| Record group | Examples |
| --- | --- |
| Profile and configuration | name, theme, geometry, quick, low, mic, speaker, model, private |
| Assistant | chats with nested messages, transcripts, explicit_memories |
| Planning | reminders with Unix due timestamps and recurrence, notes |
| Automation | registered_apps, favorites, routines with ordered steps, routine_preferences, projects |
| Files and activity | approved_roots, organize_undo, activity, clipboard_history |
| ML | intent_model, intent_evaluation, learning_launches, learning_usage, learning_recommendations |

Use Settings → Privacy to back up to a new file. SQLite backup includes committed WAL changes. The backup contains private data in plaintext. To restore, exit every instance, preserve the entire current data folder, and place a known-good backup as desk.sqlite in a fresh folder at the same path. Never combine WAL or SHM files from different snapshots.

For schema changes, add an incremental migration under the initialization transaction, test it with a prior-version copy and advance the version only after successful conversion. Each collection is written as a whole. Read-modify-write operations belong on the UI thread.

## Preview implementation notes

Additional records include recent_files, approved_scripts and routine_preferences. Resetting settings deletes preference keys in a transaction. Existing content records remain available. Recheck approvals and clear any sensitive saved information before sharing a backup.
