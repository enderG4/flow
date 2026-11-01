import numpy as np
import pytest

from flow.engine.graph import MonitorInfo
from flow.platform.fake import FakeCapture
from flow.platform.retry import grab_with_retry
from flow.regions.model import Region


class Flaky:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.calls = 0
        self.frame = np.zeros((4, 4, 3), dtype=np.uint8)

    def grab(self, region):
        self.calls += 1
        if self.failures > 0:
            self.failures -= 1
            raise RuntimeError("no frame")
        return self.frame


def test_retries_then_succeeds():
    flaky = Flaky(failures=2)
    frame = grab_with_retry(flaky, Region("r", "n", 0, 0, 4, 4), attempts=3, backoff=0.0)
    assert frame.shape == (4, 4, 3) and flaky.calls == 3


def test_raises_after_attempts():
    flaky = Flaky(failures=5)
    with pytest.raises(RuntimeError):
        grab_with_retry(flaky, Region("r", "n", 0, 0, 4, 4), attempts=3, backoff=0.0)
    assert flaky.calls == 3
