"""Optional local models and offline text similarity."""

from collections import Counter
from datetime import datetime
from functools import lru_cache
import json
import math
from pathlib import Path
import re
from statistics import median
import time


TRAINING_DIR = Path(__file__).resolve().parents[1] / "data" / "training"
WORD = re.compile(r"(?u)\b\w\w+\b")


def training_data(filename):
    examples = []
    for row in (TRAINING_DIR / filename).read_text(encoding="utf-8-sig").splitlines():
        if row.strip():
            label, phrases = row.split("\t", 1)
            examples.extend((phrase.strip(), label) for phrase in phrases.split("|"))
    return examples


def enabled(db):
    return db.get("learning", False) and not db.get("private", False)


def features(text):
    words = WORD.findall(text.lower())
    return words + [f"{first} {second}" for first, second in zip(words, words[1:])]


@lru_cache(maxsize=2)
def bundled_artifact(filename):
    try:
        return json.loads((TRAINING_DIR / filename).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def predict(db, text):
    if not enabled(db):
        return "unknown", 0.0
    model = db.get("intent_model", {}) or bundled_artifact("jarvis_baseline.json") or bundled_artifact("baseline.json")
    if model.get("version") != 1 or not text.strip():
        return "unknown", 0.0
    counts = {}
    for token in features(text[:1000]):
        if token in model["vocabulary"]:
            index = model["vocabulary"][token]
            counts[index] = counts.get(index, 0) + 1
    if not counts:
        return "unknown", 0.0
    weighted = {index: count * model["idf"][index] for index, count in counts.items()}
    norm = math.sqrt(sum(weight * weight for weight in weighted.values()))
    scores = [bias + sum(row[index] * weight / norm for index, weight in weighted.items())
              for row, bias in zip(model["weights"], model["bias"])]
    best = max(range(len(scores)), key=scores.__getitem__)
    confidence = 1 / sum(math.exp(score - scores[best]) for score in scores)
    return model["labels"][best], confidence


def train_portable(cancel=None):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import logsumexp
    from scipy.sparse import csr_matrix

    train = training_data("intents_train.tsv")
    held = training_data("intents_test.tsv")
    labels = sorted({label for _, label in train})
    label_indices = {label: index for index, label in enumerate(labels)}
    rows = [Counter(features(text)) for text, _ in train]
    vocab = {word: index for index, word in enumerate(sorted({word for row in rows for word in row}))}
    frequency = Counter(word for row in rows for word in row)
    idf = np.array([np.log((1 + len(rows)) / (1 + frequency[word])) + 1 for word in vocab])

    def vectorize(documents):
        values, columns, indptr = [], [], [0]
        for row in documents:
            weighted = [(vocab[word], count * idf[vocab[word]])
                        for word, count in row.items() if word in vocab]
            norm = np.linalg.norm([value for _, value in weighted])
            for index, value in weighted:
                columns.append(index)
                values.append(value / norm)
            indptr.append(len(values))
        return csr_matrix((values, columns, indptr), shape=(len(documents), len(vocab)))

    matrix = vectorize(rows)
    targets = np.array([label_indices[label] for _, label in train])
    index = np.arange(len(train))

    def objective(flat):
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Intent training cancelled")
        parameters = flat.reshape(len(vocab) + 1, len(labels))
        weights, bias = parameters[:-1], parameters[-1]
        scores = matrix @ weights + bias
        denominator = logsumexp(scores, axis=1)
        loss = np.sum(denominator - scores[index, targets]) + .5 * np.sum(weights ** 2)
        residual = np.exp(scores - denominator[:, None])
        residual[index, targets] -= 1
        gradient = np.vstack((matrix.T @ residual + weights, residual.sum(axis=0)))
        return loss, gradient.ravel()

    initial = np.zeros((len(vocab) + 1) * len(labels))
    optimized = minimize(objective, initial, method="L-BFGS-B", jac=True, options={"maxiter": 1000})
    if not optimized.success:
        raise RuntimeError(f"Intent training failed: {optimized.message}")
    weights, bias = optimized.x.reshape(len(vocab) + 1, len(labels))[:-1], optimized.x[-len(labels):]
    held_matrix = vectorize([Counter(features(text)) for text, _ in held])
    predictions = np.argmax(held_matrix @ weights + bias, axis=1)
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    for (_, label), guess in zip(held, predictions):
        matrix[label_indices[label], guess] += 1
    true_positive = matrix.diagonal()
    precision = true_positive / np.maximum(matrix.sum(axis=0), 1)
    recall = true_positive / np.maximum(matrix.sum(axis=1), 1)
    f1 = np.divide(2 * precision * recall, precision + recall,
                   out=np.zeros_like(precision), where=(precision + recall) != 0)
    model = {"version": 1, "vocabulary": vocab, "idf": idf.round(8).tolist(),
             "weights": weights.T.round(8).tolist(), "bias": bias.round(8).tolist(),
             "labels": labels}
    report = {"accuracy": float(true_positive.sum() / len(held)), "precision": float(precision.mean()),
              "recall": float(recall.mean()), "f1": float(f1.mean()), "train": len(train),
              "held": len(held), "labels": labels, "matrix": matrix.tolist(),
              "implementation": "NumPy/SciPy multinomial logistic regression"}
    return model, report


def train_intents(cancel, expanded=False):
    if cancel.is_set():
        return None
    try:
        result = _train_sklearn(cancel, expanded)
    except ImportError:
        if expanded:
            raise ImportError("Install scikit-learn for expanded JARVIS training.")
        try:
            result = train_portable(cancel)
        except InterruptedError:
            return None
        except ImportError as error:
            raise ImportError("Intent training needs scikit-learn or NumPy and SciPy.") from error
    if result is None or cancel.is_set():
        return None
    result[1]["trained"] = datetime.now().astimezone().isoformat(timespec="minutes")
    return result


def _train_sklearn(cancel, expanded=False):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
    from sklearn.pipeline import make_pipeline

    train, held = training_data("intents_train.tsv"), training_data("intents_test.tsv")
    if expanded:
        train.extend(training_data("jarvis_train.tsv"))
        held.extend(training_data("jarvis_test.tsv"))
        known = {phrase.casefold() for phrase,_ in train}
        if len(known)!=len(train) or any(phrase.casefold() in known for phrase,_ in held):
            raise ValueError("Duplicate training or held-out phrase.")
    texts, labels = zip(*train)
    held_texts, held_labels = zip(*held)
    if cancel.is_set():
        return None
    pipeline = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)),
                             LogisticRegression(max_iter=1000, random_state=42))
    pipeline.fit(texts, labels)
    predictions = pipeline.predict(held_texts)
    vectorizer, classifier = pipeline.steps[0][1], pipeline.steps[1][1]
    precision, recall, f1, _ = precision_recall_fscore_support(
        held_labels, predictions, average="macro", zero_division=0)
    matrix = confusion_matrix(held_labels, predictions, labels=classifier.classes_)
    model = {"version": 1, "vocabulary": {k:int(v) for k,v in vectorizer.vocabulary_.items()}, "idf": vectorizer.idf_.tolist(),
             "weights": classifier.coef_.tolist(), "bias": classifier.intercept_.tolist(),
             "labels": classifier.classes_.tolist()}
    report = {"implementation": "scikit-learn multinomial logistic regression",
              "accuracy": float(accuracy_score(held_labels, predictions)),
              "precision": float(precision), "recall": float(recall), "f1": float(f1),
              "train": len(train), "held": len(held), "matrix": matrix.tolist(),
              "labels": classifier.classes_.tolist()}
    if expanded:
        negatives = [p for p,_ in training_data("jarvis_unknown.tsv")]
        if any(p.casefold() in known for p in negatives):
            raise ValueError("Unknown example overlaps training.")
        guesses = pipeline.predict_proba(negatives)
        accepted = [(classifier.classes_[row.argmax()], row.max()) for row in guesses]
        report.update(unknown_count=len(negatives),
            unknown_rejection=sum(float(score)<.18 for _,score in accepted)/len(negatives),
            false_action_rate=sum(float(score)>=.18 and label in
                {"system_status","battery_status","disk_status","list_reminders"}
                for label,score in accepted)/len(negatives))
    return model, report


