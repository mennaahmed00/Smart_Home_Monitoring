import csv
import os
import sys
import time
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import config as cfg
import sensors

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
CSV_FILE = os.path.join(DATA_DIR, "sensor_readings.csv")

COLLECTION_INTERVAL = 2

HEADERS = [
    "timestamp",
    "temperature",
    "humidity",
    "gas_adc",
    "gas_status",
    "motion_status",
    "light_level",
    "label"
]


def create_csv():
    os.makedirs(DATA_DIR, exist_ok=True)

    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(HEADERS)


def collect_reading(label):
    temperature, humidity = sensors.read_dht11()
    gas_value = sensors.read_smoke()
    motion = sensors.read_motion()
    light = sensors.read_light()

    gas_status = 1 if gas_value >= cfg.MQ2_THRESHOLD_ON else 0
    motion_status = 1 if motion else 0

    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")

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
        label
    ]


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

    create_csv()

    # Do not silently append new columns to an old CSV schema.
    with open(CSV_FILE, "r", newline="") as file:
        existing_headers = next(csv.reader(file), [])

    if existing_headers != HEADERS:
        print("ERROR: Existing CSV has a different column structure.")
        print("Back up the old CSV before creating a new dataset.")
        return

    print("\nStarting real sensor data collection...")
    print("Label:", label)
    print("CSV:", CSV_FILE)
    print("Press CTRL+C to stop.\n")

    sensors.initialize_hardware()

    try:
        while True:
            try:
                row = collect_reading(label)

                with open(CSV_FILE, "a", newline="") as file:
                    writer = csv.writer(file)
                    writer.writerow(row)

                print("Reading saved successfully.")

            except Exception as error:
                print("Could not collect a complete reading:", error)

            time.sleep(COLLECTION_INTERVAL)

    except KeyboardInterrupt:
        print("\nData collection stopped.")

    finally:
        sensors.cleanup()


if __name__ == "__main__":
    main()
