import pandas as pd, joblib
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import classification_report, confusion_matrix

df = pd.read_csv("data/readings.csv", parse_dates=["timestamp"])
df["hour"] = df["timestamp"].dt.hour
features = ["temperature", "humidity", "motion", "light", "gas_raw", "hour"]

X, y = df[features], df["label"]
X_tr, X_te, y_tr, y_te = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42)

model = DecisionTreeClassifier(max_depth=5, class_weight="balanced", random_state=42)
model.fit(X_tr, y_tr)

pred = model.predict(X_te)
print(classification_report(y_te, pred))
print(confusion_matrix(y_te, pred))
joblib.dump({"model": model, "features": features}, "models/env_model.joblib")