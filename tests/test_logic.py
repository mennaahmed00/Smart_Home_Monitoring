"""Hardware-free unit tests (mock mode). Run from the project root:

    python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path


os.environ["SMART_HOME_MOCK"] = "1"
_tmp = tempfile.mkdtemp()
os.environ["SMART_HOME_DB"] = os.path.join(_tmp, "test.db")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as cfg      # noqa: E402
import logger             # noqa: E402
import sensors            # noqa: E402
import state              # noqa: E402
import workers            # noqa: E402
import ai_predictor       # noqa: E402


def fresh(*sources):
    """Mark sensors as having just produced a reading."""
    for s in sources:
        state._last_seen[s] = time.monotonic()


class Base(unittest.TestCase):
    def setUp(self):
        state.reset()
        workers._started = time.monotonic() - 1000          # past warm-up and start-up grace
        workers._dht_failures = workers._smoke_hits = 0
        workers._smoke_alarm = workers._fan_on = workers._temp_alert = workers._hum_alert = False
        self._buzzer = []
        self._orig = {n: getattr(sensors, n) for n in ("set_buzzer", "read_smoke", "read_dht11")}
        sensors.set_buzzer = self._buzzer.append

    def tearDown(self):
        for name, fn in self._orig.items():
            setattr(sensors, name, fn)


class StateTests(Base):
    def test_state_imports_and_has_smoke_adc(self):          # regression: missing comma in state.py
        snap = state.snapshot()
        self.assertIn("smoke_adc", snap)
        self.assertIn("sensor_age_s", snap)

    def test_source_tracks_freshness(self):
        state.update("DHT11", temperature_c=25.0)
        self.assertIn("DHT11", state.snapshot()["sensor_age_s"])


class HysteresisTests(unittest.TestCase):
    def test_hysteresis(self):
        h = workers.hysteresis
        self.assertTrue(h(False, 30.0, 30.0, 29.0))
        self.assertTrue(h(True, 29.5, 30.0, 29.0))      # inside the band: keep
        self.assertFalse(h(True, 29.0, 30.0, 29.0))
        self.assertFalse(h(False, 29.5, 30.0, 29.0))    # inside the band: keep


class SmokeTests(Base):
    def run_job(self, value):
        sensors.read_smoke = lambda: value
        workers._smoke_job()
        return state.snapshot()

    def test_warmup_never_alarms(self):
        workers._started = time.monotonic()
        for _ in range(10):
            snap = self.run_job(1023)
        self.assertEqual(snap["smoke_status"], "warming_up")
        self.assertFalse(snap["smoke"])

    def test_debounce_then_alarm_then_hysteresis_clear(self):
        self.assertEqual(self.run_job(600)["smoke_status"], "clear")      # 1 hit
        self.assertEqual(self.run_job(600)["smoke_status"], "clear")      # 2 hits
        self.assertEqual(self.run_job(600)["smoke_status"], "alarm")      # 3 hits
        self.assertEqual(self.run_job(470)["smoke_status"], "alarm")      # between OFF and ON: hold
        self.assertEqual(self.run_job(400)["smoke_status"], "clear")      # below OFF

    def test_single_spike_ignored(self):
        self.run_job(900)
        self.assertEqual(self.run_job(100)["smoke_status"], "clear")


class ControlTests(Base):
    def control(self):
        workers._control_job()
        return state.snapshot()

    def test_smoke_alarm_sounds_buzzer(self):
        state.update("MQ-2", smoke=True, smoke_adc=700, smoke_status="alarm")
        fresh("DHT11", "PIR", "Light")
        snap = self.control()
        self.assertTrue(snap["buzzer_on"])
        self.assertTrue(any("Smoke" in a for a in snap["alerts"]))

    def test_high_temperature_alert_with_hysteresis(self):
        fresh("MQ-2", "PIR", "Light")
        state.update("DHT11", temperature_c=33.0, humidity_percent=50.0, smoke=False, smoke_adc=100)
        self.assertTrue(self.control()["buzzer_on"])
        state.update("DHT11", temperature_c=31.5)               # inside 31..32 band: still on
        self.assertTrue(self.control()["buzzer_on"])
        state.update("DHT11", temperature_c=30.5)
        self.assertFalse(self.control()["buzzer_on"])

    def test_no_fan_when_relay_not_installed(self):
        fresh("MQ-2", "PIR", "Light")
        state.update("DHT11", temperature_c=35.0, humidity_percent=50.0)
        orig = cfg.RELAY_ENABLED
        cfg.RELAY_ENABLED = False
        try:
            snap = self.control()
        finally:
            cfg.RELAY_ENABLED = orig
        self.assertFalse(snap["fan_on"])
        self.assertFalse(snap["fan_installed"])

    def test_fan_follows_temperature_when_installed(self):
        fresh("MQ-2", "PIR", "Light")
        orig = cfg.RELAY_ENABLED
        cfg.RELAY_ENABLED = True
        try:
            state.update("DHT11", temperature_c=35.0, humidity_percent=50.0)
            on = self.control()
            state.update("DHT11", temperature_c=20.0)
            off = self.control()
        finally:
            cfg.RELAY_ENABLED = orig
        self.assertTrue(on["fan_on"])
        self.assertTrue(on["fan_installed"])
        self.assertFalse(off["fan_on"])

    def test_stale_dht_is_reported_and_not_trusted(self):
        fresh("MQ-2", "PIR", "Light")
        state.update("DHT11", temperature_c=40.0, humidity_percent=50.0)
        state._last_seen["DHT11"] = time.monotonic() - 999
        snap = self.control()
        self.assertFalse(snap["buzzer_on"])
        self.assertTrue(any("DHT11" in a for a in snap["alerts"]))

    def test_saturated_mq2_is_flagged(self):
        fresh("DHT11", "PIR", "Light")
        state.update("MQ-2", smoke=True, smoke_adc=1023, smoke_status="alarm")
        self.assertTrue(any("saturated" in a for a in self.control()["alerts"]))


class DhtTests(Base):
    def test_transient_errors_are_swallowed_then_reported(self):
        def boom():
            raise RuntimeError("Checksum did not validate")
        sensors.read_dht11 = boom
        for _ in range(cfg.DHT_MAX_CONSECUTIVE_FAILURES - 1):
            workers._dht_job()                                  # silent
        with self.assertRaises(RuntimeError):
            workers._dht_job()

    def test_success_resets_failure_count(self):
        workers._dht_failures = 3
        sensors.read_dht11 = lambda: (24.0, 50.0)
        workers._dht_job()
        self.assertEqual(workers._dht_failures, 0)
        self.assertEqual(state.snapshot()["temperature_c"], 24.0)


class LightTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(workers.light_level(100), "Dark")
        self.assertEqual(workers.light_level(500), "Dim")
        self.assertEqual(workers.light_level(900), "Bright")

    def test_inverted_wiring(self):
        cfg.LIGHT_HIGHER_IS_BRIGHTER = False
        try:
            self.assertEqual(workers.light_level(100), "Bright")
        finally:
            cfg.LIGHT_HIGHER_IS_BRIGHTER = True


class LoggerAndApiTests(Base):
    def test_log_and_history(self):
        logger.init()
        state.update("DHT11", temperature_c=24.5, humidity_percent=51.0)
        state.update("MQ-2", smoke=False, smoke_adc=180)
        logger.log_snapshot(state.snapshot())
        rows = logger.history(10)
        self.assertEqual(rows[-1]["temperature_c"], 24.5)
        self.assertEqual(rows[-1]["smoke_adc"], 180)
        self.assertEqual(rows[-1]["smoke"], 0)

    def test_flask_endpoints(self):
        import app
        logger.init()
        client = app.app.test_client()
        self.assertEqual(client.get("/").status_code, 200)
        self.assertIn("temperature_c", client.get("/api/data").get_json())
        self.assertIsInstance(client.get("/api/history?limit=5").get_json(), list)
        self.assertIn("ok", client.get("/api/health").get_json())

    def test_adc_channel_validation(self):
        with self.assertRaises(ValueError):
            sensors.read_adc(9)


class WorkerLifecycleTests(Base):
    def test_threads_start_update_state_and_stop(self):
        state.reset()
        cfg.LOG_INTERVAL_SECONDS = 0.2
        workers.start_workers()
        try:
            time.sleep(1.2)
            snap = state.snapshot()
            self.assertIsNotNone(snap["temperature_c"])
            self.assertIsNotNone(snap["light"])
            self.assertIsNotNone(snap["smoke_adc"])
            self.assertEqual(snap["errors"], {})
        finally:
            workers.stop_workers()


class AiSafetyTests(Base):
    def test_alarm_independent_of_ai_state(self):
        for ai in ({"ai_status": "unavailable"},
                   {"ai_status": "error"},
                   {"ai_status": "ok", "ai_label": "Normal"}):
            fresh("DHT11", "PIR", "Light")
            state.update("MQ-2", smoke=True, smoke_adc=700, smoke_status="alarm", **ai)
            snap = self.control()
            self.assertTrue(snap["buzzer_on"], ai)
            self.assertTrue(any("Smoke" in a for a in snap["alerts"]), ai)

    def control(self):
        workers._control_job()
        return state.snapshot()

    def test_predict_raises_when_model_missing(self):
        saved = ai_predictor._model
        ai_predictor._model = None
        try:
            with self.assertRaises(RuntimeError):
                ai_predictor.predict({"temperature": 22, "humidity": 45, "motion": 0,
                                      "light": 800, "gas_raw": 120})
        finally:
            ai_predictor._model = saved

if __name__ == "__main__":
    unittest.main()
