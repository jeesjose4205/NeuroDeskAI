from collections import Counter
import importlib.util
import json
from threading import Event
import unittest
from unittest.mock import patch

from app import ml


def without_sklearn(name, *args, original=__import__, **kwargs):
    if name.startswith("sklearn"):
        raise ImportError(name)
    return original(name, *args, **kwargs)


class MLTests(unittest.TestCase):
    def test_training_examples_and_held_out_split(self):
        training = ml.training_data("intents_train.tsv")
        held_out = ml.training_data("intents_test.tsv")
        counts = Counter(label for _, label in training)
        self.assertEqual(len(counts), 20)
        self.assertEqual(set(counts.values()), {15})
        self.assertEqual(set(counts), {label for _, label in held_out})
        train_phrases = {text.casefold() for text, _ in training}
        self.assertEqual(len(train_phrases), len(training))
        self.assertTrue(train_phrases.isdisjoint(text.casefold() for text, _ in held_out))

    def test_prediction_requires_local_learning_and_non_private_mode(self):
        self.assertEqual(ml.predict({}, "open notepad"), ("unknown", 0.0))
        self.assertEqual(ml.predict({"learning": True, "private": True}, "open notepad"),
                         ("unknown", 0.0))

    def test_bundled_model_matches_held_out_evaluation(self):
        held = ml.training_data("intents_test.tsv")
        report = ml.bundled_artifact("evaluation.json")
        counts = Counter((actual, ml.predict({"learning": True, "intent_model": ml.bundled_artifact("baseline.json")}, text)[0]) for text, actual in held)
        self.assertAlmostEqual(sum(counts[label, label] for label in report["labels"]) / len(held),
                               report["accuracy"])
        self.assertEqual([[counts[actual, predicted] for predicted in report["labels"]]
                          for actual in report["labels"]], report["matrix"])

    def test_training_report_and_predict_from_serialized_model(self):
        model, report = ml.train_intents(Event())
        backend = "scikit-learn" if importlib.util.find_spec("sklearn") else "NumPy/SciPy"
        self.assertIn(backend, report["implementation"])
        self.assertIn("trained", report)
        self.check_model(model, report)

    def check_model(self, model, report):
        model = json.loads(json.dumps(model))
        self.assertEqual(report["train"], 300)
        self.assertEqual(report["held"], 60)
        self.assertGreater(report["accuracy"], .5)
        self.assertGreater(report["f1"], .5)
        self.assertEqual(ml.predict({"learning": True, "intent_model": model},
                                    "report remaining battery percentage")[0], "battery_status")
        self.assertIn("100.0%", ml.similarity(["same document", "same document"]))

    @patch("builtins.__import__", without_sklearn)
    def test_portable_training_and_similarity(self):
        model, report = ml.train_intents(Event())
        self.assertIn("NumPy/SciPy", report["implementation"])
        self.check_model(model, report)
        self.assertIn("no comparable words", ml.similarity(["!", "?"]))
        self.assertIn("0.0%", ml.similarity(["cat", "dog"]))

    def test_cancel_training(self):
        cancel = Event()
        cancel.set()
        self.assertIsNone(ml.train_intents(cancel))

    def test_recommender_and_resource_samples(self):
        entries = [{"app": app, "hour": hour, "weekday": 1}
                   for app, hour in [("Music", 23), ("Editor", 10)] * 6]
        self.assertFalse(ml.train_recommender(entries[:-1]))
        ranks = ml.train_recommender(entries)
        self.assertEqual(len(ranks), 168)
        self.assertEqual(ranks["1-10"][0], "Editor")
        self.assertEqual(ranks["1-23"][0], "Music")
        baseline = [[10 + i % 5, 40 + i % 3] for i in range(30)]
        self.assertIn("31", ml.detect_anomaly(baseline))
        self.assertIn("CPU 12%", ml.detect_anomaly(baseline + [[12, 41]]))

    @patch("builtins.__import__", without_sklearn)
    def test_portable_ranking_and_resource_outliers(self):
        entries = [{"app": app, "hour": hour, "weekday": day}
                   for app, hour, day in [("Music", 23, 0), ("Editor", 10, 0),
                                          ("Mail", 10, 1)] * 4]
        ranks = ml.train_recommender(entries)
        self.assertEqual(ranks["0-0"][0], "Music")
        self.assertEqual(ranks["0-10"][0], "Editor")
        self.assertEqual(ranks["1-10"][0], "Mail")
        baseline = [[10, 40]] * 30
        self.assertIn("matches", ml.detect_anomaly(baseline + [[11, 41]]))
        for sample in ([90, 40], [10, 90]):
            self.assertIn("Unusual", ml.detect_anomaly(baseline + [sample]))


if __name__ == "__main__":
    unittest.main()
