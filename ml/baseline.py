
"""Calculate an adaptive environmental baseline from confirmed Normal sessions."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "sensor_readings.csv"
SESSIONS = ROOT / "data" / "sessions" / "sessions.csv"

MIN_SESSIONS = 2
MIN_READINGS = 30

SESSION_COLUMNS = [
    "session_id", "start", "end", "label",
    "label_confidence", "notes",
]


def parse_timestamps(values, description):
    parsed = pd.to_datetime(values, errors="coerce", utc=True)

    if parsed.isna().any():
        raise ValueError(f"Invalid timestamp in {description}.")

    return parsed

def calculate_baseline(source=SOURCE, sessions_file=SESSIONS):
    source = Path(source)
    sessions_file = Path(sessions_file)

    if not source.exists() or not sessions_file.exists():
        raise FileNotFoundError("Sensor CSV or session metadata is missing.")

    sessions = pd.read_csv(sessions_file)

    missing = set(SESSION_COLUMNS) - set(sessions.columns)
    if missing:
        raise ValueError(f"Missing session columns: {sorted(missing)}")

    if sessions.empty:
        return {"ready": False, "reason": "No sessions recorded."}

    if sessions["session_id"].isna().any():
        raise ValueError("Session IDs cannot be empty.")

    if sessions["session_id"].duplicated().any():
        raise ValueError("Duplicate session IDs found.")

    sessions["label"] = sessions["label"].astype("string").str.strip()
    sessions["label_confidence"] = (
        sessions["label_confidence"].astype("string").str.strip().str.lower()
    )

    valid_labels = {"Normal", "Unusual"}
    valid_confidence = {"confirmed", "provisional"}

    if not sessions["label"].isin(valid_labels).all():
        raise ValueError("Invalid session label found.")

    if not sessions["label_confidence"].isin(valid_confidence).all():
        raise ValueError("Invalid session confidence found.")
    sessions["start_utc"] = parse_timestamps(
        sessions["start"], "session start"
    )
    sessions["end_utc"] = parse_timestamps(
        sessions["end"], "session end"
    )

    if (sessions["start_utc"] > sessions["end_utc"]).any():
        raise ValueError("A session starts after it ends.")

    ordered = sessions.sort_values("start_utc").reset_index(drop=True)

    for i in range(1, len(ordered)):
        if ordered.loc[i, "start_utc"] <= ordered.loc[i - 1, "end_utc"]:
            raise ValueError("Overlapping sessions found.")

    normal = sessions[
        (sessions["label"] == "Normal")
        & (sessions["label_confidence"] == "confirmed")
    ].copy()

    if len(normal) < MIN_SESSIONS:
        return {
            "ready": False,
            "reason": f"Need at least {MIN_SESSIONS} confirmed Normal sessions.",
            "confirmed_normal_sessions": len(normal),
        }

    readings = pd.read_csv(source)

    required = {"timestamp", "temperature", "humidity"}
    missing = required - set(readings.columns)
    if missing:
        raise ValueError(f"Missing sensor columns: {sorted(missing)}")

    readings["timestamp_utc"] = parse_timestamps(
        readings["timestamp"], "sensor readings"
    )

    if readings["timestamp_utc"].duplicated().any():
        raise ValueError("Duplicate sensor timestamps found.")

    for column in ("temperature", "humidity"):
        readings[column] = pd.to_numeric(
            readings[column], errors="coerce"
        )

        if readings[column].isin([float("inf"), float("-inf")]).any():
            raise ValueError(f"Infinite values found in {column}.")

    selected = []

    for session in normal.itertuples():
        mask = (
            (readings["timestamp_utc"] >= session.start_utc)
            & (readings["timestamp_utc"] <= session.end_utc)
        )
        selected.append(readings.loc[mask])

    baseline_data = pd.concat(selected, ignore_index=True)
    matched_readings = len(baseline_data)

    baseline_data = baseline_data.dropna(
        subset=["temperature", "humidity"]
    )

    valid_readings = len(baseline_data)
    excluded_readings = matched_readings - valid_readings

    if valid_readings < MIN_READINGS:
        return {
            "ready": False,
            "reason": f"Need at least {MIN_READINGS} valid readings.",
            "confirmed_normal_sessions": len(normal),
            "matched_readings": matched_readings,
            "valid_readings": valid_readings,
            "excluded_readings": excluded_readings,
        }

    result = {
        "ready": True,
        "confirmed_normal_sessions": len(normal),
        "temperature": {},
        "humidity": {},
        "matched_readings": matched_readings,
        "valid_readings": valid_readings,
        "excluded_readings": excluded_readings
    }

    for column in ("temperature", "humidity"):
        values = baseline_data[column]

        result[column] = {
            "median": float(values.median()),
            "q1": float(values.quantile(0.25)),
            "q3": float(values.quantile(0.75)),
            "minimum": float(values.min()),
            "maximum": float(values.max()),
        }

    return result


if __name__ == "__main__":
    baseline = calculate_baseline()

    print("\nAdaptive baseline report")
    print("------------------------")

    for key, value in baseline.items():
        print(f"{key}: {value}")
