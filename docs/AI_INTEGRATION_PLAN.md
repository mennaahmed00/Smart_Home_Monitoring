# AI Integration Plan

Phase 1 delivers the sensing, threading, dashboard and — importantly — a data pipeline (SQLite history +
`/api/history`). Phase 2 builds the AI on top of that data. Nothing in Phase 1 is "AI"; the control thread uses fixed thresholds.

## Goals
1. **Smarter alerts** – fewer false alarms than a single smoke threshold, earlier warning of real hazards.
2. **Occupancy / routine awareness** – learn when the home is normally occupied and flag unusual activity.
3. **Sensor-health monitoring** – detect drifting or failing sensors.

## Data available (logged every 10 s)
temperature, humidity, motion, smoke ADC, light ADC, buzzer/fan state, timestamp. Plus `last_motion` and sensor ages in the live state.

## Planned models (simple and explainable first)
| Use case | Input features | Model | Output |
|---|---|---|---|
| Smoke / fire anomaly | smoke ADC rolling mean, slope, temperature slope | Rolling z-score baseline → Isolation Forest | anomaly score; alert only when smoke **and** temperature trend agree |
| Climate anomaly | temperature, humidity, hour of day | Isolation Forest / seasonal baseline | "unusual for this time of day" |
| Occupancy / activity | motion counts per 5 min, light level, hour, weekday | Logistic regression or small decision tree | occupied / away; unusual-activity flag |
| Sensor drift / failure | per-sensor variance, flat-line, out-of-range | Rule + statistical checks | "sensor suspect" |

## Architecture
```
SQLite history ──► offline training (laptop or Pi, scikit-learn) ──► model.joblib
live state ──► inference worker thread (every 10–30 s) ──► state["ai"] ──► dashboard card + /api/ai
```
- **Edge inference on the Pi**: the models above are tiny (milliseconds, a few MB), so no cloud is needed and the
  system keeps working offline and keeps data private.
- A new `ai_worker` thread reads recent history, builds the features, runs the model and writes
  `{anomaly_score, label, explanation}` into the shared state. It follows the same pattern as the existing workers.
- The AI output is **advisory**: it can raise an alert or lower alert thresholds, but a hard-coded safety rule
  (smoke ADC far above baseline) always stays active so a model failure can never silence an alarm.

## Phases
1. **Data collection (1–2 weeks of logging)**, including labelled events (cooking smoke, a lighter near the MQ-2, empty/occupied periods).
2. **Baselines and evaluation** offline: precision/recall against the labelled events, false alarms per day.
3. **Integrate the inference thread**, show the score on the dashboard, run in shadow mode (log only).
4. **Enable AI-assisted alerts** once false-alarm rate beats the fixed threshold.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Little data / no real fire examples | Anomaly detection (unsupervised) rather than a supervised fire classifier; staged smoke tests |
| MQ-2 drift and warm-up | Ignore warm-up window; per-device baseline; drift check |
| DHT11 low resolution | Use trends (slope) rather than absolute values |
| Model failure | Safety rules stay independent of the model; stale-data checks already exist |
| SD-card wear from logging | 10 s interval, WAL mode, periodic pruning/export |

## Success metrics
False alarms per day, detection delay on staged smoke events versus the fixed threshold, inference time on the Pi, CPU/RAM overhead.
