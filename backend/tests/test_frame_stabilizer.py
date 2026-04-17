from app.frame_stabilizer import FrameStabilizer


def test_frame_stabilizer_requires_two_matching_frames():
    stabilizer = FrameStabilizer(required_frames=2)
    first = stabilizer.observe("abc", valid=True)
    second = stabilizer.observe("abc", valid=True)
    assert first.committed is False
    assert second.committed is True


def test_frame_stabilizer_resets_on_invalid_frame():
    stabilizer = FrameStabilizer(required_frames=2)
    stabilizer.observe("abc", valid=True)
    invalid = stabilizer.observe(None, valid=False)
    next_frame = stabilizer.observe("abc", valid=True)
    assert invalid.committed is False
    assert next_frame.count == 1
