import csv
import os
import sys
import time
import uuid
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


import config as cfg
import sensors

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
CSV_FILE = os.path.join(DATA_DIR, "sensor_readings.csv")
SESSIONS_DIR = os.path.join(DATA_DIR, "sessions")
SESSIONS_FILE = os.path.join(SESSIONS_DIR, "sessions.csv")

COLLECTION_INTERVAL = 2

HEADERS = [
    "timestamp",
    "temperature",
    "humidity",
    "gas_adc",
    "gas_status",
    "motion_status",
    "light_level",
    "label",
]

SESSION_HEADERS = [
    "session_id",
    "start",
    "end",
    "label",
    "label_confidence",
    "notes",
]


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def create_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(SESSIONS_DIR, exist_ok=True)

    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="") as file:
            csv.writer(file).writerow(HEADERS)

    if not os.path.exists(SESSIONS_FILE):
        with open(SESSIONS_FILE, "w", newline="") as file:
            csv.writer(file).writerow(SESSION_HEADERS)

    with open(CSV_FILE, newline="") as file:
        existing_headers = next(csv.reader(file), [])

    if existing_headers != HEADERS:
        raise ValueError(
            "Existing sensor CSV has a different schema. "
            "Back it up before changing its structure."
        )

    with open(SESSIONS_FILE, newline="") as file:
        existing_headers = next(csv.reader(file), [])

    if existing_headers != SESSION_HEADERS:
        raise ValueError(
            "Existing sessions CSV has a different schema. "
            "Do not overwrite it; migrate it separately."
        )


def collect_reading(label):
    temperature, humidity = sensors.read_dht11()
    gas_value = sensors.read_smoke()
    motion = sensors.read_motion()
    light = sensors.read_light()

    gas_status = int(gas_value >= cfg.MQ2_THRESHOLD_ON)
    motion_status = int(bool(motion))
    timestamp = now_iso()

    print("\nNew REAL sensor reading")
    print("Temperature:", temperature)
    print("Humidity:", humidity)
    print("Gas ADC:", gas_value)
    print("Gas status:", gas_status)
    print("Motion:", motion_status)
    print("Light:", light)
    print("Label:", label)

    return [
        timestamp,
        temperature,
        humidity,
        gas_value,
        gas_status,
        motion_status,
        light,
        label,
    ]

def append_session(session_id, start, end, label, confidence, notes):
    with open(SESSIONS_FILE, "a", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            session_id,
            start,
            end,
            label,
            confidence,
            notes,
        ])


def main():
    if cfg.MOCK_MODE:
        print("ERROR: Mock mode is enabled. Stopping collection.")
        return

    print("REAL SENSOR DATA COLLECTION")
    print("1 = Normal")
    print("2 = Unusual")

    choice = input("Choose collection label (1 or 2): ").strip()

    if choice == "1":
        label = "Normal"
    elif choice == "2":
        label = "Unusual"
    else:
        print("Invalid choice. Collection cancelled.")
        return

    confidence = input(
        "Label confidence (provisional/confirmed): "
    ).strip().lower()

    if confidence not in ("provisional", "confirmed"):
        print("Invalid confidence. Collection cancelled.")
        return

    notes = input(
        "Describe the observed condition and reason for this label: "
    ).strip()

    if not notes:
        print("A description is required. Collection cancelled.")
        return

    if confidence == "confirmed":
        confirmation = input(
            "Confirm that you personally verified this condition "
            "throughout the session? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":
            print("Session will not be marked confirmed.")
            confidence = "provisional"

    try:
        create_files()
    except Exception as error:
        print("Cannot prepare collection files:", error)
        return

    session_id = (
        label.lower() + "_" +
        datetime.now().strftime("%Y%m%d_%H%M%S") + "_" +
        uuid.uuid4().hex[:6]
    )

    print("\nStarting real sensor collection")
    print("Session ID:", session_id)
    print("Label:", label)
    print("Confidence:", confidence)
    print("Press CTRL+C to stop.\n")

    sensors.initialize_hardware()
    start = None
    end = None

    try:
        while True:
            try:
                row = collect_reading(label)

                with open(CSV_FILE, "a", newline="") as file:
                    csv.writer(file).writerow(row)

                if start is None:
                    start = row[0]

                end = row[0]
                print("Reading saved successfully.")

            except Exception as error:
                print("Could not collect a complete reading:", error)

            time.sleep(COLLECTION_INTERVAL)

    except KeyboardInterrupt:
        print("\nData collection stopped.")

    finally:
        try:
            sensors.cleanup()
        finally:
            if start is not None and end is not None:
                append_session(
                    session_id, start, end, label, confidence, notes
                )
                print("Session metadata saved:", session_id)
            else:
                print("No successful readings; no session metadata saved.")


if __name__ == "__main__":
    main()
