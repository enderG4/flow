# Visual Flow Automation for Roblox — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a PySide6 desktop app where a user wires blocks on a canvas, OCRs named screen regions, branches on a user-written Python `decide(ctx)` function, and clicks in a focused Roblox window on KDE Wayland.

**Architecture:** A platform-blind core (`engine`, `blocks`, `vision`, `regions`, `persistence`) sits on two interfaces (`CaptureBackend`, `InputBackend`) in `platform/`. Only the Wayland backends are implemented (XDG portal ScreenCast + `uinput`); X11/Windows are stubs. The UI is Qt: palette, `QGraphicsScene` canvas, inspector, monitor panel, log. A worker thread runs the scheduler and reports via Qt signals.

**Tech Stack:** Python 3.14, PySide6, numpy, Pillow, pytesseract/tesseract 5.5.4, PyGObject + GStreamer (`pipewiresrc`, `appsink`), `evdev`, `dbus-python` (fallback `jeepney`), pytest.

**Spec:** `docs/superpowers/specs/2026-11-01-roblox-flow-automation-design.md`

## Global Constraints

- Platform: KDE Plasma 6.8.2 / Wayland only for v1. X11 and Windows backends must exist as stubs that raise `NotImplementedError`.
- Single monitor. All region and click coordinates are **monitor-relative physical pixels**. `MonitorInfo.x/y` is the monitor's global origin.
- `Region` IDs and node IDs are stable strings. Wires reference `(node_id, port_name)`.
- A block's `run()` returns an output port name, or `None` meaning "stop successfully".
- Exactly one `start` node per flow. Cycles are legal. One flow, one active block.
- Every runnable block exposes an implicit `error` port. A raised exception routes to it if wired; otherwise the run stops with status `"error"`.
- Safety limits: `max_steps=10_000`, optional `time_limit_s`, and a `threading.Event` stop flag checked every step and every Wait poll.
- Dry-run suppresses all `InputBackend` calls.
- No image/template matching, no background/unfocused operation, no global hotkey beyond the `evdev` `F12` watch.
- Automation may violate game rules; README and UI must state this is the user's responsibility.
- TDD: write the failing test, see it fail, implement, see it pass, commit. Run `pytest -q` before each commit.

## Review Focus

These are input/failure classes the spec implies but no feature task's happy-path test covers; each gets the named test in its owning task.

1. **OCR returns empty or garbage** — `Wait` must reach its `timeout` port instead of spinning or crashing; `Read Text` must deliver `""`. Test: `tests/blocks/test_wait.py::test_empty_ocr_returns_timeout`.
2. **Stop pressed during a long `Wait`** — must return `"stopped"` within roughly one poll interval, not after the full timeout. Test: `tests/blocks/test_wait.py::test_stop_interrupts_wait`.
3. **`Decide` returns an undeclared or unwired port** — must produce a clear error result, never a `KeyError` crash. Test: `tests/engine/test_scheduler.py::test_unknown_port_is_error`.
4. **Dry-run enabled** — zero input events must be emitted. Test: `tests/blocks/test_click.py::test_dry_run_emits_no_input`.
5. **Flow authored on a different monitor size** — load must still succeed and return a warning. Test: `tests/persistence/test_flow_io.py::test_monitor_size_mismatch_warns`.

---

### Task 1: Project skeleton, venv, git, pytest

**Files:**
- Create: `.gitignore`, `pyproject.toml`, `requirements.txt`, `flow/__init__.py`, `tests/__init__.py`, `tests/test_package.py`

**Interfaces:**
- Produces: importable package `flow`, `pytest` configured with `testpaths = ["tests"]`.

- [ ] **Step 1: Initialize the repo and environment**

```bash
cd /home/enica/Desktop/roblox-script
git init
printf '.venv/\n__pycache__/\n.superpowers/\n*.pyc\nflows/*.json\n' > .gitignore
python3 -m venv --system-site-packages .venv
.venv/bin/pip install pytest
mkdir -p flow tests flows docs/superpowers/plans
```

- [ ] **Step 2: Write `pyproject.toml` and `requirements.txt`**

`pyproject.toml`:

```toml
[project]
name = "flow"
version = "0.1.0"
requires-python = ">=3.12"

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"
```

`requirements.txt`:

```
pytest
numpy
Pillow
pytesseract
PySide6
evdev
dbus-python
```

- [ ] **Step 3: Write the failing import test**

`tests/test_package.py`:

```python
import flow


def test_package_imports():
    assert flow.__version__ == "0.1.0"
```

- [ ] **Step 4: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_package.py -v`
Expected: FAIL — `AttributeError` / no `__version__`.

- [ ] **Step 5: Add `flow/__init__.py`**

```python
__version__ = "0.1.0"
```

- [ ] **Step 6: Run tests, then commit**

Run: `.venv/bin/pytest -q` → 1 passed.
```bash
git add .gitignore pyproject.toml requirements.txt flow/__init__.py tests/__init__.py tests/test_package.py
git commit -m "chore: project skeleton with pytest"
```

---

### Task 2: Region model

**Files:**
- Create: `flow/regions/__init__.py`, `flow/regions/model.py`
- Test: `tests/regions/test_model.py`

**Interfaces:**
- Produces: `Region(id: str, name: str, x: int, y: int, w: int, h: int)` frozen dataclass; `Region.to_dict() -> dict`; `Region.from_dict(d: dict) -> Region`; properties `right`, `bottom`.

- [ ] **Step 1: Write the failing test**

```python
from flow.regions.model import Region


def test_round_trip_and_bounds():
    r = Region("r1", "trade", 10, 20, 100, 50)
    assert Region.from_dict(r.to_dict()) == r
    assert (r.right, r.bottom) == (110, 70)
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/regions/test_model.py -v` → FAIL (module missing).

- [ ] **Step 3: Implement**

`@dataclass(frozen=True)` with fields in the order above; `to_dict()` returns those six keys; `from_dict()` reads them (no defaults); `right`/`bottom` are computed properties.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/regions/test_model.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/regions tests/regions
git commit -m "feat: region model with dict round-trip"
```

---

### Task 3: Execution context and error types

**Files:**
- Create: `flow/engine/__init__.py`, `flow/engine/context.py`, `flow/engine/errors.py`
- Test: `tests/engine/test_context.py`

**Interfaces:**
- Produces:
  - `ExecutionContext(text: str = "", region: Region | None = None, timestamp: float = 0.0, step: int = 0, vars: dict[str, Any] = {}, matches: list[str] = [])`
  - `class RunStopped(Exception)`
  - `class BlockError(Exception)`
  - `class ConfigError(Exception)`

- [ ] **Step 1: Write the failing test**

```python
from flow.engine.context import ExecutionContext


def test_context_defaults_are_independent():
    a, b = ExecutionContext(), ExecutionContext()
    a.vars["x"] = 1
    assert b.vars == {}
    assert a.matches == [] and a.text == ""
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/engine/test_context.py -v` → FAIL.

- [ ] **Step 3: Implement**

