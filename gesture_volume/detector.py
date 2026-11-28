"""Thin wrapper around MediaPipe's HandLandmarker."""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple

import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
DEFAULT_MODEL = Path.home() / ".cache" / "gesture-volume" / "hand_landmarker.task"

HAND_CONNECTIONS = [(c.start, c.end) for c in vision.HandLandmarksConnections.HAND_CONNECTIONS]


def ensure_model(path: Path = DEFAULT_MODEL) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading hand model (~8 MB) to {path}")
        urllib.request.urlretrieve(MODEL_URL, path)
    return path


class HandDetector:
    def __init__(self, model_path: Optional[Path] = None, min_confidence: float = 0.6) -> None:
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model(model_path or DEFAULT_MODEL))),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=min_confidence,
            min_hand_presence_confidence=min_confidence,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)

    def detect(self, rgb_frame, timestamp_ms: int) -> Optional[List[Tuple[float, float]]]:
        """Return 21 normalised (x, y) points for the first hand, or None."""
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = self._landmarker.detect_for_video(image, timestamp_ms)
        if not result.hand_landmarks:
            return None
        return [(lm.x, lm.y) for lm in result.hand_landmarks[0]]

    def close(self) -> None:
        self._landmarker.close()
