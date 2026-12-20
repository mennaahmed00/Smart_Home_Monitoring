import joblib
import pandas as pd
from datetime import datetime

MODEL_PATH = "models/env_model.joblib"

_model = None
_features = None

def load_model():
    """Load the model once at startup. Returns True on success."""
    global _model, _features
    try:
        bundle = joblib.load(MODEL_PATH)
        _model = bundle["model"]
        _features = bundle["features"]
        return True
    except Exception as e:
        print(f"AI model unavailable: {e}")
        _model = None
        return False

def predict(readings):
    """readings: dict with temperature, humidity, motion, light, gas_raw.
    Returns a dict with the label and suggested action."""
    if _model is None:
        return {"status": "AI unavailable", "label": None, "action": None}
    try:
        row = dict(readings)
        row["hour"] = datetime.now().hour
        X = pd.DataFrame([row])[_features]   # same column order as training
        label = int(_model.predict(X)[0])
        if label == 1:
            return {"status": "ok", "label": "Unusual",
                    "action": "Conditions are unusual. Consider ventilation."}
        return {"status": "ok", "label": "Normal", "action": "No action needed."}
    except Exception as e:
        return {"status": f"AI error: {e}", "label": None, "action": None}