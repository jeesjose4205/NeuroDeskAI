"""Train the bundled intent model with scikit-learn or NumPy and SciPy.

Run from the source directory with python -m tools.train.
"""

import argparse
import json
from threading import Event

from app import ml
from app.ml import train_portable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portable", action="store_true", help="Force the NumPy/SciPy trainer")
    parser.add_argument("--jarvis", action="store_true", help="Evaluate expanded intents separately")
    args = parser.parse_args()
    if args.jarvis and args.portable:parser.error("Expanded evaluation needs scikit-learn.")
    model, report = train_portable() if args.portable else ml.train_intents(Event(), expanded=args.jarvis)
    for filename, payload in (("baseline.json", model), ("evaluation.json", report)):
        if args.jarvis:filename = "jarvis_" + filename
        contents = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        (ml.TRAINING_DIR / filename).write_text(contents + "\n", encoding="utf-8")
    print({key: value for key, value in report.items() if key not in {"labels", "matrix"}})


if __name__ == "__main__":
    main()
