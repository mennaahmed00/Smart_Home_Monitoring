# Smart Home Environment Monitor — Phase 1

Raspberry Pi + Flask dashboard. Four sensor threads, a control thread and a logging thread share
a lock-protected state; the browser polls `/api/data` every 2 s.

Docs: [`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md) · [`docs/AI_INTEGRATION_PLAN.md`](docs/AI_INTEGRATION_PLAN.md)

## Try it without hardware
```bash
pip install Flask
SMART_HOME_MOCK=1 python app.py        # Windows PowerShell:  $env:SMART_HOME_MOCK=1; python app.py
python -m unittest discover -s tests -v   # 19 hardware-free tests
```
Open `http://127.0.0.1:5000`. `MOCK_MODE` in `config.py` defaults to **False** (real hardware); the
`SMART_HOME_MOCK=1` environment variable overrides it without editing the file.

## Raspberry Pi setup
```bash
sudo apt update
sudo apt install -y python3-venv python3-pip python3-gpiozero python3-lgpio python3-spidev python3-dev libgpiod-dev
sudo raspi-config nonint do_spi 0        # enable SPI (needed for the MCP3008); or raspi-config -> Interface Options -> SPI
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
On another device on the same Wi-Fi open `http://PI_IP_ADDRESS:5000`.
If the DHT library fails to install, follow the Adafruit Blinka / CircuitPython DHT notes for your Pi OS release.

## Wiring (BCM numbering — matches `config.py`)
| Device | Signal | Pi pin | Power |
|---|---|---|---|
| DHT11 | DATA | GPIO4 (phys 7) | 3.3 V (bare 4-pin part needs a 4.7–10 kΩ pull-up) |
| Motion (PIR) | OUT | GPIO22 (phys 15) | 5 V |
| Buzzer | + | GPIO24 (phys 18) | other leg GND |
| MCP3008 | CLK / DOUT / DIN / CS | GPIO11 / GPIO9 / GPIO10 / GPIO8 (phys 23 / 21 / 19 / 24) | VDD + VREF = 3.3 V, AGND + DGND = GND |
| LDR divider | node | MCP3008 CH1 | 3.3 V — LDR — node — 10 kΩ — GND |
| MQ-2 | AO | MCP3008 CH2 | sensor 5 V (see warning below) |

No relay/fan is wired: `RELAY_ENABLED = False` in `config.py`, and the dashboard shows "Not installed".

## Hardware tests (run one at a time, after checking wiring)
```bash
python hardware_tests/test_adc.py            # both ADC channels
python hardware_tests/test_light.py
python hardware_tests/test_smoke.py
python hardware_tests/test_dht11.py
python hardware_tests/test_motion.py
python hardware_tests/test_actuators.py
python hardware_tests/test_smoke_buzzer.py
```
They read pins/channels/thresholds from `config.py`, so there is a single source of truth.

## Behaviour
- **MQ-2** readings are ignored for alarms during a 60 s warm-up, need 3 consecutive samples ≥ 500 to alarm,
  and clear only below 450. A reading ≥ 1020 raises a "saturated — check wiring/divider" alert.
- **Temperature / humidity** rules use hysteresis (alert 32 °C on / 31 °C off, humidity 75 % / 72 %).
- **Stale data**: a sensor with no good reading for 5× its poll interval (min 10 s) is flagged and not trusted by the rules.
- **DHT11 checksum errors** are retried silently; an error is shown only after 5 failures in a row.
- **History**: a row is stored every 10 s in `data/smart_home.db` (SQLite); `GET /api/history?limit=100`.
- `GET /api/health` reports sensor errors and data ages.

## Electrical safety — not fixable in software
- **Pi GPIO and the MCP3008 are 3.3 V devices.** The MQ-2 analog output can exceed 3.3 V when the sensor is
  powered from 5 V; put a voltage divider (e.g. 10 kΩ / 20 kΩ) between AO and CH2 so the ADC input can never
  exceed 3.3 V. If you use a bare MQ-2 (not a module), the 10 kΩ is its load resistor RL; a module already has one.
- Verify the PIR OUT pin is 3.3 V-safe with a multimeter before connecting.
- Power the MQ-2 heater from 5 V, never from a GPIO.
- A buzzer module or one drawing > 16 mA needs a transistor driver.
- Calibrate `MQ2_THRESHOLD_ON` against clean-air readings; the MQ-2 is not a calibrated or certified smoke
  detector. Do not use this prototype for life safety.
- Confirm LDR polarity: cover the sensor, and if the value rises set `LIGHT_HIGHER_IS_BRIGHTER = False`.