`@dataclass` with `field(default_factory=dict)` for `vars` and `field(default_factory=list)` for `matches`. Errors are plain `Exception` subclasses with a `message` passed to `super().__init__`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/engine/test_context.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/engine tests/engine
git commit -m "feat: execution context and error types"
```

---

### Task 4: Flow graph model

**Files:**
- Create: `flow/engine/graph.py`
- Test: `tests/engine/test_graph.py`

**Interfaces:**
- Consumes: `MonitorInfo` (defined here too), `Region`.
- Produces:
  - `MonitorInfo(name: str, x: int, y: int, width: int, height: int)` frozen dataclass, with `to_dict()`/`from_dict()`.
  - `Node(id: str, type: str, x: float, y: float, config: dict, ports: list[str])`
  - `Edge(from_node: str, port: str, to_node: str)` frozen dataclass.
  - `Flow(version: int, name: str, monitor: MonitorInfo, regions: dict[str, Region], nodes: dict[str, Node], edges: list[Edge], canvas: dict = {"pan": [0.0, 0.0], "zoom": 1.0})`
  - `Flow.start_node() -> Node` (raises `ConfigError` if not exactly one `start`)
  - `Flow.outgoing(node_id: str, port: str) -> Edge | None`
  - `Flow.next_node(node_id: str, port: str) -> Node | None`
  - `Flow.validate() -> list[str]` — error strings for: no/multiple start, edge to missing node, edge port not in source `Node.ports`, node type duplicating an existing id is impossible (dict), unknown region references are **not** checked here.

- [ ] **Step 1: Write the failing test**

```python
import pytest
from flow.engine.errors import ConfigError
from flow.engine.graph import Edge, Flow, MonitorInfo, Node


def make_flow() -> Flow:
    m = MonitorInfo("DP-2", 0, 0, 1920, 1080)
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    edges = [Edge("s", "out", "e")]
    return Flow(1, "t", m, {}, nodes, edges)


def test_start_and_next():
    f = make_flow()
    assert f.start_node().id == "s"
    assert f.next_node("s", "out").id == "e"
    assert f.next_node("s", "nope") is None


def test_validate_catches_bad_port_and_bad_target():
    f = make_flow()
    f.edges = [Edge("s", "missing", "ghost")]
    errs = f.validate()
    assert any("missing" in e for e in errs) and any("ghost" in e for e in errs)


def test_start_node_requires_exactly_one():
    f = make_flow()
    f.nodes["s2"] = Node("s2", "start", 0, 0, {}, ["out", "error"])
    with pytest.raises(ConfigError):
        f.start_node()
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/engine/test_graph.py -v` → FAIL.

- [ ] **Step 3: Implement**

Straight dataclasses. `validate()` also checks that every `Edge.port` is in `nodes[from].ports`; collect all errors (do not raise). `start_node()` counts nodes with `type == "start"`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/engine/test_graph.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/engine/graph.py tests/engine/test_graph.py
git commit -m "feat: flow graph model and validation"
```

---

### Task 5: Block contract and registry

**Files:**
- Create: `flow/blocks/__init__.py`, `flow/blocks/base.py`, `flow/engine/registry.py`
- Test: `tests/engine/test_registry.py`

**Interfaces:**
- Consumes: `ExecutionContext`, `Node`.
- Produces:
  - `BlockEnv(capture, input, regions: dict[str, Region], dry_run: bool = False, stop_flag: threading.Event)`
  - `BlockSpec` (ABC) with class attrs `type: str`, `label: str`, `description: str`; methods `ports(node) -> list[str]` (default `["out", "error"]`), `default_config() -> dict` (default `{}`), `validate(node, env) -> list[str]` (default `[]`), abstract `run(node, ctx, env) -> str | None`.
  - `BlockRegistry.register(spec)`, `.get(type) -> BlockSpec`, `.all() -> list[BlockSpec]`.

- [ ] **Step 1: Write the failing test**

```python
import threading
from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.registry import BlockRegistry


class Echo(BlockSpec):
    type, label, description = "echo", "Echo", "test block"

    def run(self, node, ctx, env):
        return "out"


def test_registry_register_and_get():
    reg = BlockRegistry()
    reg.register(Echo())
    assert reg.get("echo").label == "Echo"
    assert [s.type for s in reg.all()] == ["echo"]


def test_default_ports_include_error():
    assert Echo().ports(None) == ["out", "error"]
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/engine/test_registry.py -v` → FAIL.

- [ ] **Step 3: Implement**

`BlockSpec` uses `ABC` + `@abstractmethod`. `BlockEnv` is a dataclass; `stop_flag` uses `field(default_factory=threading.Event)`. Registry keeps `dict[str, BlockSpec]` and raises `KeyError` with the type name if missing.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/engine/test_registry.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/blocks flow/engine/registry.py tests/engine/test_registry.py
git commit -m "feat: block contract and registry"
```

---

### Task 6: Start and Exit blocks

**Files:**
- Create: `flow/blocks/start.py`, `flow/blocks/exit.py`
- Test: `tests/blocks/test_start_exit.py`

**Interfaces:**
- Consumes: `BlockSpec`, `BlockEnv`, `ExecutionContext`, `Node`.
- Produces: `StartBlock` (`type="start"`, ports `["out","error"]`, `run` → `"out"`), `ExitBlock` (`type="exit"`, ports `[]`, `run` → `None`).

- [ ] **Step 1: Write the failing test**

```python
from flow.blocks.exit import ExitBlock
from flow.blocks.start import StartBlock
from flow.engine.context import ExecutionContext
from flow.engine.graph import Node


def test_start_returns_out_and_exit_returns_none():
    ctx = ExecutionContext()
    s = Node("s", "start", 0, 0, {}, ["out", "error"])
    e = Node("e", "exit", 0, 0, {}, [])
    assert StartBlock().run(s, ctx, None) == "out"
    assert ExitBlock().run(e, ctx, None) is None
    assert ExitBlock().ports(e) == []
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/blocks/test_start_exit.py -v` → FAIL.

- [ ] **Step 3: Implement**

Both subclass `BlockSpec`; `ExitBlock.ports()` returns `[]`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/blocks/test_start_exit.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/blocks/start.py flow/blocks/exit.py tests/blocks
git commit -m "feat: start and exit blocks"
```

---

### Task 7: Scheduler

**Files:**
- Create: `flow/engine/scheduler.py`
- Test: `tests/engine/test_scheduler.py`

**Interfaces:**
- Consumes: `Flow`, `BlockRegistry`, `BlockEnv`, `ExecutionContext`, `RunStopped`, `BlockError`, `ConfigError`.
- Produces:
  - `RunResult(status: str, steps: int, node_id: str | None = None, error: str | None = None)` — status in `{"exited","stopped","error","step_limit","time_limit"}`.
  - `Scheduler(flow, registry, env, *, max_steps=10_000, time_limit_s=None, on_event=None)`
  - `Scheduler.run() -> RunResult`; `on_event(event: str, data: dict)` is called with `("step", {"node_id", "port", "text"})`, `("log", {"message"})`, `("error", {"node_id", "message"})`.

- [ ] **Step 1: Write the failing tests**

