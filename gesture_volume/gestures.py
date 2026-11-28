"""Turning 21 hand landmarks into gestures.

Everything here works on plain (x, y) points so it can be tested without a camera.
Landmark numbering follows MediaPipe:
https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Sequence, Tuple

Point = Tuple[float, float]

WRIST = 0
THUMB_IP, THUMB_TIP = 3, 4
INDEX_MCP, INDEX_PIP, INDEX_TIP = 5, 6, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP = 9, 10, 12
RING_PIP, RING_TIP = 14, 16
PINKY_MCP, PINKY_PIP, PINKY_TIP = 17, 18, 20

# (tip, pip) for index, middle, ring, pinky
_FINGERS = ((INDEX_TIP, INDEX_PIP), (MIDDLE_TIP, MIDDLE_PIP), (RING_TIP, RING_PIP), (PINKY_TIP, PINKY_PIP))


class Gesture(Enum):
    NONE = "none"
    PINCH = "pinch"  # thumb + index out, other fingers folded: controls volume
    FIST = "fist"  # hold to toggle mute
    OPEN_PALM = "open palm"  # hand visible but not controlling anything


def dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hand_size(pts: Sequence[Point]) -> float:
    """Wrist to middle-finger knuckle. Used to make distances independent of how far
    the hand is from the camera."""
    return max(dist(pts[WRIST], pts[MIDDLE_MCP]), 1e-6)


def fingers_up(pts: Sequence[Point]) -> Tuple[bool, bool, bool, bool, bool]:
    """Which fingers are extended: (thumb, index, middle, ring, pinky).

    A finger counts as extended when its tip is further from the wrist than its middle
    joint. Comparing distances (rather than "tip.y < pip.y") keeps it working when the
    hand is tilted.
    """
    wrist = pts[WRIST]
    others = [dist(pts[tip], wrist) > dist(pts[pip], wrist) for tip, pip in _FINGERS]
    # The thumb folds sideways across the palm, so measure from the pinky knuckle instead.
    thumb = dist(pts[THUMB_TIP], pts[PINKY_MCP]) > dist(pts[THUMB_IP], pts[PINKY_MCP])
    return (thumb, others[0], others[1], others[2], others[3])


def pinch_ratio(pts: Sequence[Point]) -> float:
    """Thumb tip to index tip, relative to hand size."""
    return dist(pts[THUMB_TIP], pts[INDEX_TIP]) / hand_size(pts)


def classify(pts: Sequence[Point], curled_index: float = 0.35) -> Gesture:
    thumb, index, middle, ring, pinky = fingers_up(pts)
    if all((thumb, index, middle, ring, pinky)):
        return Gesture.OPEN_PALM
    if middle or ring or pinky:
        return Gesture.NONE
    if index:
        return Gesture.PINCH
    # Index looks folded. That happens in a fist, but also when thumb and index touch
    # (volume 0), because the index bends to meet the thumb. In a fist the index tip is
    # tucked right next to its knuckle; in a pinch it is still well away from it.
    if dist(pts[INDEX_TIP], pts[INDEX_MCP]) / hand_size(pts) > curled_index:
        return Gesture.PINCH
    return Gesture.FIST


def ratio_to_volume(ratio: float, min_ratio: float = 0.25, max_ratio: float = 1.1) -> float:
    """Map a pinch ratio linearly onto 0..100."""
    t = (ratio - min_ratio) / (max_ratio - min_ratio)
    return max(0.0, min(100.0, t * 100.0))
