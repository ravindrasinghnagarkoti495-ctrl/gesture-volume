from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

from .detector import HAND_CONNECTIONS, HandDetector
from .gestures import INDEX_TIP, THUMB_TIP, Gesture, classify, hand_size, pinch_ratio, ratio_to_volume
from .smoothing import HoldTrigger, Smoother
from .volume import FakeVolume, VolumeWorker, system_volume

# BGR
GREEN = (120, 200, 120)
DARK = (30, 40, 30)
WHITE = (240, 240, 240)
RED = (80, 80, 230)
GREY = (150, 150, 150)

GESTURE_HINT = {
    Gesture.PINCH: "pinch to set volume",
    Gesture.FIST: "hold fist to mute / unmute",
    Gesture.OPEN_PALM: "paused",
    Gesture.NONE: "",
}


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Control your system volume with hand gestures.")
    p.add_argument("--camera", type=int, default=0, help="camera index (default 0)")
    p.add_argument("--dry-run", action="store_true", help="don't touch the real system volume")
    p.add_argument("--min-ratio", type=float, default=0.25, help="pinch ratio that means 0%%")
    p.add_argument("--max-ratio", type=float, default=1.1, help="pinch ratio that means 100%%")
    p.add_argument("--no-mirror", action="store_true", help="don't flip the camera image")
    p.add_argument("--model", type=Path, default=None, help="path to hand_landmarker.task")
    return p.parse_args(argv)


def draw_hand(frame: np.ndarray, pts: List[Tuple[int, int]], active: bool) -> None:
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], WHITE, 2, cv2.LINE_AA)
    for x, y in pts:
        cv2.circle(frame, (x, y), 4, GREEN, -1, cv2.LINE_AA)
    if active:
        thumb, index = pts[THUMB_TIP], pts[INDEX_TIP]
        mid = ((thumb[0] + index[0]) // 2, (thumb[1] + index[1]) // 2)
        cv2.line(frame, thumb, index, GREEN, 3, cv2.LINE_AA)
        for c in (thumb, index):
            cv2.circle(frame, c, 10, GREEN, -1, cv2.LINE_AA)
        cv2.circle(frame, mid, 6, WHITE, -1, cv2.LINE_AA)


def draw_volume_bar(frame: np.ndarray, level: int, muted: bool) -> None:
    h = frame.shape[0]
    x, top, bottom, width = 30, int(h * 0.2), int(h * 0.8), 28
    cv2.rectangle(frame, (x, top), (x + width, bottom), DARK, -1)
    fill = bottom - int((bottom - top) * level / 100)
    cv2.rectangle(frame, (x, fill), (x + width, bottom), GREY if muted else GREEN, -1)
    cv2.rectangle(frame, (x, top), (x + width, bottom), WHITE, 1)
    label = "MUTE" if muted else f"{level}%"
    cv2.putText(frame, label, (x - 6, bottom + 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, WHITE, 2, cv2.LINE_AA)


def draw_status(frame: np.ndarray, gesture: Optional[Gesture], fps: float, hold: float) -> None:
    w = frame.shape[1]
    text = "no hand" if gesture is None else gesture.value
    cv2.putText(frame, text, (90, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.0, WHITE, 2, cv2.LINE_AA)
    hint = "" if gesture is None else GESTURE_HINT[gesture]
    cv2.putText(frame, hint, (90, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.55, GREY, 1, cv2.LINE_AA)
    cv2.putText(frame, f"{fps:4.0f} fps", (w - 120, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, GREY, 1, cv2.LINE_AA)
    if hold > 0:
        center = (w - 60, 100)
        cv2.circle(frame, center, 22, DARK, 4, cv2.LINE_AA)
        cv2.ellipse(frame, center, (22, 22), -90, 0, 360 * hold, RED, 4, cv2.LINE_AA)
    bottom = frame.shape[0] - 20
    cv2.putText(frame, "q to quit", (w - 120, bottom), cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREY, 1, cv2.LINE_AA)


def run(args: argparse.Namespace) -> None:
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise SystemExit(
            f"couldn't open camera {args.camera}. On macOS, give your terminal camera access in "
            "System Settings > Privacy & Security > Camera."
        )

    detector = HandDetector(args.model)
    volume = VolumeWorker(FakeVolume() if args.dry_run else system_volume())
    smoother = Smoother()
    mute_hold = HoldTrigger(0.6)
    started = time.monotonic()
    last_frame = started
    fps = 0.0
    failed_reads = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                # macOS cameras often return empty frames for a moment after starting up.
                failed_reads += 1
                if failed_reads > 100:
                    print("camera stopped sending frames")
                    break
                time.sleep(0.03)
                continue
            failed_reads = 0
            if not args.no_mirror:
                frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]
            now = time.monotonic()
            timestamp_ms = int((now - started) * 1000)

            landmarks = detector.detect(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), timestamp_ms)
            gesture: Optional[Gesture] = None
            if landmarks is None:
                smoother.reset()
                mute_hold.update(False, now)
            else:
                # Work in pixels so the frame's aspect ratio doesn't skew distances.
                pts = [(int(x * w), int(y * h)) for x, y in landmarks]
                gesture = classify(pts)
                if mute_hold.update(gesture is Gesture.FIST, now):
                    volume.toggle_mute()
                if gesture is Gesture.PINCH and hand_size(pts) > 0:
                    target = ratio_to_volume(pinch_ratio(pts), args.min_ratio, args.max_ratio)
                    volume.set_level(round(smoother.update(target)))
                else:
                    smoother.reset()
                draw_hand(frame, pts, gesture is Gesture.PINCH)

            fps = 0.9 * fps + 0.1 / max(now - last_frame, 1e-6)
            last_frame = now
            draw_volume_bar(frame, volume.level, volume.muted)
            draw_status(frame, gesture, fps, mute_hold.progress(now))

            cv2.imshow("gesture volume", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
    finally:
        volume.stop()
        detector.close()
        cap.release()
        cv2.destroyAllWindows()


def main(argv: Optional[List[str]] = None) -> None:
    run(parse_args(argv))