def launch(w, name):
    if not enabled(w.db) or not name.strip():
        return
    now = datetime.now()
    entries = w.db.get("learning_launches", [])
    entries.append({"app": name.strip(), "hour": now.hour, "weekday": now.weekday()})
    w.db.set("learning_launches", entries[-500:])


def observe(w, cpu, ram):
    if not enabled(w.db) or not w.db.get("learning_anomaly", False):
        return
    now = time.monotonic()
    if now - getattr(w, "_last_ml_sample", -60) < 60:
        return
    if not all(math.isfinite(value) and 0 <= value <= 100 for value in (cpu, ram)):
        return
    w._last_ml_sample = now
    usage = w.db.get("learning_usage", [])
    w.db.set("learning_usage", (usage + [[cpu, ram]])[-500:])


def _kernel_rank(entries, hour, day):
    """Estimate launch frequencies with a circular two-hour Gaussian kernel."""
    scores = Counter()
    for item in entries:
        distance = abs(hour - item["hour"])
        distance = min(distance, 24 - distance)
        day_weight = 3 if day == item["weekday"] else 1
        scores[item["app"]] += day_weight * math.exp(-distance ** 2 / 8)
    return [name for name, _ in scores.most_common(3)]


def train_recommender(entries):
    if len(entries) < 12 or len({item["app"] for item in entries}) < 2:
        return {}
    slots = [(hour, day) for day in range(7) for hour in range(24)]
    try:
        from sklearn.ensemble import RandomForestClassifier
    except ImportError:
        return {f"{day}-{hour}": _kernel_rank(entries, hour, day) for hour, day in slots}

    model = RandomForestClassifier(n_estimators=80, max_depth=6, random_state=42)
    model.fit([[item["hour"], item["weekday"]] for item in entries],
              [item["app"] for item in entries])
    ranked = model.predict_proba(slots)
    result = {}
    for (hour, day), probabilities in zip(slots, ranked):
        pairs = sorted(zip(probabilities, model.classes_), reverse=True)
        result[f"{day}-{hour}"] = [name for probability, name in pairs[:3] if probability > 0]
    return result


