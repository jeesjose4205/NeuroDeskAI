from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from app.desk_files import (
    bulk_rename_plan, copy_file, create_zip, destination_path, duplicates, extract_zip,
    move_file, organize_plan, safe_component, validated,
)
from app.desk_dev import project_command, project_type, script_command, script_record, stream_project
from app.desktop import (
    app_executable, handle, open_file, recent_files, routine, routine_step, routine_trigger,
    store_memory, website,
)


class DesktopTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.folder = self.base / "Approved"
        self.folder.mkdir()
        self.roots = [str(self.folder)]

    def test_scoped_paths(self):
        for bad in ("..", "CON.txt", "name. ", "file:stream", "sub/file"):
            self.assertFalse(safe_component(bad))
        with self.assertRaises(ValueError):
            validated(self.base, self.roots)
        with self.assertRaises(ValueError):
            validated(self.folder / ".." / "outside", self.roots, missing=True)
        protected = self.folder / ".git"
        protected.mkdir()
        with self.assertRaises(ValueError):
            validated(protected, self.roots)

    def test_organize_undo_and_duplicates(self):
        for name in ("a.txt", "b.txt"):
            (self.folder / name).write_text("same", encoding="utf-8")
        groups = duplicates(self.folder, self.roots, Event(), lambda _: None)
        self.assertEqual([{"a.txt", "b.txt"}], [set(group) for group in groups])
        plan = organize_plan(self.folder, self.roots)
        self.assertEqual(2, len(plan))
        for source, destination in plan:
            move_file(source, destination, self.roots)
            self.assertTrue(Path(destination).is_file())
            move_file(destination, source, self.roots)
            self.assertTrue(Path(source).is_file())
        (self.folder / "Documents" / "a.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(ValueError):
            move_file(*plan[0], self.roots)

    def test_zip_round_trip_and_traversal(self):
        source = self.folder / "file.txt"
        source.write_text("example", encoding="utf-8")
        archive = self.folder / "example.zip"
        create_zip(archive, [source], self.roots, Event())
        dest = self.folder / "Extracted"
        extract_zip(archive, dest, self.roots, Event())
        self.assertEqual("example", (dest / "file.txt").read_text(encoding="utf-8"))
        malicious = self.folder / "unsafe.zip"
        with ZipFile(malicious, "w") as zip_file:
            zip_file.writestr("../outside.txt", "ignored")
        with self.assertRaises(ValueError):
            extract_zip(malicious, self.folder / "Unsafe", self.roots, Event())
        self.assertFalse((self.folder / "Unsafe").exists())

    def test_cancelled_zip_removes_partial_archive(self):
        source = self.folder / "file.txt"
        source.write_text("example", encoding="utf-8")
        archive = self.folder / "example.zip"
        cancel = Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            create_zip(archive, [source], self.roots, cancel)
        self.assertFalse(archive.exists())

    def test_copy_and_bulk_rename_conflicts(self):
        source = self.folder / "photo.jpg"
        source.write_bytes(b"data")
        other = destination_path(self.folder, "New folder", self.roots)
        other.mkdir()
        destination = destination_path(other, source.name, self.roots)
        copy_file(source, destination, self.roots, Event())
        self.assertEqual(b"data", destination.read_bytes())
        destination.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            copy_file(source, destination, self.roots, Event())
        self.assertEqual(b"keep", destination.read_bytes())
        plan = bulk_rename_plan([source], "Trip", self.roots)
        self.assertEqual([(source, self.folder / "Trip 01.jpg")], plan)
        plan[0][1].touch()
        with self.assertRaises(FileExistsError):
            bulk_rename_plan([source], "Trip", self.roots)

    def test_organizer_distinguishes_installers_programming_and_videos(self):
        categories = {"setup.msi": "Installers", "test.py": "Programming",
                      "demo.mp4": "Videos", "unknown.abc": "Others"}
        for name in categories:
            (self.folder / name).touch()
        actual = {Path(source).name: Path(dest).parent.name
                  for source, dest in organize_plan(self.folder, self.roots)}
        self.assertEqual(categories, actual)

    def test_project_detection_and_command_allowlist(self):
        (self.folder / "package.json").write_text(
            '{"dependencies":{"expo":"1"}}', encoding="utf-8",
        )
        (self.folder / "main.py").touch()
        self.assertEqual(["Python", "Node.js", "Expo"], project_type(self.folder))
        with self.assertRaises(ValueError):
            project_command("python -c arbitrary")
        with patch("app.desk_dev.tool_executable", return_value=r"C:\Program Files\Node\npm.cmd"):
            command = project_command("npm run dev")
        self.assertIn(" /d /s /c ", command)
        self.assertIn("npm.cmd", command)

    def test_project_stream_and_cancel_owned_job(self):
        class Job:
            def __init__(self):
                self.stdout = StringIO("line 1\nline 2\n")
                self.terminated = False
                self.closed = False

            def poll(self):
                return 0

            def terminate(self):
                self.terminated = True

            def close(self):
                self.closed = True

        job = Job()
        lines = []
        with patch("app.desk_dev.WindowsJob", return_value=job):
            result = stream_project(["python", "main.py"], self.folder, Event(), lines.append)
        self.assertIn("code 0", result)
        self.assertEqual(["line 1", "line 2"], lines)
        self.assertTrue(job.closed)
        self.assertFalse(job.terminated)
        cancel = Event()
        job = Job()
        with patch("app.desk_dev.WindowsJob", return_value=job):
            result = stream_project(["python", "main.py"], self.folder, cancel, lambda _: cancel.set())
        self.assertIn("cancelled", result)
        self.assertTrue(job.terminated)
        self.assertTrue(job.closed)

    def test_configured_routine_steps(self):
        class State:
            db = {
                "approved_roots": self.roots,
                "favorites": {"Work": "https://example.org"},
                "routine_preferences": {"favorite": "Work", "folder": str(self.folder)},
            }
        self.assertEqual(("url", "https://example.org"), routine_step(State, "open preferred website"))
        self.assertEqual(("folder", self.folder), routine_step(State, "open preferred folder"))
        self.assertEqual(("wait", 3), routine_step(State, "wait 3"))
        self.assertEqual(("notify", "Start Here"), routine_step(State, "notify Start Here"))
        for invalid in ("wait 0", "wait 301", "exec powershell"):
            with self.assertRaises(ValueError):
                routine_step(State, invalid)

    def test_script_approval_fixes_path_folder_and_argv(self):
        script = self.folder / "script & notes.py"
        script.write_text("print('demo')", encoding="utf-8")
        approval = script_record(script, self.folder)
        state = Mock(db={"approved_scripts": {str(script): approval}})
        executable = str(self.folder / "Python Install" / "python.exe")
        with patch("app.desk_dev.tool_executable", return_value=executable):
            self.assertEqual(
                ("script", ([executable, "-u", str(script)], self.folder)),
                routine_step(state, f"run script {script}"),
            )
        with self.assertRaisesRegex(ValueError, "Approve this script"):
            routine_step(state, f"run script {script} --other")
        script.write_text("# modified since approval", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "script changed"):
            script_command(script, approval)
        batch = self.folder / "unsupported.cmd"
        batch.touch()
        with self.assertRaises(ValueError):
            script_record(batch, self.folder)

    def test_recent_files_and_workflow_file_scope(self):
        class Database(dict):
            set = dict.__setitem__

        first, second = [self.folder / name for name in ("first.txt", "second.txt")]
        for path in (first, second):
            path.touch()
        state = Mock(db=Database(approved_roots=self.roots))
        with patch("app.desktop.open_path") as opener:
            for path in (first, second, first):
                open_file(state, path)
            self.assertEqual(first, opener.call_args.args[0])
        self.assertEqual([str(first), str(second)], recent_files(state))
        self.assertEqual(("file", first), routine_step(state, f"open file {first}"))
        second.unlink()
        self.assertEqual([str(first)], recent_files(state))
        outside = self.base / "outside.txt"
        outside.touch()
        with self.assertRaises(ValueError):
            routine_step(state, f"open file {outside}")
        executable = self.folder / "launcher.exe"
        executable.touch()
        with self.assertRaises(ValueError):
            routine_step(state, f"open file {executable}")
        state.db["private"] = True
        self.assertEqual([], recent_files(state))

    def test_routine_command_failure_and_cancellation_skip_following_steps(self):
        recipe = f"run project recipe python main.py | {self.folder}"
        state = Mock(
            db={"projects": [str(self.folder)], "routines": {"Example": [recipe, "notify skipped"]}},
            jobs={}, workflow_confirming=False, workflow_job=None, workflow_output=None,
        )
        state.dispatch.emit.side_effect = lambda callback: callback()
        with patch("app.desk_dev.project_command", return_value=["python.exe", "-u", "main.py"]), \
                patch("app.desktop.confirm", return_value=True) as confirm_run, \
                patch("app.desk_dev.stream_project") as stream:
            for status in ("failed", "cancelled"):
                with self.subTest(status=status):
                    cancel = Event()
                    state.run.return_value = cancel
                    if status == "failed":
                        stream.side_effect = RuntimeError("Command exited with code 1.")
                    else:
                        stream.side_effect = lambda *args, **kwargs: cancel.set()
                    routine(state, "Example")
                    work, _, progress = state.run.call_args.args
                    work(cancel, progress)
                    self.assertIn(str(self.folder), confirm_run.call_args.args[1])
                    self.assertIn("python.exe -u main.py", confirm_run.call_args.args[1])
                    state.log.assert_called_with(f"Workflow {status}: Example")
                    self.assertNotIn("skipped", state.notify.call_args.args[0])

    def test_default_and_custom_routine_triggers(self):
        class State:
            db = {}
        self.assertEqual("Coding Mode", routine_trigger(State, "Start Coding"))
        self.assertEqual("Coding Mode", routine_trigger(State, "  CODING    MODE  "))
        self.assertEqual("Morning Routine", routine_trigger(State, "morning routine"))
        self.assertEqual("explorer.exe", app_executable(State, "file explorer").name)
        self.assertNotEqual("system32", app_executable(State, "file explorer").parent.name.lower())
        State.db = {"routines": {"Custom": {"steps": ["open browser"],
                                          "trigger": "start research", "enabled": False},
                                 "Start Coding": ["open vs code"]}}
        self.assertEqual("Start Coding", routine_trigger(State, "start coding"))
        self.assertEqual("Custom", routine_trigger(State, "start research"))
        with self.assertRaisesRegex(ValueError, "disabled"):
            handle(State, "start research")

    def test_website_and_private_memory(self):
        self.assertEqual("https://example.org", website("https://example.org"))
        for url in ("file:///C:/Windows", "https://user@example.org", "https://a\\b", "http://"):
            with self.assertRaises(ValueError):
                website(url)

        class State:
            class Database(dict):
                set = dict.__setitem__

            db = Database()

        w = State()
        store_memory(w, "language", "English")
        self.assertEqual("English", handle(w, "recall language"))
        with self.assertRaises(ValueError):
            store_memory(w, "API key", "example")
        with self.assertRaises(ValueError):
            store_memory(w, "Work", "password is example")
        w.db["private"] = True
        with self.assertRaises(ValueError):
            store_memory(w, "language", "French")
        with self.assertRaises(ValueError):
            handle(w, "recall language")
        self.assertEqual({"language": "English"}, w.db["explicit_memories"])


if __name__ == "__main__":
    unittest.main()
