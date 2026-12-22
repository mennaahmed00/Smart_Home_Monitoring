"""Hardware access layer. Nothing outside this file talks to GPIO/SPI directly."""
import random
import threading

import config as cfg

_dht = _pir = _relay = _buzzer = _led = None
_spi = None
_spi_lock = threading.Lock()   # one SPI bus shared by the LDR and MQ-2 threads


# ------------------------------------------------------------------ init
def init_adc():
    """Open the MCP3008 on SPI. Safe to call twice."""
    global _spi
    if cfg.MOCK_MODE or _spi is not None:
        return
    import spidev
    spi = spidev.SpiDev()
    spi.open(cfg.SPI_BUS, cfg.SPI_DEVICE)
    spi.max_speed_hz = cfg.SPI_SPEED_HZ
    _spi = spi


def initialize_hardware():
    global _dht, _pir, _relay, _buzzer, _led

    if cfg.MOCK_MODE:
        return

    try:
        import board
        import adafruit_dht
        from gpiozero import DigitalInputDevice, OutputDevice

        _dht = adafruit_dht.DHT11(getattr(board, f"D{cfg.DHT_PIN}"), use_pulseio=False)
        _pir = DigitalInputDevice(cfg.PIR_PIN, pull_up=False)
        init_adc()
        _buzzer = OutputDevice(cfg.BUZZER_PIN, active_high=cfg.BUZZER_ACTIVE_HIGH, initial_value=False)
        _led = OutputDevice(17, initial_value=False)
        if cfg.RELAY_ENABLED:
            _relay = OutputDevice(cfg.RELAY_PIN, active_high=cfg.RELAY_ACTIVE_HIGH, initial_value=False)
    except Exception:
        cleanup()          # do not leave half-claimed GPIO pins behind
        raise


# ------------------------------------------------------------------ ADC
def read_adc(channel):
    """Raw MCP3008 reading, 0-1023."""
    if not 0 <= channel <= 7:
        raise ValueError("MCP3008 channel must be 0-7")
    if _spi is None:
        raise RuntimeError("MCP3008 SPI is not initialized")
    with _spi_lock:
        result = _spi.xfer2([1, (8 + channel) << 4, 0])
    return ((result[1] & 3) << 8) | result[2]


# ------------------------------------------------------------------ sensors
def read_dht11():
    """Returns (temperature_c, humidity_percent). Raises RuntimeError on a bad read
    (checksum / timing) - that is normal for a DHT11, the caller retries."""
    if cfg.MOCK_MODE:
        return round(random.uniform(22, 29), 1), round(random.uniform(40, 65), 1)

    t = _dht.temperature
    h = _dht.humidity
    if t is None or h is None:
        raise RuntimeError("DHT11 returned no reading")
    return float(t), float(h)


def read_motion():
    if cfg.MOCK_MODE:
        return random.random() < 0.1
    return bool(_pir.value)


def read_smoke():
    """Raw MQ-2 analog level, 0-1023."""
    if cfg.MOCK_MODE:
        return random.randint(120, 260)
    return read_adc(cfg.MQ2_ADC_CHANNEL)


def read_light():
    """Raw LDR level, 0-1023."""
    if cfg.MOCK_MODE:
        return random.randint(350, 800)
    return read_adc(cfg.LDR_ADC_CHANNEL)


# ------------------------------------------------------------------ actuators
def set_fan(on):
    if not cfg.MOCK_MODE and _relay is not None:
        _relay.on() if on else _relay.off()


def set_buzzer(on):
    if not cfg.MOCK_MODE and _buzzer is not None:
        _buzzer.on() if on else _buzzer.off()


def set_led(on):
    if not cfg.MOCK_MODE and _led is not None:
        _led.on() if on else _led.off()


# ------------------------------------------------------------------ shutdown
def cleanup():
    global _dht, _pir, _relay, _buzzer, _led, _spi
    if cfg.MOCK_MODE:
        return

    for obj in (_relay, _buzzer, _led):          # actuators off first
        try:
            if obj is not None:
                obj.off()
        except Exception:
            pass

    try:
        if _dht is not None:
            _dht.exit()                    # adafruit_dht uses exit(), not close()
    except Exception:
        pass

    for obj in (_pir, _relay, _buzzer, _led):
        try:
            if obj is not None:
                obj.close()
        except Exception:
            pass

    try:
        if _spi is not None:
            _spi.close()
    except Exception:
        pass

    _dht = _pir = _relay = _buzzer = _spi = None
