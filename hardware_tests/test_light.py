"""LDR on the MCP3008. Cover the sensor: if the value goes UP, set LIGHT_HIGHER_IS_BRIGHTER = False."""
import time
import _path  # noqa: F401
import config as cfg
import sensors

sensors.init_adc()
try:
    while True:
        value = sensors.read_adc(cfg.LDR_ADC_CHANNEL)
        print(f"Light sensor reading: {value}/1023")
        time.sleep(1)
except KeyboardInterrupt:
    print("Test stopped")
finally:
    sensors.cleanup()
