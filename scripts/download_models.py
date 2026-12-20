"""One-time developer script to download & SHA-256 checksum official MediaPipe .task models.

Models are saved locally under assets/models/ along with checksums.json so AirSign
runs 100% offline with integrity verification thereafter.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent.parent / "assets" / "models"

OFFICIAL_MODELS: dict[str, str] = {
    "blaze_face_short_range.tflite": (
        "https://storage.googleapis.com/mediapipe-models/face_detector/"
        "blaze_face_short_range/float16/latest/blaze_face_short_range.tflite"
    ),
    "face_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
        "face_landmarker/float16/latest/face_landmarker.task"
    ),
    "hand_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
        "hand_landmarker/float16/latest/hand_landmarker.task"
    ),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    checksums: dict[str, dict[str, object]] = {}

    for filename, url in OFFICIAL_MODELS.items():
        dest = MODELS_DIR / filename
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"[SKIP] {filename} already exists ({dest.stat().st_size:,} bytes)")
        else:
            print(f"[DOWNLOAD] {filename} ...")
            tmp = dest.with_suffix(".task.tmp")
            try:
                urllib.request.urlretrieve(url, tmp)
                tmp.replace(dest)
                print(f"[OK] Saved {filename} ({dest.stat().st_size:,} bytes)")
            except Exception as exc:
                if tmp.exists():
                    tmp.unlink()
                print(f"[ERROR] Failed to download {filename}: {exc}", file=sys.stderr)
                return 1

        digest = sha256_file(dest)
        checksums[filename] = {
            "sha256": digest,
            "size_bytes": dest.stat().st_size,
            "source_url": url,
        }
        print(f"       sha256={digest[:16]}...")

    manifest_path = MODELS_DIR / "checksums.json"
    manifest_path.write_text(json.dumps(checksums, indent=2), encoding="utf-8")
    print(f"[DONE] Wrote manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
