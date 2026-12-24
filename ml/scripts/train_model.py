import sys
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[2]          # smart_home/
df = pd.read_csv(ROOT / "ml" / "data" / "readings.csv", parse_dates=["timestamp"])
df["hour"] = df["timestamp"].dt.hour
features = ["temperature", "humidity", "motion", "light", "gas_raw", "hour"]

X, y, groups = df[features], df["label"], df["session_id"]
tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
              .split(X, y, groups))
X_tr, X_te, y_tr, y_te = X.iloc[tr], X.iloc[te], y.iloc[tr], y.iloc[te]

if y_tr.nunique() < 2 or y_te.nunique() < 2:
    sys.exit("Train or test set has only one class: record more sessions per class "
             "(for this fake test, try random_state=1 instead of 42).")

model = DecisionTreeClassifier(max_depth=5, class_weight="balanced", random_state=42)
'''Rows in one session are very similar, so requiring at least 100 rows per leaf stops the tree from memorizing single sessions. It improved my cross-validation slightly.'''
#model = DecisionTreeClassifier(max_depth=5, min_samples_leaf=100, class_weight="balanced", random_state=42)
model.fit(X_tr, y_tr)

pred = model.predict(X_te)
print(classification_report(y_te, pred))
print(confusion_matrix(y_te, pred))

(ROOT / "models").mkdir(exist_ok=True)
joblib.dump({"model": model, "features": features, "sklearn": sklearn.__version__},
            ROOT / "models" / "env_model.joblib")
print("Saved. scikit-learn", sklearn.__version__, "(use the same version on the Pi)")