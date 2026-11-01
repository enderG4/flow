import time

from flow.regions.model import Region


def grab_with_retry(capture, region: Region, attempts: int = 3, backoff: float = 0.05):
    last: Exception | None = None
    for i in range(attempts):
        try:
            return capture.grab(region)
        except Exception as exc:  # noqa: BLE001 - retried, then re-raised
            last = exc
            if i < attempts - 1:
                time.sleep(backoff)
    if last is None:
        raise RuntimeError("grab failed without an exception")
    raise last
