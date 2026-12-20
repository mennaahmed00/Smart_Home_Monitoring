"""PIR motion sensor on the pin from config.py."""
import _path  # noqa: F401
from time import sleep
from gpiozero import MotionSensor
import config as cfg

motion = MotionSensor(cfg.PIR_PIN)
print(f"Motion sensor on GPIO{cfg.PIR_PIN} initializing (30 s warm-up)...")
sleep(30)
print("Motion sensor ready. Waiting for movement...")
try:
    while True:
        print("MOTION DETECTED!" if motion.motion_detected else "No motion")
        sleep(1)
except KeyboardInterrupt:
    print("Motion test stopped.")
finally:
    motion.close()