```python
import threading
from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError, RunStopped
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.engine.scheduler import Scheduler


class Out(BlockSpec):
    type, label, description = "out", "Out", ""


class Boom(BlockSpec):
    type, label, description = "boom", "Boom", ""

    def run(self, node, ctx, env):
        raise BlockError("kaboom")


class Stop(BlockSpec):
    type, label, description = "stop", "Stop", ""

    def run(self, node, ctx, env):
        raise RunStopped()


def build(types, edges, **kw):
    nodes = {f"n{i}": Node(f"n{i}", t, 0, 0, {}, ["out", "error"]) for i, t in enumerate(types)}
    nodes["n0"].type = "start"
    reg = BlockRegistry()
    for spec in (Out(), Boom(), Stop()):
        reg.register(spec)
    flow = Flow(1, "t", MonitorInfo("m", 0, 0, 100, 100), {}, nodes, edges)
    env = BlockEnv(None, None, {}, stop_flag=kw.get("stop_flag", threading.Event()))
    return flow, reg, env


def test_linear_run_exits():
    flow, reg, env = build(
        ["start", "out"], [Edge("n0", "out", "n1"), Edge("n1", "out", "n1")]
    )
    flow.nodes["n1"].type = "exit"
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"


def test_error_without_error_wire_stops(  ):
    flow, reg, env = build(["start", "boom"], [Edge("n0", "out", "n1")])
    res = Scheduler(flow, reg, env).run()
    assert res.status == "error" and "kaboom" in res.error


def test_error_with_error_wire_continues():
    flow, reg, env = build(
        ["start", "boom", "exit"],
        [Edge("n0", "out", "n1"), Edge("n1", "error", "n2")],
    )
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"


def test_stop_flag_wins():
    flow, reg, env = build(["start", "out"], [])
    env.stop_flag.set()
    res = Scheduler(flow, reg, env).run()
    assert res.status == "stopped"


def test_unknown_port_is_error():
    flow, reg, env = build(["start", "out"], [])
    flow.nodes["n1"].ports = ["other"]
    res = Scheduler(flow, reg, env).run()
    assert res.status == "error" and "out" in res.error


def test_step_limit():
    flow, reg, env = build(
        ["start", "out"], [Edge("n0", "out", "n1"), Edge("n1", "out", "n1")]
    )
    res = Scheduler(flow, reg, env, max_steps=5).run()
    assert res.status == "step_limit" and res.steps == 5
```

- [ ] **Step 2: Run to verify they fail**

Run: `.venv/bin/pytest tests/engine/test_scheduler.py -v` → FAIL.

- [ ] **Step 3: Implement**

Algorithm: validate `flow.validate()` → error result if non-empty; `node = flow.start_node()`; loop while `steps < max_steps`: check stop flag → stopped; check `time_limit_s` → time_limit; `ctx.step = steps`; call `spec.run`; `RunStopped` → stopped; other `Exception` → if `flow.outgoing(node.id, "error")` exists, follow it and continue, else error result; `None` return → exited; returned port not in `node.ports` → error; `flow.outgoing` missing → error "port not wired"; increment `steps`; advance. Emit events. Treat `type == "exit"` normally (its `run` returns `None`).

- [ ] **Step 4: Run to verify they pass**

Run: `.venv/bin/pytest tests/engine/test_scheduler.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/engine/scheduler.py tests/engine/test_scheduler.py
git commit -m "feat: scheduler with cycles, limits, and error routing"
```

---

### Task 8: OCR pipeline

**Files:**
- Create: `flow/vision/__init__.py`, `flow/vision/preprocess.py`, `flow/vision/ocr.py`
- Test: `tests/vision/test_ocr.py`, `tests/helpers.py`

**Interfaces:**
- Produces:
  - `preprocess(img: np.ndarray, preset: str = "auto") -> np.ndarray` — `preset ∈ {"auto","single-line","block","light-on-dark"}`.
  - `OcrOptions(preset: str = "auto", psm: int | None = None)` frozen dataclass.
  - `read(img: np.ndarray, opts: OcrOptions = OcrOptions()) -> str` — whitespace-normalised, stripped.
  - `tests/helpers.py`: `render_text(text: str, w: int = 400, h: int = 80) -> np.ndarray` (Pillow, black text on white, returns BGR).

- [ ] **Step 1: Write the failing test**

```python
import numpy as np
from flow.vision.ocr import OcrOptions, read
from tests.helpers import render_text


def test_reads_rendered_text():
    img = render_text("DIAMOND 42")
    text = read(img, OcrOptions(preset="single-line")).upper()
    assert "DIAMOND" in text


def test_empty_image_returns_empty_string():
    blank = np.full((60, 200, 3), 255, dtype=np.uint8)
    assert read(blank).strip() == ""
```

Add `tests/helpers.py`:

```python
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def render_text(text: str, w: int = 400, h: int = 80) -> np.ndarray:
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=32)
    draw.text((10, 10), text, fill="black", font=font)
    return np.array(img)[:, :, ::-1].copy()  # BGR
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/vision/test_ocr.py -v` → FAIL.

- [ ] **Step 3: Implement**

`preprocess`: grayscale → upscale 2x (cubic) → Otsu threshold via `cv2` **or**, since `cv2` is absent, a numpy threshold (`median`-based) — use `pytesseract` directly on grayscale if thresholding hurts. `single-line` sets `--psm 7`, `block`/`auto` use `--psm 6`, `light-on-dark` inverts first. `read` calls `pytesseract.image_to_string(img, config=f"--psm {psm}")`, then `" ".join(text.split())`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/vision/test_ocr.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/vision tests/vision tests/helpers.py
git commit -m "feat: OCR pipeline with presets"
```

---

### Task 9: Platform interfaces and fakes

**Files:**
- Create: `flow/platform/__init__.py`, `flow/platform/base.py`, `flow/platform/fake.py`
- Test: `tests/platform/test_base.py`

**Interfaces:**
- Consumes: `Region`, `MonitorInfo`.
- Produces:
  - `crop_monitor(frame: np.ndarray, region: Region) -> np.ndarray` — region is monitor-relative; returns `frame[y:y+h, x:x+w]`.
  - `class CaptureBackend(Protocol)`: `monitor() -> MonitorInfo`, `grab(region) -> np.ndarray`, `close() -> None`.
  - `class InputBackend(Protocol)`: `move(x, y, duration_ms=0)`, `click(x, y, button="left")`, `key(name)`, `close()`.
  - `FakeCapture(frame: np.ndarray, monitor: MonitorInfo)` with `set_frame()`, `grab()`.
  - `RecordingInput()` with `.events: list[tuple[str, int, int, str]]`; `move` appends `("move", x, y, "")`, `click` appends `("click", x, y, button)`.

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/platform/test_base.py -v` → FAIL.

- [ ] **Step 3: Implement**

Protocols from `typing`. `FakeCapture.grab` calls `crop_monitor`. `RecordingInput` methods append tuples. Both `close()` are no-ops.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/platform/test_base.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/platform tests/platform
git commit -m "feat: platform interfaces and fakes"
```

---

### Task 10: Read Text block + capture-error test

**Files:**
- Create: `flow/blocks/read_text.py`
- Test: `tests/blocks/test_read_text.py`

**Interfaces:**
- Consumes: `BlockSpec`, `BlockEnv`, `ocr.read`, `OcrOptions`.
- Produces: `ReadTextBlock` (`type="read_text"`, label `"Read Text"`, ports `["out","error"]`).

- [ ] **Step 1: Write the failing tests**

```python
import threading
from flow.blocks.base import BlockEnv
from flow.blocks.read_text import ReadTextBlock
from flow.engine.context import ExecutionContext
from flow.engine.graph import MonitorInfo, Node
from flow.platform.fake import FakeCapture
from flow.regions.model import Region
from tests.helpers import render_text


