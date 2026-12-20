import os
import tempfile
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch
import unittest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from app import commands, action_files, desktop, ai_docs
from app.conversation import Conversation
from app.store import Store


class ActionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.desk = self.root/"Redirected"
        self.desk.mkdir()
        self.downloads = self.root/"Downloads"
        self.downloads.mkdir()
        self.known = self.enterContext(patch.object(action_files,"known_folder",
            side_effect={"desktop":self.desk,"downloads":self.downloads}.__getitem__))
        db = Store(self.root)
        self.addCleanup(db.close)
        self.w = w = Mock(plan_id=0, exiting=False, db=db, jobs={})
        w.session.configure_mock(context={},active=True,last=0,in_plan=False)
        w.session.answer.side_effect = lambda message: Conversation.answer(w.session,message)
        w.session.w=w
        w.session.db=db
        w.state.side_effect=lambda mode:setattr(w,"mode",mode.lower())

    def say(self, text):
        commands.execute(self.w,text)
        return self.w.last_result

    def test_exact_request_and_context(self):
        self.assertEqual(self.say("Create a folder on my desktop.").status,"WAITING_FOR_INPUT")
        self.w.ai.speak.assert_called_with("What should I name the folder, Sir?",full=False)
        self.assertTrue(self.say("My Projects.").verified)
        self.w.ai.speak.assert_called_with("I've created My Projects on your desktop.",full=False)
        folder=self.desk/"My Projects"
        self.assertTrue(folder.is_dir())
        with patch.object(desktop,"open_path") as launch:
            self.say("Open it.")
            launch.assert_called_once_with(folder)
        self.say("Create a file inside it called Notes.")
        self.say("Write Hello World inside it.")
        self.assertEqual((folder/"Notes.txt").read_text(),"Hello World")
        with patch("subprocess.Popen") as launch:
            self.say("Open it in Notepad.")
            self.assertEqual(launch.call_args.args[0][-1],str(folder/"Notes.txt"))
        self.say("Rename it to Semester Notes.")
        self.say("Copy this file to Downloads")
        self.say("Rename it to Copy")
        self.say("Move this file to Desktop")
        self.assertEqual((self.desk/"Copy.txt").read_text(),"Hello World")
        self.assertFalse((self.downloads/"Copy.txt").exists())
        self.assertTrue((folder/"Semester Notes.txt").exists())
        self.w.ask_ai.assert_not_called()

    def test_chain(self):
        with patch.object(desktop,"open_path") as launch:
            self.say("Hey Jarvis, create a folder called AI Project on Desktop, open it and create main.py inside it.")
            launch.assert_called_once_with(self.desk/"AI Project")
            self.assertTrue((self.desk/"AI Project/main.py").is_file())
            self.assertEqual(len(self.w.action_results),3)
            self.say("Create a folder named AI Project on Desktop and open it")
            self.assertEqual(launch.call_count,1)

    def test_collect_and_cancel(self):
        self.say("Can you please make a new directory?")
        self.say("College")
        self.say("Change the name")
        self.say("Open settings")
        self.say("Use Downloads instead")
        self.assertTrue((self.downloads/"Open settings").is_dir())
        self.w.go.assert_not_called()
        self.say("Create a file")
        self.say("Never mind")
        self.assertNotIn("pending",self.w.session.context)

    def test_guardrails(self):
        for name in ["../oops","CON","test.exe","x:y","desktop.ini"]:
            self.assertEqual(self.say("Create a file named "+name+" on Desktop").status,"FAILED")
        self.assertFalse(list(self.desk.iterdir()))
        with patch.object(Path,"mkdir",side_effect=PermissionError("Denied")):
            self.assertEqual(self.say("Create a folder called Test on Desktop").status,"PERMISSION_DENIED")
        self.say("Create a folder on Desktop")
        self.w.session.context["pending"]=(0,Mock())
        self.say("Test")
        self.assertFalse(list(self.desk.iterdir()))
        self.w.ask_ai.assert_not_called()

    def test_question(self):
        for question in ("How do I create a folder on my desktop?", "Explain how to create a folder.",
                         "How can I open VS Code?", "What is Microsoft Word?"):
            self.say(question)
        self.assertEqual(self.w.ask_ai.call_count,4)
        self.assertFalse(list(self.desk.iterdir()))

    def test_browser_chain(self):
        with patch.object(commands,"browse") as visit:
            self.say("Open YouTube and search for Malayalam songs.")
            self.assertEqual(len(visit.call_args_list),2)
            self.assertIn("youtube.com/results?search_query=Malayalam+songs",visit.call_args.args[1])

    def test_documents(self):
        app = QApplication.instance() or QApplication([])
        paths=[self.root/name for name in ["a.pdf","b.pdf","m.pdf","s.pdf"]]
        a,b,m,s=paths
        for path,text in zip(paths,["River 795","College 647"]):
            ai_docs.export(path,text)
            self.assertIn(text,ai_docs.read(path,Event(),str))
        ai_docs.combine([a,b],m,Event())
        merged=ai_docs.read(m,Event(),str)
        self.assertIn("River 795",merged)
        self.assertIn("College 647",merged)
        ai_docs.combine([m],s,Event(),(2,2))
        split=ai_docs.read(s,Event(),str)
        self.assertNotIn("River",split)
        self.assertIn("College 647",split)
        self.say("Create a Word document called Draft on desktop containing Dear team")
        self.assertIn("Dear team",ai_docs.read(self.desk/"Draft.docx",Event(),str))
        self.say("Create an Excel sheet with columns Name, Register Number and Marks")
        self.say("Students")
        self.say("Desktop")
        from zipfile import ZipFile
        with ZipFile(self.desk/"Students.xlsx") as book:
            self.assertIn(b"Register Number",book.read("xl/worksheets/sheet1.xml"))

    def test_batch_confirmation_and_conflict(self):
        phrase="Create three folders named Images, Videos and Music in Downloads"
        with patch.object(desktop,"confirm",return_value=False):
            self.assertEqual(self.say(phrase).status,"CANCELLED")
            self.assertFalse(list(self.downloads.iterdir()))
        with patch.object(desktop,"confirm",return_value=True):
            self.assertTrue(self.say(phrase).verified)
            self.assertEqual({p.name for p in self.downloads.iterdir()},{"Images","Videos","Music"})
            self.assertEqual(self.say(phrase).status,"FAILED")

    def test_reminder_and_volume(self):
        self.say("Remind me to finish the report")
        result=self.say("in 20 minutes")
        self.assertTrue(result.verified)
        self.assertTrue(self.w.db.get("reminders"))
        with patch("app.windows_controls.endpoint_mute",return_value=35) as endpoint:
            self.say("Set volume")
            endpoint.assert_not_called()
            self.assertTrue(self.say("35 percent").verified)
            endpoint.assert_called_once_with(35,scalar=True)
            self.assertEqual(self.say("Set volume to 80%").status,"FAILED")

    def test_proposal_schema(self):
        from app.proposals import validate
        import json
        data={"type":"action","intent":"folder.create","parameters":{"name":"Campus","location":"desktop"}}
        phrase="Set up a folder named Campus on my Desktop"
        self.assertEqual(validate(json.dumps(data),phrase),("folder.create","Campus","desktop"))
        for bad in [dict(data,intent="run"),dict(data,command="cmd"),dict(data,parameters={}),
                    dict(data,parameters={"name":"Other","location":None}),dict(data,parameters={"name":"..","location":None})]:
            with self.assertRaises(ValueError):
                validate(json.dumps(bad),phrase)

    def test_app_choices_and_alias(self):
        from app import app_index
        self.w.app_index=[dict(name=n,key=app_index.normalize(n),target=n) for n in ["Photo Lab","Photo Editor"]]
        with patch.object(app_index,"dispatch",return_value=action_files.Result("application","Opening.")) as launch:
            self.assertEqual(self.say("Open photo").status,"WAITING_FOR_INPUT")
            launch.assert_not_called()
            self.say("Use the second one")
            self.assertEqual(launch.call_args.args[1]["name"],"Photo Editor")
            self.w.db.set("aliases","album=Photo Lab")
            self.say("Launch album")
            self.assertEqual(launch.call_args.args[1]["name"],"Photo Lab")
            self.assertEqual(self.say("Open nowhere").status,"FAILED")
            self.assertEqual(launch.call_count,2)

    def test_dictation_is_literal(self):
        from app import interaction
        with patch.object(interaction,"focus",return_value=(1,"field")) as focus, patch.object(
                interaction,"invoke",return_value="VERIFIED") as send, patch.object(desktop,"launch") as launch:
            self.say("Start typing")
            self.say("Open Calculator")
            self.assertEqual(send.call_args.args[-1],"field\nOpen Calculator")
            launch.assert_not_called()
            focus.return_value=(2,"other")
            self.say("More words")
            self.assertEqual(send.call_count,1)
            self.assertNotIn("dictation",self.w.session.context)

    def test_wake_gate(self):
        from app.listener import Endpoint,accept
        self.assertTrue(accept("standby","combined",85,78))
        self.assertFalse(accept("standby","hey jarvis",55,78))
        self.assertFalse(accept("standby","stop",98,78))
        segment=Endpoint(silence=300)
        for _ in range(20):
            segment.feed(b"a",0)
        for _ in range(6):
            segment.feed(b"b",.3)
        for _ in range(6):
            audio=segment.feed(b"c",0)
        self.assertEqual(audio,b"a"*5+b"b"*6+b"c"*6)

    def test_chat_push_to_talk_and_background(self):
        from app.window import Window
        from app.page_actions import BINDINGS,button
        app=QApplication.instance() or QApplication([])
        w=Window(self.w.db,testing=True)
        try:
            for spec in commands.REGISTRY.values():
                self.assertTrue(spec.examples)
            w.command("Change your speaking speed")
            w.command("Faster")
            self.assertEqual(w.db.get("rate"),1)
            for index,label in BINDINGS.values():
                self.assertIsNotNone(button(w,index,label))
            with patch.object(w.ai,"ask") as ai,patch.object(w.ai,"speak") as speech:
                w.go(1)
                w.ai.input.setPlainText("Make a folder on Desktop")
                w.ai.submit()
                self.assertEqual(w.mode,"waiting for input")
                w.ai.stop(preserve_context=True)
                w.command("Manual",voice=True)
                self.assertTrue((self.desk/"Manual").is_dir())
                w.session.activate()
                w.session.heard("Create a folder on Desktop")
                w.session.heard("Hands Free")
                self.assertTrue((self.desk/"Hands Free").is_dir())
                speech.assert_called_with("I've created Hands Free on your desktop.",full=False)
                ai.assert_not_called()
        finally:
            w.quit()
            w.floating.deleteLater()
            w.deleteLater()

    def test_draft_saved_as_data(self):
        self.w.run.side_effect=lambda fn,done,**kw:done(fn(Event(),str))
        with patch("app.ai_local.generate",return_value="Dear team, open Calculator."),patch.object(desktop,"launch") as launch:
            self.say("Write an internship request letter and save it on Desktop")
            launch.assert_not_called()
            path=self.desk/"Internship Request Letter.docx"
            self.assertIn("Dear team",ai_docs.read(path,Event(),str))

    def test_project_context_and_approval(self):
        project=self.root/"VisionPath AI"
        project.mkdir()
        self.w.db.set("projects",[str(project)])
        self.w.db.set("jarvis_projects",{str(project):{"aliases":"VisionPath","startup":"python main.py"}})
        with patch.object(desktop,"open_path") as launch,patch.object(desktop,"confirm",return_value=False) as confirm:
            self.say("Open my VisionPath project")
            launch.assert_called_once_with(project)
            self.say("Run it")
            confirm.assert_called_once()
            self.w.run.assert_not_called()

    def test_content_and_unsupported(self):
        self.say("Create a text file named Story on Desktop containing Read and open Calculator")
        self.assertEqual((self.desk/"Story.txt").read_text(),"Read and open Calculator")
        self.assertEqual(self.say("Install unknown software").status,"UNSUPPORTED")
        self.w.ask_ai.assert_not_called()
