import atexit
import signal
import sys
import ai_predictor
from flask import Flask, jsonify, render_template, request

import config as cfg
import logger
import workers
from state import snapshot

app = Flask(__name__)
ai_predictor.load_model()

@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/data")
def api_data():
    return jsonify(snapshot())


@app.get("/api/history")
def api_history():
    limit = request.args.get("limit", 100, type=int)
    return jsonify(logger.history(limit))


@app.get("/api/health")
def api_health():
    data = snapshot()
    return jsonify(ok=not data["errors"], mock_mode=cfg.MOCK_MODE,
                   errors=data["errors"], sensor_age_s=data["sensor_age_s"])


def main():
    try:
        workers.start_workers()
    except Exception as exc:
        print(f"Hardware/startup failure: {exc}\n"
              "Check wiring, that SPI is enabled (sudo raspi-config -> Interface Options -> SPI),\n"
              "or run with SMART_HOME_MOCK=1 to test without hardware.", file=sys.stderr)
        sys.exit(1)

    atexit.register(workers.stop_workers)                      # buzzer/relay off + GPIO released
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))      # so atexit also runs on `systemctl stop`
    # Local network only; do not expose the Flask development server to the public internet.
    app.run(host=cfg.HOST, port=cfg.PORT, debug=False, threaded=True)


if __name__ == "__main__":
    main()