def env_for(frame):
    return BlockEnv(FakeCapture(frame, MonitorInfo("m", 0, 0, frame.shape[1], frame.shape[0])), None,
                    {"r1": Region("r1", "box", 0, 0, frame.shape[1], frame.shape[0])})


def test_read_sets_context_text():
    frame = render_text("HELLO WORLD")
    env = env_for(frame)
    node = Node("n", "read_text", 0, 0, {"region": "r1", "preset": "single-line"}, ["out", "error"])
    ctx = ExecutionContext()
    assert ReadTextBlock().run(node, ctx, env) == "out"
    assert "HELLO" in ctx.text.upper()


def test_capture_failure_raises():
    class Broken:
        def grab(self, region):
            raise RuntimeError("no frames")

    env = BlockEnv(Broken(), None, {"r1": Region("r1", "box", 0, 0, 10, 10)})
    node = Node("n", "read_text", 0, 0, {"region": "r1", "preset": "auto"}, ["out", "error"])
    try:
        ReadTextBlock().run(node, ExecutionContext(), env)
        assert False, "expected exception"
    except RuntimeError:
        pass
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/blocks/test_read_text.py -v` → FAIL.

- [ ] **Step 3: Implement**

`validate`: region id must exist in `env.regions`. `run`: look up region, `img = env.capture.grab(region)`, `ctx.text = read(img, OcrOptions(cfg["preset"]))`, `ctx.region = region`, `ctx.timestamp = time.time()`, return `"out"`. Do not catch exceptions — the scheduler routes them to `error`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/blocks/test_read_text.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/blocks/read_text.py tests/blocks/test_read_text.py
git commit -m "feat: read text block"
```

---

### Task 11: Wait block

**Files:**
- Create: `flow/blocks/wait.py`
- Test: `tests/blocks/test_wait.py`

**Interfaces:**
- Consumes: `BlockSpec`, `BlockEnv`, `RunStopped`, `ocr.read`.
- Produces: `WaitBlock` (`type="wait"`, ports `["matched","timeout","error"]`).
  - Config keys: `region`, `mode` (`contains|regex|nonempty`), `pattern`, `interval_ms` (default 250), `timeout_ms` (default 30000), `case_sensitive` (default false).
  - On match: sets `ctx.text`, `ctx.region`, `ctx.timestamp`, `ctx.matches` (regex groups; `[]` otherwise), returns `"matched"`. On timeout returns `"timeout"`. Raises `RunStopped` if the stop flag is set.

- [ ] **Step 1: Write the failing tests**

```python
import re
import threading
from flow.blocks.base import BlockEnv
from flow.blocks.wait import WaitBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import MonitorInfo, Node
from flow.platform.fake import FakeCapture
from flow.regions.model import Region
from tests.helpers import render_text


def make(frame, stop=None, interval=5, timeout=300):
    env = BlockEnv(FakeCapture(frame, MonitorInfo("m", 0, 0, 400, 80)), None,
                   {"r1": Region("r1", "box", 0, 0, 400, 80)},
                   stop_flag=stop or threading.Event())
    cfg = {"region": "r1", "mode": "contains", "pattern": "DIAMOND",
           "interval_ms": interval, "timeout_ms": timeout, "case_sensitive": False}
    return env, Node("n", "wait", 0, 0, cfg, ["matched", "timeout", "error"])


def test_match_returns_matched():
    env, node = make(render_text("DIAMOND 3"))
    ctx = ExecutionContext()
    assert WaitBlock().run(node, ctx, env) == "matched"
    assert "DIAMOND" in ctx.text.upper()


def test_empty_ocr_returns_timeout():
    env, node = make(render_text(""))
    assert WaitBlock().run(node, ExecutionContext(), env) == "timeout"


def test_regex_sets_matches():
    env, node = make(render_text("PRICE 500"))
    node.config.update(mode="regex", pattern=r"PRICE (\d+)")
    ctx = ExecutionContext()
    assert WaitBlock().run(node, ctx, env) == "matched"
    assert ctx.matches == ["500"]


def test_stop_interrupts_wait():
    stop = threading.Event()
    env, node = make(render_text(""), stop=stop, interval=20, timeout=60000)
    stop.set()
    try:
        WaitBlock().run(node, ExecutionContext(), env)
        assert False, "expected RunStopped"
    except RunStopped:
        pass
```

- [ ] **Step 2: Run to verify they fail**

Run: `.venv/bin/pytest tests/blocks/test_wait.py -v` → FAIL.

- [ ] **Step 3: Implement**

Loop while `time.monotonic() < deadline`: if `env.stop_flag.is_set(): raise RunStopped`; grab+OCR; match per mode (`" ".join(text.split())`, case-fold when not case-sensitive); on match set context and return `"matched"`; else `time.sleep(interval_ms / 1000)`; on deadline return `"timeout"`. `validate`: region exists; `contains`/`regex` require a non-empty pattern; `regex` pattern must compile.

- [ ] **Step 4: Run to verify they pass**

Run: `.venv/bin/pytest tests/blocks/test_wait.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/blocks/wait.py tests/blocks/test_wait.py
git commit -m "feat: wait block with modes, timeout, and stop"
```

---

### Task 12: Decide block

**Files:**
- Create: `flow/blocks/decide.py`
- Test: `tests/blocks/test_decide.py`

**Interfaces:**
- Consumes: `BlockSpec`, `ExecutionContext`, `BlockError`.
- Produces: `DecideBlock` (`type="decide"`, ports from `node.ports`, which must include `"error"`).
  - Config key `code` (default `"def decide(ctx):\n    return \"error\""`).
  - `run`: executes `code` in a namespace with a restricted builtins set (`len,str,int,float,bool,list,dict,tuple,set,min,max,sum,any,all,abs,round,sorted,enumerate,range,isinstance,print`), `re`, `math`, `time`; calls `decide(ctx)`; the result must be a `str` that is in `node.ports` — otherwise raises `BlockError`.

- [ ] **Step 1: Write the failing tests**

```python
import pytest
from flow.blocks.decide import DecideBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError
from flow.engine.graph import Node


def node(code, ports=("accept", "other", "error")):
    return Node("d", "decide", 0, 0, {"code": code}, list(ports))


def test_routes_on_text():
    n = node("def decide(ctx):\n    return 'accept' if 'diamond' in ctx.text.lower() else 'other'")
    assert DecideBlock().run(n, ExecutionContext(text="DIAMOND"), None) == "accept"
    assert DecideBlock().run(n, ExecutionContext(text="dirt"), None) == "other"


def test_unknown_return_raises_block_error():
    n = node("def decide(ctx):\n    return 'nope'")
    with pytest.raises(BlockError):
        DecideBlock().run(n, ExecutionContext(), None)


def test_exception_raises_block_error():
    n = node("def decide(ctx):\n    raise ValueError('x')")
    with pytest.raises(BlockError):
        DecideBlock().run(n, ExecutionContext(), None)


def test_vars_persist_across_calls():
    n = node("def decide(ctx):\n    ctx.vars['n'] = ctx.vars.get('n', 0) + 1\n    return 'other'")
    ctx = ExecutionContext()
    DecideBlock().run(n, ctx, None)
    DecideBlock().run(n, ctx, None)
    assert ctx.vars["n"] == 2
```

