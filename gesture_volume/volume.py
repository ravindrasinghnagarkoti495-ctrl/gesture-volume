"""System volume on macOS, Windows and Linux.

Setting the volume can be slow (``osascript`` takes ~50ms), so ``VolumeWorker`` does it
on a background thread and only ever applies the latest requested value. The video
loop never waits on it.
"""

from __future__ import annotations

import platform
import re
import subprocess
import threading
from typing import Optional


class VolumeBackend:
    def get(self) -> int:
        raise NotImplementedError

    def set(self, level: int) -> None:
        raise NotImplementedError

    def is_muted(self) -> bool:
        raise NotImplementedError

    def set_muted(self, muted: bool) -> None:
        raise NotImplementedError


class MacVolume(VolumeBackend):
    @staticmethod
    def _osa(script: str) -> str:
        return subprocess.run(["osascript", "-e", script], capture_output=True, text=True, check=True).stdout

    def get(self) -> int:
        return int(self._osa("output volume of (get volume settings)").strip())

    def set(self, level: int) -> None:
        self._osa(f"set volume output volume {int(level)}")

    def is_muted(self) -> bool:
        return self._osa("output muted of (get volume settings)").strip() == "true"

    def set_muted(self, muted: bool) -> None:
        self._osa(f"set volume output muted {'true' if muted else 'false'}")


class LinuxVolume(VolumeBackend):
    """PulseAudio / PipeWire through ``pactl``."""

    SINK = "@DEFAULT_SINK@"

    @staticmethod
    def _pactl(*args: str) -> str:
        return subprocess.run(["pactl", *args], capture_output=True, text=True, check=True).stdout

    def get(self) -> int:
        match = re.search(r"(\d+)%", self._pactl("get-sink-volume", self.SINK))
        return int(match.group(1)) if match else 0

    def set(self, level: int) -> None:
        self._pactl("set-sink-volume", self.SINK, f"{int(level)}%")

    def is_muted(self) -> bool:
        return "yes" in self._pactl("get-sink-mute", self.SINK)

    def set_muted(self, muted: bool) -> None:
        self._pactl("set-sink-mute", self.SINK, "1" if muted else "0")


class WindowsVolume(VolumeBackend):
    """Uses pycaw (``pip install pycaw``)."""

    def __init__(self) -> None:
        from pycaw.pycaw import AudioUtilities

        speakers = AudioUtilities.GetSpeakers()
        endpoint = getattr(speakers, "EndpointVolume", None)
        if endpoint is None:  # older pycaw releases
            from ctypes import POINTER, cast

            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import IAudioEndpointVolume

            iface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            endpoint = cast(iface, POINTER(IAudioEndpointVolume))
        self._ep = endpoint

    def get(self) -> int:
        return round(self._ep.GetMasterVolumeLevelScalar() * 100)

    def set(self, level: int) -> None:
        self._ep.SetMasterVolumeLevelScalar(level / 100, None)

    def is_muted(self) -> bool:
        return bool(self._ep.GetMute())

    def set_muted(self, muted: bool) -> None:
        self._ep.SetMute(int(muted), None)


class FakeVolume(VolumeBackend):
    """Keeps the volume in memory. Used for --dry-run and tests."""

    def __init__(self, level: int = 50) -> None:
        self.level = level
        self.muted = False

    def get(self) -> int:
        return self.level

    def set(self, level: int) -> None:
        self.level = int(level)

    def is_muted(self) -> bool:
        return self.muted

    def set_muted(self, muted: bool) -> None:
        self.muted = muted


def system_volume() -> VolumeBackend:
    name = platform.system()
    if name == "Darwin":
        return MacVolume()
    if name == "Windows":
        return WindowsVolume()
    if name == "Linux":
        return LinuxVolume()
    raise RuntimeError(f"volume control isn't supported on {name}; use --dry-run")


class VolumeWorker:
    """Applies volume changes on a background thread, dropping stale requests."""

    def __init__(self, backend: VolumeBackend) -> None:
        self.backend = backend
        self.level = backend.get()
        self.muted = backend.is_muted()
        self._pending_level: Optional[int] = None
        self._pending_mute: Optional[bool] = None
        self._cond = threading.Condition()
        self._stopped = False
        self._thread = threading.Thread(target=self._run, name="volume", daemon=True)
        self._thread.start()

    def set_level(self, level: int) -> None:
        level = max(0, min(100, int(level)))
        if level == self.level:
            return
        self.level = level
        with self._cond:
            self._pending_level = level
            self._cond.notify()

    def toggle_mute(self) -> None:
        self.muted = not self.muted
        with self._cond:
            self._pending_mute = self.muted
            self._cond.notify()

    def stop(self) -> None:
        with self._cond:
            self._stopped = True
            self._cond.notify()
        self._thread.join(timeout=2)

    def _run(self) -> None:
        while True:
            with self._cond:
                while self._pending_level is None and self._pending_mute is None and not self._stopped:
                    self._cond.wait()
                level, mute = self._pending_level, self._pending_mute
                self._pending_level = self._pending_mute = None
                if self._stopped and level is None and mute is None:
                    return
            try:
                if mute is not None:
                    self.backend.set_muted(mute)
                if level is not None:
                    self.backend.set(level)
            except Exception as exc:  # keep the camera running even if one call fails
                print(f"volume: {exc}")
