from __future__ import annotations

from typing import Optional


class Smoother:
    """Exponential moving average with a dead band.

    Raw landmarks jitter by a few pixels every frame. Without this the volume would
    flicker between neighbouring values even with a perfectly still hand.
    """

    def __init__(self, alpha: float = 0.35, deadband: float = 2.0) -> None:
        self.alpha = alpha
        self.deadband = deadband
        self._ema: Optional[float] = None
        self.value: Optional[float] = None

    def update(self, x: float) -> float:
        self._ema = x if self._ema is None else self.alpha * x + (1 - self.alpha) * self._ema
        if self.value is None or abs(self._ema - self.value) >= self.deadband:
            self.value = self._ema
        return self.value

    def reset(self) -> None:
        self._ema = None
        self.value = None


class HoldTrigger:
    """Fires once when a condition has been true for ``hold`` seconds.

    It won't fire again until the condition goes false, so holding a fist toggles
    mute once instead of flipping it every frame.
    """

    def __init__(self, hold: float = 0.6) -> None:
        self.hold = hold
        self._since: Optional[float] = None
        self._fired = False

    def update(self, active: bool, now: float) -> bool:
        if not active:
            self._since = None
            self._fired = False
            return False
        if self._since is None:
            self._since = now
        if not self._fired and now - self._since >= self.hold:
            self._fired = True
            return True
        return False

    def progress(self, now: float) -> float:
        """0..1 while the condition is held, for drawing a progress ring."""
        if self._since is None or self._fired:
            return 0.0
        return min(1.0, (now - self._since) / self.hold)
