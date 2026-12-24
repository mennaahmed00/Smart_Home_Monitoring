import joblib
import pandas as pd
from datetime import datetime
from pathlib import Path
import config as cfg

MODEL_PATH = "models/env_model.joblib"

_model = None
_features = None
_pd = None

def load_model():
    """Load once at startup. Returns True on success, never raises."""
    global _model, _features, _pd
    try:
        import joblib
        import pandas
        bundle = joblib.load(Path(__file__).parent / cfg.AI_MODEL_PATH)
        _model, _features, _pd = bundle["model"], bundle["features"], pandas
        return True
    except Exception as exc:
        print(f"AI model unavailable: {exc}")
        _model = _features = _pd = None
        return False


def is_loaded():
    return _model is not None


def predict(readings):
    if _model is None:
        raise RuntimeError("model not loaded")
    row = dict(readings, hour=datetime.now().hour)
    X = _pd.DataFrame([row])[_features]
    if int(_model.predict(X)[0]) == 0:
        return "Normal", "No action needed."

    if readings["gas_raw"] >= cfg.MQ2_THRESHOLD_ON:
        action = "High gas/smoke level. Ventilate and check for a source."
    elif readings["temperature"] >= cfg.TEMP_ALERT_ON_C:
        action = "High temperature. Activate ventilation."
    elif readings["humidity"] >= cfg.HUMIDITY_ALERT_ON:
        action = "High humidity. Activate ventilation."
    elif readings["motion"]:
        action = "Unusual activity detected. Check the room."
    else:
        action = "Conditions are unusual. Check the room."
    return "Unusual", action