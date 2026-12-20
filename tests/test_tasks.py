import unittest
from datetime import datetime
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

from app import tasks, utilities


class MemorySettings(dict):
    def set(self, key, value):
        self[key] = value


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.db = MemorySettings()
        self.window = SimpleNamespace(db=self.db)

    def test_schedule_snooze_cancel(self):
        self.assertIn("set for", tasks.handle(self.window, "Remind me to test in 10 minutes"))
        item = self.db["reminders"][0]
        self.assertIn(item["id"], tasks.pending(self.window))
        old_due = item["due"]
        tasks.handle(self.window, f"Snooze reminder {item['id']} for 15 minutes")
        self.assertGreater(item["due"], old_due)
        tasks.handle(self.window, f"Cancel reminder {item['id']}")
        self.assertEqual(tasks.pending(self.window), "No pending reminders.")

    def test_missed_recurrence_is_delivered_once(self):
        item = tasks.add_reminder(self.db, "water plants", 100, "daily")
        now = 200000
        self.assertEqual(tasks.collect_due(self.db, now), ["Missed reminder: water plants"])
        self.assertGreater(item["due"], now)
        self.assertEqual(tasks.collect_due(self.db, now), [])

    def test_natural_time_monthly_recurrence_and_priority(self):
        examples = (
            "Remind me to attend a meeting at 5 PM",
            "Remind me tomorrow at 9 AM to submit my assignment",
            "Create a daily reminder to study at 7 PM",
            "Create a monthly reminder to pay rent at 7 PM with high priority",
        )
        for text in examples:
            self.assertIn("set for", tasks.handle(self.window, text))
        self.assertIn("submit my assignment", tasks.handle(self.window, "Show my pending tasks"))
        self.assertEqual(self.db["reminders"][-1]["priority"], "high")
        self.assertEqual(self.db["reminders"][-1]["repeat"], "monthly")

        january = datetime(2028, 1, 31, 9)
        item = tasks.add_reminder(self.db, "renew", january.timestamp(), "monthly")
        tasks.collect_due(self.db, january.timestamp())
        self.assertEqual(datetime.fromtimestamp(item["due"]), datetime(2028, 2, 29, 9))
        tasks.collect_due(self.db, item["due"])
        self.assertEqual(datetime.fromtimestamp(item["due"]), datetime(2028, 3, 31, 9))

    def test_notes_and_utility_commands(self):
        tasks.handle(self.window, "Take a note: flowers on the desk")
        self.assertIn("flowers on the desk", tasks.handle(self.window, "list notes"))
        self.assertEqual(utilities.handle(self.window, "calculate (2 + 3) * 5"), "25")
        self.assertEqual(utilities.handle(self.window, "convert 2 km to m"), "2000 m")
        with self.assertRaises(ValueError):
            utilities.calculate("open('file')")

    def test_complete_and_edit_note(self):
        reminder = tasks.add_reminder(self.db, "finish report", 9999999999)
        tasks.handle(self.window, f"complete reminder {reminder['id']}")
        self.assertEqual(reminder["status"], "completed")
        self.assertEqual(tasks.pending(self.window), "No pending reminders.")
        note = tasks.add_note(self.db, "original")
        self.assertTrue(tasks.edit_note(self.db, note["id"], body="revised", pin=True))
        self.assertTrue(note["pinned"])
        self.assertEqual(note["body"], "revised")

    def test_percentage_area_storage_and_calculation_history(self):
        self.assertEqual(utilities.handle(self.window, "Calculate 15 percent of 200"), "30.0")
        self.assertEqual(utilities.handle(self.window, "Convert 1 m^2 to cm2"), "10000 cm2")
        self.assertEqual(utilities.handle(self.window, "Convert 1 GiB to MiB"), "1024 MiB")
        self.assertEqual(len(self.db["calculator_history"]), 1)
        self.db["private"] = True
        utilities.handle(self.window, "Calculate 10 % of 5")
        self.assertEqual(len(self.db["calculator_history"]), 1)
        self.assertTrue(utilities.password(16, ["Digits"]).isdigit())
        with self.assertRaises(ValueError):
            utilities.password(16, [])

    def test_timer_preserves_remaining_time_across_pause(self):
        with patch.object(utilities.time, "monotonic", side_effect=[100, 103, 120]):
            utilities.start_timer(self.window, 30)
            utilities.pause_timer(self.window)
            self.assertEqual(self.window._utility_timer_pause, 27)
            utilities.pause_timer(self.window)
            self.assertEqual(self.window._utility_timer_due, 147)

    def test_weather_request_uses_city_and_requested_current_values(self):
        calls = []

        def fetch(endpoint, parameters):
            calls.append((endpoint, parameters))
            if endpoint.endswith("/search"):
                return {"results": [{"name": "Paris", "country": "France",
                                    "latitude": 48.85, "longitude": 2.35}]}
            return {"current": {"temperature_2m": 20, "relative_humidity_2m": 40,
                                "wind_speed_10m": 9, "time": "2026-05-01T12:00"},
                    "current_units": {"temperature_2m": "°C", "relative_humidity_2m": "%",
                                      "wind_speed_10m": "km/h"}}

        report = utilities.request_weather("Paris, France", Event(), fetch=fetch)
        self.assertEqual(calls[0][1]["name"], "Paris, France")
        self.assertEqual(calls[1][1]["latitude"], 48.85)
        self.assertIn("Paris, France", utilities.weather_text(report))
        self.assertFalse(utilities.weather_allowed(self.db))
        self.db["weather_enabled"] = True
        self.assertTrue(utilities.weather_allowed(self.db))
        self.db["offline"] = True
        self.assertFalse(utilities.weather_allowed(self.db))

    def test_clipboard_requires_consent_and_private_mode_blocks_recording(self):
        utilities.record_clipboard(self.db, "ordinary clipboard text")
        self.assertEqual(utilities.clipboard_history(self.db), [])
        self.db["clipboard_enabled"] = True
        utilities.record_clipboard(self.db, "password: 167262")
        utilities.record_clipboard(self.db, "ordinary clipboard text")
        self.db["private"] = True
        utilities.record_clipboard(self.db, "private text")
        self.assertEqual([item["text"] for item in utilities.clipboard_history(self.db)],
                         ["ordinary clipboard text"])
        stamp = self.db["clipboard_history"][0]["time"]
        self.db["clipboard_retention_hours"] = 1
        self.assertEqual(utilities.clipboard_history(self.db, stamp + 3600), [])


if __name__ == "__main__":
    unittest.main()
