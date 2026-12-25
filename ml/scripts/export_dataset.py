"""Export confirmed session-labelled sensor CSV readings for Decision Tree training."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "sensor_readings.csv"
SESSIONS = ROOT / "data" / "sessions" / "sessions.csv"
OUT = ROOT / "data" / "processed" / "readings.csv"

SESSION_COLUMNS = [
    "session_id", "start", "end", "label",
    "label_confidence", "notes",
]

FEATURES = [
    "temperature", "humidity", "motion",
    "light", "gas_raw",
]


def parse_timestamps(values, description):
    parsed = pd.to_datetime(values, errors="coerce", utc=True)

    if parsed.isna().any():
        raise ValueError(f"Invalid timestamp found in {description}.")

    return parsed


def main():
    if not SOURCE.exists():
        raise FileNotFoundError(f"Sensor CSV not found: {SOURCE}")

    if not SESSIONS.exists():
        raise FileNotFoundError(f"Session metadata not found: {SESSIONS}")

    sessions = pd.read_csv(SESSIONS)

    missing = set(SESSION_COLUMNS) - set(sessions.columns)
    if missing:
        raise ValueError(f"Missing session columns: {sorted(missing)}")

    if sessions.empty:
        raise ValueError("No session records found.")

    if sessions["session_id"].isna().any():
        raise ValueError("Session IDs cannot be empty.")

    if sessions["session_id"].duplicated().any():
        raise ValueError("Duplicate session IDs found.")

    sessions["label"] = sessions["label"].str.strip()
    sessions["label_confidence"] = (
        sessions["label_confidence"].str.strip().str.lower()
    )

    if not sessions["label"].isin({"Normal", "Unusual"}).all():
        raise ValueError("Labels must be Normal or Unusual.")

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
            raise ValueError(
                "Overlapping sessions: "
                f"{ordered.loc[i - 1, 'session_id']} and "
                f"{ordered.loc[i, 'session_id']}"
            )

    df = pd.read_csv(SOURCE)

    required = {
        "timestamp", "temperature", "humidity", "gas_adc",
        "gas_status", "motion_status", "light_level", "label",
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing sensor CSV columns: {sorted(missing)}")

    df = df.copy()
    df["timestamp_utc"] = parse_timestamps(
        df["timestamp"], "sensor CSV"
    )

    # Validate numeric sensor values.
    df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")
    df["humidity"] = pd.to_numeric(df["humidity"], errors="coerce")
    df["gas_raw"] = pd.to_numeric(df["gas_adc"], errors="coerce")
    df["motion"] = pd.to_numeric(df["motion_status"], errors="coerce")
    df["light"] = pd.to_numeric(df["light_level"], errors="coerce")

    df["source_label"] = df["label"].astype("string").str.strip()

    print("Sensor CSV readings:", len(df))
    print("Total sessions:", len(sessions))

    confirmed = sessions[
        sessions["label_confidence"] == "confirmed"
    ].copy()

    print("Confirmed sessions:", len(confirmed))
    print("Excluded provisional sessions:", len(sessions) - len(confirmed))

    df["session_id"] = pd.NA
    df["label"] = pd.NA

    for session in confirmed.itertuples():
        mask = (
            (df["timestamp_utc"] >= session.start_utc)
            & (df["timestamp_utc"] <= session.end_utc)
        )

        # Session metadata is authoritative, but a conflicting
        # non-empty CSV label is treated as a data-integrity error.
        existing = df.loc[mask, "source_label"].dropna()
        existing = existing[existing != ""]

        if not existing.empty and not existing.eq(session.label).all():
            raise ValueError(
                f"CSV labels conflict with session {session.session_id}."
            )

        df.loc[mask, "session_id"] = session.session_id
        df.loc[mask, "label"] = session.label

    # Retain only readings inside confirmed sessions.
    matched = df.dropna(
        subset=["session_id", "label"] + FEATURES
    ).copy()

    matched["motion"] = matched["motion"].astype(int)

    if not matched.empty:
        matched["label"] = matched["label"].map({
            "Normal": 0,
            "Unusual": 1,
        }).astype(int)

        matched["hour"] = matched["timestamp"].map(
            lambda value: pd.Timestamp(value).hour
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)

    columns = [
        "timestamp_utc", "temperature", "humidity",
        "motion", "light", "gas_raw", "hour",
        "session_id", "label",
    ]

    if matched.empty:
        pd.DataFrame(columns=columns).to_csv(OUT, index=False)
    else:
        matched[columns].to_csv(OUT, index=False)

    print("\nExport complete.")
    print("Output:", OUT)
    print("Eligible readings:", len(matched))
    print("Excluded readings:", len(df) - len(matched))

    if not matched.empty:
        print("\nLabel distribution:")
        print(matched["label"].value_counts().sort_index())

        print("\nSession distribution:")
        print(matched.groupby("session_id")["label"].agg(["count", "first"]))
    else:
        print("\nNo confirmed readings are eligible for training.")
if __name__ == "__main__":
    main()
