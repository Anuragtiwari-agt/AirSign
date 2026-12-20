# AirSign 2.0 — Intelligent Risk Engine Design

**Document ID:** AS2-RSK-001  
**Version:** 2.0.0-draft

---

## 1. Design Philosophy

AirSign 2.0's Risk Engine avoids brittle binary `if/else` triggers. It fuses **heterogeneous, noisy webcam signals** into a smooth, explainable **`risk_score ∈ [0, 100]`** with:
- **Confidence weighting** (a `0.58` borderline face box contributes less risk than a `0.95` crisp detection).
- **Temporal accumulation** (leaky integrator — brief glances fade harmlessly, sustained threats climb rapidly).
- **Epistemic honesty** (signals describe *potential visual exposure*, never *proven screen reading*).
- **Zero false inflation on degraded frames** (`UNCERTAIN`, `DARK_OR_COVERED`, `OVEREXPOSED` route to `DEGRADED_SECURITY` instead of hallucinating threats).

---

## 2. Normalized Signal Contributions

Each active signal `k` produces `(strength ∈ [0, 1], confidence ∈ [0, 1])`:

| Signal `k` | Source | Strength Calculation | Default Weight `w_k` |
| --- | --- | --- | --- |
| `additional_face` | `FaceTracker` | `0.45` during confirm frames, `1.0` once confirmed; scaled up slightly (`+0.15` cap `1.0`) if additional face stays `> 2 s` | `85` |
| `primary_missing` | `FaceTracker` | `0.0` tracked; linear `0.30 → 1.0` across `absence_grace_s + primary_missing_persist_s` | `72` |
| `gaze_away` | `GazeAnalyzer` | `0.0` looking at screen; linear `0.25 → 1.0` across `away_timeout_s` | `55` |
| `eye_closure` | `GazeAnalyzer` | `0.0` open/blink; ramps `0.0 → 0.5` only if closed `> 1.5 s` (sleep/distraction hint) | `30` |
| `camera_obstruction` | `FrameQuality` | `0.0` OK; `0.4` if `DARK_OR_COVERED` sustained `> 2 s` and `treat_obstructed_as_risk=True` (else `DEGRADED_SECURITY` only) | `45` |
| `idle_timeout` | `IdleDetector` | `0.0` active; `1.0` when `idle_s >= idle_limit_s` | `75` |
| `gesture_override` | `GestureAnalyzer` | `1.0` instant bypass on confirmed `OPEN_PALM` / `CLOSED_FIST` (per user mapping) | `100` (bypass) |

### Confidence-Weighted Raw Risk Formula

$$R_{\text{raw}}(t) = \min\!\left(100,\; m_{\text{policy}} \cdot \sum_{k} w_k \cdot s_k(t) \cdot c_k(t)\right)$$

Where:
- `s_k(t) ∈ [0, 1]`: persisted signal strength.
- `c_k(t) ∈ [0.5, 1.0]`: clamped detection confidence weight (`0.5 + 0.5 * raw_conf` so valid detections above threshold still contribute meaningfully).
- `m_policy`: mode/App Guard multiplier (`0.0` excluded, `0.6` Meeting advisory, `1.0` Work, `1.25` Strict app, `1.4` Maximum Privacy).

### Temporal Accumulation & Asymmetric Smoothing (Leaky Integrator)

$$R(t) = \text{clamp}_{[0, 100]}\!\Big(R(t - \Delta t) + \alpha(\Delta t, \tau) \cdot \big(R_{\text{raw}}(t) - R(t - \Delta t)\big)\Big)$$

where $\alpha(\Delta t, \tau) = 1 - e^{-\Delta t / \tau}$, with fast attack ($\tau_{\text{attack}} = 0.25\text{ s}$) and slower calm decay ($\tau_{\text{release}} = 1.10\text{ s}$).

---

## 3. Threat Classification Tiers

| Tier | Default Score Band | FSM State | Default Action (`Work` Mode) |
| --- | --- | --- | --- |
| `NONE` | `0 – 19` | `MONITORING` | None |
| `ADVISORY` | `20 – 34` | `MONITORING` | Subtle HUD/Radar amber highlight |
| `ELEVATED` | `35 – 64` | `SUSPICIOUS` | Click-through soft dim (`45%`) or notification |
| `HIGH` | `65 – 84` | `PROTECTION_ACTIVE` | Fullscreen privacy overlay (`Frosted Navy`) |
| `CRITICAL` | `85 – 100` | `PROTECTION_ACTIVE` | Opaque shield + optional explicit opt-in OS lock countdown |

---

## 4. Sensitivity Presets & Mode Parameters

| Mode / Level | `suspicious_thr` | `protect_thr` | `recover_thr` | `absence_grace_s` | `away_timeout_s` | `min_hold_s` | `recovery_hold_s` | `m_policy` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Work (Balanced)** | `35` | `65` | `20` | `1.5 s` | `3.0 s` | `1.5 s` | `1.5 s` | `1.00` |
| **Meeting** | `55` | `90` | `30` | `4.0 s` | `6.0 s` | `1.0 s` | `1.0 s` | `0.60` |
| **Strict** | `28` | `50` | `15` | `0.8 s` | `2.0 s` | `2.5 s` | `2.0 s` | `1.25` |
| **Presentation** | `60` | `95` | `30` | `6.0 s` | `8.0 s` | `1.0 s` | `1.0 s` | `0.50` |
| **Maximum Privacy** | `20` | `40` | `10` | `0.5 s` | `1.2 s` | `3.0 s` | `3.0 s` | `1.40` |

---

## 5. False-Positive Reduction Stack (6 Layers)
1. **Confidence Gating:** Rejects low-score BlazeFace/HandLandmarker boxes (`< min_confidence`).
2. **Spatial Size Gate:** Filters tiny distant posters/TVs (`< 18%` of primary face area or `< 6%` frame height).
3. **Persistence Debounce:** Requires `N` consecutive ticks (`confirm=3` extra face, `0.45 s` palm dwell, `1.5–3.0 s` gaze away).
4. **Adaptive EMA + Hysteresis:** `5°` return hysteresis eliminates boundary flicker on head turns.
5. **Blink Grace:** `0.45 s` EAR grace prevents normal blinking from triggering eye-closure or gaze-away.
6. **Anti-Loop Guard:** Caps rapid automated triggers (`8 / 15 s` → `5 s` cooldown) while preserving manual emergency controls.

---

## 6. Explainability Contract
Every `ProtectionDecision` includes a structured `contributors: tuple[RiskContribution, ...]` breakdown (signal name, raw confidence, weighted points, duration active) so **Privacy Radar**, **Overview**, and **Activity Center** always explain *exactly why* the risk score moved.
