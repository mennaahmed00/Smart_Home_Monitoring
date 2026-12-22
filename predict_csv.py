
import pandas as pd
import ai_predictor

# Load the CSV
df = pd.read_csv("sensor_readings.csv")

# Load the trained model
if not ai_predictor.load_model():
    raise RuntimeError("Could not load the AI model.")

predictions = []
actions = []

# Predict each row
for _, row in df.iterrows():

    timestamp = pd.to_datetime(row["timestamp"])

    readings = {
        "temperature": row["temperature"],
        "humidity": row["humidity"],
        "motion": int(row["motion_status"]),
        "light": row["light_level"],
        "gas_raw": row["gas_adc"],
        "hour": timestamp.hour
    }

    label, action = ai_predictor.predict(readings)

    predictions.append(label)
    actions.append(action)

# Add predictions to the original data
df["ai_prediction"] = predictions
df["ai_action"] = actions

# Compare predictions with existing labels
df["correct"] = df["label"] == df["ai_prediction"]

# Save results
df.to_csv("sensor_readings_with_predictions.csv", index=False)

# Display results
print(df[[
    "timestamp",
    "label",
    "ai_prediction",
    "ai_action",
    "correct"
]].to_string(index=False))

print("\nPrediction summary:")
print(df["ai_prediction"].value_counts())

print("\nAccuracy against existing labels:")
print(f"{df['correct'].mean() * 100:.2f}%")

print("\nSaved to sensor_readings_with_predictions.csv")
