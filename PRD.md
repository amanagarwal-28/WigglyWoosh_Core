# WigglyWoosh Integrated Pet Care Ecosystem — Product Requirements Document

**Document Version:** 2.0.0
**Status:** Draft — Engineering Review
**Classification:** Internal — Confidential
**Last Updated:** 2026-06-11

---

## Table of Contents

1. [System Architecture & Cross-Device Data Flow](#1-system-architecture--cross-device-data-flow)
2. [Functional Requirements Per Device](#2-functional-requirements-per-device)
3. [Ecosystem Hardware-Software Integration Matrix (MoSCoW)](#3-ecosystem-hardware-software-integration-matrix-moscow)
4. [Edge Compliance, Safety & Raw Metric Handling](#4-edge-compliance-safety--raw-metric-handling)
5. [Appendix](#5-appendix)

---

## 1. System Architecture & Cross-Device Data Flow

### 1.1 Ecosystem Overview

The WigglyWoosh ecosystem is a closed-loop, multi-sensor, edge-cloud hybrid system composed of three proprietary hardware devices:

| Device | Role | Primary Sensor Outputs | Connectivity |
|---|---|---|---|
| **Wiggly Hub** | Central perception node; bioacoustic inference host | Audio tokens (Zooglossia intent classifications), HD video frames, ambient audio PCM buffers | Wi-Fi 802.11n (2.4/5 GHz), BLE 5.0 (provisioning + Tag relay) |
| **Wiggly Tag** | Wearable telemetry node; motion and vitals source | 6-DOF IMU (accel/gyro), PPG (heart rate, SpO₂ estimate), skin temperature | BLE 5.0 → Hub relay (primary), BLE 5.0 → mobile direct (fallback) |
| **Wiggly Feed** | Actuator node; food dispensing executor | Load-cell mass readings, dispense motor encoder counts, jam sensor state, LED status | Wi-Fi 802.11n (2.4/5 GHz), BLE 5.0 (provisioning only) |

The system's intelligence emerges from the **fusion of two independent signal streams**: the bioacoustic intent tokens produced by Zooglossia on the Wiggly Hub, and the continuous biometric/motion telemetry streamed from the Wiggly Tag. These streams are correlated in the cloud backend to produce context-aware actuation commands for the Wiggly Feed and behavioral insight surfaces in the mobile UI.

---

### 1.2 End-to-End Data Pipeline

```
╔═══════════════════════════════════════════════════════════════════════════╗
║                         WIGGLY HUB (Edge Node)                           ║
║                                                                           ║
║  Microphone Array (4-mic)                                                 ║
║  └─ PDM → I²S → SoC DSP                                                  ║
║      ├─ Beamforming + Noise Gate (hardware stage)                        ║
║      ├─ Local Ring Buffer (circular, 30s PCM @ 16kHz, 16-bit)            ║
║      └─ SNR Check (on-device):                                            ║
║          ├─ SNR < 18 dB  → discard, re-arm mic array                    ║
║          └─ SNR ≥ 18 dB  → forward to Zooglossia inference pipeline     ║
║                                                                           ║
║  Zooglossia (Local Inference Engine — MCU/NPU)                            ║
║  ├─ Feature Extraction: MFCCs (40 coefficients), mel-spectrogram          ║
║  ├─ Model: Quantized INT8 CNN-Transformer (< 2MB footprint)              ║
║  ├─ Output: Intent Token + Confidence Score                               ║
║  │    Token Format: { petId, intentClass, confidence, timestamp_utc,     ║
║  │                    audioSegmentId, snrScore }                          ║
║  ├─ Local Threshold:                                                      ║
║  │    confidence ≥ 0.75 → emit token to cloud immediately                ║
║  │    0.55 ≤ confidence < 0.75 → buffer locally; batch upload every 60s  ║
║  │    confidence < 0.55 → discard (logged as "inconclusive" event)        ║
║  └─ Audio Segment Buffer: encrypted 15s WAV clips retained locally       ║
║       for 90 minutes; pruned FIFO; uploaded only if cloud requests replay ║
║                                                                           ║
║  Camera Module (HD, Night Vision)                                         ║
║  └─ RTSP stream → local H.264 encode → cloud ingest (on user demand)    ║
╚══════════════════════════════╦════════════════════════════════════════════╝
                               ║ HTTPS/WSS (TLS 1.3) — Intent Tokens
                               ║ MQTT (TLS) — Device Telemetry & Commands
                               ▼
╔═══════════════════════════════════════════════════════════════════════════╗
║                      WIGGLY TAG (Wearable Node)                           ║
║                                                                           ║
║  MPU6050 (IMU)                                                            ║
║  └─ I²C @ 400kHz → MCU                                                   ║
║      ├─ Active Mode: accel @ 50 Hz, gyro @ 50 Hz                        ║
║      ├─ Low-Power Mode: accel @ 10 Hz, gyro OFF                         ║
║      └─ Sleep Mode: accel @ 1 Hz (wake-on-motion interrupt only)         ║
║                                                                           ║
║  MAX30102 (PPG Sensor)                                                    ║
║  └─ I²C → MCU                                                            ║
║      ├─ Active Mode: 100 samples/s, 18-bit ADC resolution                ║
║      ├─ Low-Power Mode: 25 samples/s                                     ║
║      └─ Sleep Mode: sensor powered OFF (HR/SpO₂ not available)           ║
║                                                                           ║
║  Local MCU Processing                                                     ║
║  ├─ Activity Classification: rest / walk / run / shake (on-device)       ║
║  ├─ HR extraction: Pan-Tompkins algorithm on PPG signal                  ║
║  ├─ Packet Formation: { deviceId, timestamp_utc, accel_xyz, gyro_xyz,   ║
║  │                      hr_bpm, spo2_pct, activity_class, battery_pct } ║
║  └─ BLE 5.0 → Hub (primary relay path)                                  ║
║       Packet interval: 1s (active), 5s (low-power), 30s (sleep)         ║
╚══════════════════════════════╦════════════════════════════════════════════╝
                               ║ BLE 5.0 → Wi-Fi relay via Wiggly Hub
                               ║ (Tag has no direct Wi-Fi interface)
                               ▼
╔═══════════════════════════════════════════════════════════════════════════╗
║                    MERN STACK CLOUD BACKEND                               ║
║                                                                           ║
║  API Gateway (Kong — rate limiting, JWT auth, routing)                    ║
║  │                                                                        ║
║  ├─ Device Ingest Service (Node.js)                                       ║
║  │   ├─ MQTT broker (EMQX) → subscribes to all device telemetry topics   ║
║  │   ├─ Tag packets → validated → InfluxDB (time-series store)           ║
║  │   └─ Hub intent tokens → validated → MongoDB (event store)            ║
║  │                                                                        ║
║  ├─ Fusion Engine (Node.js — event-driven)                                ║
║  │   ├─ Triggered on each Hub intent token emission                       ║
║  │   ├─ Queries InfluxDB: Tag telemetry in ±30s window around token ts   ║
║  │   ├─ Correlation logic:                                                ║
║  │   │   IF intentClass == "Hungry" AND activity_class IN [rest, walk]   ║
║  │   │   AND time_since_last_dispense > schedule_interval                 ║
║  │   │   → emit FeedCommand { petId, portion_g, trigger: "ai_hungry" }   ║
║  │   │                                                                    ║
║  │   │   IF intentClass IN ["Distress","Pain"] AND hr_bpm > baseline+20  ║
║  │   │   → emit HealthAlert { petId, alertType: "elevated_hr_distress",  ║
║  │   │                         severity: "high", requiresAck: true }      ║
║  │   │                                                                    ║
║  │   └─ All fusion events logged to MongoDB with full signal provenance   ║
║  │                                                                        ║
║  ├─ Feed Command Service (Node.js)                                        ║
║  │   ├─ Receives FeedCommand from Fusion Engine or user schedule API      ║
║  │   ├─ Publishes to MQTT topic: devices/{feederId}/commands/dispense     ║
║  │   ├─ Awaits ACK from Wiggly Feed (max wait: 10s → retry × 2 → alert) ║
║  │   └─ Stores dispense record: { timestamp, portion_g, trigger,         ║
║  │                                 actualMass_g, status }                 ║
║  │                                                                        ║
║  ├─ Alert Service (Node.js)                                               ║
║  │   └─ Routes HealthAlerts to FCM/APNs push → mobile UI                 ║
║  │                                                                        ║
║  └─ Data Store Layer                                                      ║
║      ├─ MongoDB Atlas — event store (audio tokens, fusion events, alerts) ║
║      ├─ InfluxDB — time-series telemetry (Tag biometrics + motion)        ║
║      ├─ Redis — session cache, device shadow state, command dedup         ║
║      └─ AWS S3 — encrypted audio segment archives (Hub clips, on-request)║
║                                                                           ║
║  React.js Frontend ← served via CDN (CloudFront)                         ║
║  React Native Mobile App ← connects to backend over REST + WebSocket     ║
╚══════════════════════════════╦════════════════════════════════════════════╝
                               ║ MQTT (TLS) — FeedCommands
                               ▼
╔═══════════════════════════════════════════════════════════════════════════╗
║                      WIGGLY FEED (Actuator Node)                          ║
║                                                                           ║
║  MCU receives FeedCommand → validates portion_g against safety limits    ║
║  └─ Dispense Motor Controller:                                            ║
║      ├─ Encoder feedback loop → rotations-to-grams calibration table     ║
║      ├─ Load cell (HX711 ADC) → real-time mass delta verification        ║
║      ├─ Jam detection: if encoder stall > 500ms → halt + alert           ║
║      └─ Post-dispense: load cell confirms actualMass_g; publishes ACK    ║
║                                                                           ║
║  Offline Fail-Safe Scheduler                                              ║
║  └─ Pre-loaded schedule (RTC + flash storage) executes if cloud          ║
║     connection lost > 5 minutes                                           ║
╚═══════════════════════════════════════════════════════════════════════════╝
```

---

### 1.3 Device Communication Protocol Map

| Link | Protocol | Transport | Encryption | Typical Latency |
|---|---|---|---|---|
| Wiggly Tag → Wiggly Hub | BLE 5.0 (GATT) | Proprietary WigglyWoosh GATT profile | BLE link-layer AES-128 | < 50 ms |
| Wiggly Hub → Cloud | MQTT over TLS 1.3 | TCP/IP via Wi-Fi | TLS 1.3 (AES-256-GCM) | < 200 ms (P99) |
| Wiggly Hub → Cloud (audio segments) | HTTPS multipart upload | TCP/IP via Wi-Fi | TLS 1.3 | < 3 s per 15s clip |
| Wiggly Feed → Cloud | MQTT over TLS 1.3 | TCP/IP via Wi-Fi | TLS 1.3 (AES-256-GCM) | < 200 ms (P99) |
| Cloud → Wiggly Feed (commands) | MQTT over TLS 1.3 | TCP/IP | TLS 1.3 | < 500 ms (P99) |
| Cloud → Mobile App | WebSocket (WSS) | TCP/IP | TLS 1.3 | < 300 ms (P99) |
| Hub ↔ Mobile (provisioning) | BLE 5.0 | Wi-Fi credential exchange | ECDH key agreement + AES-128 | N/A (one-time setup) |

---

### 1.4 Device Provisioning & Onboarding Flow

```
PHASE 1 — Hub Onboarding (BLE-Assisted Wi-Fi Provisioning)
1. Mobile app discovers Hub via BLE advertisement (UUID: WigglyHub-Provisioning)
2. App establishes encrypted BLE channel (ECDH key exchange)
3. App pushes Wi-Fi SSID + PSK to Hub over BLE characteristic write
4. Hub attempts Wi-Fi association → reports status over BLE (success/fail + error code)
5. Hub receives device certificate from cloud PKI (mutual TLS)
6. Hub BLE advertisement switches to "configured" mode; provisioning channel closed

PHASE 2 — Tag Pairing (Hub-Mediated)
1. Hub enters Tag pairing mode (commanded from mobile app)
2. Tag boots into pairing mode (hold button 3s → LED blinks)
3. Hub performs BLE scan → discovers Tag by WigglyTag-Pair UUID
4. Hub registers Tag's BLE MAC + device ID in cloud via MQTT registration message
5. Cloud stores Tag↔Hub↔PetProfile binding in MongoDB

PHASE 3 — Feeder Onboarding (Independent Wi-Fi Provisioning)
1. Same BLE-assisted Wi-Fi flow as Hub (separate provisioning service UUID)
2. Feeder linked to pet profile via mobile app post-provisioning
3. Initial load-cell tare performed remotely (cloud sends tare command; Feeder ACKs)
```

---

## 2. Functional Requirements Per Device

### 2.1 Wiggly Hub — Functional Requirements

#### 2.1.1 Audio Ingestion Pipeline

- **Microphone Array Specification:**
  - Configuration: 4-microphone linear or planar array
  - Interface: PDM (Pulse-Density Modulation) → I²S bridge to application SoC
  - Target sampling rate: 16,000 Hz (sufficient for canine and feline vocalization range: 50 Hz – 8,000 Hz)
  - Bit depth: 16-bit PCM after decimation filter
  - Pre-amplifier SNR target: ≥ 65 dB(A)

- **Hardware-Stage Beamforming:**
  - Spatial filtering implemented in DSP firmware using delay-and-sum beamforming
  - Beam steered toward the anticipated pet zone (configurable via room calibration routine)
  - Reduces off-axis noise (e.g., television, HVAC) by ≥ 12 dB relative to on-axis signal

- **SNR Gate (Pre-Inference Quality Check):**
  - Computed on each 500ms audio frame in sliding window
  - Gate threshold: 18 dB SNR minimum
  - Below threshold: frame discarded; mic array re-armed; no inference triggered
  - Above threshold: frame forwarded to Zooglossia pipeline

- **Local Ring Buffer:**
  - Size: 30 seconds of PCM audio at 16kHz, 16-bit (approx. 960 KB RAM)
  - Implementation: circular overwrite FIFO
  - Purpose: allows retrospective retrieval of audio preceding a detected event (pre-roll context for inference)
  - Buffer is not persisted to flash in normal operation; only captured WAV segments are persisted

- **Captured Audio Segment Storage:**
  - Trigger: Zooglossia produces any classification with confidence ≥ 0.55
  - Segment length: 15 seconds (5s pre-event pre-roll from ring buffer + detected segment)
  - Format: WAV (PCM 16kHz, 16-bit, mono), AES-128 encrypted at rest using device-unique key
  - Local retention: FIFO queue capped at 90 minutes of audio (360 segments × 15s); oldest pruned on overflow
  - Upload policy: segments uploaded to S3 only on explicit cloud request or user "Review clip" action; not uploaded by default

#### 2.1.2 Zooglossia Inference Engine

- **Model Architecture:** Quantized INT8 CNN-Transformer hybrid derived from YAMNet base, fine-tuned on proprietary pet vocalization dataset
- **Model Footprint Target:** ≤ 2 MB flash; ≤ 512 KB RAM during inference
- **Inference Runtime:** On-device MCU/NPU; no audio data transmitted to cloud for inference
- **Input Features:**
  - 40 MFCCs computed per 25ms frame with 10ms hop
  - 128-band mel-spectrogram (log scale)
  - Chroma and spectral centroid features appended
  - Feature tensor: [time_steps × 180] per inference window
- **Inference Window:** 2-second sliding window with 50% overlap
- **Output:** Probability distribution over N intent classes (v1.0 target: 12 classes — see Appendix 5.1)
- **Confidence Thresholding & Routing:**

| Confidence Level | Action |
|---|---|
| ≥ 0.75 | Emit intent token to cloud immediately via MQTT |
| 0.55 – 0.74 | Buffer locally; batch-upload every 60 seconds |
| < 0.55 | Discard; log as `inconclusive` (no token emitted) |

- **Cloud Inference Fallback:**
  - If on-device NPU fails (hardware fault flagged by watchdog) → Hub streams raw audio to cloud inference endpoint over HTTPS
  - Cloud path adds ~1.5s additional latency; user notified via device status indicator
  - Cloud inference endpoint uses identical model architecture (full-precision FP32 version)

#### 2.1.3 Video Streaming Constraints

- **Resolution:** 1920×1080 @ 30fps (default live view); 1280×720 @ 15fps (bandwidth-conserve mode)
- **Codec:** H.264 (Baseline profile for compatibility; Main profile when bandwidth confirmed stable)
- **Streaming Protocol:** RTSP → transcoded to WebRTC at cloud media relay for browser/app compatibility
- **Bitrate Adaptive Range:** 512 kbps – 4 Mbps (ABR based on measured uplink bandwidth)
- **Local Storage:** No continuous local video recording in v1.0 (descoped); on-demand 30s clip capture only
- **Night Vision:** IR LED array, auto-activated at ambient lux < 5; no user configuration required
- **Video Latency Target:** ≤ 800ms glass-to-glass (P90) for live view

#### 2.1.4 Local Processing vs. Cloud Inference Thresholds

| Processing Task | Execution Location | Rationale |
|---|---|---|
| Beamforming & noise gate | On-device DSP | Latency-critical; cannot tolerate network round-trip |
| MFCC / spectrogram feature extraction | On-device MCU | Privacy: raw audio never leaves device for normal inference |
| Intent classification (Zooglossia) | On-device NPU (primary) | < 200ms inference; preserves privacy; cloud only as fallback |
| Video encode (H.264) | On-device SoC hardware encoder | Offloads CPU; hardware encoder present in target SoC |
| Fusion logic (Tag + Hub signal correlation) | Cloud Fusion Engine | Requires cross-device data unavailable locally on Hub |
| Behavioral trend analytics | Cloud | Compute-intensive; not latency-sensitive |

---

### 2.2 Wiggly Tag — Functional Requirements

#### 2.2.1 Sensor Specifications

**MPU6050 — Inertial Measurement Unit**

| Parameter | Specification |
|---|---|
| Interface | I²C (fast mode, 400 kHz) |
| Accelerometer range | ±8g (configured for pet motion range) |
| Gyroscope range | ±500°/s |
| Accelerometer sensitivity | 4,096 LSB/g at ±8g |
| Internal DLPF cutoff | 44 Hz (reduces high-frequency vibration noise) |
| FIFO buffer (on-chip) | 512 bytes (prevents data loss during BLE transmission gaps) |

**MAX30102 — PPG Optical Sensor**

| Parameter | Specification |
|---|---|
| Interface | I²C (fast mode, 400 kHz) |
| LEDs | Red (660nm) + IR (880nm) |
| ADC resolution | 18-bit |
| LED pulse width | 411µs (maximum SNR, minimum motion artifact) |
| Sample averaging | 4 samples averaged per output (hardware register) |
| SpO₂ estimation | Ratio-of-ratios method; accuracy ±2% SpO₂ at ≥ 95% saturation |
| Heart rate extraction | Pan-Tompkins algorithm on IR channel; target accuracy ±5 BPM |

#### 2.2.2 Power Management Profiles

The Tag operates a three-state power management state machine to maximize battery life while preserving data fidelity during active behavioral events.

```
STATE MACHINE:

  ┌─────────────┐   motion detected (wake interrupt)   ┌─────────────┐
  │    SLEEP    │──────────────────────────────────────▶│ LOW-POWER   │
  │             │◀──────────────────────────────────────│             │
  └─────────────┘   no motion for 5 minutes             └──────┬──────┘
                                                               │
                                              sustained motion │
                                              > 30 seconds     │
                                                               ▼
                                                        ┌─────────────┐
                                                        │   ACTIVE    │
                                                        │             │
                                                        └──────┬──────┘
                                                               │
                                              no motion for    │
                                              90 seconds       │
                                                               ▼
                                                        [LOW-POWER]
```

| Parameter | Sleep Mode | Low-Power Mode | Active Mode |
|---|---|---|---|
| Accel polling rate | 1 Hz (wake-on-motion) | 10 Hz | 50 Hz |
| Gyro state | OFF | OFF | ON @ 50 Hz |
| PPG (MAX30102) state | OFF | ON @ 25 sps | ON @ 100 sps |
| BLE packet interval | 30s (keepalive only) | 5s | 1s |
| Estimated current draw | ~80 µA | ~3.2 mA | ~12 mA |
| Estimated battery life (280 mAh cell) | ~145 days | ~3.6 days | ~23 hours |
| Typical duty cycle contribution | 60% | 30% | 10% |
| **Weighted battery life estimate** | | | **~7–10 days mixed use** |

- **Wake Interrupt Configuration:** MPU6050 motion detection interrupt (INT pin) fires when resultant acceleration exceeds 0.15g for ≥ 20ms; wakes MCU from deep sleep without polling
- **BLE Connection Parameters (Active Mode):** Connection interval 7.5ms, slave latency 0, supervision timeout 4s

#### 2.2.3 Local Data Packet Buffering

- **On-chip IMU FIFO:** 512-byte FIFO on MPU6050 absorbs up to ~25 samples at 50Hz polling during BLE retransmission gaps
- **MCU-side packet queue:** Circular buffer of 64 telemetry packets in SRAM; each packet ~40 bytes; total ~2.5 KB overhead
- **BLE retransmit policy:** If Hub BLE connection drops, Tag buffers up to 5 minutes of telemetry in MCU flash (64 KB dedicated partition); delivered in burst on reconnection with original timestamps preserved
- **Packet integrity:** CRC-16 per packet; Hub validates checksum and rejects malformed packets (no silent discard — rejected count telemetered to cloud)
- **Timestamp authority:** Tag MCU clock synchronized to Hub via BLE characteristic at pairing and every 30 minutes thereafter; clock drift correction applied to buffered packets on delivery

#### 2.2.4 Activity Classification (On-Device)

- **Algorithm:** Threshold-based classifier on resultant accelerometer magnitude and gyroscope norm
  - `rest`: resultant_accel < 0.3g sustained over 5s window
  - `walk`: resultant_accel 0.3g – 0.9g, periodic variance within 1–3 Hz cadence band
  - `run`: resultant_accel > 0.9g, periodic variance within 3–6 Hz cadence band
  - `shake`: high gyroscope norm (> 200°/s) sustained > 200ms with irregular cadence
- **Output:** `activity_class` enum field appended to each BLE telemetry packet
- **Compute budget:** Classification executes in < 2ms on MCU; does not impact polling rate

---

### 2.3 Wiggly Feed — Functional Requirements

#### 2.3.1 Dispense Mechanism & Accuracy

- **Mechanism type:** Auger-screw positive displacement dispenser (gravity-assist hopper above auger)
- **Target dispense accuracy:** ±2g per portion at portions ≥ 10g; ±3g at portions < 10g
- **Portion granularity:** Minimum dispense unit: 5g; maximum single dispense: 150g; maximum per-meal aggregate (multi-dispense): 300g
- **Auger calibration table:** MCU stores a rotations-to-grams lookup table (calibrated per food type during setup). Table is keyed by food density class (light kibble / standard kibble / dense kibble) selected during onboarding
- **Calibration workflow:**
  1. User initiates calibration from mobile app
  2. Feed command issued: dispense 3 × 20g calibration portions
  3. Load cell measures actual dispensed mass for each portion
  4. MCU computes correction factor: `k = target_mass / mean(actual_mass_3_runs)`
  5. Correction factor `k` applied to all subsequent auger rotation calculations
  6. Calibration record (timestamp + k) stored in flash and synced to MongoDB
  7. Re-calibration triggered automatically if mean dispense error > ±5g over 7 days (detected by load cell vs. commanded comparison)

#### 2.3.2 Load Cell Integration & Verification

- **Sensor:** HX711 24-bit ADC connected to a single-point load cell (rated capacity: 2 kg)
- **Resolution:** ~0.1g at 24-bit resolution after averaging filter
- **Measurement timing:**
  - Pre-dispense baseline reading: taken 500ms before motor start
  - Post-dispense reading: taken 3 seconds after motor stop (allows kibble to settle)
  - `actualMass_g = post_reading − pre_reading`
- **Tare:** Automatic tare on power-on and on every 24-hour cycle. Remote tare command supported from cloud (used after bowl removal/replacement)
- **Dispense verification report:**
  ```json
  {
    "commandedMass_g": 45,
    "actualMass_g": 43.8,
    "errorMargin_g": -1.2,
    "withinTolerance": true,
    "dispensedAt": "2026-06-11T07:00:02Z",
    "trigger": "ai_hungry"
  }
  ```

#### 2.3.3 Jam Detection & Recovery

- **Detection method:** Encoder pulse count monitoring during motor run cycle
  - If encoder reports < 10% of expected pulses during a 500ms motor-on window → jam condition declared
  - Jam detection latency: ≤ 500ms from jam occurrence
- **Recovery sequence:**
  1. Motor halted immediately
  2. Motor reverses direction for 200ms (attempt to dislodge obstruction)
  3. Motor re-attempts forward drive for 500ms
  4. If jam persists after 1 retry: motor permanently halted; `JAM_FAULT` flag set in device state
  5. MQTT alert published: `devices/{feederId}/status/fault { faultCode: "JAM", timestamp, portionAttempted_g }`
  6. Mobile push notification dispatched with user instruction to manually clear
  7. All pending dispense commands for this feeder suspended until jam is manually cleared and acknowledged via app
  8. Jam event logged to MongoDB with full signal context (commandedMass, encoder counts, retry count)

#### 2.3.4 Offline Scheduling Fail-Safe

- **Offline detection:** Feed MCU considers itself offline if MQTT heartbeat ACK not received within 5 minutes
- **Fail-safe schedule storage:** Up to 7 days of future scheduled meals pre-loaded from cloud into MCU flash storage (updated on every successful cloud sync)
- **Schedule format in flash:**
  ```
  [ { "time_utc": "07:00", "portion_g": 45 },
    { "time_utc": "12:00", "portion_g": 30 },
    { "time_utc": "18:00", "portion_g": 45 } ]
  ```
- **Real-Time Clock:** Dedicated RTC module (±2 ppm accuracy) with battery-backed VBAT pin; maintains accurate time for ≥ 72 hours without main power
- **Offline behavior:** Scheduled meals execute exactly as pre-loaded; AI-triggered feeds and user remote overrides are NOT executed offline (require cloud connectivity by design)
- **Reconnection behavior:** Upon cloud reconnection, feeder publishes a reconciliation report of all offline dispenses (timestamp, portion, load-cell-confirmed actual mass) to allow cloud event log to be backfilled accurately
- **Fail-safe limitation disclosure (required in user documentation):** Smart triggers (bioacoustic-driven feeds) do not operate in offline mode; users should configure a base scheduled meal as backup

#### 2.3.5 Status LED Specification

| LED State | Pattern | Meaning |
|---|---|---|
| Solid white | On continuously | Cloud-connected, idle, ready |
| Pulsing white (slow, 2s cycle) | Breathing | Dispensing in progress |
| Pulsing blue (fast, 0.5s cycle) | Fast blink | Provisioning / BLE pairing mode |
| Solid amber | On continuously | Offline (fail-safe scheduler active) |
| Solid red | On continuously | Fault state (jam, load cell error, motor fault) |
| Off | No light | Power disconnected or boot failure |

---

## 3. Ecosystem Hardware-Software Integration Matrix (MoSCoW)

### 3.1 MUST HAVE — Launch Blockers (v1.0)

| ID | Feature | Devices Involved | Engineering Description | Acceptance Criteria |
|---|---|---|---|---|
| **INT-001** | Real-time bioacoustic classification in mobile UI | Hub → Cloud → Mobile | Intent token arrives at mobile UI via WebSocket within 4s of vocalization; UI renders intent class, confidence score, and timestamp | P99 end-to-end latency ≤ 4s from vocalization onset to UI render; confidence gauge displayed accurately; inconclusive state handled in UI |
| **INT-002** | Unified device provisioning over BLE/Wi-Fi | Hub, Tag, Feed → Mobile | All three devices provisioned through single in-app flow: Hub BLE→Wi-Fi, Tag BLE→Hub-relay, Feed BLE→Wi-Fi. Provisioning state machine fully implemented | All three devices provision within 3 minutes each on 2.4GHz WPA2 network; error states displayed clearly (wrong PSK, out-of-range, device already registered) |
| **INT-003** | Synchronized timeline UI combining Tag telemetry + Hub audio clips | Hub + Tag → Cloud → Mobile | Mobile UI renders unified chronological timeline: HR (BPM), activity class, and Zooglossia tokens plotted on shared time axis; audio clip available on tap | Tag telemetry and Hub tokens aligned within ±2s on shared timeline; chart renders events from last 24 hours; audio clip playback functional |
| **INT-004** | Automated feeding triggered by AI behavioral signal | Hub + Tag + Feed → Cloud | Fusion Engine correlates Hungry intent token + activity/HR context → dispatches FeedCommand → Feed executes → ACK logged | Feed dispenses within 30s of FeedCommand issuance; dispense record shows `trigger: "ai_hungry"`; load-cell confirmation logged |
| **INT-005** | Remote manual feed override | Mobile → Cloud → Feed | User initiates single-tap dispense from mobile app; specifies portion (5g–150g); command routed to Feed via MQTT | Feed dispenses within 10s of user tap (online); UI shows dispense confirmation with actual mass; command rejected (with error shown) if JAM_FAULT active |
| **INT-006** | Meal schedule management | Mobile → Cloud → Feed | User creates/edits/deletes meal schedules in app; schedules synced to Feed flash within 60s of change | Schedule changes reflected in Feed flash within 60s; up to 7 days pre-loaded; offline execution verified |
| **INT-007** | Pet profile + device binding | Mobile → Cloud | User creates pet profile (species, breed, weight, age) and binds Hub, Tag, and Feed devices to a single profile | All three devices visible in pet profile; all telemetry and tokens associated with correct petId; multi-pet household supported (separate profile per pet) |
| **INT-008** | Device health monitoring | Hub + Tag + Feed → Cloud → Mobile | MQTT heartbeat from each device every 60s; cloud marks device offline after 5-minute silence; mobile shows device status indicators | Offline detection within 5 minutes; push notification on device offline; battery level shown for Tag; Wi-Fi RSSI shown for Hub and Feed |

---

### 3.2 SHOULD HAVE — Post-MVP Sprint 1 (Weeks 6–12)

| ID | Feature | Devices Involved | Engineering Description | Key Dependency |
|---|---|---|---|---|
| **INT-009** | Predictive health alerts: elevated HR + distress token correlation | Hub + Tag → Cloud Fusion Engine → Mobile | Fusion Engine detects compound signal: Zooglossia distress/pain token AND Tag HR_bpm > pet_baseline + 20 BPM in ±30s window → HighPriority HealthAlert dispatched | Requires establishment of individual HR baseline per pet (minimum 7 days of Tag data to compute baseline). Alert delivery via FCM/APNs with required user acknowledgement |
| **INT-010** | Activity anomaly detection: prolonged inactivity | Tag → Cloud → Mobile | If activity_class == `rest` continuously for user-configured threshold (default: 4 hours during expected active period) → LowSeverity alert dispatched | Requires per-pet activity baseline profile (7-day minimum). Alert threshold configurable in app (1–8 hours) |
| **INT-011** | Feeding behavior correlation dashboard | Hub + Tag + Feed → Cloud → Mobile | Dashboard chart showing temporal alignment of Hungry audio tokens, food dispense events, and post-meal activity levels. Computed from historical event store | Requires ≥ 14 days of data per pet for meaningful chart. Powered by InfluxDB range queries |
| **INT-012** | Smart portion adjustment suggestion | Hub + Tag + Feed → Cloud → Mobile | Backend analyzes: trend of Hungry tokens per day, post-meal activity, and weight change (if available) → suggests portion size or meal frequency adjustment as a non-automated recommendation to user | Non-automated: surfaces as a suggestion card; no autonomous portion changes without explicit user approval |
| **INT-013** | Audio clip access from timeline | Hub → S3 → Mobile | User taps an audio token on the timeline → app requests clip from cloud → Hub encrypted WAV segment retrieved from S3 → decoded and played in-app | Requires Hub to have retained the corresponding segment in local buffer long enough for upload, OR clip already uploaded. Segments older than 90 minutes local retention window require prior upload |

---

### 3.3 COULD HAVE — Roadmap Evaluation (Months 6–18)

| ID | Feature | Devices Involved | Engineering Note | Blocking Factor |
|---|---|---|---|---|
| **INT-014** | Multi-pet household cross-device isolation | Hub + Tag (×N) | Hub must distinguish between multiple Tags in BLE range and correctly attribute audio tokens to the correct pet (requires audio source localization or proximity inference via RSSI). Complex signal disambiguation problem | Requires additional ML work for audio source separation; deferred until ≥ 20% of user base is multi-pet |
| **INT-015** | Zooglossia species expansion (cats) | Hub (model update) | Current v1.0 model optimized for canine vocalizations. Feline model requires separate training dataset and class taxonomy. OTA model delivery framework required | Requires proprietary feline vocalization training dataset and model validation |
| **INT-016** | OTA firmware update pipeline | Hub + Tag + Feed | Differential firmware update delivery via MQTT + cloud update service. Staged rollout with rollback capability | Engineering effort: ~6 weeks. Infrastructure dependency: firmware artifact store + rollout orchestrator |
| **INT-017** | Extended biometric baselines: skin temperature trend | Tag | Utilize on-board temperature sensor (if present in Tag hardware revision) to contribute to health baseline. Long-term trend analysis only (not real-time alert) | Hardware dependency: temperature sensor inclusion TBD for Tag v1.1 |

---

### 3.4 WON'T HAVE — Explicitly Descoped for v1.0 and Roadmap

| ID | Feature | Reason |
|---|---|---|
| **INT-EX-001** | Telemedicine routing to veterinary professionals | Outside core competency; introduces regulatory liability (state telehealth licensing); no clinical validation pipeline in place |
| **INT-EX-002** | Third-party e-commerce marketplace integration (affiliate links, product recommendations) | Scope boundary: WigglyWoosh is a hardware+data platform, not a commerce layer. Re-evaluation only after core ecosystem is validated |
| **INT-EX-003** | AI-generated diagnostic assessments or health diagnoses | Legally prohibited without veterinary licensing; system outputs are labeled strictly as behavioral observations, not clinical assessments |
| **INT-EX-004** | Always-on continuous audio monitoring (passive mic) | Unacceptable privacy exposure; regulatory risk; battery constraint on Hub; contradicts data minimization principle |
| **INT-EX-005** | Cloud-side video analysis or CV-based pet identification | Compute cost and privacy risk disproportionate to v1.0 scope; no CV model trained or validated |

---

## 4. Edge Compliance, Safety & Raw Metric Handling

### 4.1 Raw Biometric Stream Handling (Wiggly Tag)

#### 4.1.1 Data Classification

| Data Field | Classification | Justification |
|---|---|---|
| Raw PPG waveform (IR/Red ADC samples) | Sensitive biometric | Can reveal resting HR, SpO₂ trend, and by inference, stress state. Treat as sensitive. |
| Computed HR (BPM) | Derived health metric | Less sensitive than raw waveform but still health-adjacent |
| Raw accelerometer (XYZ) | Motion data | Lower sensitivity; not uniquely identifying in isolation |
| Activity class (enum) | Behavioral label | Lowest sensitivity; processed abstraction |
| Device ID + Pet ID | Identity-linked | All above fields become personal data when linked; binding must be protected |

#### 4.1.2 Data Minimization Strategy

- **Raw PPG waveform:** Never transmitted to cloud. HR (BPM) and SpO₂ extracted on-device (Tag MCU). Only the derived scalar values leave the device.
- **Raw IMU samples:** Not transmitted individually. Activity classification performed on-device. Raw XYZ packets are transmitted only at the sensor polling granularity necessary for timeline reconstruction (1s packets in active mode), not at 50Hz raw sample rate.
- **Transmission rule:** No raw ADC output from any sensor is transmitted beyond the Tag. All cloud-transmitted telemetry consists of processed, human-interpretable values.
- **Retention policy:**
  - Tag telemetry in InfluxDB: retained for 12 months; downsampled to 5-minute resolution after 30 days for storage efficiency
  - Raw HR/SpO₂ time-series: accessible to user for 12 months; purged on account deletion within 30 days

#### 4.1.3 Sensor Data Integrity

- **Artifact rejection:** PPG samples where motion artifact is high (concurrent accelerometer magnitude > 0.5g during PPG sampling) are flagged as `low_confidence` and excluded from HR computation
- **Invalid reading guard:** If HR algorithm returns values outside physiological bounds for species (dogs: 40–220 BPM; cats: 120–240 BPM), reading is discarded and `hr_bpm: null` is transmitted rather than an erroneous value
- **Null propagation:** Cloud and mobile UI must handle `null` biometric fields gracefully (no imputation; display "No signal" indicator)

---

### 4.2 Audio Data Minimization (Wiggly Hub / Zooglossia)

#### 4.2.1 Core Principle: Inference Without Persistent Transmission

The Zooglossia pipeline is designed so that raw audio **never reaches the cloud** under normal operating conditions. Only the derived intent token (a structured JSON object) is transmitted. This is a foundational privacy constraint, not a performance optimization.

#### 4.2.2 Audio Capture Policy

| Policy | Specification |
|---|---|
| Capture trigger | Explicit: SNR gate ≥ 18 dB AND pet vocalization frequency signature detected (not ambient sound) |
| Continuous recording | Not implemented. No audio captured outside of triggered event windows. |
| Maximum captured segment | 15 seconds per event (5s pre-roll + up to 10s active window) |
| Local retention limit | 90 minutes of captured segments in encrypted local FIFO; auto-pruned |
| Cloud upload default | OFF. Segments uploaded only on explicit user request ("Review clip") |
| User consent for cloud upload | Required at first use; consent state stored per user account |
| Third-party audio transmission | Prohibited. Audio segments do not leave WigglyWoosh-controlled infrastructure at any time. |

#### 4.2.3 Audio Segment Encryption

- **At-rest (Hub local storage):** AES-128-CBC, device-unique key stored in MCU secure element (hardware-backed, not extractable via software)
- **In-transit (Hub → S3 on user request):** TLS 1.3 channel encryption; payload additionally encrypted with server-side AES-256 key managed by AWS KMS
- **At-rest (S3):** AWS SSE-S3 with AES-256; additionally, WigglyWoosh application-layer AES-256 (envelope encryption via KMS)
- **Access control:** S3 objects accessible only via short-lived (15-minute expiry) pre-signed URLs generated by the authenticated backend; no direct S3 public access

---

### 4.3 Mechanical Safety Fail-Safes (Wiggly Feed)

#### 4.3.1 Dispense Safety Limits

| Limit | Value | Enforcement Layer |
|---|---|---|
| Minimum portion | 5g | Cloud validates before command dispatch; MCU validates before actuation |
| Maximum single dispense | 150g | Same dual validation |
| Maximum per-meal aggregate (multi-step dispenses) | 300g | Cloud enforces meal-level cap; MCU tracks running total per meal window |
| Maximum daily total | 800g (configurable by user, default) | Cloud enforces; escalation alert if daily target approached |
| Portion command authority | Cloud-originated or offline schedule only | MCU does not accept arbitrary local dispense commands; all commands validated against registered session token |

**Dual-layer validation rationale:** Cloud validation prevents erroneous commands from reaching the device. MCU validation provides a hardware-level backstop in case of cloud logic regression or MQTT message tampering.

#### 4.3.2 Motor & Electrical Safety

- **Stall current protection:** Motor driver IC includes overcurrent shutdown at 150% of rated motor current; triggers hardware interrupt → MCU halts drive signal within < 1ms
- **Thermal runaway protection:** NTC thermistor on motor driver PCB; if temperature > 85°C, motor disabled until temperature < 60°C; thermal fault logged and alerted
- **Watchdog timer:** Hardware watchdog resets MCU if main loop does not check in within 8 seconds; prevents MCU lockup from leaving motor in indeterminate state
- **Power-on state:** Motor defaults to OFF on boot; must receive an explicit validated dispense command before actuation

#### 4.3.3 Jam Detection (Operational Safety)

- See [Section 2.3.3](#233-jam-detection--recovery) for full jam detection and recovery sequence
- Jam recovery attempts are limited to 1 automatic retry; human intervention required thereafter
- No autonomous jam-clear attempts beyond the single reverse-direction retry to prevent food dispersal or mechanical damage

#### 4.3.4 Food Hopper Empty Detection

- **Method:** Load cell trend analysis. If pre-dispense baseline mass decreases by < 1g across 3 consecutive dispense cycles → `LOW_FOOD` warning
- If pre-dispense baseline mass delta is effectively 0g across 3 cycles → `EMPTY_HOPPER` alert; further dispense commands suspended with user notification
- User must acknowledge refill via app to re-enable dispensing (prevents repeated motor cycling against empty hopper)

---

### 4.4 Network & Infrastructure Security

#### 4.4.1 Device Identity & Mutual Authentication

- Each device (Hub, Tag, Feed) ships with a unique X.509 device certificate pre-provisioned in the hardware secure element
- MQTT connection requires mutual TLS: device presents its certificate; broker validates against WigglyWoosh root CA; broker's certificate validated by device
- Device certificates are non-extractable from secure element via software interfaces; compromise requires physical hardware access
- Certificate revocation: OCSP stapling supported; revocation list pushed via MQTT retained message on broker startup

#### 4.4.2 Command Integrity

- All cloud-to-device commands (FeedCommand, tare, calibrate, OTA trigger) carry an HMAC-SHA256 signature computed using a per-device symmetric key stored in secure element
- Device validates HMAC before executing any command; invalid HMAC → command discarded + tamper event logged to MQTT
- Commands carry monotonic sequence number; device rejects replayed commands (sequence number ≤ last accepted)

#### 4.4.3 Backend Security (Cloud)

- All API endpoints require JWT bearer token (15-minute expiry + refresh token rotation)
- Device MQTT topics namespaced by device ID: `devices/{deviceId}/...`; topic ACL enforced on broker so each device can only publish/subscribe to its own namespace
- MQTT broker (EMQX) runs in private VPC subnet; no public MQTT port; accessible only via internal load balancer
- Dependency scanning: Snyk + GitHub Dependabot on all Node.js and Python service repositories

---

## 5. Appendix

### 5.1 Zooglossia Intent Classification Taxonomy (v1.0 — Canine)

| Class ID | Intent Class | Vocalization Type | Example Acoustic Signature |
|---|---|---|---|
| 0 | `Hungry` | Whine, soft bark | Low-frequency whine, 200–800 Hz, periodic |
| 1 | `Playful` | Bark, yip | Mid-frequency, short duration, high energy |
| 2 | `Alert` | Bark (sustained) | High amplitude, regular repetition, 400–2000 Hz |
| 3 | `Anxious` | Whine, pant-vocalization | Continuous low whine, elevated fundamental frequency |
| 4 | `Distress` | Yelp, whimper | High-frequency, high amplitude transients > 1000 Hz |
| 5 | `Pain` | Yelp, sustained cry | Irregular high-frequency bursts; spectrally broadband |
| 6 | `Territorial` | Deep bark | Low fundamental frequency (150–400 Hz), sustained |
| 7 | `Greeting` | Bark, whine | Short burst + whine sequence within 2s window |
| 8 | `Bored` | Extended whine, howl | Long-duration sustained vocalization, harmonic structure |
| 9 | `Content` | Soft vocalization | Low amplitude, low frequency, minimal temporal variation |
| 10 | `Requesting` | Bark + whine combo | Bark + whine alternation pattern within 3s window |
| 11 | `Inconclusive` | — | Confidence < 0.55 across all classes |

---

### 5.2 Non-Functional Requirements Summary

| Category | Requirement | Target |
|---|---|---|
| Bioacoustic inference latency (on-device, P99) | Time from vocalization offset to token emission | ≤ 250 ms |
| End-to-end token delivery latency (P99) | Vocalization offset to mobile UI render | ≤ 4,000 ms |
| API gateway response time (P95) | All REST endpoints | ≤ 200 ms |
| Feed command execution latency (P99) | FeedCommand issue to motor start | ≤ 30 s (online) |
| Platform availability | Monthly uptime (cloud backend) | ≥ 99.5% |
| Tag BLE connection stability | Packet delivery ratio to Hub | ≥ 98% in 10m range |
| Audio inference accuracy (Precision@1) | Canine intent classification | ≥ 85% on held-out test set |
| Dispense accuracy | Load-cell-verified portion error | ≤ ±2g for portions ≥ 10g |
| Jam detection latency | Jam event to motor halt | ≤ 500 ms |
| Offline schedule reliability | Meal execution accuracy without cloud | 100% (RTC-backed, all scheduled meals execute) |
| Tag battery life | Mixed-use daily operation | ≥ 7 days |

---

### 5.3 Open Engineering Questions

| # | Question | Owner | Priority |
|---|---|---|---|
| OQ-01 | Target SoC/NPU for Hub (determines on-device model footprint ceiling and inference runtime) | Hardware Lead | Critical |
| OQ-02 | BLE relay architecture: does Hub act as a GATT proxy or does it receive raw BLE packets and re-packetize for MQTT? | Firmware Lead | Critical |
| OQ-03 | Multi-pet household: audio source attribution strategy when ≥ 2 pets vocalize simultaneously in Hub range | ML Lead | High |
| OQ-04 | MAX30102 motion artifact rejection: validate Pan-Tompkins accuracy against pet anatomy (sensor placed on collar, not wrist) | Hardware + ML | High |
| OQ-05 | HX711 load cell: what is the thermal drift behavior at rated capacity? Is temperature compensation required? | Hardware Lead | Medium |
| OQ-06 | OTA firmware delivery: target framework (MCUboot + MCUMGR over MQTT, or custom)? | Firmware Lead | Medium |
| OQ-07 | Proprietary GATT profile specification: finalize UUID allocation and characteristic schema for Tag↔Hub link | Firmware Lead | Critical |

---

### 5.4 Glossary

| Term | Definition |
|---|---|
| Zooglossia | WigglyWoosh's proprietary bioacoustic AI inference module, hosted on the Wiggly Hub. Produces intent tokens from pet vocalizations. |
| Intent Token | Structured JSON payload produced by Zooglossia: `{ petId, intentClass, confidence, timestamp_utc, audioSegmentId, snrScore }` |
| Fusion Engine | Cloud-side service that correlates Hub intent tokens with Tag telemetry in a time window to produce compound behavioral assessments and trigger FeedCommands or HealthAlerts |
| MFCC | Mel-Frequency Cepstral Coefficients — primary feature representation for audio in the Zooglossia pipeline |
| PPG | Photoplethysmography — optical HR/SpO₂ sensing method used by MAX30102 in the Wiggly Tag |
| GATT | Generic Attribute Profile — BLE protocol layer defining how Tag telemetry data is structured and exposed to the Hub |
| FeedCommand | Structured actuation message issued by cloud to Wiggly Feed: `{ petId, portion_g, trigger, commandId }` |
| Dead Reckoning (RTC) | Wiggly Feed's use of its real-time clock to execute pre-loaded meal schedules during cloud connectivity loss |
| SNR Gate | Hardware/firmware threshold that discards audio frames with signal-to-noise ratio < 18 dB before inference |
| Platt Scaling | Post-hoc probability calibration applied to Zooglossia model logits to produce calibrated confidence scores |
| Tare | Load-cell zeroing operation that establishes the empty-bowl baseline mass reference |

---

*Document Status: DRAFT — Pending review by Hardware Lead, Firmware Lead, ML Lead, and Backend Lead*
*Next Review Checkpoint: 2026-06-25*
*Distribution: Internal Engineering & Product — Do Not Distribute*
