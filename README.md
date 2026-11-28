# gesture-volume

[![CI](https://github.com/ravindrasinghnagarkoti495-ctrl/gesture-volume/actions/workflows/ci.yml/badge.svg)](https://github.com/ravindrasinghnagarkoti495-ctrl/gesture-volume/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-0097A7?logo=google&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)

Control your laptop's volume with your hand, using a webcam, MediaPipe and OpenCV.

Pinch your thumb and index finger together to turn it down and spread them apart to turn it
up. Hold a fist to mute. Works on macOS, Windows and Linux.

## Gestures

| Gesture | What it does |
|---|---|
| 🤏 thumb + index out, other fingers folded | volume follows the gap between thumb and index |
| ✊ fist, held for ~0.6s | mute / unmute |
| 🖐 open palm | nothing. Use it to "let go" without the volume jumping |

## Running it

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m gesture_volume
```

The first run downloads MediaPipe's hand model (~8 MB) into `~/.cache/gesture-volume/`.
Press `q` or `Esc` to quit.

On macOS your terminal needs camera access: System Settings → Privacy & Security → Camera.

Options:

```bash
python -m gesture_volume --dry-run          # don't change the real volume, just show it
python -m gesture_volume --camera 1         # use a different webcam
python -m gesture_volume --min-ratio 0.2 --max-ratio 1.0   # tune the pinch range
```

## How it works

MediaPipe gives 21 landmarks per hand for every frame. Everything after that is in
[`gestures.py`](gesture_volume/gestures.py) and is plain Python, so it's unit tested
without a camera.

A few details that matter:

- **Distance from the camera.** The raw pixel distance between thumb and index changes a
  lot when you move your hand closer or further away. So I divide it by the hand's size
  (wrist to middle knuckle). Now the same pinch gives the same volume at any distance.
- **Which fingers are up.** The usual trick is "tip is above the middle joint", but that
  breaks as soon as the hand tilts. I check whether the tip is further from the wrist than
  the middle joint is, which doesn't care about rotation. The thumb is measured from the
  pinky knuckle instead, since it folds sideways.
- **Fist vs. pinch at 0%.** When thumb and index touch, the index bends and looks folded,
  just like in a fist. The difference is that in a fist the index tip is tucked next to its
  own knuckle, while in a pinch it's still far from it.
- **Jitter.** Landmarks shake a little every frame, so the volume goes through a moving
  average with a 2% dead band. Without it the volume flickers between two values even
  when your hand is still.
- **Lag.** Changing the volume on macOS means running `osascript`, which takes ~50ms. Doing
  that inside the video loop would make the camera stutter, so volume changes happen on a background
  thread that only applies the latest value.

```
webcam → MediaPipe (21 landmarks) → gesture → smoothing → volume thread → OS
                                       ↓
                                 OpenCV overlay
```

## Project layout

```
gesture_volume/
  app.py         camera loop + on-screen overlay
  detector.py    MediaPipe HandLandmarker wrapper
  gestures.py    landmarks → gesture, pinch → volume
  smoothing.py   moving average, hold-to-trigger
  volume.py      macOS / Windows / Linux volume + background worker
tests/
```

## Tests

```bash
pip install pytest
pytest
```

## Ideas for later

- [ ] brightness control with the other hand
- [ ] swipe left / right for previous / next track
- [ ] calibration step at startup instead of fixed pinch range
- [ ] menu bar / tray app so it runs in the background
