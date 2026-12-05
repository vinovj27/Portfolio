"""Builds the Power BI source tables from the IS734 poster's confusion matrices and checks them against the poster."""
import csv
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

# Confusion matrices from the IS734 poster: (true negatives, false positives, false negatives, true positives).
# Rows are the actual class, so phishing emails = FN + TP.
MODELS = {
    "Logistic Regression": (155341, 0, 2111, 2),
    "Decision Tree": (154384, 957, 1385, 728),
    "Random Forest": (155247, 94, 1562, 551),
    "Gradient Boosting": (155322, 19, 2036, 77),
}
POSTER_ACCURACY = {"Logistic Regression": 0.9866, "Decision Tree": 0.9851, "Random Forest": 0.9895, "Gradient Boosting": 0.9869}


def metrics(tn: int, fp: int, fn: int, tp: int) -> dict:
    n = tn + fp + fn + tp
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn)
    specificity = tn / (tn + fp)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    mcc = (tp * tn - fp * fn) / math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return {"accuracy": (tp + tn) / n, "precision": precision, "recall": recall, "specificity": specificity,
            "f1": f1, "balanced_accuracy": (recall + specificity) / 2, "mcc": mcc,
            "false_alarms_per_10k": fp / (tn + fp) * 10000}


def main() -> None:
    DATA.mkdir(exist_ok=True)
    totals = {sum(v) for v in MODELS.values()}
    assert totals == {157454}, totals
    for name, (tn, fp, fn, tp) in MODELS.items():
        assert round((tn + tp) / sum(MODELS[name]), 4) == POSTER_ACCURACY[name], name

    with open(DATA / "confusion_matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Model", "Actual", "Predicted", "Emails"])
        for name, (tn, fp, fn, tp) in MODELS.items():
            w.writerows([[name, "Legitimate", "Legitimate", tn], [name, "Legitimate", "Phishing", fp],
                         [name, "Phishing", "Legitimate", fn], [name, "Phishing", "Phishing", tp]])

    with open(DATA / "model_metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        keys = list(metrics(*MODELS["Random Forest"]))
        w.writerow(["Model", "TN", "FP", "FN", "TP", *keys])
        for name, cm in MODELS.items():
            m = metrics(*cm)
            w.writerow([name, *cm, *(round(m[k], 6) for k in keys)])

    legit = MODELS["Random Forest"][0] + MODELS["Random Forest"][1]
    phish = MODELS["Random Forest"][2] + MODELS["Random Forest"][3]
    with open(DATA / "dataset.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Class", "Emails"])
        w.writerows([["Legitimate", legit], ["Phishing", phish]])

    print(f"baseline (always 'legitimate') accuracy: {legit / (legit + phish):.4f}")
    for name, cm in MODELS.items():
        m = metrics(*cm)
        print(f"{name:<20} accuracy {m['accuracy']:.4f}  recall {m['recall']:.4f}  precision {m['precision']:.3f}  "
              f"F1 {m['f1']:.3f}  MCC {m['mcc']:.3f}")


if __name__ == "__main__":
    main()
