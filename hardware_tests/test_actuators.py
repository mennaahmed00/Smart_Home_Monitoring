"""Buzzer (and relay, only if RELAY_ENABLED). Disconnect any fan from the relay contacts for the first run."""
import _path  # noqa: F401
from time import sleep
from gpiozero import OutputDevice
import config as cfg

buzzer = OutputDevice(cfg.BUZZER_PIN, active_high=cfg.BUZZER_ACTIVE_HIGH, initial_value=False)
relay = (OutputDevice(cfg.RELAY_PIN, active_high=cfg.RELAY_ACTIVE_HIGH, initial_value=False)
         if cfg.RELAY_ENABLED else None)
try:
    if relay:
        print("Relay ON for 2 seconds"); relay.on(); sleep(2); relay.off()
    else:
        print("Relay not enabled in config.py - skipping")
    print(f"Buzzer (GPIO{cfg.BUZZER_PIN}) ON for 1 second")
    buzzer.on(); sleep(1); buzzer.off()
finally:
    buzzer.off(); buzzer.close()
    if relay:
        relay.off(); relay.close()