- [ ] **Step 2: Run to verify they fail**

Run: `.venv/bin/pytest tests/blocks/test_decide.py -v` → FAIL.

- [ ] **Step 3: Implement**

Compile with `compile(code, "<decide>", "exec")`, `exec` into a dict namespace, call `ns["decide"](ctx)` inside `try/except Exception` → wrap in `BlockError(f"decide failed: {e}")`. `validate`: code compiles and the namespace defines callable `decide`; ports must include `"error"`.

- [ ] **Step 4: Run to verify they pass**

Run: `.venv/bin/pytest tests/blocks/test_decide.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/blocks/decide.py tests/blocks/test_decide.py
git commit -m "feat: decide block executing user python"
```

---

### Task 13: Click block and dry-run

**Files:**
- Create: `flow/blocks/click.py`
- Test: `tests/blocks/test_click.py`

**Interfaces:**
- Consumes: `BlockSpec`, `BlockEnv`.
- Produces: `ClickBlock` (`type="click"`, ports `["out","error"]`). Config: `x`, `y`, `button` (`"left"`), `move_duration_ms` (80), `post_delay_ms` (0). When `env.dry_run` is true, performs no input calls.

- [ ] **Step 1: Write the failing tests**

```python
from flow.blocks.base import BlockEnv
from flow.blocks.click import ClickBlock
from flow.engine.context import ExecutionContext
from flow.engine.graph import Node
from flow.platform.fake import RecordingInput


def node(cfg):
    base = {"x": 100, "y": 200, "button": "left", "move_duration_ms": 0, "post_delay_ms": 0}
    base.update(cfg)
    return Node("c", "click", 0, 0, base, ["out", "error"])


def test_click_emits_move_then_click():
    inp = RecordingInput()
    ClickBlock().run(node({}), ExecutionContext(), BlockEnv(None, inp, {}))
    assert inp.events == [("move", 100, 200, ""), ("click", 100, 200, "left")]


def test_dry_run_emits_no_input():
    inp = RecordingInput()
    ClickBlock().run(node({}), ExecutionContext(), BlockEnv(None, inp, {}, dry_run=True))
    assert inp.events == []
```

- [ ] **Step 2: Run to verify they fail**

Run: `.venv/bin/pytest tests/blocks/test_click.py -v` → FAIL.

- [ ] **Step 3: Implement**

If not `env.dry_run`: `env.input.move(x, y, duration)`, `env.input.click(x, y, button)`, and sleep `post_delay_ms/1000` always (delay is fine in dry-run). Return `"out"`.

- [ ] **Step 4: Run to verify they pass**

Run: `.venv/bin/pytest tests/blocks/test_click.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/blocks/click.py tests/blocks/test_click.py
git commit -m "feat: click block with dry-run suppression"
```

---

### Task 14: Flow persistence

**Files:**
- Create: `flow/persistence/__init__.py`, `flow/persistence/flow_io.py`
- Test: `tests/persistence/test_flow_io.py`

**Interfaces:**
- Consumes: `Flow`, `Node`, `Edge`, `MonitorInfo`, `Region`.
- Produces:
  - `flow_to_dict(flow) -> dict` / `flow_from_dict(d) -> Flow` matching the spec's JSON.
  - `save_flow(flow, path: Path) -> None`
  - `load_flow(path: Path, current_monitor: MonitorInfo | None = None) -> tuple[Flow, list[str]]` — warnings list; on monitor size mismatch: `"flow authored on 2560x1440, current monitor is ..."`.

- [ ] **Step 1: Write the failing tests**

```python
from pathlib import Path
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.persistence.flow_io import flow_to_dict, load_flow, save_flow
from flow.regions.model import Region


def sample() -> Flow:
    m = MonitorInfo("DP-2", 0, 0, 1920, 1080)
    nodes = {"s": Node("s", "start", 0.0, 0.0, {}, ["out", "error"])}
    return Flow(1, "demo", m, {"r1": Region("r1", "box", 1, 2, 3, 4)}, nodes, [Edge("s", "out", "s")],
                {"pan": [0.0, 0.0], "zoom": 1.0})


def test_round_trip(tmp_path: Path):
    p = tmp_path / "f.json"
    save_flow(sample(), p)
    flow, warns = load_flow(p)
    assert flow == sample() and warns == []


def test_monitor_size_mismatch_warns(tmp_path: Path):
    p = tmp_path / "f.json"
    save_flow(sample(), p)
    flow, warns = load_flow(p, MonitorInfo("X", 0, 0, 2560, 1440))
    assert flow.name == "demo" and len(warns) == 1 and "1920x1080" in warns[0]
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/persistence/test_flow_io.py -v` → FAIL.

- [ ] **Step 3: Implement**

JSON with `version`, `name`, `canvas`, `monitor`, `regions`, `nodes` (list), `edges` (list). On load, reject `version != 1` with `ConfigError`. Compare `(width, height)` only for the warning.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/persistence/test_flow_io.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/persistence tests/persistence
git commit -m "feat: flow json persistence with monitor warnings"
```

---

### Task 15: App config

**Files:**
- Create: `flow/persistence/config.py`
- Test: `tests/persistence/test_config.py`

**Interfaces:**
- Produces: `AppConfig(backend: str | None = None, capture: str = "portal", ocr_preset: str = "auto", psm: int | None = None, kill_key: str = "F12", portal_restore_token: str | None = None)`; `load_config(path) -> AppConfig` (returns defaults if missing); `save_config(cfg, path) -> None`.

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path
from flow.persistence.config import AppConfig, load_config, save_config


def test_defaults_when_missing(tmp_path: Path):
    cfg = load_config(tmp_path / "none.json")
    assert cfg.backend is None and cfg.kill_key == "F12"


def test_round_trip(tmp_path: Path):
    p = tmp_path / "c.json"
    save_config(AppConfig(backend="wayland", portal_restore_token="abc"), p)
    assert load_config(p).portal_restore_token == "abc"
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/persistence/test_config.py -v` → FAIL.

- [ ] **Step 3: Implement**

Dataclass + `dataclasses.asdict`; `load_config` catches `FileNotFoundError` and returns defaults; unknown keys are ignored.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/persistence/test_config.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/persistence/config.py tests/persistence/test_config.py
git commit -m "feat: app config load/save"
```

---

### Task 16: Wayland input backend (`uinput`)

**Files:**
- Create: `flow/platform/wayland/__init__.py`, `flow/platform/wayland/input_uinput.py`
- Test: `tests/platform/test_uinput.py`

**Interfaces:**
- Consumes: `InputBackend`, `MonitorInfo`.
- Produces:
  - `abs_coords(x: int, y: int, monitor: MonitorInfo) -> tuple[int, int]` — adds the monitor origin; clamps to the screen bounding box.
  - `class UinputBackend(InputBackend)`; `__init__(monitor: MonitorInfo)`; lazily creates `evdev.UInput` with `ABS_X`/`ABS_Y` max = `monitor.x + monitor.width - 1` / `monitor.y + monitor.height - 1`, `BTN_LEFT`, `BTN_RIGHT`; `close()` destroys it.

- [ ] **Step 1: Write the failing test**

```python
from flow.engine.graph import MonitorInfo
from flow.platform.wayland.input_uinput import abs_coords


