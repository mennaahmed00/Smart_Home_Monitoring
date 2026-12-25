"""Worker threads: one per sensor, plus a control thread and a logger thread.

All threads share data only through state.py (lock protected).
"""
import threading
import time

import config as cfg
import logger
import sensors
import ai_predictor
from state import update, set_error, clear_error, snapshot
from ml.baseline import calculate_baseline

_stop = threading.Event()
_threads = []
_started = time.monotonic()

# Per-sensor poll intervals (also used to decide when a sensor is "stale").
INTERVALS = {
    "DHT11": cfg.DHT_POLL_SECONDS,
    "PIR": cfg.PIR_POLL_SECONDS,
    "MQ-2": cfg.SMOKE_POLL_SECONDS,
    "Light": cfg.LIGHT_POLL_SECONDS,
}

# Private state, each touched by exactly one thread.
_dht_failures = 0                       # DHT thread
_smoke_hits = 0                         # MQ-2 thread
_smoke_alarm = False                    # MQ-2 thread
_fan_on = _temp_alert = _hum_alert = False
_led_on = False   # control thread


def _loop(name, fn, interval):
    while not _stop.is_set():
        try:
            fn()
            clear_error(name)
        except Exception as exc:
            set_error(name, exc)
        _stop.wait(interval)


# ------------------------------------------------------------------ helpers
def hysteresis(previous, value, on_at, off_at):
    """True at/above on_at, False at/below off_at, otherwise keep the previous state."""
    if value >= on_at:
        return True
    if value <= off_at:
        return False
    return previous


def stale_limit(name):
    return max(cfg.STALE_MIN_SECONDS, cfg.STALE_FACTOR * INTERVALS[name])


def sensor_health(name, ages):
    """'starting' | 'ok' | 'stale'"""
    age = ages.get(name)
    limit = stale_limit(name)
    if age is None:
        return "starting" if time.monotonic() - _started < limit else "stale"
    return "stale" if age > limit else "ok"


def light_level(raw):
    brightness = raw if cfg.LIGHT_HIGHER_IS_BRIGHTER else cfg.ADC_MAX - raw
    if brightness < cfg.LIGHT_DARK_BELOW:
        return "Dark"
    if brightness > cfg.LIGHT_BRIGHT_ABOVE:
        return "Bright"
    return "Dim"


# ------------------------------------------------------------------ sensor jobs
def _dht_job():
    global _dht_failures
    try:
        t, h = sensors.read_dht11()
    except RuntimeError:
        # DHT11 checksum/timing errors are routine: keep the last good value and only
        # report an error if it keeps failing (e.g. wiring problem).
        _dht_failures += 1
        if _dht_failures >= cfg.DHT_MAX_CONSECUTIVE_FAILURES:
            raise
        return
    _dht_failures = 0
    update("DHT11", temperature_c=t, humidity_percent=h)


