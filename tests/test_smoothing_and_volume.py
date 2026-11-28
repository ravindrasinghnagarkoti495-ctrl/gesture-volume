import time

from gesture_volume.smoothing import HoldTrigger, Smoother
from gesture_volume.volume import FakeVolume, VolumeWorker


def test_smoother_ignores_small_jitter():
    s = Smoother(alpha=0.5, deadband=2.0)
    assert s.update(50) == 50
    for noisy in (51, 49, 50.5, 49.5):
        assert s.update(noisy) == 50


def test_smoother_follows_real_movement():
    s = Smoother(alpha=0.5, deadband=2.0)
    s.update(0)
    for _ in range(20):
        value = s.update(100)
    assert value > 95


def test_hold_trigger_fires_once_per_hold():
    t = HoldTrigger(hold=0.5)
    assert not t.update(True, 0.0)
    assert not t.update(True, 0.3)
    assert t.update(True, 0.6)
    assert not t.update(True, 2.0)  # still held, doesn't fire again
    assert not t.update(False, 2.1)
    assert not t.update(True, 2.2)
    assert t.update(True, 2.8)


def test_hold_trigger_resets_if_released_early():
    t = HoldTrigger(hold=0.5)
    t.update(True, 0.0)
    t.update(False, 0.4)
    assert not t.update(True, 0.6)


def wait_for(cond, timeout=1.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_volume_worker_applies_latest_level():
    backend = FakeVolume(level=30)
    worker = VolumeWorker(backend)
    for level in range(31, 80):
        worker.set_level(level)
    assert wait_for(lambda: backend.level == 79)
    worker.stop()


def test_volume_worker_clamps_and_toggles_mute():
    backend = FakeVolume(level=50)
    worker = VolumeWorker(backend)
    worker.set_level(150)
    worker.toggle_mute()
    assert wait_for(lambda: backend.level == 100 and backend.muted)
    worker.toggle_mute()
    assert wait_for(lambda: not backend.muted)
    worker.stop()