def _robust_outlier(values, current):
    center = median(values)
    mad = median(abs(value - center) for value in values)
    # Estimate sigma from median absolute deviation. Ignore small changes on idle PCs.
    return abs(current - center) > max(5, 3.5 * 1.4826 * mad)


def detect_anomaly(usage):
    if len(usage) < 31:
        return "Collect at least 31 CPU and RAM samples to assess the latest sample."
    baseline, latest = usage[:-1], usage[-1]
    try:
        from sklearn.ensemble import IsolationForest
    except ImportError:
        method = "Median absolute deviation"
        unusual = any(_robust_outlier(values, current)
                      for values, current in zip(zip(*baseline), latest))
    else:
        method = "Isolation forest"
        forest = IsolationForest(n_estimators=80, contamination=.05, random_state=42)
        forest.fit(baseline)
        unusual = forest.predict([latest])[0] == -1
    summary = "Unusual resource sample" if unusual else "Latest resource sample matches the baseline"
    return f"{summary}. CPU {latest[0]:.0f}%, RAM {latest[1]:.0f}%. {method} ({len(baseline)} samples)."


def suggest(w):
    if not enabled(w.db):
        return "Enable local learning to receive app suggestions."
    now = datetime.now()
    apps = w.db.get("learning_recommendations", {}).get(f"{now.weekday()}-{now.hour}", [])
    if apps:
        return "Suggested for this hour: " + ", ".join(apps)
    counts = Counter(item["app"] for item in w.db.get("learning_launches", []))
    if counts:
        return "Most launched: " + ", ".join(name for name, _ in counts.most_common(3))
    return "Collect at least 12 launches across two apps and train the recommender in Settings."


def similarity(list_of_texts):
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
    except ImportError:
        if len(list_of_texts)<2:return "Choose at least two documents."
        counts=[Counter(WORD.findall(text.lower())) for text in list_of_texts]
        frequency=Counter(word for row in counts for word in row)
        if not frequency:
            return "The selected documents contain no comparable words."
        vectors=[]
        for row in counts:
            weighted={t:n*(1+math.log((1+len(counts))/(1+frequency[t]))) for t,n in row.items()}
            norm=math.sqrt(sum(x*x for x in weighted.values())) or 1
            vectors.append({t:x/norm for t,x in weighted.items()})
        pairs=[]
        for i,a in enumerate(vectors):
            for j,b in enumerate(vectors[i+1:],i+1):
                common=sorted(((a[t]*b[t],t) for t in a.keys() & b.keys()),reverse=True)
                score=sum(x for x,_ in common)
                pairs.append((score,f"Document {i+1} and {j+1}: {score:.1%}   "+", ".join(t for _,t in common[:8])))
        return "\n".join(line for _,line in sorted(pairs,reverse=True))

    if len(list_of_texts) < 2:
        return "Choose at least two documents."
    try:
        vectorizer = TfidfVectorizer(max_features=30000)
        matrix = vectorizer.fit_transform(list_of_texts)
    except ValueError:
        return "The selected documents contain no comparable words."
    scores = cosine_similarity(matrix)
    pairs = [(scores[first, second], first, second) for first in range(len(scores))
             for second in range(first + 1, len(scores))]
    words=vectorizer.get_feature_names_out()
    lines=[]
    for score,first,second in sorted(pairs,reverse=True):
        common=matrix[first].multiply(matrix[second]).tocoo()
        ranked=sorted(zip(common.data,common.col),reverse=True)
        shared=", ".join(words[i] for _,i in ranked[:8])
        lines.append(f"Document {first+1} and {second+1}: {score:.1%}   {shared}")
    return "\n".join(lines)


