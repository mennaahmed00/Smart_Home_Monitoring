import sqlite3, sys
from pathlib import Path
import numpy as np
import pandas as pd

db = sys.argv[1]
with sqlite3.connect(db) as conn:
    t = pd.to_datetime(pd.read_sql_query(
        "SELECT ts FROM readings ORDER BY id", conn)["ts"].str[:19])

t = t.iloc[15:].reset_index(drop=True)        # skip the first rows (MQ-2 warm-up)
print(f"{len(t)} usable rows from {t.min()} to {t.max()}")
if len(t) < 60:
    sys.exit("Not enough rows: run the app in mock mode a bit longer.")

rows = []
for i, chunk in enumerate(np.array_split(np.arange(len(t)), 6)):
    rows.append((i + 1, t.iloc[chunk[0]], t.iloc[chunk[-1]], i % 2, "fake test session"))

out = Path(__file__).resolve().parents[1] / "data" / "sessions.csv"
out.parent.mkdir(parents=True, exist_ok=True)
pd.DataFrame(rows, columns=["session_id", "start", "end", "label", "notes"]).to_csv(out, index=False)
print(open(out).read())