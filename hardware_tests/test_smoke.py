"""MQ-2 analog output on the MCP3008. Note the clean-air value and pick MQ2_THRESHOLD_ON well above it.
The sensor needs to warm up - values are unreliable for the first minute."""
import time
import _path  # noqa: F401
import config as cfg
import sensors

sensors.init_adc()
try:
    print("Reading MQ-2 analog output...")
    while True:
        value = sensors.read_adc(cfg.MQ2_ADC_CHANNEL)
        note = "  <-- saturated: check wiring / voltage divider" if value >= cfg.MQ2_SATURATED_ADC else ""
        print(f"MQ-2 gas sensor reading: {value}/1023{note}")
        time.sleep(2)
except KeyboardInterrupt:
    print("MQ-2 test stopped.")
finally:
    sensors.cleanup()
