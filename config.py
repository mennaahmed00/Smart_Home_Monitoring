"""Central configuration. Every pin, channel and threshold lives here.

Pin numbers are BCM GPIO numbers (not physical header pins).
Override MOCK_MODE without editing this file:
    SMART_HOME_MOCK=1 python app.py      # simulated sensors, no hardware needed
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _flag(name, default):
    return os.environ.get(name, "1" if default else "0").strip().lower() in ("1", "true", "yes", "on")


# True  -> simulated sensors (laptop / no wiring).  False -> real Raspberry Pi hardware.
MOCK_MODE = _flag("SMART_HOME_MOCK", False)

# ---------------------------------------------------------------- wiring (BCM)
AI_POLL_SECONDS = 5
AI_MODEL_PATH = "models/env_model.joblib"
DHT_PIN = 4          # DHT11 DATA      -> GPIO4  (physical pin 7),  VCC 3.3 V
PIR_PIN = 22         # Motion sensor   -> GPIO22 (physical pin 15), VCC 5 V
BUZZER_PIN = 24      # Buzzer signal   -> GPIO24 (physical pin 18), other leg GND
RELAY_PIN = 23       # Relay IN        -> GPIO23 (physical pin 16)  (only if RELAY_ENABLED)

# No relay/fan is wired in the current hardware. Set True only after wiring one;
# while False no GPIO is touched for it and the dashboard shows "Not installed".
RELAY_ENABLED = True

# MCP3008 on SPI0 / CE0 (CS -> GPIO8, physical pin 24)
SPI_BUS = 0
SPI_DEVICE = 0
SPI_SPEED_HZ = 1350000
ADC_MAX = 1023                 # 10-bit ADC
LDR_ADC_CHANNEL = 1            # LDR divider  -> MCP3008 CH1
MQ2_ADC_CHANNEL = 2            # MQ-2 AO      -> MCP3008 CH2

# ---------------------------------------------------------------- polarity
PIR_ACTIVE_STATE = True        # HIGH = motion
RELAY_ACTIVE_HIGH = False      # many relay boards are active-low; verify yours
BUZZER_ACTIVE_HIGH = True

# ---------------------------------------------------------------- light (LDR)
# True if the ADC value rises with more light (LDR between 3.3 V and the ADC node,
# 10k to GND). Verify: cover the LDR and watch the value; flip this if it goes UP.
LIGHT_HIGHER_IS_BRIGHTER = True
LIGHT_DARK_BELOW = 300         # "brightness" (0-1023) below this  -> Dark
LIGHT_BRIGHT_ABOVE = 700       # above this                         -> Bright   (calibrate!)

# ---------------------------------------------------------------- smoke / gas (MQ-2)
MQ2_THRESHOLD_ON = 500         # ADC value that raises the alarm  (calibrate against clean air!)
MQ2_THRESHOLD_OFF = 450        # alarm clears only below this (hysteresis, stops chatter)
MQ2_DEBOUNCE_SAMPLES = 3       # consecutive samples >= ON before alarming (3 x 0.5 s)
MQ2_WARMUP_SECONDS = 60        # readings ignored for alarms after start (sensor heater warm-up)
MQ2_SATURATED_ADC = 1020       # reading this high usually means wiring/divider problem
MQ2_THRESHOLD = MQ2_THRESHOLD_ON   # backwards-compatible alias

# ---------------------------------------------------------------- climate rules (hysteresis)
TEMP_FAN_ON_C = 22.0
TEMP_FAN_OFF_C = 21.0
TEMP_ALERT_ON_C = 32.0
TEMP_ALERT_OFF_C = 31.0
HUMIDITY_ALERT_ON = 75.0
HUMIDITY_ALERT_OFF = 72.0

# ---------------------------------------------------------------- timing
DHT_POLL_SECONDS = 2.5         # DHT11 needs > 2 s between reads (library throttles at 2 s)
PIR_POLL_SECONDS = 0.25
SMOKE_POLL_SECONDS = 0.5
LIGHT_POLL_SECONDS = 2.0
CONTROL_POLL_SECONDS = 0.5
LOG_INTERVAL_SECONDS = 5

DHT_MAX_CONSECUTIVE_FAILURES = 5   # DHT11 checksum errors are normal; only report after this many in a row
STALE_FACTOR = 5                   # a sensor is "stale" if no good reading for FACTOR x its poll interval
STALE_MIN_SECONDS = 10

# ---------------------------------------------------------------- storage / server
DB_PATH = os.environ.get("SMART_HOME_DB", os.path.join(BASE_DIR, "data", "smart_home.db"))
HOST = "0.0.0.0"               # local network only; never expose the Flask dev server to the internet
PORT = 5000
