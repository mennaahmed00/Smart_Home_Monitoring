# System Design — Phase 1

## Architecture
```mermaid
flowchart LR
    subgraph Hardware
        DHT[DHT11<br/>GPIO4]
        PIR[PIR motion<br/>GPIO22]
        LDR[LDR divider] --> ADC[MCP3008<br/>SPI0 / CE0]
        MQ2[MQ-2 AO] --> ADC
        BUZ[Buzzer<br/>GPIO24]
    end
    subgraph "Raspberry Pi - Python process"
        direction TB
        S[sensors.py<br/>hardware access + SPI lock]
        T1[DHT11 thread 2.5 s]
        T2[PIR thread 0.25 s]
        T3[MQ-2 thread 0.5 s]
        T4[Light thread 2 s]
        ST[(state.py<br/>locked shared state)]
        C[Control thread 0.5 s<br/>rules + hysteresis + stale checks]
        L[Logger thread 10 s]
        DB[(SQLite<br/>data/smart_home.db)]
        F[Flask app.py]
    end
    DHT --> S
    PIR --> S
    ADC --> S
    S --> T1 & T2 & T3 & T4 --> ST
    ST --> C --> S
    S --> BUZ
    C --> ST
    ST --> L --> DB
    ST --> F
    DB --> F
    F -->|/api/data /api/history /api/health| B[Browser dashboard<br/>polls every 2 s]
```

## Modules
| File | Responsibility |
|---|---|
| `config.py` | All pins, channels, thresholds, timings (single source of truth) |
| `sensors.py` | Only module that touches GPIO/SPI; mock mode for development |
| `state.py` | Lock-protected shared dict + per-sensor "last good reading" times |
| `workers.py` | Thread loops, smoke warm-up/debounce, hysteresis rules, staleness |
| `logger.py` | SQLite history (training data for Phase 2) |
| `app.py` | Flask routes; starts workers; clean shutdown (actuators off) |

## Multithreading design
| Thread | Period | Writes |
|---|---|---|
| DHT11 | 2.5 s | temperature, humidity |
| PIR | 0.25 s | motion, last_motion |
| MQ-2 | 0.5 s | smoke_adc, smoke, smoke_status |
| Light | 2 s | light, light_level |
| Actuators (control) | 0.5 s | alerts, buzzer_on, fan_on |
| Logger | 10 s | SQLite rows |
| Flask | per request | read-only |

- Each sensor has its own thread so a slow/failing sensor (the DHT11 is the slowest and flakiest) cannot block the others.
- Shared data goes only through `state.py` (one `Lock`); each thread owns its private variables (debounce counters, hysteresis flags).
- The MCP3008 SPI handle is shared by the MQ-2 and Light threads, so `read_adc` takes a lock.
- Threads are daemons; `stop_workers()` signals a shared `Event`, joins, switches actuators off and releases GPIO.
- A failing sensor sets an error in state and the loop keeps running; a good read clears it.

## Control rules
| Condition | Action |
|---|---|
| Temperature ≥ 32 °C (clears < 31) | alert + buzzer |
| Humidity ≥ 75 % (clears ≤ 72) | alert |
| MQ-2 ≥ 500 for 3 samples, after 60 s warm-up (clears < 450) | alert + buzzer |
| Temperature ≥ 30 °C (clears ≤ 29) and relay installed | fan on (not installed in this build) |
| Sensor stale / MQ-2 saturated | alert; stale data is never used by the rules |

These are fixed threshold rules, not the AI component (see the AI plan).

## API
`GET /api/data` current snapshot · `GET /api/history?limit=N` stored readings · `GET /api/health` errors + data ages.

## Known hardware limits (see README)
MQ-2 analog level must be divided to ≤ 3.3 V; MQ-2 is uncalibrated; the DHT11 is ±2 °C / ±5 % RH, integer-resolution.
