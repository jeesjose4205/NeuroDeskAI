import json, logging, os, sqlite3, threading
from contextlib import closing
from logging.handlers import RotatingFileHandler
from pathlib import Path

class Store:
    def __init__(self, root=None):
        self.root = Path(root or Path(os.environ["LOCALAPPDATA"]) / "NeuroDeskAI")
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(self.root / "desk.sqlite", check_same_thread=False)
        with self.conn:
            self.conn.execute("pragma journal_mode=WAL")
            version = self.conn.execute("pragma user_version").fetchone()[0]
            if version > 1:
                raise ValueError("Use the newer version of NeuroDesk to open this database.")
            if not version:
                self.conn.execute("create table if not exists records(name text primary key, value text not null)")
                self.conn.execute("pragma user_version=1")

    def get(self, key, default=None):
        with self.lock:
            row = self.conn.execute("select value from records where name=?", (key,)).fetchone()
            return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.lock, self.conn:
            self.conn.execute("insert or replace into records values(?,?)", (key,json.dumps(value)))

    def backup(self, path):
        with self.lock, open(path, "xb"), closing(sqlite3.connect(path)) as target:
            self.conn.backup(target)

    def reset_preferences(self):
        keys="""name theme browser tray startup minimized notifications animate voice top
        listen_key stop_key orb_size opacity low background interval CPU RAM Battery Disk
        retention memory private offline geometry floating_pos small quick float
        mute read_ai rate volume record_seconds mic_sensitivity mic speaker language
        whisper_size context output temperature stream unload_seconds model learning
        learning_anomaly clipboard_enabled clipboard_retention_hours weather_enabled
        wake_enabled mic_muted deep_sleep wake_chime auto_overlay continuous barge adaptive_noise
        wake_threshold wake_cooldown silence_ms follow_seconds address response_style voice_replies
        voice_history video_extension screen_access context_seconds voice_pitch audio_output vocabulary aliases app_folders app_launches jarvis_projects
        proactive spoken_alerts greet focus alert_cooldown quiet_start quiet_end
        spoken_reminders screenshot_folder approved_roots approved_scripts registered_apps
        routine_preferences recent_files""".split()
        with self.lock,self.conn:
            self.conn.executemany("delete from records where name=?",((k,) for k in keys))

    def close(self):
        with self.lock:
            self.conn.close()

def setup_log(root):
    logging.basicConfig(level=logging.WARNING, handlers=[RotatingFileHandler(
        root / "diagnostics.log", maxBytes=524288, backupCount=3)])
    for name in ("httpx","urllib3","huggingface_hub"):
        logging.getLogger(name).disabled = True
