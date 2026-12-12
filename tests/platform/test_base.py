import numpy as np

from flow.engine.graph import MonitorInfo
from flow.platform.base import crop_monitor
from flow.platform.fake import FakeCapture, RecordingInput
from flow.regions.model import Region


def test_crop_monitor():
    frame = np.zeros((100, 200, 3), dtype=np.uint8)
    frame[10:30, 20:50] = 255
    out = crop_monitor(frame, Region("r", "n", 20, 10, 30, 20))
    assert out.shape == (20, 30, 3) and out.mean() == 255


def test_fakes_record():
    cap = FakeCapture(np.zeros((10, 10, 3), dtype=np.uint8), MonitorInfo("m", 0, 0, 10, 10))
    assert cap.grab(Region("r", "n", 0, 0, 5, 5)).shape == (5, 5, 3)
    inp = RecordingInput()
    inp.click(3, 4, "left")
    assert inp.events == [("click", 3, 4, "left")]


def test_recording_input_records_key_hold():
    inp = RecordingInput()
    inp.key_down("w")
    inp.key_up("w")
    assert inp.events == [("key_down", 0, 0, "w"), ("key_up", 0, 0, "w")]
