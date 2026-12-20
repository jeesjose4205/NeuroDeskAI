# Local machine learning

## Intent classification

The source dataset in data/training contains 20 categories with 15 training and three held-out phrases per category. Each TSV line holds a label and pipe-delimited examples. Tests check class counts, training uniqueness and exact separation. The set was written for this project and does not measure real microphone accuracy or generalization to a wider population.

Run `.\.venv\Scripts\python.exe -m tools.train` from the root to train and regenerate baseline.json and evaluation.json. The preferred pipeline uses scikit-learn TF-IDF word unigrams and bigrams with logistic regression. The bundled model was trained with the portable NumPy/SciPy implementation because scikit-learn was unavailable. It uses smoothed IDF, L2 row normalization and L-BFGS multinomial logistic regression. The serialized representation contains vocabulary, IDF, coefficient matrix, intercepts and class labels. Prediction uses sparse counts and softmax. The code does not unpickle arbitrary model files.

| Metric | Held-out result |
| --- | ---: |
| Accuracy | 95.00% |
| Macro precision | 96.25% |
| Macro recall | 95.00% |
| Macro F1 | 94.86% |

57 of 60 examples were classified correctly by the stored model. See [the confusion matrix](../data/training/evaluation.json) in the reported label order, actual classes by row. This is top-class accuracy. End-to-end routing applies deterministic rules and a confidence gate. An opt-in threshold of 0.18 applies to a limited group of read-only fallback intents and does not authorize OS changes.

## User learning

Settings → Learning controls consent. Retraining in the UI writes per-user SQLite values. Clearing learning data restores the bundled baseline. Disabling learning or using private mode stops learning and classifier lookup.

- Recommendations start with counted launches. A random forest can train on at least 12 launches spanning two applications. It estimates app choices by weekday and hour and stores ranked results for 168 time slots. Retrain after gathering observations.
- Anomaly analysis uses at most 500 opt-in samples collected no more than once per minute while resource monitoring is active. After at least 31 readings it fits an Isolation Forest on previous CPU and RAM percentages and checks the newest sample. An unusual reading warrants investigation. No automatic process action follows.
- Document comparison builds TF-IDF vectors on demand and sorts cosine similarity pairs with shared terms. Up to twelve files and 30,000 characters per file are compared. A standard-library implementation handles missing scikit-learn. Scores measure shared vocabulary and do not establish plagiarism.

The personal recommendation and anomaly models have no evaluation scores yet. No usage samples were fabricated.

## Preview implementation notes

When scikit-learn is missing, training falls back to NumPy and SciPy, recommendations use weekday and hour weighting, and anomaly checks use median absolute deviation. Use python -m tools.train --portable to explicitly select portable intent training. Both the automatic and forced portable training paths were exercised. The forest backends still require a full environment.
