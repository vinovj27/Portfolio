"""Re-runs the IS734 phishing study correctly and exports the tables the Power BI report reads.

Data: Kaggle "Email Phishing Dataset" by Ethan Cratchley (Apache 2.0), email_phishing_data.csv.
Two protocols are compared:
  poster  - random 70/30 split of all 524,846 rows, default models, accuracy (what the poster did)
  proper  - exact duplicates removed, group split so identical emails never cross train/test,
            length-normalised ratio features, class weighting, threshold tuned on a validation split,
            precision/recall/PR-AUC on the phishing class
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.tree import DecisionTreeClassifier

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "powerbi" / "data"
SEED = 42
FEATURES = ["num_words", "num_unique_words", "num_stopwords", "num_links", "num_unique_domains",
            "num_email_addresses", "num_spelling_errors", "num_urgent_keywords"]
LABELS = {"num_words": "Words", "num_unique_words": "Unique words", "num_stopwords": "Stopwords",
          "num_links": "Links", "num_unique_domains": "Unique link domains", "num_email_addresses": "Email addresses",
          "num_spelling_errors": "Spelling errors", "num_urgent_keywords": "Urgent keywords"}
ENGINEERED = {"unique_ratio": "Unique-word ratio", "stopword_ratio": "Stopword ratio", "error_ratio": "Spelling-error ratio",
              "links_per_100w": "Links per 100 words", "domains_per_link": "Domains per link"}
LABELS.update(ENGINEERED)
POSTER = {"Logistic Regression": 0.9866, "Decision Tree": 0.9851, "Random Forest": 0.9895, "Gradient Boosting": 0.9869}


def engineer(d: pd.DataFrame) -> pd.DataFrame:
    """Length-normalised ratios: raw counts mostly measure email length, ratios measure style."""
    w = d["num_words"].clip(lower=1)
    x = d[FEATURES].copy()
    x["unique_ratio"] = d["num_unique_words"] / w
    x["stopword_ratio"] = d["num_stopwords"] / w
    x["error_ratio"] = d["num_spelling_errors"] / w
    x["links_per_100w"] = 100 * d["num_links"] / w
    x["domains_per_link"] = d["num_unique_domains"] / d["num_links"].clip(lower=1)
    return x


def poster_models():
    return {
        "Logistic Regression": LogisticRegression(max_iter=1000),
        "Decision Tree": DecisionTreeClassifier(random_state=SEED),
        "Random Forest": RandomForestClassifier(n_estimators=100, n_jobs=-1, random_state=SEED),
        "Gradient Boosting": HistGradientBoostingClassifier(random_state=SEED),
    }


def proper_models():
    log1p = FunctionTransformer(np.log1p)
    return {
        "Baseline (always safe)": DummyClassifier(strategy="most_frequent"),
        "Logistic Regression": make_pipeline(log1p, StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")),
        "Decision Tree": DecisionTreeClassifier(max_depth=12, min_samples_leaf=20, class_weight="balanced", random_state=SEED),
        "Random Forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced_subsample",
                                                n_jobs=-1, random_state=SEED),
        "Gradient Boosting": HistGradientBoostingClassifier(max_iter=400, learning_rate=0.08, class_weight="balanced",
                                                            random_state=SEED),
    }


def scores(model, X):
    return model.predict_proba(X)[:, 1] if hasattr(model, "predict_proba") else model.predict(X).astype(float)


def metric_row(protocol, name, y, p, threshold, seconds):
    pred = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    ranked = len(np.unique(p)) > 1
    return {"protocol": protocol, "model": name, "threshold": round(float(threshold), 4),
            "accuracy": accuracy_score(y, pred), "precision": precision_score(y, pred, zero_division=0),
            "recall": recall_score(y, pred), "f1": f1_score(y, pred, zero_division=0),
            "roc_auc": roc_auc_score(y, p) if ranked else 0.5, "pr_auc": average_precision_score(y, p) if ranked else y.mean(),
            "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn), "test_emails": int(len(y)),
            "train_seconds": round(seconds, 2)}


def best_threshold(y, p):
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = 2 * prec * rec / np.maximum(prec + rec, 1e-12)
    i = int(np.nanargmax(f1[:-1])) if len(thr) else 0
    return float(thr[i]) if len(thr) else 0.5


def main():
    raw = pd.read_csv(HERE / "email_phishing_data.csv")
    X, y = raw[FEATURES], raw["label"]
    rows = []

    # 1. Poster protocol: random split on everything, default settings, threshold 0.5.
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=SEED)
    poster_copies = Xte.merge(Xtr.drop_duplicates(), how="left", indicator=True)["_merge"].eq("both").mean()
    for name, model in poster_models().items():
        t = time.perf_counter()
        model.fit(Xtr, ytr)
        rows.append(metric_row("Poster protocol", name, yte.to_numpy(), scores(model, Xte), 0.5, time.perf_counter() - t))
        print("poster", name, round(rows[-1]["accuracy"], 4), "recall", round(rows[-1]["recall"], 4))

    # 2. Proper protocol on unique emails, grouped by feature vector.
    counts = raw.groupby(FEATURES + ["label"]).size().rename("copies").reset_index()
    counts["group"] = counts.groupby(FEATURES).ngroup()
    gss = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=SEED)
    train_idx, test_idx = next(gss.split(counts, counts["label"], counts["group"]))
    train, test = counts.iloc[train_idx], counts.iloc[test_idx]
    fit_idx, val_idx = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED)
                            .split(train, train["label"], train["group"]))
    fit, val = train.iloc[fit_idx], train.iloc[val_idx]

    Xfit, Xval, Xtest = engineer(fit), engineer(val), engineer(test)
    raw_rf = proper_models()["Random Forest"]
    t = time.perf_counter()
    raw_rf.fit(fit[FEATURES], fit["label"])
    th = best_threshold(val["label"].to_numpy(), scores(raw_rf, val[FEATURES]))
    rows.append(metric_row("Proper, raw counts only", "Random Forest", test["label"].to_numpy(),
                           scores(raw_rf, test[FEATURES]), th, time.perf_counter() - t))
    print("raw-only RF pr_auc", round(rows[-1]["pr_auc"], 4))

    curves, importances, test_scores = [], [], pd.DataFrame(index=test.index)
    for name, model in proper_models().items():
        t = time.perf_counter()
        model.fit(Xfit, fit["label"])
        threshold = best_threshold(val["label"].to_numpy(), scores(model, Xval)) if "Baseline" not in name else 0.5
        p = scores(model, Xtest)
        rows.append(metric_row("Proper protocol", name, test["label"].to_numpy(), p, threshold, time.perf_counter() - t))
        print("proper", name, {k: round(v, 4) for k, v in rows[-1].items() if k in ("precision", "recall", "f1", "pr_auc")})
        if "Baseline" in name:
            continue
        test_scores[name] = p
        yt = test["label"].to_numpy()
        for th in np.round(np.arange(0.02, 1.0, 0.02), 2):
            pred = p >= th
            tp, fp = int((pred & (yt == 1)).sum()), int((pred & (yt == 0)).sum())
            fn = int((~pred & (yt == 1)).sum())
            curves.append({"model": name, "threshold": th, "flagged": tp + fp, "tp": tp, "fp": fp, "fn": fn,
                           "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn),
                           "f1": 2 * tp / (2 * tp + fp + fn) if tp else 0.0})
        imp = permutation_importance(model, Xtest, test["label"], scoring="average_precision",
                                     n_repeats=5, random_state=SEED, n_jobs=-1)
        for f, m, s in zip(Xtest.columns, imp.importances_mean, imp.importances_std):
            importances.append({"model": name, "feature": LABELS[f], "pr_auc_drop": m, "std": s})

    metrics = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    metrics.round(5).to_csv(OUT / "model_metrics.csv", index=False)
    pd.DataFrame(curves).round(5).to_csv(OUT / "threshold_curve.csv", index=False)
    pd.DataFrame(importances).round(6).to_csv(OUT / "feature_importance.csv", index=False)

    emails = counts.drop(columns="group").copy()
    emails.insert(0, "email_id", np.arange(1, len(emails) + 1))
    emails["split"] = np.where(emails.index.isin(test.index), "Test", "Train")
    emails["class"] = emails["label"].map({0: "Safe", 1: "Phishing"})
    for name in test_scores:
        emails[f"score_{name.lower().replace(' ', '_')}"] = test_scores[name].reindex(emails.index).round(4)
    emails.to_csv(OUT / "emails.csv", index=False)

    best = metrics[metrics.protocol == "Proper protocol"].sort_values("pr_auc", ascending=False).iloc[0]
    quality = {
        "rows": int(len(raw)), "phishing_rows": int(y.sum()), "phishing_share": float(y.mean()),
        "duplicate_rows": int(raw.duplicated().sum()), "duplicate_share": float(raw.duplicated().mean()),
        "unique_emails": int(len(counts)), "unique_phishing": int(counts["label"].sum()),
        "conflicting_feature_vectors": int((counts.groupby(FEATURES)["label"].nunique() > 1).sum()),
        "poster_test_rows_seen_in_train": float(poster_copies),
        "always_safe_accuracy_poster_split": float(1 - yte.mean()), "best_model": best["model"],
        "best_pr_auc": float(best["pr_auc"]), "best_recall": float(best["recall"]), "best_precision": float(best["precision"]),
    }
    (OUT / "summary.json").write_text(json.dumps(quality, indent=1))
    pd.DataFrame([{"metric": k, "value": v} for k, v in quality.items() if not isinstance(v, str)]).to_csv(
        OUT / "data_quality.csv", index=False)
    pd.DataFrame([{"model": m, "poster_reported_accuracy": a,
                   **metrics[(metrics.protocol == "Poster protocol") & (metrics.model == m)][
                       ["accuracy", "recall", "precision", "f1"]].rename(columns=lambda c: "replicated_" + c).iloc[0].to_dict()}
                  for m, a in POSTER.items()]).round(5).to_csv(OUT / "poster_vs_replication.csv", index=False)
    print(json.dumps(quality, indent=1))


if __name__ == "__main__":
    main()
