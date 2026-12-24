"""Export labelled training data from the app's SQLite history.
Usage: python export_dataset.py path/to/history.db   (DB_PATH from config.py)
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ML = Path(__file__).resolve().parents[1]
SESSIONS = ML / "data" / "sessions.csv"
OUT = ML / "data" / "readings.csv"
CORE = ["temperature", "humidity", "motion", "light", "gas_raw"]


def main(db_path):
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM readings", conn)
    df = df.rename(columns={"temperature_c": "temperature", "humidity_percent": "humidity",
                            "smoke_adc": "gas_raw", "smoke": "gas_flag"})
    df["timestamp"] = pd.to_datetime(df["ts"].str[:19])     # local wall-clock time

    sessions = pd.read_csv(SESSIONS, parse_dates=["start", "end"])
    df["session_id"] = None
    df["label"] = None
    for s in sessions.itertuples():
        m = (df["timestamp"] >= s.start) & (df["timestamp"] <= s.end)
        df.loc[m, "session_id"] = s.session_id
        df.loc[m, "label"] = s.label

    df = df.dropna(subset=["session_id", "label"] + CORE)   # outside sessions / failed reads
    df["label"] = df["label"].astype(int)
    df["motion"] = df["motion"].astype(int)

    cols = ["timestamp"] + CORE + ["gas_flag", "session_id", "label"]
    df[cols].to_csv(OUT, index=False)
    print(f"Wrote {len(df)} rows to {OUT}")
    print(df.groupby("session_id")["label"].agg(["count", "first"]))
    print(df["label"].value_counts())


if __name__ == "__main__":
    main(sys.argv[1])