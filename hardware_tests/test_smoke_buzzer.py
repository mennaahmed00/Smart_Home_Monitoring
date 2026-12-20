"""MQ-2 -> buzzer demo using the pins and threshold from config.py."""
import time
import _path  # noqa: F401
from gpiozero import OutputDevice
import config as cfg
import sensors

sensors.init_adc()
buzzer = OutputDevice(cfg.BUZZER_PIN, active_high=cfg.BUZZER_ACTIVE_HIGH, initial_value=False)
try:
    print("Reading MQ-2 analog output...")
    while True:
        value = sensors.read_adc(cfg.MQ2_ADC_CHANNEL)
        print(f"MQ-2 gas sensor reading: {value}/1023")
        if value >= cfg.MQ2_THRESHOLD_ON:
            print("WARNING! Gas level threshold exceeded!")
            buzzer.on()
        else:
            buzzer.off()
        time.sleep(2)
except KeyboardInterrupt:
    print("MQ-2 test stopped.")
finally:
    buzzer.off(); buzzer.close()
    sensors.cleanup()
