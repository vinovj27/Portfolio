"""Generates the Power BI project (PBIP: TMDL semantic model + PBIR report) for the phishing study.

Usage: python build_pbip.py OUT_DIR "C:\\path\\to\\data\\" TEMPLATE_DIR [CULTURE]
The data folder holds the CSVs written by analysis/train.py.
"""
import hashlib
import json
import shutil
import sys
import uuid
from pathlib import Path

NAME = "PhishingDetection"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
VERSIONS = {"visual": "2.15.0", "report": "3.4.0", "page": "2.3.1"}
W, H = 1280, 720
NAVY, PURPLE, RED, GREEN, GREY, AMBER = "#1B1F3B", "#6C3BFF", "#E5484D", "#12A150", "#8A8FA3", "#F5A524"


def tag(*parts):
    return str(uuid.UUID(hashlib.md5("|".join(parts).encode()).hexdigest()))


def vid(*parts):
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:20]


# ---------------------------------------------------------------- semantic model

TABLES = {
    "emails": {
        "file": "emails.csv",
        "columns": [("email_id", "int64"), ("num_words", "int64"), ("num_unique_words", "int64"), ("num_stopwords", "int64"),
                    ("num_links", "int64"), ("num_unique_domains", "int64"), ("num_email_addresses", "int64"),
                    ("num_spelling_errors", "int64"), ("num_urgent_keywords", "int64"), ("label", "int64"),
                    ("copies", "int64"), ("split", "string"), ("class", "string"),
                    ("score_logistic_regression", "double"), ("score_decision_tree", "double"),
                    ("score_random_forest", "double"), ("score_gradient_boosting", "double")],
        "measures": [
            ("Emails in dataset", "SUM(emails[copies])", "#,0"),
            ("Emails in dataset (label)", 'FORMAT([Emails in dataset], "#,0", "en-US")', None),
            ("Unique emails (label)", 'FORMAT([Unique emails], "#,0", "en-US")', None),
            ("Unique emails", "COUNTROWS(emails)", "#,0"),
            ("Duplicate rows", "[Emails in dataset] - [Unique emails]", "#,0"),
            ("Duplicate share", "DIVIDE([Duplicate rows], [Emails in dataset])", "0.0%"),
            ("Phishing emails", "CALCULATE(SUM(emails[copies]), emails[label] = 1)", "#,0"),
            ("Phishing share", "DIVIDE([Phishing emails], [Emails in dataset])", "0.00%"),
            ("Avg words", "AVERAGE(emails[num_words])", "#,0"),
            ("Avg links", "AVERAGE(emails[num_links])", "0.00"),
            ("Avg link domains", "AVERAGE(emails[num_unique_domains])", "0.00"),
            ("Avg urgent keywords", "AVERAGE(emails[num_urgent_keywords])", "0.00"),
            ("Spelling errors per 100 words", "DIVIDE(SUM(emails[num_spelling_errors]), SUM(emails[num_words])) * 100", "0.0"),
            ("Share with links", "DIVIDE(CALCULATE(COUNTROWS(emails), emails[num_links] > 0), COUNTROWS(emails))", "0.0%"),
            ("Share with urgent words", "DIVIDE(CALCULATE(COUNTROWS(emails), emails[num_urgent_keywords] > 0), COUNTROWS(emails))", "0.0%"),
        ],
    },
    "model_metrics": {
        "file": "model_metrics.csv",
        "columns": [("protocol", "string"), ("model", "string"), ("threshold", "double"), ("accuracy", "double"),
                    ("precision", "double"), ("recall", "double"), ("f1", "double"), ("roc_auc", "double"),
                    ("pr_auc", "double"), ("tp", "int64"), ("fp", "int64"), ("fn", "int64"), ("tn", "int64"),
                    ("test_emails", "int64"), ("train_seconds", "double")],
        "measures": [(label, f'CALCULATE(MAX(model_metrics[{col}]), model_metrics[protocol] = "Proper protocol")', fmt)
                     for label, col, fmt in [("Precision (phishing)", "precision", "0.0%"), ("Recall (phishing)", "recall", "0.0%"),
                                             ("F1 score", "f1", "0.000"), ("PR-AUC", "pr_auc", "0.000"),
                                             ("ROC-AUC", "roc_auc", "0.000"), ("Threshold used", "threshold", "0.00")]]
        + [(label, f'CALCULATE(SUM(model_metrics[{col}]), model_metrics[protocol] = "Proper protocol")', "#,0")
           for label, col in [("Phishing caught", "tp"), ("Phishing missed", "fn"), ("False alarms", "fp")]]
        + [("RF PR-AUC, raw counts", 'CALCULATE(MAX(model_metrics[pr_auc]), model_metrics[protocol] = "Proper, raw counts only", model_metrics[model] = "Random Forest")', "0.000"),
           ("RF PR-AUC, with ratios", 'CALCULATE(MAX(model_metrics[pr_auc]), model_metrics[protocol] = "Proper protocol", model_metrics[model] = "Random Forest")', "0.000"),
           ("Chance PR-AUC", 'CALCULATE(MAX(model_metrics[pr_auc]), model_metrics[model] = "Baseline (always safe)")', "0.000")],
    },
    "threshold_curve": {
        "file": "threshold_curve.csv",
        "columns": [("model", "string"), ("threshold", "double"), ("flagged", "int64"), ("tp", "int64"), ("fp", "int64"),
                    ("fn", "int64"), ("precision", "double"), ("recall", "double"), ("f1", "double")],
        "measures": [
            ("Selected model", "SELECTEDVALUE('Models'[model], \"Random Forest\")", None),
            ("Selected threshold", "SELECTEDVALUE('Thresholds'[threshold], 0.5)", "0.00"),
        ] + [(label, f"VAR m = [Selected model] RETURN CALCULATE(AVERAGE(threshold_curve[{col}]), threshold_curve[model] = m)", fmt)
             for label, col, fmt in [("Curve precision", "precision", "0%"), ("Curve recall", "recall", "0%"), ("Curve F1", "f1", "0.00")]]
        + [(label, "VAR m = [Selected model] VAR t = [Selected threshold] RETURN "
                   f"CALCULATE({agg}(threshold_curve[{col}]), threshold_curve[model] = m, threshold_curve[threshold] = t)", fmt)
           for label, agg, col, fmt in [("Caught at threshold", "SUM", "tp", "#,0"), ("Missed at threshold", "SUM", "fn", "#,0"),
                                        ("False alarms at threshold", "SUM", "fp", "#,0"),
                                        ("Precision at threshold", "AVERAGE", "precision", "0.0%"),
                                        ("Recall at threshold", "AVERAGE", "recall", "0.0%")]],
    },
    "feature_importance": {
        "file": "feature_importance.csv",
        "columns": [("model", "string"), ("feature", "string"), ("pr_auc_drop", "double"), ("std", "double")],
        "measures": [("Importance (PR-AUC drop)",
                      "VAR m = [Selected model] RETURN CALCULATE(SUM(feature_importance[pr_auc_drop]), feature_importance[model] = m)",
                      "0.000")],
    },
    "poster_vs_replication": {
        "file": "poster_vs_replication.csv",
        "columns": [("model", "string"), ("poster_reported_accuracy", "double"), ("replicated_accuracy", "double"),
                    ("replicated_recall", "double"), ("replicated_precision", "double"), ("replicated_f1", "double")],
        "measures": [("Reported accuracy", "SUM(poster_vs_replication[poster_reported_accuracy])", "0.0%"),
                     ("Replicated accuracy", "SUM(poster_vs_replication[replicated_accuracy])", "0.0%"),
                     ("Phishing recall", "SUM(poster_vs_replication[replicated_recall])", "0.0%")],
    },
    "data_quality": {
        "file": "data_quality.csv",
        "columns": [("metric", "string"), ("value", "double")],
        "measures": [("Always-safe accuracy",
                      'CALCULATE(MAX(data_quality[value]), data_quality[metric] = "always_safe_accuracy_poster_split")', "0.00%"),
                     ("Test rows seen in training",
                      'CALCULATE(MAX(data_quality[value]), data_quality[metric] = "poster_test_rows_seen_in_train")', "0.0%")],
    },
}

