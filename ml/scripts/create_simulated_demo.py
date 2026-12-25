from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[2]
DATA_OUT = ROOT / "data/processed/simulated_readings.csv"
MODEL_OUT = ROOT / "models/env_model_experimental.joblib"

FEATURES = [
    "temperature", "humidity", "motion",
    "light", "gas_raw", "hour"
]

rng = np.random.default_rng(42)

def make_rows(label, count):
    rows = []

    for i in range(count):
        motion = int(rng.integers(0, 2))
        light = int(rng.integers(100, 901))
        hour = int(rng.integers(0, 24))

        if label == 0:
            # Simulated ordinary room conditions
            temperature = rng.uniform(18, 25)
            humidity = rng.uniform(35, 65)
            gas = rng.uniform(100, 350)
            scenario = "simulated_normal"

        else:
            # Three simulated unusual-condition scenarios
            scenario_type = i % 3

            if scenario_type == 0:
                temperature = rng.uniform(18, 25)
                humidity = rng.uniform(30, 70)
                gas = rng.uniform(550, 900)
                scenario = "simulated_high_gas"

            elif scenario_type == 1:
                temperature = rng.uniform(30, 40)
                humidity = rng.uniform(30, 70)
                gas = rng.uniform(100, 350)
                scenario = "simulated_high_temperature"

            else:
                temperature = rng.uniform(5, 12)
                humidity = rng.uniform(30, 70)
                gas = rng.uniform(100, 350)
                scenario = "simulated_low_temperature"

        rows.append({
            "temperature": round(temperature, 2),
            "humidity": round(humidity, 2),
            "motion": motion,
            "light": light,
            "gas_raw": round(gas, 2),
            "hour": hour,
            "label": label,
            "label_confidence": "provisional",
            "data_origin": "simulated",
            "scenario": scenario,
        })

    return rows


# 200 simulated examples per class
rows = make_rows(0, 200) + make_rows(1, 200)
df = pd.DataFrame(rows)

# Shuffle the rows reproducibly
df = df.sample(frac=1, random_state=42).reset_index(drop=True)
df.insert(0, "session_id", [
    f"simulated_session_{i // 20 + 1:02d}"
    for i in range(len(df))
])

DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(DATA_OUT, index=False)

X = df[FEATURES]
y = df["label"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.25,
    random_state=42,
    stratify=y
)

model = DecisionTreeClassifier(
    max_depth=5,
    class_weight="balanced",
    random_state=42
)

model.fit(X_train, y_train)
predictions = model.predict(X_test)

joblib.dump({
    "model": model,
    "features": FEATURES,
    "sklearn": sklearn.__version__,
    "label_mapping": {0: "Normal", 1: "Unusual"},
    "data_origin": "simulated_provisional",
}, MODEL_OUT)

print("SIMULATED DATASET CREATED")
print("Dataset:", DATA_OUT)
print("Rows:", len(df))
print("\nLabel counts:")
print(df["label"].value_counts().sort_index())
print("\nScenario counts:")
print(df["scenario"].value_counts())
print("\nTraining rows:", len(X_train))
print("Testing rows:", len(X_test))
print("\nExperimental model:", MODEL_OUT)
print("Tree depth:", model.get_depth())
print("Leaf count:", model.get_n_leaves())
print("\nSIMULATED TEST RESULTS (not real-world accuracy):")
print(classification_report(
    y_test, predictions,
    labels=[0, 1],
    target_names=["Normal", "Unusual"],
    zero_division=0
))
print("Confusion matrix:")
print(confusion_matrix(y_test, predictions, labels=[0, 1]))
print("\nExisting production model was not modified.")
