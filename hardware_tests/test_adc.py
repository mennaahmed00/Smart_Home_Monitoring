"""Prints both MCP3008 channels. Run:  python hardware_tests/test_adc.py"""
import time
import _path  # noqa: F401
import config as cfg
import sensors

sensors.init_adc()
try:
    while True:
        ldr = sensors.read_adc(cfg.LDR_ADC_CHANNEL)
        smoke = sensors.read_adc(cfg.MQ2_ADC_CHANNEL)
        print(f"LDR (CH{cfg.LDR_ADC_CHANNEL}): {ldr}/1023 | MQ-2 (CH{cfg.MQ2_ADC_CHANNEL}): {smoke}/1023")
        time.sleep(1)
except KeyboardInterrupt:
    print("Test stopped")
finally:
    sensors.cleanup()