M_TYPE = {"int64": "Int64.Type", "double": "type number", "string": "type text"}


def table_tmdl(name, spec):
    lines = [f"table {name}", f"\tlineageTag: {tag(name)}", ""]
    for mname, expr, fmt in spec["measures"]:
        lines.append(f"\tmeasure '{mname}' = {expr}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tlineageTag: {tag(name, 'm', mname)}", ""]
    for col, dtype in spec["columns"]:
        lines += [f"\tcolumn {col}", f"\t\tdataType: {dtype}"]
        if dtype == "double":
            lines.append("\t\tformatString: 0.0000")
        lines += [f"\t\tlineageTag: {tag(name, 'c', col)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {col}", "",
                  "\t\tannotation SummarizationSetBy = Automatic", ""]
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t in spec["columns"])
    lines += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
              f'\t\t\t\t    Source = Csv.Document(File.Contents(DataFolder & "{spec["file"]}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
              "\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
              f'\t\t\t\t    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")',
              "\t\t\t\tin", "\t\t\t\t    Typed", "", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(lines)


def m_table_tmdl(name, columns, m_lines):
    lines = [f"table {name}", f"\tlineageTag: {tag(name)}", ""]
    for col, dtype, fmt in columns:
        lines += [f"\tcolumn {col}", f"\t\tdataType: {dtype}"]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tlineageTag: {tag(name, 'c', col)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {col}", "",
                  "\t\tannotation SummarizationSetBy = Automatic", ""]
    lines += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet"]
    lines += [f"\t\t\t\t    {ln}" for ln in m_lines[:-1]] + ["\t\t\t\tin", f"\t\t\t\t    {m_lines[-1]}", "",
                                                             "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(lines)


CULTURE = "en-US"


def semantic_model(root: Path, data_folder: str):
    d = root / f"{NAME}.SemanticModel" / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    names = list(TABLES) + ["Models", "Thresholds"]
    (d / "model.tmdl").write_text("\n".join([
        "model Model", f"\tculture: {CULTURE}", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", f"\tsourceQueryCulture: {CULTURE}",
        "\tvalueFilterBehavior: independent", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        "annotation __PBI_TimeIntelligenceEnabled = 0", "", 'annotation PBI_ProTooling = ["DevMode"]', "",
        *[f"ref table {n}" for n in names], "", f"ref cultureInfo {CULTURE}", ""]), encoding="utf-8")
    (d / "expressions.tmdl").write_text(
        f'expression DataFolder = "{data_folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
        f"\tlineageTag: {tag('DataFolder')}\n\n\tannotation PBI_ResultType = Text\n", encoding="utf-8")
    for name, spec in TABLES.items():
        (d / "tables" / f"{name}.tmdl").write_text(table_tmdl(name, spec), encoding="utf-8")
    (d / "tables" / "Models.tmdl").write_text(m_table_tmdl("Models", [("model", "string", None)], [
        'Source = Table.FromColumns({{"Random Forest", "Gradient Boosting", "Decision Tree", "Logistic Regression"}}, {"model"}),',
        'Typed = Table.TransformColumnTypes(Source, {{"model", type text}})', "Typed"]), encoding="utf-8")
    (d / "tables" / "Thresholds.tmdl").write_text(m_table_tmdl("Thresholds", [("threshold", "double", "0.00")], [
        'Source = Table.FromColumns({List.Transform(List.Numbers(1, 49), each Number.Round(_ * 0.02, 2))}, {"threshold"}),',
        'Typed = Table.TransformColumnTypes(Source, {{"threshold", type number}})', "Typed"]), encoding="utf-8")
    rels = []
    for t in ("threshold_curve", "feature_importance"):
        rels += [f"relationship {tag('rel', t)}", f"\tfromColumn: {t}.model", "\ttoColumn: Models.model", ""]
    (d / "relationships.tmdl").write_text("\n".join(rels), encoding="utf-8")


# ---------------------------------------------------------------- report

def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def measure(entity, prop):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
            "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}


def column(entity, prop):
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
            "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}


def container(page, key, vtype, pos, roles=None, title=None, objects=None, extra=None, sort=None):
    x, y, w, h = pos
    visual = {"visualType": vtype}
    if roles:
        visual["query"] = {"queryState": {role: {"projections": projs} for role, projs in roles.items()}}
        if sort:
            visual["query"]["sortDefinition"] = {"sort": [{"field": sort["field"], "direction": "Descending"}]}
    if objects:
        visual["objects"] = objects
    vco = {}
    if title:
        vco["title"] = [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]
        vco["subTitle"] = [{"properties": {"show": lit("false")}}]
    if extra:
        vco.update(extra)
    if vco:
        visual["visualContainerObjects"] = vco
    return {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/{VERSIONS['visual']}/schema.json",
            "name": vid(page, key), "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
            "visual": visual}


def textbox(page, key, pos, runs_by_paragraph):
    paragraphs = [{"textRuns": [{"value": text, "textStyle": style} for text, style in runs]} for runs in runs_by_paragraph]
    v = container(page, key, "textbox", pos, objects={"general": [{"properties": {"paragraphs": paragraphs}}]})
    v["visual"]["visualContainerObjects"] = {"background": [{"properties": {"show": lit("false")}}],
                                             "border": [{"properties": {"show": lit("false")}}]}
    return v


def header(page, title, subtitle):
    return textbox(page, "header", (24, 6, 1232, 90), [
        [(title, {"fontSize": "20pt", "fontWeight": "bold", "color": NAVY, "fontFamily": "Segoe UI Semibold"})],
        [(subtitle, {"fontSize": "10.5pt", "color": GREY})]])


def card(page, key, pos, entity, prop, title):
    return container(page, key, "card", pos, {"Values": [measure(entity, prop)]}, title,
                     objects={"labels": [{"properties": {"fontSize": lit("26D"), "labelDisplayUnits": lit("1D"), "color": {"solid": {"color": lit(f"'{NAVY}'")}}}}],
                              "categoryLabels": [{"properties": {"show": lit("false")}}]})


def series_colors(entity, props_colors):
    return [{"properties": {"fill": {"solid": {"color": lit(f"'{c}'")}}},
             "selector": {"metadata": f"{entity}.{p}"}} for p, c in props_colors]


def slicer(page, key, pos, entity, col, title, dropdown=False):
    objs = {"selection": [{"properties": {"singleSelect": lit("true")}}],
            "data": [{"properties": {"mode": lit("'Dropdown'" if dropdown else "'Basic'")}}],
            "header": [{"properties": {"show": lit("false")}}]}
    return container(page, key, "slicer", pos, {"Values": [column(entity, col)]}, title, objects=objs)


def bullets(page, key, pos, heading, items):
    paras = [[(heading, {"fontSize": "13pt", "fontWeight": "bold", "color": NAVY})]]
    paras += [[("• " + t, {"fontSize": "10.5pt", "color": "#3A3F5C"})] for t in items]
    return textbox(page, key, pos, paras)


NO_TOTALS = {"total": [{"properties": {"totals": lit("false")}}]}


def pages():
    out = []

    p = "overview"
    out.append((p, "Why 98.9% accuracy misled", [
        header(p, "Email phishing detection: what the 98.9% accuracy hid",
               "IS734 project re-run on the real Kaggle Email Phishing Dataset (524,846 emails) with an honest evaluation"),
        card(p, "c1", (24, 100, 296, 110), "emails", "Emails in dataset (label)", "Emails in the dataset"),
        card(p, "c2", (336, 100, 296, 110), "emails", "Phishing share", "Share that are phishing"),
        card(p, "c3", (648, 100, 296, 110), "emails", "Duplicate share", "Rows that are exact duplicates"),
        card(p, "c4", (960, 100, 296, 110), "data_quality", "Always-safe accuracy", "Accuracy of always saying 'safe'"),
        container(p, "bars", "clusteredBarChart", (24, 226, 800, 470),
                  {"Category": [column("poster_vs_replication", "model")],
                   "Y": [measure("poster_vs_replication", "Reported accuracy"), measure("poster_vs_replication", "Replicated accuracy"),
                         measure("poster_vs_replication", "Phishing recall")]},
                  "Poster protocol: accuracy is ~99% for every model, but phishing recall is 0-35%",
                  objects={"dataPoint": series_colors("poster_vs_replication", [("Reported accuracy", GREY),
                                                                                ("Replicated accuracy", PURPLE),
                                                                                ("Phishing recall", RED)]),
                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
        bullets(p, "notes", (840, 226, 416, 470), "What went wrong in the original poster", [
            "Only 1.3% of emails are phishing, so labelling everything 'safe' already scores 98.7% accuracy.",
            "Logistic Regression's 98.7% caught 0 phishing emails in the replication (2 of 2,113 in the poster).",
            "61% of rows are exact duplicates; 75% of test rows also appeared in training, inflating scores.",
            "Accuracy was the only metric reported. Precision, recall and PR-AUC on the phishing class tell the real story.",
            "The next pages re-run the study properly: duplicates removed, a grouped split, class weights and tuned thresholds."]),
    ]))

    p = "models"
    out.append((p, "Honest model comparison", [
        header(p, "Honest model comparison",
               "205,052 unique emails · grouped 70/30 split so no email appears in both train and test · threshold tuned on validation data"),
        container(p, "table", "tableEx", (24, 100, 760, 290),
                  {"Values": [column("model_metrics", "model"), measure("model_metrics", "Precision (phishing)"), measure("model_metrics", "Recall (phishing)"),
                              measure("model_metrics", "F1 score"), measure("model_metrics", "PR-AUC"), measure("model_metrics", "ROC-AUC"),
                              measure("model_metrics", "Threshold used")]},
                  "Phishing-class metrics on the held-out test set", objects=NO_TOTALS),
        container(p, "prauc", "clusteredBarChart", (800, 100, 456, 290),
                  {"Category": [column("model_metrics", "model")], "Y": [measure("model_metrics", "PR-AUC")]},
                  "PR-AUC (chance = 0.029)", sort=measure("model_metrics", "PR-AUC"),
                  objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{PURPLE}'")}}}}],
                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
        container(p, "caught", "barChart", (24, 406, 620, 290),
                  {"Category": [column("model_metrics", "model")],
                   "Y": [measure("model_metrics", "Phishing caught"), measure("model_metrics", "Phishing missed")]},
                  "Phishing emails caught vs missed (test set)",
                  objects={"dataPoint": series_colors("model_metrics", [("Phishing caught", GREEN), ("Phishing missed", RED)]),
                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
        container(p, "alarms", "clusteredBarChart", (660, 406, 300, 290),
                  {"Category": [column("model_metrics", "model")], "Y": [measure("model_metrics", "False alarms")]},
                  "False alarms (safe emails flagged)",
                  objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{AMBER}'")}}}}],
                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
        card(p, "raw", (976, 406, 280, 140), "model_metrics", "RF PR-AUC, raw counts", "Random Forest, 8 raw counts"),
        card(p, "eng", (976, 556, 280, 140), "model_metrics", "RF PR-AUC, with ratios", "Random Forest, + ratio features"),
    ]))

    p = "threshold"
    out.append((p, "Threshold explorer", [
        header(p, "Threshold explorer",
               "Pick a model and a decision threshold: lower thresholds catch more phishing but raise more false alarms"),
        slicer(p, "model", (24, 100, 296, 190), "Models", "model", "Model"),
        slicer(p, "thr", (24, 300, 296, 110), "Thresholds", "threshold", "Decision threshold", dropdown=True),
        card(p, "k1", (336, 100, 176, 104), "threshold_curve", "Caught at threshold", "Phishing caught"),
        card(p, "k2", (520, 100, 176, 104), "threshold_curve", "Missed at threshold", "Phishing missed"),
        card(p, "k3", (704, 100, 176, 104), "threshold_curve", "False alarms at threshold", "False alarms"),
        card(p, "k4", (888, 100, 176, 104), "threshold_curve", "Precision at threshold", "Precision"),
        card(p, "k5", (1072, 100, 184, 104), "threshold_curve", "Recall at threshold", "Recall"),
        container(p, "curve", "lineChart", (336, 216, 920, 480),
                  {"Category": [column("threshold_curve", "threshold")],
                   "Y": [measure("threshold_curve", "Curve precision"), measure("threshold_curve", "Curve recall"),
                         measure("threshold_curve", "Curve F1")]},
                  "Precision, recall and F1 across thresholds (selected model)",
                  objects={"dataPoint": series_colors("threshold_curve", [("Curve precision", PURPLE), ("Curve recall", RED),
                                                                          ("Curve F1", NAVY)])}),
        bullets(p, "notes", (24, 424, 296, 272), "How to read this", [
            "Defaults: Random Forest at 0.50 until you pick something.",
            "The tuned threshold for each model is on the previous page.",
            "A mail filter would favour recall; a SOC triage queue would favour precision."]),
    ]))

    p = "signals"
    out.append((p, "Phishing signals", [
        header(p, "What signals phishing?",
               "Permutation importance on the test set (drop in PR-AUC when a feature is shuffled) and feature profiles by class"),
        slicer(p, "model", (24, 100, 260, 190), "Models", "model", "Model"),
        container(p, "imp", "clusteredBarChart", (300, 100, 560, 596),
                  {"Category": [column("feature_importance", "feature")], "Y": [measure("feature_importance", "Importance (PR-AUC drop)")]},
                  "Feature importance (selected model)", sort=measure("feature_importance", "Importance (PR-AUC drop)"),
                  objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(f"'{PURPLE}'")}}}}],
                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
        container(p, "share", "clusteredColumnChart", (876, 100, 380, 300),
                  {"Category": [column("emails", "class")],
                   "Y": [measure("emails", "Share with links"), measure("emails", "Share with urgent words")]},
                  "Share of unique emails with links / urgent words",
                  objects={"dataPoint": series_colors("emails", [("Share with links", PURPLE), ("Share with urgent words", AMBER)]),
                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
        container(p, "profile", "tableEx", (876, 416, 380, 280),
                  {"Values": [column("emails", "class"), measure("emails", "Unique emails (label)"), measure("emails", "Avg words"),
                              measure("emails", "Avg links"), measure("emails", "Avg urgent keywords"),
                              measure("emails", "Spelling errors per 100 words")]},
                  "Average profile by class", objects=NO_TOTALS),
        bullets(p, "notes", (24, 306, 260, 390), "Takeaways", [
            "Length-normalised ratios beat raw counts: they describe writing style, not email length.",
            "Surprise: safe emails here contain links more often than phishing ones. Most safe mail is Enron corporate email, so the model partly learns the source, not universal phishing rules.",
            "Urgent words appear in about a quarter of both classes, so on their own they barely separate them.",
            "Eight count features cap performance; the next step is text features (TF-IDF or embeddings) on raw emails."]),
    ]))
    return out


THEME = {
    "name": "Phishing Study",
    "dataColors": [PURPLE, RED, NAVY, GREEN, AMBER, "#2D9CDB", "#9B51E0", GREY],
    "background": "#FFFFFF", "foreground": NAVY, "tableAccent": PURPLE,
    "visualStyles": {
        "page": {"*": {"background": [{"color": {"solid": {"color": "#F4F5FA"}}, "transparency": 0}]}},
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": "#E3E5EF"}}, "radius": 12}],
            "padding": [{"top": 10, "bottom": 10, "left": 12, "right": 12}],
            "title": [{"show": True, "fontColor": {"solid": {"color": NAVY}}, "fontSize": 11, "bold": True}],
        }},
    },
}


def report(root: Path, template: Path):
    r = root / f"{NAME}.Report"
    shutil.copytree(template / f"{NAME}.Report" / "StaticResources", r / "StaticResources", dirs_exist_ok=True)
    (r / "StaticResources" / "RegisteredResources").mkdir(parents=True, exist_ok=True)
    (r / "StaticResources" / "RegisteredResources" / "PhishingTheme.json").write_text(json.dumps(THEME, indent=1), encoding="utf-8")
    for f in [".platform", "definition.pbir", "definition/version.json"]:
        (r / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(template / f"{NAME}.Report" / f, r / f)
    rep = json.loads((template / f"{NAME}.Report" / "definition" / "report.json").read_text())
    rep["themeCollection"]["customTheme"] = {"name": "PhishingTheme.json", "reportVersionAtImport": VERSIONS,
                                             "type": "RegisteredResources"}
    rep["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources",
                                    "items": [{"name": "PhishingTheme.json", "path": "PhishingTheme.json", "type": "CustomTheme"}]})
    (r / "definition" / "report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    pdir = r / "definition" / "pages"
    if pdir.exists():
        shutil.rmtree(pdir)
    order = []
    for name, display, visuals in pages():
        order.append(name)
        (pdir / name / "visuals").mkdir(parents=True)
        (pdir / name / "page.json").write_text(json.dumps({
            "$schema": f"{SCHEMA}/item/report/definition/page/2.1.0/schema.json", "name": name, "displayName": display,
            "displayOption": "FitToPage", "height": H, "width": W}, indent=2), encoding="utf-8")
        for z, v in enumerate(visuals):
            v["position"]["z"] = z * 1000
            v["position"]["tabOrder"] = z * 1000
            (pdir / name / "visuals" / v["name"]).mkdir()
            (pdir / name / "visuals" / v["name"] / "visual.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
    (pdir / "pages.json").write_text(json.dumps({
        "$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.1.0/schema.json", "pageOrder": order,
        "activePageName": order[0]}, indent=2), encoding="utf-8")


def main(out: Path, data_folder: str, template: Path):
    for sub in (f"{NAME}.SemanticModel/definition", f"{NAME}.Report"):
        if (out / sub).exists():
            shutil.rmtree(out / sub)
    out.mkdir(parents=True, exist_ok=True)
    for f in [f"{NAME}.pbip", ".gitignore", f"{NAME}.SemanticModel/.platform", f"{NAME}.SemanticModel/definition.pbism"]:
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(template / f, out / f)
    semantic_model(out, data_folder)
    d = out / f"{NAME}.SemanticModel" / "definition"
    shutil.copy(template / f"{NAME}.SemanticModel/definition/database.tmdl", d / "database.tmdl")
    (d / "cultures").mkdir(exist_ok=True)
    (d / "cultures" / f"{CULTURE}.tmdl").write_text(f"cultureInfo {CULTURE}\n\n", encoding="utf-8")
    report(out, template)


if __name__ == "__main__":
    if len(sys.argv) > 4:
        CULTURE = sys.argv[4]
    main(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
