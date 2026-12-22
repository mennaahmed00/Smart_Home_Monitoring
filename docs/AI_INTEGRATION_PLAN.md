# AI Integration Plan

Phase 1 delivers the sensing, threading, dashboard and — importantly — a data pipeline (SQLite history +
`/api/history`). Phase 2 builds the AI on top of that data. Nothing in Phase 1 is "AI"; the control thread uses fixed thresholds.

## Goals
1. **Smarter alerts** – fewer false alarms than a single smoke threshold, earlier warning of real hazards.
2. **Occupancy / routine awareness** – learn when the home is normally occupied and flag unusual activity.
3. **Sensor-health monitoring** – detect drifting or failing sensors.

## Data available (logged every 10 s)
temperature, humidity, motion, smoke ADC, light ADC, buzzer/fan state, timestamp. Plus `last_motion` and sensor ages in the live state.

## Phase 2 model (implemented)
| Item | Choice |
|---|---|
| Task | Classify the room state as Normal or Unusual |
| Model | Decision Tree Classifier (scikit-learn, max_depth=5, balanced class weights) |
| Features | temperature, humidity, motion, light (ADC), MQ-2 ADC, hour of day |
| Labels | Assigned per recorded scenario session (sessions.csv), not by rules |
| Training | Offline: logger DB -> export_dataset.py -> train_model.py -> env_model.joblib |
| Inference | `ai_worker` thread every 5 s; writes ai_status, ai_label, ai_action, ai_updated into the shared state (shown via /api/data) |
| Safety | Advisory only. MQ-2/temperature alerts, buzzer and fan never depend on the model. If the model is missing or fails, ai_status becomes "unavailable" or "error" and everything else keeps running |

## Future work
Isolation Forest / rolling-window features (slopes, rolling means), occupancy
modelling, sensor-drift checks, and shadow-mode evaluation over weeks of data.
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
