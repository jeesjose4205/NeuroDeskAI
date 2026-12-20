"""Exercise voice command routing without performing desktop actions."""
from pathlib import Path
import unittest
from unittest.mock import Mock

from app.commands import REGISTRY, execute, plan, resolve


class VoiceCommandTests(unittest.TestCase):
    def test_voice_examples(self):
        examples = Path(__file__).with_name("voice_commands.tsv")
        covered = set()
        for line in examples.read_text(encoding="utf-8-sig").splitlines():
            expected, phrase = line.split("\t")
            with self.subTest(phrase=phrase):
                steps = plan(phrase)
                self.assertEqual(len(steps), 1)
                command, _ = resolve(steps[0])
                self.assertEqual(command.id if command else None, expected)
                covered.add(expected)
        self.assertEqual(covered, set(REGISTRY))

    def test_cancel_while_waiting_for_note(self):
        for phrase in ("Jarvis stop", "Cancel!", "Be quiet", "Cancel listening"):
            with self.subTest(phrase=phrase):
                window = Mock()
                window.session.active = True
                window.session.context = {"note": float("inf")}
                execute(window, phrase)
                window.cancel.assert_called_once_with()
                self.assertNotIn("note", window.session.context)

    def test_command_chain_and_literal_content(self):
        self.assertEqual(plan("Check battery and show dashboard"),
                         ["Check battery", "show dashboard"])
        for phrase in ("Note study and open settings", "Find devices and open settings"):
            self.assertEqual(plan(phrase), [phrase])
        self.assertEqual(resolve("Find devices manual")[0].id, "files.search")
        with self.assertRaises(ValueError):
            plan(" and ".join(["show dashboard"] * 7))

    def test_device_discovery_dispatch(self):
        window = Mock(spec=["ai"])
        command, match = resolve(plan("Jarvis, find devices!")[0])
        self.assertEqual(command.handler(window, match), "")
        window.ai.devices.assert_called_once_with()