def test_abs_coords_offsets_and_clamps():
    m = MonitorInfo("m", 1920, 0, 1920, 1080)
    assert abs_coords(10, 20, m) == (1930, 20)
    assert abs_coords(-5, 5000, m) == (1920, 1079)
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/platform/test_uinput.py -v` → FAIL.

- [ ] **Step 3: Implement**

`abs_coords` clamps to `[monitor.x, monitor.x+width-1]` and `[monitor.y, monitor.y+height-1]`. `UinputBackend.move` writes `(EV_ABS, ABS_X, 0, gx)`, `(EV_ABS, ABS_Y, 0, gy)`, `syn()`. `click` does `move` then `(EV_KEY, BTN_LEFT, 1)`, `syn()`, `(EV_KEY, BTN_LEFT, 0)`, `syn()`. Sleep 0.5 s after creation. Raise `RuntimeError("/dev/uinput not writable")` if the device cannot be opened.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/platform/test_uinput.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/platform/wayland tests/platform/test_uinput.py
git commit -m "feat: uinput input backend with absolute coordinates"
```

---

### Task 17: Wayland capture (portal + crop)

**Files:**
- Create: `flow/platform/wayland/portal_session.py`, `flow/platform/wayland/capture_portal.py`
- Test: `tests/platform/test_portal.py`

**Interfaces:**
- Consumes: `CaptureBackend`, `MonitorInfo`, `crop_monitor`.
- Produces:
  - `build_select_sources_options(restore_token: str | None) -> dict` → `{"types": 1, "multiple": False, "cursor_mode": 1}` plus `"restore_token": t` when `t` is truthy.
  - `stream_props_to_monitor(name: str, props: dict) -> MonitorInfo` from portal `position` `(x, y)` and `size` `(w, h)`.
  - `class PortalCapture(CaptureBackend)` with `__init__(frame_supplier: Callable[[], np.ndarray], monitor: MonitorInfo)`; `grab(region)` returns `crop_monitor(frame_supplier(), region)`.
  - `class PortalSession` (live, not unit-tested): `ensure() -> PortalStream(node_id, monitor, fd)`; persists `restore_token`.

- [ ] **Step 1: Write the failing test**

```python
import numpy as np
from flow.engine.graph import MonitorInfo
from flow.platform.wayland.capture_portal import PortalCapture
from flow.platform.wayland.portal_session import build_select_sources_options, stream_props_to_monitor
from flow.regions.model import Region


def test_select_options_include_token_only_when_set():
    assert "restore_token" not in build_select_sources_options(None)
    assert build_select_sources_options("tok")["restore_token"] == "tok"
    assert build_select_sources_options(None)["types"] == 1


def test_stream_props_to_monitor():
    m = stream_props_to_monitor("DP-2", {"position": (1920, 0), "size": (1920, 1080)})
    assert m == MonitorInfo("DP-2", 1920, 0, 1920, 1080)


def test_capture_crops():
    frame = np.arange(100 * 200 * 3, dtype=np.uint8).reshape(100, 200, 3)
    cap = PortalCapture(lambda: frame, MonitorInfo("m", 0, 0, 200, 100))
    assert cap.grab(Region("r", "n", 5, 6, 10, 20)).shape == (20, 10, 3)
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/platform/test_portal.py -v` → FAIL.

- [ ] **Step 3: Implement**

Pure helpers as specified. `PortalSession.ensure()`: DBus `CreateSession → SelectSources(types=MONITOR, restore_token) → Start`, read `streams[0]` node id and props, `OpenPipeWireRemote` → fd. `PortalCapture` stores a callable; the GStreamer pipeline lives in `PortalSession`/`capture_portal` and is created lazily. If no sample arrives for >2 s, rebuild once, then raise `RuntimeError`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/platform/test_portal.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/platform/wayland tests/platform/test_portal.py
git commit -m "feat: portal screen cast capture backend"
```

---

### Task 18: Platform factory

**Files:**
- Create: `flow/platform/factory.py`
- Test: `tests/platform/test_factory.py`

**Interfaces:**
- Produces: `detect_platform(env: dict[str, str]) -> str` (`"wayland"|"x11"|"windows"|"unsupported"`); `create_platform(config=None) -> tuple[CaptureBackend, InputBackend]` (raises `NotImplementedError` for x11/windows/unsupported, naming the platform).

- [ ] **Step 1: Write the failing test**

```python
import pytest
from flow.platform.factory import detect_platform, create_platform


def test_detect_platform():
    assert detect_platform({"XDG_SESSION_TYPE": "wayland"}) == "wayland"
    assert detect_platform({"DISPLAY": ":0"}) == "x11"
    assert detect_platform({}) == "unsupported"


def test_x11_is_not_implemented():
    with pytest.raises(NotImplementedError):
        create_platform(backend="x11")
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/platform/test_factory.py -v` → FAIL.

- [ ] **Step 3: Implement**

`detect_platform`: Wayland wins if `XDG_SESSION_TYPE == "wayland"`; else `DISPLAY` → x11; `sys.platform == "win32"` → windows; else unsupported. `create_platform` uses the config override then detection; Wayland constructs `PortalCapture` + `UinputBackend` (wired to `PortalSession`).

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/platform/test_factory.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/platform/factory.py tests/platform/test_factory.py
git commit -m "feat: platform factory with wayland detection"
```

---

### Task 19: Global kill switch

**Files:**
- Create: `flow/runtime/__init__.py`, `flow/runtime/kill_switch.py`
- Test: `tests/runtime/test_kill_switch.py`

**Interfaces:**
- Produces:
  - `is_kill_event(event, key_code: int) -> bool` — true for `event.type == EV_KEY and event.code == key_code and event.value == 1`.
  - `class KillSwitch(threading.Thread)`; `__init__(key_name: str, stop_flag: threading.Event, devices=None)`; `stop()` sets a flag and closes devices; `key_code_for(name) -> int` via `evdev.ecodes`.

- [ ] **Step 1: Write the failing test**

```python
from types import SimpleNamespace
from flow.runtime.kill_switch import is_kill_event


def test_is_kill_event():
    ev = lambda t, c, v: SimpleNamespace(type=t, code=c, value=v)
    assert is_kill_event(ev(1, 88, 1), 88) is True
    assert is_kill_event(ev(1, 88, 0), 88) is False
    assert is_kill_event(ev(1, 87, 1), 88) is False
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/runtime/test_kill_switch.py -v` → FAIL.

- [ ] **Step 3: Implement**

