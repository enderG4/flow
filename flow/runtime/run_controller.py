from PySide6.QtCore import QEventLoop, QObject, QThread, QTimer, Qt, Signal

from flow.blocks.base import BlockEnv
from flow.engine.graph import Flow
from flow.engine.registry import BlockRegistry
from flow.engine.scheduler import Scheduler


class _Worker(QThread):
    active = Signal(str)
    step = Signal(str, str, str)
    logline = Signal(str)
    done = Signal(object)

    def __init__(self, scheduler: Scheduler) -> None:
        super().__init__()
        self.scheduler = scheduler

    def run(self) -> None:
        self.done.emit(self.scheduler.run())


class RunController(QObject):
    active = Signal(str)
    step = Signal(str, str, str)
    log = Signal(str)
    finished = Signal(object)
    error = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self._worker: _Worker | None = None
        self.env: BlockEnv | None = None

    def is_running(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def start(
        self,
        flow: Flow,
        registry: BlockRegistry,
        env: BlockEnv,
        *,
        dry_run: bool = False,
        max_steps: int = 10_000,
    ) -> None:
        if self.is_running():
            raise RuntimeError("a run is already in progress")
        env.dry_run = dry_run
        self.env = env
        scheduler = Scheduler(flow, registry, env, max_steps=max_steps, on_event=self._on_event)
        worker = _Worker(scheduler)
        worker.active.connect(self.active)
        worker.step.connect(self.step)
        worker.logline.connect(self.log)
        worker.done.connect(self.finished, Qt.DirectConnection)
        self._worker = worker
        worker.start()

    def stop(self) -> None:
        if self.env is not None:
            self.env.stop_flag.set()

    def wait(self, timeout_ms: int) -> bool:
        worker = self._worker
        if worker is None:
            return True
        if not worker.isRunning() and not worker.isFinished():
            return True
        loop = QEventLoop()
        self.finished.connect(lambda _result: loop.quit())
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        timer.start(timeout_ms)
        if worker.isRunning():
            loop.exec()
        worker.wait(50)
        return not worker.isRunning()

    def _on_event(self, event: str, data: dict) -> None:
        if event == "active":
            self._worker.active.emit(str(data.get("node_id", "")))
        elif event == "step":
            self._worker.step.emit(data.get("node_id", ""), str(data.get("port", "")), data.get("text", ""))
        elif event == "error":
            node_id = str(data.get("node_id", ""))
            message = str(data.get("message", ""))
            self._worker.logline.emit(f"error at {node_id}: {message}")
            self.error.emit(node_id, message)
