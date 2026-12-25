"""Thread-safe shared state. Worker threads write, Flask reads."""
import time
from threading import Lock
from datetime import datetime
import ai_predictor

_lock = Lock()
_last_seen = {}          # sensor name -> time.monotonic() of last good reading


def _initial():
    return {
        "temperature_c": None, "humidity_percent": None,
        "motion": None, "last_motion": None,
        "smoke": None, "smoke_adc": None, "smoke_status": "starting",
        "light": None, "light_unit": "ADC 0-1023", "light_level": None,
        "fan_on": False, "fan_installed": False, "buzzer_on": False,
        "alerts": [], "errors": {}, "last_update": None,
        "ai_status": "starting", "ai_label": None, "ai_action": None, "ai_updated": None,
	"baseline_status": "collecting",
	"baseline_temperature": None,
	"baseline_humidity": None,
	"baseline_advice": "Waiting for confirmed Normal sessions.",
    }


_data = _initial()


def update(_source=None, **values):
    """Merge values. Pass _source="DHT11" etc. to record that sensor's freshness."""
    with _lock:
        _data.update(values)
        _data["last_update"] = datetime.now().astimezone().isoformat(timespec="seconds")
        if _source:
            _last_seen[_source] = time.monotonic()


def set_error(device, message):
    with _lock:
        _data["errors"][device] = str(message)


def clear_error(device):
    with _lock:
        _data["errors"].pop(device, None)


def ages():
    """Seconds since each sensor last produced a good reading."""
    now = time.monotonic()
    with _lock:
        return {name: round(now - ts, 1) for name, ts in _last_seen.items()}


def snapshot():
    with _lock:
        result = dict(_data)
        result["alerts"] = list(_data["alerts"])
        result["errors"] = dict(_data["errors"])
        now = time.monotonic()
        result["sensor_age_s"] = {n: round(now - ts, 1) for n, ts in _last_seen.items()}
        return result


def reset():
    """Used by the unit tests."""
    global _data
    with _lock:
        _data = _initial()
        _last_seen.clear()