def page(w):
    from PySide6.QtWidgets import (
        QCheckBox, QDialog, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
        QVBoxLayout, QWidget,
    )

    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.addWidget(QLabel("Local learning"))
    consent = QCheckBox("Enable local intent recognition and app recommendations")
    consent.setChecked(w.db.get("learning", False))
    consent.toggled.connect(lambda value: w.db.set("learning", value))
    anomaly = QCheckBox("Record CPU and RAM samples for anomaly analysis")
    anomaly.setChecked(w.db.get("learning_anomaly", False))
    anomaly.toggled.connect(lambda value: w.db.set("learning_anomaly", value))
    layout.addWidget(consent)
    layout.addWidget(anomaly)
    status = QLabel()
    status.setWordWrap(True)

    def metrics(report):
        if not report:
            return "No intent evaluation has been saved."
        return (f"Intent v1   /   {report.get('trained','Bundled baseline')}\n"
                f"{report.get('implementation', 'Logistic regression')}\n"
                f"Held-out accuracy {report['accuracy']:.1%}  ·  Macro F1 {report['f1']:.1%}\n"
                f"Macro precision {report.get('precision', 0):.1%}  ·  "
                f"Macro recall {report.get('recall', 0):.1%}\n"
                f"{report['train']} training examples  ·  {report['held']} held-out examples")

    def evaluation_report():
        return w.db.get("intent_evaluation", {}) or bundled_artifact("jarvis_evaluation.json") or bundled_artifact("evaluation.json")

    evaluation = QLabel(metrics(evaluation_report()))
    evaluation.setWordWrap(True)
    data_generation = 0

    def train():
        if not enabled(w.db):
            status.setText("Enable local learning outside private mode to train.")
            return
        status.setText("Training intent and app models…")
        entries = w.db.get("learning_launches", [])
        generation = data_generation

        def work(cancel, emit):
            try:
                result = train_intents(cancel, expanded=True)
                if result is None or cancel.is_set():
                    return None
                return (*result, train_recommender(entries))
            except (ImportError, OSError, ValueError, RuntimeError) as error:
                return str(error)

        def done(result):
            if isinstance(result, str):
                status.setText(result)
            elif result and enabled(w.db) and generation == data_generation:
                model, report, recommendations = result
                w.db.set("intent_model", model)
                w.db.set("intent_evaluation", report)
                w.db.set("learning_recommendations", recommendations)
                evaluation.setText(metrics(report))
                if recommendations:
                    status.setText(suggest(w))
                else:
                    status.setText(f"Intent model saved. Recommender needs 12 launches across "
                                   f"two apps. Recorded {len(entries)} launches.")
            else:
                status.setText("Training ended before models were saved.")

        w.run(work, done, heavy=True)

    def analyze():
        if not enabled(w.db) or not anomaly.isChecked():
            status.setText("Enable local learning and anomaly sampling outside private mode.")
            return
        samples = w.db.get("learning_usage", [])

        def work(cancel, emit):
            if cancel.is_set():
                return None
            try:
                return detect_anomaly(samples)
            except (ImportError, ValueError) as error:
                return str(error)

        def done(result):
            if result and enabled(w.db) and anomaly.isChecked():
                status.setText(result)

        w.run(work, done, heavy=True)

    def clear_data():
        nonlocal data_generation
        data_generation += 1
        for key in ("learning_launches", "learning_usage"):
            w.db.set(key, [])
        for key in ("intent_model", "intent_evaluation", "learning_recommendations"):
            w.db.set(key, {})
        evaluation.setText(metrics(evaluation_report()))
        status.setText("Learning data cleared.")

    def show_matrix():
        report = evaluation_report()
        labels, matrix = report.get("labels", []), report.get("matrix", [])
        if not matrix:
            status.setText("Train the intent model to view the confusion matrix.")
            return
        dialog = QDialog(widget)
        dialog.setWindowTitle("Held-out intent confusion matrix")
        rows = QVBoxLayout(dialog)
        rows.addWidget(QLabel("Rows show actual intents. Columns show predicted intents."))
        table = QTableWidget(len(labels), len(labels))
        table.setVerticalHeaderLabels(labels)
        table.setHorizontalHeaderLabels(labels)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for index, values in enumerate(matrix):
            for column, value in enumerate(values):
                table.setItem(index, column, QTableWidgetItem(str(value)))
        table.resizeColumnsToContents()
        rows.addWidget(table)
        dialog.resize(900, 550)
        dialog.exec()

    for label, callback in (("Train or retrain models", train), ("Analyze latest resource sample", analyze),
                            ("View intent confusion matrix", show_matrix),
                            ("Clear learning data", clear_data)):
        button = QPushButton(label)
        button.clicked.connect(callback)
        layout.addWidget(button)
    layout.addWidget(evaluation)
    layout.addWidget(status)
    layout.addStretch()
    return widget
