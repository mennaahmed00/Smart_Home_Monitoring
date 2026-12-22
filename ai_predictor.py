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
    row = dict(readings)
    row["hour"] = readings.get("hour", datetime.now().hour)
    X = _pd.DataFrame([row])[_features]
    if int(_model.predict(X)[0]) == 1:
        return "Unusual", "Conditions are unusual. Consider ventilation."
    return "Normal", "No action needed."