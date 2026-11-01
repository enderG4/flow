from typing import Callable

import numpy as np

from flow.engine.graph import MonitorInfo
from flow.platform.base import crop_monitor
from flow.regions.model import Region


def make_gst_frame_supplier(node_id: int, fd: int) -> Callable[[], np.ndarray]:
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    Gst.init(None)
    desc = (
        f"pipewiresrc path={node_id} fd={fd} ! videoconvert ! "
        "video/x-raw,format=BGRx ! appsink name=sink max-buffers=1 drop=True sync=false"
    )
    pipeline = Gst.parse_launch(desc)
    sink = pipeline.get_by_name("sink")
    pipeline.set_state(Gst.State.PLAYING)

    def supplier() -> np.ndarray:
        sample = sink.try_pull_sample(2 * Gst.SECOND)
        if sample is None:
            raise RuntimeError("no frame from pipewire")
        buf = sample.get_buffer()
        caps = sample.get_caps().get_structure(0)
        w = caps.get_value("width")
        h = caps.get_value("height")
        ok, mapinfo = buf.map(Gst.MapFlags.READ)
        if not ok:
            raise RuntimeError("could not map gst buffer")
        arr = np.frombuffer(mapinfo.data, dtype=np.uint8).reshape(h, w, 4)[:, :, :3].copy()
        buf.unmap(mapinfo)
        return arr

    supplier._pipeline = pipeline  # keep pipeline alive with the closure
    return supplier


class PortalCapture:
    def __init__(
        self,
        frame_supplier: Callable[[], np.ndarray],
        monitor: MonitorInfo,
        rebuild: Callable[[], None] | None = None,
    ) -> None:
        self.frame_supplier = frame_supplier
        self._monitor = monitor
        self.rebuild = rebuild

    def monitor(self) -> MonitorInfo:
        return self._monitor

    def grab(self, region: Region) -> np.ndarray:
        try:
            frame = self.frame_supplier()
        except Exception:
            if self.rebuild is None:
                raise
            self.rebuild()
            frame = self.frame_supplier()
        return crop_monitor(frame, region)

    def close(self) -> None:
        pipeline = getattr(self.frame_supplier, "_pipeline", None)
        if pipeline is not None:
            pipeline.set_state(4)  # Gst.State.NULL, without importing Gst here
