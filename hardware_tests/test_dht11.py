"""DHT11 on the pin from config.py. Checksum errors are normal; the last good reading is reused."""
import time
import _path  # noqa: F401
import board
import adafruit_dht
import config as cfg

sensor = adafruit_dht.DHT11(getattr(board, f"D{cfg.DHT_PIN}"), use_pulseio=False)
last = None
try:
    while True:
        try:
            t, h = sensor.temperature, sensor.humidity
            if t is not None and h is not None:
                last = (t, h)
                print(f"Temperature: {t} C | Humidity: {h}%")
        except RuntimeError:
            print("Using previous reading: %s C | %s%%" % last if last else "Waiting for first valid DHT11 reading...")
        time.sleep(cfg.DHT_POLL_SECONDS)
except KeyboardInterrupt:
    print("DHT11 test stopped.")
finally:
    sensor.exit()