`EV_KEY` from `evdev.ecodes`. The thread polls each readable device from `evdev.list_devices()` (only devices with `KEY_F12` in `capabilities`), sets `stop_flag` on a kill event, and never logs key codes. Catch `OSError` and continue. `devices=None` means discover; tests pass fakes.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/runtime/test_kill_switch.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/runtime tests/runtime
git commit -m "feat: evdev global kill switch"
```

---

### Task 20: UI theme and main window shell

**Files:**
- Create: `flow/app/__init__.py`, `flow/app/theme.py`, `flow/app/main_window.py`, `flow/main.py`, `tests/conftest.py`
- Test: `tests/app/test_main_window.py`

**Interfaces:**
- Consumes: `AppConfig`, `BlockRegistry`.
- Produces:
  - `theme` constants: `BG`, `PANEL`, `BORDER`, `TEXT`, `MUTED`, `ACCENT`, `ACCENT2`, `MONO_FONT`, `SANS_FONT`, `STYLESHEET` (str).
  - `MainWindow(registry: BlockRegistry, config: AppConfig)` with attributes `palette`, `canvas`, `inspector`, `monitor_panel`, `log_panel`, `run_bar`; method `show_status(text: str)`.
  - `flow/main.py`: `main()` builds the registry, config, window, and starts the app.
  - `tests/conftest.py` with a session `qapp` fixture setting `QT_QPA_PLATFORM=offscreen`.

- [ ] **Step 1: Write the failing test**

```python
from flow.app.main_window import MainWindow
from flow.engine.registry import BlockRegistry
from flow.persistence.config import AppConfig


def test_main_window_builds(qapp):
    w = MainWindow(BlockRegistry(), AppConfig())
    for attr in ("palette", "canvas", "inspector", "monitor_panel", "log_panel", "run_bar"):
        assert hasattr(w, attr)
    w.show_status("ready")
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/app/test_main_window.py -v` → FAIL.

- [ ] **Step 3: Implement**

`MainWindow(QMainWindow)` with a top bar (name label, Save, Run/Stop, dry-run checkbox, armed dot), a left `QDockWidget`-free layout using `QSplitter`, placeholder widgets for each panel. Apply `STYLESHEET`. `main.py` is a thin `QApplication` runner.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/app/test_main_window.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/app flow/main.py tests/conftest.py tests/app
git commit -m "feat: dark theme and main window shell"
```

---

### Task 21: Canvas and palette

**Files:**
- Create: `flow/app/palette.py`, `flow/app/canvas/__init__.py`, `flow/app/canvas/scene.py`, `flow/app/canvas/node_item.py`, `flow/app/canvas/edge_item.py`
- Test: `tests/app/test_canvas.py`

**Interfaces:**
- Consumes: `BlockRegistry`, `Flow`, `Node`, `Edge`, `theme`.
- Produces:
  - `Palette(registry)` — `QWidget` with a search `QLineEdit` and grouped `QListWidget`s (`Source`, `Logic`, `Action`); `block_activated(str)` signal carrying a block type.
  - `CanvasScene(QGraphicsScene)` — `add_block(type: str, x: float, y: float) -> NodeItem`, `connect_nodes(src: NodeItem, port: str, dst: NodeItem) -> None`, `set_flow(flow: Flow) -> None`, `to_flow(name: str, monitor, regions) -> Flow`.
  - `NodeItem` — holds `node_id`, `type`, `ports`; `EdgeItem` — bezier between port anchors.

- [ ] **Step 1: Write the failing test**

```python
from flow.app.canvas.scene import CanvasScene
from flow.engine.graph import MonitorInfo


def test_add_connect_and_serialize(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 200, 0)
    scene.connect_nodes(a, "out", b)
    flow = scene.to_flow("t", MonitorInfo("m", 0, 0, 100, 100), {})
    assert flow.nodes[a.node_id].type == "start"
    assert len(flow.edges) == 1 and flow.edges[0].port == "out"
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/app/test_canvas.py -v` → FAIL.

- [ ] **Step 3: Implement**

`NodeItem` is a `QGraphicsItem` (or `QGraphicsObject`) painting a rounded rect, header, and port circles; `edge_item` paints a cubic bezier. `CanvasScene` keeps `dict[str, NodeItem]` and an edge list, generates `n1, n2, ...` ids, supports drag-move (update edges on `itemChange`), pan with middle-button, wheel zoom. `to_flow` builds `Node`/`Edge` objects. `Palette` groups by a static map `{"read_text": "Source", "wait": "Logic", "decide": "Logic", "click": "Action", "exit": "Action"}`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/app/test_canvas.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/app/palette.py flow/app/canvas tests/app/test_canvas.py
git commit -m "feat: node canvas and grouped palette"
```

---

### Task 22: Inspector, region picker, monitor panel, log, run bar

**Files:**
- Create: `flow/app/inspector.py`, `flow/app/region_picker.py`, `flow/app/monitor_panel.py`, `flow/app/log_panel.py`, `flow/app/run_bar.py`
- Test: `tests/app/test_inspector.py`, `tests/app/test_region_picker.py`

**Interfaces:**
- Consumes: `Node`, `BlockRegistry`, `Region`, `MonitorInfo`, `CaptureBackend`.
- Produces:
  - `Inspector(registry)` — `set_node(node: Node | None)`; builds widgets from `BlockSpec` config keys; emits `changed(node_id, config)`; uses a `QPlainTextEdit` for `code` with a monospace font.
  - `RegionPicker(capture: CaptureBackend)` — `pick_region(parent) -> Region | None` and `pick_point(parent) -> tuple[int, int] | None`, via a frameless full-screen overlay showing the captured monitor frame at 1:1; Esc cancels.
  - `MonitorPanel` — `update_text(region_id: str, text: str)`; one row per region.
  - `LogPanel` — `append(message: str)`; append-only, copyable.
  - `RunBar` — Start/Stop, dry-run checkbox, countdown label; signals `started`, `stop_requested`, `dry_run_changed(bool)`.

- [ ] **Step 1: Write the failing tests**

```python
from flow.app.inspector import Inspector
from flow.app.region_picker import overlay_rect
from flow.engine.graph import Node
from flow.engine.registry import BlockRegistry
from flow.blocks.click import ClickBlock


def test_inspector_builds_click_fields(qapp):
    reg = BlockRegistry()
    reg.register(ClickBlock())
    node = Node("c", "click", 0, 0, ClickBlock().default_config(), ["out", "error"])
    insp = Inspector(reg)
    insp.set_node(node)
    assert insp.widget_for("x") is not None and insp.widget_for("y") is not None


def test_overlay_rect_normalizes_drag():
    assert overlay_rect(50, 60, 10, 20) == (10, 20, 40, 40)
    assert overlay_rect(10, 20, 10, 20) == (10, 20, 0, 0)
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/app/test_inspector.py tests/app/test_region_picker.py -v` → FAIL.

- [ ] **Step 3: Implement**

`overlay_rect(x0, y0, x1, y1)` returns a normalized `(x, y, w, h)`. `Inspector` maps config keys to widgets (`QSpinBox` for `x/y/interval_ms/timeout_ms`, `QComboBox` for `region`/`mode`/`preset`, `QLineEdit` for `pattern`, `QCheckBox` for `case_sensitive`, `QPlainTextEdit` for `code`). `RegionPicker` shows `capture.monitor()`'s frame in a `QWidget` with `Qt.FramelessWindowHint` and `showFullScreen()`, rubber-band selection. `MonitorPanel` is a `QTableWidget` (region, text, age). `LogPanel` is a read-only `QPlainTextEdit`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/app/test_inspector.py tests/app/test_region_picker.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/app/inspector.py flow/app/region_picker.py flow/app/monitor_panel.py flow/app/log_panel.py flow/app/run_bar.py tests/app
git commit -m "feat: inspector, region picker, monitor and run panels"
```

