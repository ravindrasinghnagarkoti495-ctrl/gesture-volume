import pytest

from gesture_volume.gestures import (
    INDEX_TIP,
    THUMB_TIP,
    Gesture,
    classify,
    fingers_up,
    pinch_ratio,
    ratio_to_volume,
)


def make_hand(thumb=True, index=True, middle=True, ring=True, pinky=True, tilt=0.0):
    """A rough upright right hand in pixel-ish coordinates (y grows downwards).

    ``tilt`` shears the hand sideways to check nothing depends on it being perfectly upright.
    """
    pts = [(0.0, 0.0)] * 21
    pts[0] = (50, 90)  # wrist
    # thumb: cmc, mcp, ip, tip
    if thumb:
        pts[1:5] = [(40, 80), (35, 72), (30, 66), (26, 60)]
    else:
        pts[1:5] = [(40, 80), (38, 72), (40, 68), (47, 65)]
    for base, x, up in ((5, 44, index), (9, 50, middle), (13, 56, ring), (17, 62, pinky)):
        if up:
            ys = (60, 50, 45, 40)
        else:
            ys = (60, 55, 60, 62)
        pts[base : base + 4] = [(x, y) for y in ys]
    return [(x + tilt * (90 - y), y) for x, y in pts]


@pytest.mark.parametrize("tilt", [0.0, 0.3, -0.3])
def test_open_palm(tilt):
    hand = make_hand(tilt=tilt)
    assert fingers_up(hand) == (True, True, True, True, True)
    assert classify(hand) is Gesture.OPEN_PALM


@pytest.mark.parametrize("tilt", [0.0, 0.3, -0.3])
def test_fist(tilt):
    hand = make_hand(thumb=False, index=False, middle=False, ring=False, pinky=False, tilt=tilt)
    assert fingers_up(hand) == (False, False, False, False, False)
    assert classify(hand) is Gesture.FIST


def test_pinch_open():
    hand = make_hand(middle=False, ring=False, pinky=False)
    assert classify(hand) is Gesture.PINCH
    assert pinch_ratio(hand) > 0.5


def test_closed_pinch_with_bent_index_is_still_pinch():
    hand = make_hand(middle=False, ring=False, pinky=False)
    # index bends over to meet the thumb: tip ends up closer to the wrist than the middle joint
    hand[6:9] = [(40, 48), (36, 46), (36, 50)]
    hand[THUMB_TIP] = hand[INDEX_TIP]
    assert fingers_up(hand)[1] is False
    assert classify(hand) is Gesture.PINCH
    assert pinch_ratio(hand) == pytest.approx(0)


def test_other_shapes_are_ignored():
    peace = make_hand(thumb=False, ring=False, pinky=False)
    assert classify(peace) is Gesture.NONE


def test_pinch_ratio_ignores_distance_from_camera():
    near = make_hand(middle=False, ring=False, pinky=False)
    far = [(x * 0.5, y * 0.5) for x, y in near]
    assert pinch_ratio(near) == pytest.approx(pinch_ratio(far))


@pytest.mark.parametrize(
    "ratio, expected",
    [(0.0, 0), (0.25, 0), (0.675, 50), (1.1, 100), (3.0, 100)],
)
def test_ratio_to_volume(ratio, expected):
    assert ratio_to_volume(ratio, 0.25, 1.1) == pytest.approx(expected)
