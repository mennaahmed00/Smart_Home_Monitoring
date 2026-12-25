import joblib
import pandas as pd

MODEL_PATH = "models/env_model_experimental.joblib"

bundle = joblib.load(MODEL_PATH)
model = bundle["model"]
features = bundle["features"]

examples = pd.DataFrame([
    [22, 45, 0, 500, 200, 14],
    [22, 45, 0, 500, 750, 14],
    [35, 50, 0, 500, 200, 14],
    [8, 50, 0, 500, 200, 14],
], columns=features)

names = [
    "Normal room",
    "High gas (simulated)",
    "High temperature (simulated)",
    "Low temperature (simulated)",
]

print("\nEXPERIMENTAL SMART HOME AI")
print("-" * 35)

predictions = model.predict(examples)

for name, prediction in zip(names, predictions):
    label = "Normal" if prediction == 0 else "Unusual"
    print(f"{name}: {label}")

print("-" * 35)
print("Experimental model only — simulated examples.")
print("Live dashboard model was not changed.")