---

### Task 23: Run controller and UI wiring

**Files:**
- Create: `flow/runtime/run_controller.py`; modify `flow/app/main_window.py`, `flow/app/canvas/scene.py` (selection → inspector)
- Test: `tests/runtime/test_run_controller.py`

**Interfaces:**
- Consumes: `Scheduler`, `BlockRegistry`, `BlockEnv`, `Flow`, `KillSwitch`, `threading.Event`, PySide6 `QObject`/`Signal`.
- Produces:
  - `RunController(QObject)` with signals `step(str, str, str)`, `log(str)`, `finished(object)`; methods `start(flow, registry, env, *, dry_run, max_steps=10_000)`, `stop()`, `is_running() -> bool`.
  - Wires: `run_bar.started` → build env from platform → `controller.start`; `kill_switch` and `run_bar.stop_requested` → `controller.stop()`.

- [ ] **Step 1: Write the failing test**

```python
import threading
from flow.blocks.base import BlockEnv
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.blocks.start import StartBlock
from flow.blocks.exit import ExitBlock
from flow.runtime.run_controller import RunController


def test_controller_emits_finished(qapp):
    reg = BlockRegistry()
    reg.register(StartBlock())
    reg.register(ExitBlock())
    nodes = {"s": Node("s", "start", 0, 0, {}, ["out", "error"]),
             "e": Node("e", "exit", 0, 0, {}, [])}
    flow = Flow(1, "t", MonitorInfo("m", 0, 0, 10, 10), {}, nodes, [Edge("s", "out", "e")])
    results = []
    c = RunController()
    c.finished.connect(results.append)
    c.start(flow, reg, BlockEnv(None, None, {}))
    c.wait(2000)
    assert results and results[0].status == "exited"
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/runtime/test_run_controller.py -v` → FAIL.

- [ ] **Step 3: Implement**

`RunController` owns a `QThread` (or `threading.Thread` + signals marshalled with `QMetaObject.invokeMethod`); simplest reliable approach: a `QThread` subclass whose `run()` calls `Scheduler.run()` and emits `finished`; `wait(ms)` delegates to the thread. Keep the scheduler event callback emitting `step`/`log`. Wire the kill switch in `MainWindow` construction, and wire canvas selection to `inspector.set_node`.

- [ ] **Step 4: Run to verify it passes**

Run: `.venv/bin/pytest tests/runtime/test_run_controller.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add flow/runtime/run_controller.py flow/app/main_window.py flow/app/canvas/scene.py tests/runtime/test_run_controller.py
git commit -m "feat: threaded run controller wired into the UI"
```

---

### Task 24: End-to-end integration and README

**Files:**
- Create: `tests/test_end_to_end.py`, `README.md`, `docs/superpowers/smoke-checklist.md`
- Test: `tests/test_end_to_end.py`

**Interfaces:**
- Consumes: everything above.
- Produces: a full-flow test that needs no game, plus the user-facing README (install, run, Wayland setup, ToS warning, manual smoke steps).

- [ ] **Step 1: Write the failing integration test**

```python
import threading
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.start import StartBlock
from flow.blocks.wait import WaitBlock
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.platform.fake import FakeCapture, RecordingInput
from flow.regions.model import Region
from flow.engine.scheduler import Scheduler
from flow.blocks.base import BlockEnv
from tests.helpers import render_text


def test_read_decide_click_exit():
    frame = render_text("DIAMOND 3")
    m = MonitorInfo("m", 0, 0, 400, 80)
    reg = BlockRegistry()
    for b in (StartBlock(), ReadTextBlock(), DecideBlock(), ClickBlock(), ExitBlock(), WaitBlock()):
        reg.register(b)
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "r": Node("r", "read_text", 0, 0, {"region": "r1", "preset": "single-line"}, ["out", "error"]),
        "d": Node("d", "decide", 0, 0,
                  {"code": "def decide(ctx):\n    return 'accept' if 'DIAMOND' in ctx.text.upper() else 'error'"},
                  ["accept", "error"]),
        "c": Node("c", "click", 0, 0,
                  {"x": 10, "y": 20, "button": "left", "move_duration_ms": 0, "post_delay_ms": 0},
                  ["out", "error"]),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    edges = [Edge("s", "out", "r"), Edge("r", "out", "d"), Edge("d", "accept", "c"), Edge("c", "out", "e")]
    flow = Flow(1, "e2e", m, {"r1": Region("r1", "box", 0, 0, 400, 80)}, nodes, edges)
    inp = RecordingInput()
    env = BlockEnv(FakeCapture(frame, m), inp, flow.regions, stop_flag=threading.Event())
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"
    assert inp.events == [("move", 10, 20, ""), ("click", 10, 20, "left")]
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest tests/test_end_to_end.py -v` → FAIL (missing wiring/behavior to fix).

- [ ] **Step 3: Fix integration gaps**

Resolve whatever the test exposes (usually config keys or registration). Do not weaken the assertions.

- [ ] **Step 4: Write `README.md` and `docs/superpowers/smoke-checklist.md`**

README sections: what it is; install (`python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt`); run (`.venv/bin/python -m flow.main`); Wayland/portal consent + `restore_token`; `F12` kill switch; **automation may violate game rules — your responsibility**; limitations (focused stationary game, single monitor, text only). Smoke checklist: launch, pick a region over the game, write a Decide, dry-run, real run, press `F12`, move the game window and confirm the warning.

- [ ] **Step 5: Run the full suite, then commit**

Run: `.venv/bin/pytest -q` → all pass.
```bash
git add tests/test_end_to_end.py README.md docs/superpowers/smoke-checklist.md
git commit -m "test: end-to-end flow and project docs"
```

---

## Self-Review

**Spec coverage:** intent→all tasks; goals→T2–T22; non-goals honored (no image matching, no background); constraints→Global Constraints + T18 stubs; architecture→file layout in T1–T22; data model→T4/T14; execution semantics→T7/T11/T12/T13; error handling→T7/T10; UI/style→T20–T22; region picker→T22; platform/Wayland→T16–T18; OCR→T8; persistence→T14/T15; testing→each task + T24; risks→mitigations implemented (dry-run T13, kill switch T19, monitor warning T14, pipeline rebuild T17, error routing T7).

**Type consistency:** `Region` fields `id/name/x/y/w/h`; `MonitorInfo(name,x,y,width,height)`; `Node(id,type,x,y,config,ports)`; `Edge(from_node,port,to_node)`; `BlockSpec.run(node, ctx, env) -> str | None`; `RunResult(status, steps, node_id, error)`; `BlockEnv(capture, input, regions, dry_run, stop_flag)`; `load_flow(path, current_monitor) -> (Flow, warnings)`.

**Review Focus tests:** empty OCR→T11; stop during Wait→T11; unknown port→T7; dry-run→T13; monitor mismatch→T14. All present.

**Proportion:** plan is task-structured around signatures and assertions; bodies appear only where an algorithm is non-obvious (scheduler, OCR preprocessing, portal session).