def _motion_job():
    motion = sensors.read_motion()
    if motion:
        update("PIR", motion=True,
               last_motion=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    else:
        update("PIR", motion=False)


def _smoke_job():
    global _smoke_hits, _smoke_alarm
    value = sensors.read_smoke()
    warming = time.monotonic() - _started < cfg.MQ2_WARMUP_SECONDS

    if warming:
        _smoke_hits, _smoke_alarm = 0, False
        status = "warming_up"
    else:
        _smoke_hits = _smoke_hits + 1 if value >= cfg.MQ2_THRESHOLD_ON else 0
        if not _smoke_alarm and _smoke_hits >= cfg.MQ2_DEBOUNCE_SAMPLES:
            _smoke_alarm = True
        elif _smoke_alarm and value < cfg.MQ2_THRESHOLD_OFF:
            _smoke_alarm = False
        status = "alarm" if _smoke_alarm else "clear"

    update("MQ-2", smoke=_smoke_alarm, smoke_adc=value, smoke_status=status)


def _light_job():
    global _led_on

    value = sensors.read_light()

    # Turn the LED on in darkness and off in bright light.
    if cfg.LIGHT_HIGHER_IS_BRIGHTER:
        if value <= cfg.LIGHT_DARK_BELOW:
            _led_on = True
        elif value >= cfg.LIGHT_BRIGHT_ABOVE:
            _led_on = False
    else:
        if value >= cfg.LIGHT_BRIGHT_ABOVE:
            _led_on = True
        elif value <= cfg.LIGHT_DARK_BELOW:
            _led_on = False

    sensors.set_led(_led_on)
    update("Light", light=value, light_unit="ADC 0-1023", light_level=light_level(value))


# ------------------------------------------------------------------ control + logging
def _control_job():
    global _fan_on, _temp_alert, _hum_alert
    data = snapshot()
    ages = data["sensor_age_s"]
    alerts = []

    # ---- climate (only trust fresh DHT11 data)
    dht = sensor_health("DHT11", ages)
    t = data["temperature_c"] if dht == "ok" else None
    h = data["humidity_percent"] if dht == "ok" else None
    if dht == "stale":
        alerts.append("DHT11 not responding - temperature/humidity data is stale")

    if t is not None:
        _fan_on = hysteresis(_fan_on, t, cfg.TEMP_FAN_ON_C, cfg.TEMP_FAN_OFF_C)
        _temp_alert = hysteresis(_temp_alert, t, cfg.TEMP_ALERT_ON_C, cfg.TEMP_ALERT_OFF_C)
    else:
        _fan_on = _temp_alert = False
    if h is not None:
        _hum_alert = hysteresis(_hum_alert, h, cfg.HUMIDITY_ALERT_ON, cfg.HUMIDITY_ALERT_OFF)
    else:
        _hum_alert = False

    if _temp_alert:
        alerts.append(f"High temperature: {t} °C")
    if _hum_alert:
        alerts.append(f"High humidity: {h}%")

    # ---- smoke / gas
    mq = sensor_health("MQ-2", ages)
    smoke = data["smoke"] is True and mq == "ok"
    adc = data["smoke_adc"]
    if mq == "stale":
        alerts.append("MQ-2 not responding - smoke data is stale")
    if smoke:
        alerts.append(f"Smoke/gas level high (ADC {adc} >= {cfg.MQ2_THRESHOLD_ON})")
    if mq == "ok" and data["smoke_status"] != "warming_up" and adc is not None \
            and adc >= cfg.MQ2_SATURATED_ADC:
        alerts.append(f"MQ-2 reading saturated (ADC {adc}) - check wiring / voltage divider")

    # ---- other stale sensors
    for name in ("PIR", "Light"):
        if sensor_health(name, ages) == "stale":
            alerts.append(f"{name} not responding")

    # ---- actuators
    fan = cfg.RELAY_ENABLED and _fan_on
    buzzer = smoke or _temp_alert
    sensors.set_fan(fan)
    sensors.set_buzzer(buzzer)
    update(alerts=alerts, fan_on=fan, fan_installed=cfg.RELAY_ENABLED, buzzer_on=buzzer)


def _log_job():
    data = snapshot()
    if data["last_update"] is not None:
        logger.log_snapshot(data)




# ------------------------------------------------------------------ AI (advisory only)
def _ai_job():
    data = snapshot()

    # Adaptive baseline: independent of the Decision Tree model.
    try:
        baseline = calculate_baseline()

        if not baseline.get("ready"):
            update(
                baseline_status="collecting",
                baseline_temperature=None,
                baseline_humidity=None,
                baseline_advice=baseline.get("reason", "Collecting confirmed Normal data."),
            )
        else:
            temp = baseline["temperature"]
            humidity = baseline["humidity"]

            outside = []
            current_temp = data.get("temperature_c")
            current_humidity = data.get("humidity_percent")

            if current_temp is not None and not (
                temp["minimum"] <= current_temp <= temp["maximum"]
            ):
                outside.append("temperature")

            if current_humidity is not None and not (
                humidity["minimum"] <= current_humidity <= humidity["maximum"]
            ):
                outside.append("humidity")

            advice = (
                "Outside the learned range: " + ", ".join(outside) + "."
                if outside else "Current readings are within the learned ranges."
            )

            update(
                baseline_status="ready",
                baseline_temperature=temp,
                baseline_humidity=humidity,
                baseline_advice=advice,
            )

    except Exception as exc:
        update(
            baseline_status="error",
            baseline_advice=f"Baseline unavailable: {exc}",
        )

    # Existing Decision Tree prediction remains separate.
    if not ai_predictor.is_loaded():
        update(ai_status="unavailable", ai_label=None, ai_action=None)
        return

    data = snapshot()
    ages = data["sensor_age_s"]

    print("\n========== AI DEBUG ==========")
    print("Model loaded:", ai_predictor.is_loaded())
    print("Smoke status:", data["smoke_status"])
    print("Warm-up elapsed:", round(time.monotonic() - _started, 1))

    for name in ("DHT11", "PIR", "MQ-2", "Light"):
        print(
            name,
            "| Age:", ages.get(name),
            "| Health:", sensor_health(name, ages)
        )

    print("==============================\n")

    if (data["smoke_status"] == "warming_up"
            or any(sensor_health(n, ages) != "ok" for n in ("DHT11", "PIR", "MQ-2", "Light"))):
        update(ai_status="waiting_for_data", ai_label=None, ai_action=None)
        return

    readings = {
        "temperature": data["temperature_c"],
        "humidity": data["humidity_percent"],
        "motion": int(bool(data["motion"])),
        "light": data["light"],
        "gas_raw": data["smoke_adc"],
    }
    try:
        label, action = ai_predictor.predict(readings)
    except Exception:
        update(ai_status="error", ai_label=None, ai_action=None)
        raise                      # _loop records it via set_error("AI", ...)
    update(ai_status="ok", ai_label=label, ai_action=action,
           ai_updated=time.strftime("%Y-%m-%dT%H:%M:%S%z"))


# ------------------------------------------------------------------ lifecycle
def start_workers():
    global _started
    _started = time.monotonic()
    _stop.clear()
    logger.init()
    sensors.initialize_hardware()
    jobs = [
        ("DHT11", _dht_job, cfg.DHT_POLL_SECONDS),
        ("PIR", _motion_job, cfg.PIR_POLL_SECONDS),
        ("MQ-2", _smoke_job, cfg.SMOKE_POLL_SECONDS),
        ("Light", _light_job, cfg.LIGHT_POLL_SECONDS),
        ("Actuators", _control_job, cfg.CONTROL_POLL_SECONDS),
        ("Logger", _log_job, cfg.LOG_INTERVAL_SECONDS),
        ("AI", _ai_job, cfg.AI_POLL_SECONDS),
    ]
    for name, fn, interval in jobs:
        th = threading.Thread(target=_loop, args=(name, fn, interval), name=name, daemon=True)
        th.start()
        _threads.append(th)


def stop_workers():
    _stop.set()
    for th in _threads:
        th.join(timeout=2)
    _threads.clear()
    try:
        sensors.set_fan(False)
        sensors.set_buzzer(False)
    except Exception:
        pass
    sensors.cleanup()
