# gesture-volume

[![CI](https://github.com/ravindrasinghnagarkoti495-ctrl/gesture-volume/actions/workflows/ci.yml/badge.svg)](https://github.com/ravindrasinghnagarkoti495-ctrl/gesture-volume/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-0097A7?logo=google&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)

Control your laptop's volume with your hand. No keyboard, no mouse, just the webcam.

Pinch your thumb and index finger together to bring the volume down, spread them apart to
bring it up, and hold a fist to mute. It runs on macOS, Windows and Linux.

<p align="center">
  <img src="docs/demo.gif" alt="Pinching to change the volume and holding a fist to mute" width="560">
</p>

I wanted to try MediaPipe on something I'd actually use, and changing the volume while
watching something from the bed seemed like a good excuse.

## What you need

- Python 3.9 or newer
- a webcam (the built-in one is fine)
- Linux only: `pactl`, which comes with PulseAudio / PipeWire on most distros

## Setup

```bash
git clone https://github.com/ravindrasinghnagarkoti495-ctrl/gesture-volume.git
cd gesture-volume
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate the venv with `.venv\Scripts\activate` instead. `requirements.txt`
installs `pycaw` there automatically, which is what's used to talk to the Windows mixer.

## Running it

```bash
python -m gesture_volume
```

The first time:

1. It downloads MediaPipe's hand model (~8 MB) to `~/.cache/gesture-volume/`. This only
   happens once.
2. **macOS** will ask whether Terminal can use the camera. Click **Allow**. If you missed the
   popup, go to System Settings → Privacy & Security → Camera, turn Terminal on, then
   restart Terminal and run it again.

A window called **gesture volume** opens with your camera feed. If you don't see it, look for
the Python icon in the Dock. Sometimes the window opens behind the terminal.

Want to try it without touching your real volume first? Use `--dry-run`. Everything works the
same, only the on-screen bar moves.

```bash
python -m gesture_volume --dry-run
```

## Using it

Keep your hand about an arm's length from the camera, palm facing it.

| Gesture | What happens |
|---|---|
| 🤏 thumb + index out, other three fingers folded | volume follows the gap between thumb and index. Close = 0%, wide open = 100% |
| ✊ fist, held for about half a second | mute. Do it again to unmute |
| 🖐 open palm | nothing. Handy for moving your hand away without the volume jumping |
| anything else | ignored |

A typical round: show an open palm, fold three fingers so only thumb and index are out, set
the volume you want, then open your palm again before you take your hand away.

### What's on screen

- **green bar on the left:** current volume, with the % below it. It turns grey and says
  `MUTE` when muted.
- **top left:** the gesture it currently sees (`pinch`, `fist`, `open palm`, `none`, or
  `no hand`) and a hint for what that gesture does.
- **lines and dots on your hand:** the 21 points MediaPipe tracks. In pinch mode a thicker
  green line joins your thumb and index tip.
- **red ring on the right:** shows up while you hold a fist and fills as you hold it. Mute
  toggles when it's full.
- **top right:** frames per second.

### Stopping it

Click on the video window and press **`q`** or **`Esc`**. `Ctrl+C` in the terminal works too.
The camera is released and the window closes. The volume stays wherever you left it.

## Options

| Flag | Default | What it does |
|---|---|---|
| `--dry-run` | off | don't change the real system volume |
| `--camera N` | `0` | which camera to use, if you have more than one |
| `--min-ratio X` | `0.25` | pinch size that counts as 0% |
| `--max-ratio X` | `1.1` | pinch size that counts as 100% |
| `--no-mirror` | off | don't flip the image (by default it's mirrored like a selfie cam) |
| `--model PATH` | auto | use a hand model file you already have |

The pinch size is measured relative to your hand, so it's the same whether your hand is close
to the camera or far away. If you can't reach 100% even with your fingers wide open, lower
`--max-ratio`. If it never gets to 0%, raise `--min-ratio`:

```bash
python -m gesture_volume --min-ratio 0.3 --max-ratio 0.9
```

## Troubleshooting

**`couldn't open camera 0`.** The terminal doesn't have camera permission (see Running it), or
another app like Zoom or Meet is using the camera. Close that app and try again.

**Window opens but it doesn't detect my hand.** Lighting matters most. Avoid having a bright
window behind you. Also keep your whole hand in the frame, wrist included.

**Volume jumps around.** Make sure only thumb and index are out. If the middle finger is half
open, it flips between `pinch` and `none`.

**Linux: volume doesn't change.** Check that `pactl info` works in your terminal.

## How it works

```
webcam → MediaPipe (21 points) → which gesture? → smoothing → volume thread → OS
                                        ↓
                                OpenCV overlay
```

MediaPipe gives 21 (x, y) points for the hand in every frame. Everything after that is in
[`gestures.py`](gesture_volume/gestures.py). It's plain Python with no camera involved, so
it's easy to unit test.

Some details worth explaining:

- **Distance from the camera.** The pixel gap between thumb and index changes a lot when you
  move your hand closer or further away. So I divide it by the size of the hand (wrist to
  middle knuckle). The same pinch then gives the same volume at any distance.
- **Which fingers are up.** The common check is "fingertip is above the middle joint", but
  that breaks once the hand tilts. Instead I check whether the tip is further from the wrist
  than the middle joint is, which works at any angle. The thumb folds sideways, so it's
  measured from the pinky knuckle instead.
- **Fist vs. pinch at 0%.** When thumb and index touch, the index bends and looks folded, just
  like in a fist. The difference: in a fist the index tip is tucked right next to its own
  knuckle, in a pinch it's still far from it.
- **Jitter.** The points shake a little every frame, so the volume goes through a moving
  average with a 2% dead band. Without it the volume keeps flickering between two values
  even when your hand is still.
- **Lag.** On macOS the volume is changed through `osascript`, which takes around 50ms. Doing
  that inside the video loop would make the camera stutter, so it runs on a background thread
  that only applies the latest value.
- **Mute.** A fist only toggles mute after being held for a bit, and only once per hold.
  Otherwise passing through a fist shape for one frame would mute you by accident.

## Project layout

```
gesture_volume/
  __main__.py    entry point (python -m gesture_volume)
  app.py         camera loop, overlay, keyboard handling
  detector.py    MediaPipe HandLandmarker wrapper, downloads the model
  gestures.py    points → gesture, pinch → volume
  smoothing.py   moving average, hold-to-trigger
  volume.py      macOS / Windows / Linux volume + background worker
tests/           gesture, smoothing and volume tests (no camera needed)
```

## Tests

```bash
pip install pytest
pytest
```

## Ideas for later

- [ ] brightness control with the other hand
- [ ] swipe left / right for previous / next track
- [ ] a quick calibration at startup instead of a fixed pinch range
- [ ] menu bar / tray app so it can run in the background
