# AirSign 2.0 — Detection Accuracy & Limitations Report

**Date:** 2026-12-20

## 1. Scope & Epistemic Honesty

AirSign 2.0 uses consumer RGB webcams and local CPU MediaPipe Tasks models:
- **`blaze_face_short_range.tflite`** (229 KB) — face bounding boxes & 6 keypoints
- **`face_landmarker.task`** (3.76 MB) — 478 facial landmarks + transformation matrix for pose/EAR/iris
- **`hand_landmarker.task`** (7.82 MB) — 21 3D hand landmarks per hand

**Verified via automated synthetic & fixture tests:**
- Multi-face tracking stability with persistent ephemeral IDs (`test_v2_tracking_and_observer.py`).
- EAR blink hysteresis and sustained closure differentiation (`test_v2_attention_and_blink.py`).
- All 5 geometric gesture classifiers (`OPEN_PALM`, `TWO_FINGERS`, `THUMBS_UP`, `CLOSED_FIST`, `HAND_WAVE`) with dwell & cooldown (`test_v2_gestures_5.py`).
- Live webcam smoke verification (`HP Wide Vision HD Camera`, `640×480`): valid face/environment/attention pipeline output with `ENV: quality=OK score=0.991`.

## 2. Important Measurement Boundaries

- **No pixel-level screen fixation accuracy claimed:** Gaze labels represent coarse head orientation + secondary iris offset relative to the user's calibrated baseline.
- **No proof of shoulder-surfing claimed:** `ObserverAssessment` estimates coarse head yaw relative to the camera/primary user; a standard RGB camera cannot prove another person can read screen text.
- **No real-world multi-subject precision/recall dataset yet:** Formal labeled benchmark evaluation across diverse lighting, skin tones, glasses, hats, seating distances, and camera angles has **not** yet been executed and is tracked in `RELEASE_READINESS.md`.
