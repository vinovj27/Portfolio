# Building the Power BI report

This takes about 30 minutes in Power BI Desktop (free, Windows). The finished report has three pages and matches the web version at https://vinovj27.github.io/Portfolio/phishing-bi/.

## 1. Load the data

1. **Get data > Text/CSV** and load `data/confusion_matrix.csv`. Rename the table to `Confusion`.
2. Load `data/model_metrics.csv` (rename it `Metrics`) for the comparison table, and `data/dataset.csv` (rename it `Dataset`).
3. In **Model view**, relate `Metrics[Model]` to `Confusion[Model]` (one-to-many, single direction).

## 2. Add measures and the theme

1. **Modeling > New table**: `Measures = ROW("x", 1)`. Hide the `x` column.
2. Add every measure in `measures.dax` to that table. Set Accuracy, Precision, Recall, Specificity, F1 Score and Balanced Accuracy to **Percentage** with 1–2 decimals.
3. **Modeling > New parameter > Numeric range**: create `Cost per Missed Phish` (0–5000, step 50, default 1000) and `Cost per False Alarm` (0–100, step 1, default 5). Keep "Add slicer to this page" ticked.
4. **View > Themes > Browse for themes** and pick `theme.json`.

## 3. Page 1: Overview ("Accuracy hides the misses")

- **Slicer**: `Confusion[Model]`, tile style, single select.
- **Cards**: Accuracy, Recall, Precision, F1 Score, MCC, Phishing Caught Label.
- **Clustered bar chart**: Axis = Model; Values = Accuracy and Recall. Add a constant line at `Baseline Accuracy` (Analytics pane).
- **Donut**: `Dataset[Class]` by `Dataset[Emails]`, to show the 1.3% phishing share.
- **Text box**: "Always answering 'legitimate' scores 98.66% accuracy. Logistic Regression scores 98.66% while catching 2 of 2,113 phishing emails."

## 4. Page 2: Error analysis

- **Matrix**: Rows = Actual, Columns = Predicted, Values = Emails. Add background-color conditional formatting on Emails (theme gradient). Sync the Model slicer from page 1 (**View > Sync slicers**).
- **100% stacked bar**: Axis = Model, Values = TP and FN, renamed "Caught" and "Missed".
- **Column chart**: Axis = Model, Value = False Alarms per 10k.
- **Scatter chart**: X = Precision, Y = Recall, Legend = Model, Size = Phishing Emails. It shows the precision/recall trade-off.

## 5. Page 3: Cost what-if

- Two parameter slicers: Cost per Missed Phish and Cost per False Alarm.
- **Bar chart**: Axis = Model, Value = Expected Cost, sorted ascending. Under **Bars > Color > fx**, color by rule on `Is Best Model` (1 = green, 0 = grey).
- **Card**: Best Model by Cost.
- **Table**: Model, Accuracy, Recall, Precision, F1 Score, MCC, Balanced Accuracy.

## 6. Publish and capture

1. Save as `Phishing_Model_Performance.pbix` in this folder.
2. **File > Export > PDF** for an offline copy, and take a screenshot of each page for the portfolio.
3. Optional: **Publish > My workspace**, then **File > Embed report > Publish to web**. Only do this for public data, which this is.
