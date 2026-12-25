
import csv
import tempfile
import unittest
from pathlib import Path

from ml.baseline import calculate_baseline


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "sensor_readings.csv"
        self.sessions = self.root / "sessions.csv"

    def tearDown(self):
        self.temp.cleanup()

    def write_files(self, sessions, readings):
        with self.sessions.open("w", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "session_id", "start", "end",
                    "label", "label_confidence", "notes",
                ],
            )
            writer.writeheader()
            writer.writerows(sessions)

        with self.source.open("w", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["timestamp", "temperature", "humidity"],
            )
            writer.writeheader()
            writer.writerows(readings)

    def test_provisional_session_is_excluded(self):
        self.write_files(
            [{
                "session_id": "normal_1",
                "start": "2026-12-21T10:00:00+02:00",
                "end": "2026-12-21T10:10:00+02:00",
                "label": "Normal",
                "label_confidence": "provisional",
                "notes": "Test",
            }],
            [{
                "timestamp": "2026-12-21T10:05:00+02:00",
                "temperature": 23,
                "humidity": 41,
            }],
        )

        result = calculate_baseline(self.source, self.sessions)

        self.assertFalse(result["ready"])
        self.assertEqual(result["confirmed_normal_sessions"], 0)

    def test_confirmed_normal_sessions_create_baseline(self):
        sessions = []
        readings = []

        for number, day in enumerate((21, 22), start=1):
            start = f"2026-12-{day}T10:00:00+02:00"
            end = f"2026-12-{day}T10:14:00+02:00"

            sessions.append({
                "session_id": f"normal_{number}",
                "start": start,
                "end": end,
                "label": "Normal",
                "label_confidence": "confirmed",
                "notes": "Verified normal test session",
            })

            for minute in range(15):
                readings.append({
                    "timestamp": f"2026-12-{day}T10:{minute:02d}:00+02:00",
                    "temperature": 23 + number * 0.1,
                    "humidity": 40 + number,
                })

        self.write_files(sessions, readings)

        result = calculate_baseline(self.source, self.sessions)

        self.assertTrue(result["ready"])
        self.assertEqual(result["confirmed_normal_sessions"], 2)
        self.assertEqual(result["valid_readings"], 30)
        self.assertAlmostEqual(result["temperature"]["median"], 23.15)
        self.assertAlmostEqual(result["humidity"]["median"], 41.5)

    def test_duplicate_sensor_timestamps_are_rejected(self):
        sessions = []

        for number, day in enumerate((21, 22), start=1):
            sessions.append({
                "session_id": f"normal_{number}",
                "start": f"2026-12-{day}T10:00:00+02:00",
                "end": f"2026-12-{day}T10:14:00+02:00",
                "label": "Normal",
                "label_confidence": "confirmed",
                "notes": "Test",
            })

        readings = [
            {
                "timestamp": "2026-12-21T10:05:00+02:00",
                "temperature": 23,
                "humidity": 41,
            },
            {
                "timestamp": "2026-12-21T10:05:00+02:00",
                "temperature": 23,
                "humidity": 41,
            },
        ]

        self.write_files(sessions, readings)

        with self.assertRaisesRegex(ValueError, "Duplicate sensor timestamps"):
            calculate_baseline(self.source, self.sessions)

    def test_infinite_sensor_values_are_rejected(self):
        sessions = []

        for number, day in enumerate((21, 22), start=1):
            sessions.append({
                "session_id": f"normal_{number}",
                "start": f"2026-12-{day}T10:00:00+02:00",
                "end": f"2026-12-{day}T10:14:00+02:00",
                "label": "Normal",
                "label_confidence": "confirmed",
                "notes": "Test",
            })

        readings = [{
            "timestamp": "2026-12-21T10:05:00+02:00",
            "temperature": float("inf"),
            "humidity": 41,
        }]

        self.write_files(sessions, readings)

        with self.assertRaisesRegex(ValueError, "Infinite values"):
            calculate_baseline(self.source, self.sessions)

    def test_invalid_session_label_is_rejected(self):
        sessions = [{
            "session_id": "normal_1",
            "start": "2026-12-21T10:00:00+02:00",
            "end": "2026-12-21T10:10:00+02:00",
            "label": "Unknown",
            "label_confidence": "confirmed",
            "notes": "Test",
        }]

        self.write_files(sessions, [])

        with self.assertRaisesRegex(ValueError, "Invalid session label"):
            calculate_baseline(self.source, self.sessions)

    def test_missing_sensor_values_are_counted(self):
        sessions = []
        readings = []

        for number, day in enumerate((21, 22), start=1):
            sessions.append({
                "session_id": f"normal_{number}",
                "start": f"2026-12-{day}T10:00:00+02:00",
                "end": f"2026-12-{day}T10:15:00+02:00",
                "label": "Normal",
                "label_confidence": "confirmed",
                "notes": "Test",
            })

            for minute in range(16):
                readings.append({
                    "timestamp": f"2026-12-{day}T10:{minute:02d}:00+02:00",
                    "temperature": 23 if minute != 0 else "",
                    "humidity": 41,
                })

        self.write_files(sessions, readings)

        result = calculate_baseline(self.source, self.sessions)

        self.assertTrue(result["ready"])
        self.assertEqual(result["matched_readings"], 32)
        self.assertEqual(result["valid_readings"], 30)
        self.assertEqual(result["excluded_readings"], 2)

if __name__ == "__main__":
    unittest.main()
