# Design: visual flow automation for Roblox (working title: `flow`)

Date: 2026-11-01
Status: awaiting approval
Author: (agent, from conversation with the user)

---

## 1. Intent

Build a Python desktop app that automates repetitive tasks in Roblox by
watching user-defined screen regions, reading their text with OCR, and
running a **visual block graph**. Each block does one thing and then hands
control to the next block along a wire. A **Decide** block runs a small
Python function the user writes, which receives the parsed text and returns
the name of the port to follow. A **Click** block clicks a coordinate.

The feel: Steve's Factory Manager — blocks wired together on a canvas, data
routing through ports — but as a polished, self-hosted desktop tool.

The user plays Roblox through **Sober** on Linux. Automation happens entirely
from outside the game: no injection, no memory reading.

**Scope for v1: text-only detection.** The block registry is designed so
image/template matching and timing-bar detection can be added later as new
block types without touching the engine.

---

## 2. Success criteria

- A user can drag blocks onto a canvas, wire them, configure a named screen
  region, write a Decide function, and run the flow.
- During a run, the app reads the configured region, OCRs it, routes based on
  the Decide return value, and clicks the configured coordinates in the live
  game — against Sober on this machine (Wayland, KDE Plasma 6.8.2).
- A **Monitor** mode shows the live OCR text of every region without running
  a flow.
- A flow survives save/load as JSON and reopens identically.
- Adding a new block type requires adding one file and one registry entry.
- Adding a new platform requires only new `platform/` backends.

---

## 3. Non-goals (v1)

- Image/template matching, colour detection, timing-bar (progress bar) blocks.
- X11 and Windows backends (interfaces exist; implementations are stubs).
- Running several flows at once, or several concurrent execution threads.
- Remote/network control, cloud sync, accounts.
- **Background operation**: clicking an unfocused game, or running while the
  user uses the desktop. v1 requires the game to be the focused window during
  a run.
- Shipping installers / auto-update.
- OCR model tuning beyond tesseract preprocessing presets.

## 4. Anti-goals

- A tool that only works because of hardcoded game-specific coordinates and
  cannot be edited by the user.
- A black box: every step, read, and decision must be visible/loggable.
- Fragile "sleep 10s and click" scripting presented as a workflow engine.

---

## 5. Constraints and verified environment

Verified on the user's machine:

| Item | Value |
|---|---|
| Session | KDE Plasma 6.8.2, Wayland (`XDG_SESSION_TYPE=wayland`), XWayland present (`X0`, `X1`) |
| Game | Roblox via Sober 1.8.0 (flatpak, native Wayland window) |
| Python | 3.14.8 |
| GUI | PySide6 installed |
| OCR | tesseract 5.5.4 + `pytesseract` installed |
| Numerics | numpy, Pillow installed (`mss`, `cv2`, `pynput` NOT installed) |
| Portal | `org.freedesktop.portal.Desktop` exposes `ScreenCast`, `Screenshot`, `RemoteDesktop`; `xdg-desktop-portal-kde` running |
| GStreamer | `pipewiresrc`, `appsink`, PyGObject `Gst` all present |
| DBus/lib | `dbus-python`, `jeepney` present |
| Input | `/dev/uinput` exists with ACL `user:enica:rw-` (no root needed) |
| KDE fast path | `org.kde.KWin.ScreenShot2` present (`CaptureArea`, `CaptureWindow`, ...) |

Other constraints:

- **Wayland security model.** No client may read another window's pixels or
  inject events into another client. Capture must use the portal (or a
  compositor-specific API); input must use `/dev/uinput`.
- **Roblox/ToS.** Screen capture and synthetic input may violate a game's
  rules. The tool is the user's responsibility; the app must not be presented
  as undetectable or as anti-cheat circumvention.
- Coordinates are defined in **monitor pixel space**; changing resolution,
  display scaling, or moving the game window invalidates saved coordinates.

---

## 6. Approaches considered

### 6.1 Authoring interface
- **Text DSL / YAML** — rejected: user wants a window and a graph.
- **Script-with-helper-blocks** (Python code calling `wait_for_text()`) —
  rejected: user explicitly pictured blocks wired in a window.
- **Node graph with inline Python in one block type** — **chosen**. Visual
  structure for flow, Python only where it earns its keep (Decide).

### 6.2 Capture
- **`mss` under XWayland** — rejected: requires relaunching the *target* app
  under XWayland (per-app hacks), and is target-client-type dependent.
- **XDG portal ScreenCast (+ PipeWire/GStreamer)** — **chosen** as the
  portable Wayland path; works for any app, flatpak or not, no relaunch.
- **KWin `ScreenShot2`** — optional KDE-only fast path behind the same
  interface; added only if portal latency proves too high.
- **`mss`** — retained for future X11/Windows backends.

### 6.3 Input
- **XTest (`python-xlib`/`pynput`/`xdotool`)** — rejected for Wayland: does
  not reach native Wayland clients.
- **`ydotool` daemon** — rejected: extra daemon, socket, and setup.
- **Direct `/dev/uinput`** (via `evdev.UInput` or raw writes) — **chosen**:
  works on every WM/compositor and X11; ACL already grants access here.

### 6.4 Process model
- **Single process, UI on the Qt main thread, engine+capture on a worker
  thread**, communicating via Qt signals — **chosen**. Simpler than a second
  process, adequate because the engine is lightweight and I/O-bound.
- Separate engine process — deferred; revisit if GStreamer/OCR stalls the UI.

### 6.5 Canvas implementation
- **Custom `QGraphicsScene`/`QGraphicsView`** — recommended. Full control over
  the Style A look (thin borders, monospace, cyan/amber), ports, and bezier
  wires.
- `NodeGraphQt` (third-party) — faster to start but imposes its own look and
  API; its PySide6 support is less certain. Left to the builder with the above
  recommendation.

---

## 7. Architecture

```
flow/
  main.py                     # entry point, QApplication
  app/                        # UI (PySide6)
    main_window.py            # top bar, palette, canvas, inspector, monitor, log
    palette.py                # grouped sections + search (Style A option 1)
    canvas/
      scene.py                # QGraphicsScene: nodes, ports, wires, grid, pan/zoom
      node_item.py            # node rendering (header, body, ports)
      edge_item.py            # bezier wire, hit-testing, routing
    inspector.py              # per-block config forms + code editor
    monitor_panel.py          # live OCR text per region
    run_bar.py                # Start/Stop, step counter, dry-run toggle
    region_picker.py          # freeze-frame overlay, drag rectangle, name
    theme.py                  # Style A tokens (colours, fonts, metrics)
  engine/
    graph.py                  # Flow/Node/Edge dataclasses, validation
    context.py                # ExecutionContext (text, region, vars, counters)
    scheduler.py              # one-active-block loop, step limit, stop flag
    registry.py               # block type registry
    errors.py
  blocks/
    base.py                   # BlockSpec: type, label, config schema, ports, run()
    start.py
    read_text.py
    wait.py
    decide.py
    click.py
    exit.py
  platform/
    base.py                   # CaptureBackend, InputBackend, MonitorInfo, Frame
    factory.py                # detect/override -> concrete platform
    wayland/
      capture_portal.py       # portal ScreenCast + PipeWire/GStreamer
      capture_kwin.py         # optional KDE ScreenShot2 fast path
      input_uinput.py         # virtual mouse via evdev.UInput
      portal_session.py       # DBus session/source/token handling
    x11/…                     # stubs (raise NotImplementedError)
    windows/…                 # stubs
  vision/
    ocr.py                    # crop -> upscale -> threshold -> tesseract
    preprocess.py             # presets, light-on-dark inversion
  regions/
    model.py                  # Region {id, name, x, y, w, h}
    store.py                  # load/save regions in the flow
  persistence/
    flow_io.py                # JSON save/load + schema version + migration hook
    config.py                 # app config (backend override, hotkey, OCR, token)
  runtime/
    run_controller.py         # worker thread, Qt signals, log buffer
  tests/
```

**Rule:** nothing above `platform/` imports a platform-specific module. The
factory returns interfaces from `platform/base.py`. `vision`, `engine`,
`blocks`, `app` depend only on those interfaces.

### 7.1 Block contract

```python
class BlockSpec:
    type: str
    label: str
    description: str
    config_schema: dict          # what the inspector renders
    output_ports: list[str]      # static for most blocks

    def run(self, ctx, config) -> str:
        """Perform work; return the name of the output port to follow."""
```

`Decide` is special: its output ports are user-declared and it returns one of
them. The scheduler validates the returned port exists on that node.

---

## 8. Data model

Flow (saved JSON, `version: 1`):

```json
{
  "version": 1,
  "name": "diamond run",
  "canvas": {"pan": [0, 0], "zoom": 1.0},
  "monitor": {"name": "DP-2", "width": 2560, "height": 1440},
  "regions": [
    {"id": "r1", "name": "trade window", "x": 780, "y": 320, "w": 420, "h": 120}
  ],
  "nodes": [
    {"id": "n1", "type": "start", "x": 40, "y": 40, "config": {}, "ports": ["out"]},
    {"id": "n2", "type": "wait",  "x": 200, "y": 40,
     "config": {"region": "r1", "mode": "contains", "pattern": "offer",
                "interval_ms": 250, "timeout_ms": 30000, "case_sensitive": false},
     "ports": ["matched", "timeout"]},
    {"id": "n3", "type": "decide", "x": 420, "y": 40,
     "config": {"code": "def decide(ctx):\n    return 'accept' if 'diamond' in ctx.text.lower() else 'other'"},
     "ports": ["accept", "other", "error"]},
    {"id": "n4", "type": "click", "x": 640, "y": 20,
     "config": {"x": 1010, "y": 640, "button": "left", "move_duration_ms": 80},
     "ports": ["out"]},
    {"id": "n5", "type": "exit",  "x": 840, "y": 20, "config": {}, "ports": []}
  ],
  "edges": [
    {"from": "n1", "port": "out", "to": "n2"},
    {"from": "n2", "port": "matched", "to": "n3"},
    {"from": "n2", "port": "timeout", "to": "n2"},
    {"from": "n3", "port": "accept", "to": "n4"},
    {"from": "n3", "port": "other", "to": "n2"},
    {"from": "n4", "port": "out", "to": "n5"}
  ]
}
```

- IDs are stable strings; wires reference `(node, port)`.
- Cycles are legal: `n2.timeout → n2`, `n3.other → n2`. The loop is how a
  flow keeps polling.
- `Decide`'s `ports` include an implicit `error` port.

---

## 9. Execution semantics

- **Single active block.** The scheduler starts at the unique `start` node and
  repeatedly runs the active block; the returned port selects the outgoing
  edge, whose target becomes active. One activation of any block = **one
  step**, including `Wait` (its internal polls do not increment the step
  count, but each poll checks the stop flag).
- **Cycles allowed**, so `Wait → Decide → (back to Wait)` polls forever until
  a port leads to `Exit` or the user stops.
- **Safety stop conditions:** user Stop (button, `Esc` while the app is
  focused, or the global kill key `F12` detected via `evdev` — see §9.3), an
  optional max step count (default 10 000), and a per-run optional wall-clock
  time limit. Stop is checked between blocks and inside `Wait` polling, so it
  interrupts a `Wait` promptly. Every stop is graceful and logged.
- **Context** passed to blocks:
  `ctx.text` (last OCR), `ctx.region`, `ctx.timestamp`, `ctx.step`,
  `ctx.vars` (dict, writable by Decide; lives for the whole run and resets at
  each start), `ctx.matches` (the `re.Match` groups from the most recent
  successful `Wait`/`Read Text` match; empty list if none).
- **Error port.** `Start`, `Wait`, `Read Text`, `Click` and `Decide` all expose
  an implicit `error` port. A runtime error routes there if it is wired;
  otherwise the run stops (§9.2). This is uniform so no block is a special
  case.
- **Arming and focus.** v1 requires the **game to be the focused window during
  a run**; the app does not need focus. Starting a run shows a 3-second
  countdown so the user can click into the game. The app cannot detect or raise
  focus on Wayland, so it does not try; if the game loses focus, clicks go
  wherever the user clicked and the flow's results are unreliable. The game may
  be **windowed**, but the window must not be moved or resized while running
  (regions are monitor pixels; moving the window invalidates them).
- **Dry-run toggle:** performs OCR and Decide but suppresses Click; useful for
  validating a flow before touching the game. *Decision: default OFF (real
  clicks), but the UI shows a clear armed indicator; a "Dry run" checkbox is
  prominent.*

### 9.1 Block behaviour

| Block | Config | Ports | Notes |
|---|---|---|---|
| Start | — | `out`, `error` | Exactly one per flow |
| Read Text | region, preprocess preset, `psm` | `out`, `error` | grabs → OCR → sets `ctx.text`; capture failure routes to `error` (or stops if unwired) |
| Wait | region, mode (`contains`/`regex`/`nonempty`), pattern, interval, timeout, case-sensitivity | `matched`, `timeout`, `error` | oversamples the region each interval; sets `ctx.text` and `ctx.matches` on match; regex compile errors are config errors |
| Decide | code, declared ports | user-named + `error` | runs `decide(ctx)` in a fresh namespace (`re`, `math`, `time`, `str` available); return must be a declared port; exception → `error` port, or stop if unwired |
| Click | x, y, button, move duration, post-click delay | `out`, `error` | coordinates in monitor space; uses InputBackend |
| Exit | — | — | stops the run successfully |

### 9.2 Error handling

- **Config errors** (bad regex, undeclared Decide port, missing region): shown
  in the inspector before running; run refuses to start.
- **Runtime errors** (OCR exception, Decide exception, capture failure, input
  failure): the active node is marked red, the error is logged with node id and
  step, and the run stops unless the node exposes an `error` port that is
  wired.
- **Capture failure retries:** 3 attempts with backoff; then error.
- The log panel is append-only for the run and copyable.

### 9.3 Global kill switch (`evdev`)

Because the game holds focus during a run, the in-app stop key is not enough.
A small watcher opens the keyboard devices under `/dev/input/event*` with
`evdev` and sets the scheduler's stop flag when the configured key (`F12` by
default) is pressed. Verified: the user is in the `input` group and all 30
input nodes are readable, so no extra setup is required.

- It reads raw key events only to compare the keycode; it never logs or stores
  other keystrokes.
- It works regardless of which window has focus, and without KWin or any
  compositor API.
- If no readable keyboard is found, the app logs a warning and falls back to
  the button/`Esc`; the run still works.

---

## 10. UI (Style A)

Tokens: background `#0b0d11`, panels `#0e1014`, borders `#262b36`, text
`#cdd3de`, muted `#6b7486`/`#4d5668`, accent cyan `#48d1c2`, accent amber
`#e0a458`; monospace for labels and code, sans for prose. Thin 1px borders,
small radii (3–4px), no glows (that was direction C).

Layout, left to right, top to bottom:

1. **Top bar** — flow name, Save, Run/Stop, Dry-run checkbox, armed-status dot.
2. **Palette (left, 168px)** — search field; sections **SOURCE / LOGIC /
   ACTION**; each item: glyph, name, one-line description; drag to canvas.
3. **Canvas (centre)** — dotted grid; nodes: header (title, type colour dot),
   body (short config summary), ports (named, coloured by port); bezier wires;
   pan with middle/space-drag, zoom with wheel; snap to 12px grid.
4. **Inspector (right, 280px)** — selected node's config form. Region dropdown,
   "pick region" button, coordinate "pick from screen", interval/timeout
   fields, Decide code editor with line numbers.
5. **Monitor panel** (bottom of the right column or toggleable) — one row per
   region: name, latest raw OCR text, last-updated age.
6. **Log** (bottom, collapsible) — timestamped run events with node ids.

Keyboard: `Ctrl+R` run/stop, `Esc` stop, `Delete` remove node,
`Ctrl+S` save — these are **window-local**. The global `F12` kill switch is
detected via `evdev` (§9.3), so it works even while the game has focus.

---

## 11. Region picker

1. Capture a full-monitor frame via the active `CaptureBackend`.
2. Show it in a full-screen overlay window at 1:1.
3. User drags a rectangle; overlay shows live pixel dimensions.
4. User names it (default `region N`).
5. Save `{x, y, w, h}` in monitor coordinates and preview the crop.

The picker also supports "pick a point" for Click coordinates.

---

## 12. Platform layer

```python
class CaptureBackend(Protocol):
    def list_monitors(self) -> list[MonitorInfo]: ...
    def grab(self, region: Region) -> Frame: ...      # Frame = numpy BGR array

class InputBackend(Protocol):
    def move(self, x: int, y: int, duration_ms: int = 0) -> None: ...
    def click(self, x: int, y: int, button: str = "left") -> None: ...
    def key(self, name: str) -> None: ...
```

`factory.create_platform(override=None)`:

- `override = "wayland" | "x11" | "windows" | None`
- Wayland detected from `XDG_SESSION_TYPE == "wayland"`; X11 from `DISPLAY`
  without Wayland; Windows from `sys.platform`.
- Unknown/unimplemented → clear error naming the missing backend.

### 12.1 Wayland capture (portal ScreenCast)

`portal_session.py`:

1. Connect to the session bus (`jeepney` or `dbus-python`).
2. `CreateSession` → `SelectSources(types=MONITOR, multiple=false,
   restore_token=<saved>)` → `Start(parent_window, {})`.
3. The compositor shows the share picker once; response yields `streams:
   [{node_id, props:{size, position, source_type}}]`.
4. `OpenPipeWireRemote(session)` → fd.
5. Persist `restore_token` in app config so later launches skip the dialog
   (best-effort; the portal may still re-prompt).

`capture_portal.py` builds one GStreamer pipeline per run:

```
pipewiresrc path=<node_id> fd=<fd> ! videoconvert ! video/x-raw,format=BGRx ! appsink
```

`grab(region)` pulls the newest sample, maps it to a numpy array, and crops
`region` using the monitor's `position`/`size` for mapping. If the pipeline
stops or produces no sample for >2 s, it is rebuilt once, then errors.

**Session lifetime.** The portal session and the streaming pipeline are
**app-wide**, created lazily the first time any frame is needed (region picker,
Monitor mode, or a run), and reused thereafter. The consent prompt therefore
appears once per app launch at worst. Monitor mode, the region picker, and a
running flow share this one capture source. Monitor mode and a run are
**mutually exclusive** (starting a run leaves Monitor mode), so only one OCR
loop is ever active; the region picker temporarily pauses either.

### 12.2 Wayland capture (KDE fast path, optional)

`capture_kwin.py`: `memfd_create` → `org.kde.KWin.ScreenShot2.CaptureArea(x,y,
w,h,...)` → read pixels from the fd. Used only if config sets
`capture.backend = "kwin"`. Not required for v1 correctness.

### 12.3 Wayland input (`uinput`)

`input_uinput.py`:

- Create one virtual device at startup: `EV_KEY` (`BTN_LEFT`, `BTN_RIGHT`,
  `KEY_*` as needed), `EV_REL`, `EV_ABS` with `ABS_X`/`ABS_Y` ranging over the
  monitor size.
- `move(x, y)`: emit absolute `EV_ABS` for both axes + `EV_SYN`.
- `click`: move, then `BTN_LEFT` 1, `EV_SYN`, `BTN_LEFT` 0, `EV_SYN`.
- Wait ~0.5 s after device creation for registration; destroy the device on
  shutdown.
- Fail with a clear message if `/dev/uinput` is unavailable.

### 12.4 Coordinates and monitor model

All coordinates are **physical pixels of one monitor**. v1 is
**single-monitor**: the flow records the monitor it was authored on as
`"monitor": {"name", "width", "height"}` (name is informational), and every
region/click coordinate is relative to that monitor's origin. The picker
captures that monitor at 1:1 and stores physical pixels (never Qt logical
coordinates); the UI does not assume a display scale.

- The portal requests `types = MONITOR`, one source; the returned
  `position`/`size` define the mapping.
- `uinput` absolute axes are set from `0` to the monitor `width`/`height`;
  `monitor_to_abs()` is the single shared mapping for crops and clicks.
- On flow load, if the current monitor size differs from the saved
  `monitor.width`/`height`, warn and mark coordinates as possibly stale; the
  user can re-pick regions.
- Region picker and Click "pick a point" both operate on the same monitor.
- The game window may be **windowed or fullscreen**; either way regions are
  monitor pixels and assume the window is stationary during a run. A moved or
  resized window requires re-picking regions.
- Multi-monitor selection is out of scope for v1; `list_monitors()` exists so a
  later version can add a monitor dropdown and a per-flow monitor choice.

---

## 13. OCR pipeline

`vision/ocr.py`:

1. Crop the region from the frame.
2. Convert to grayscale.
3. Upscale ×2–3 (cubic).
4. Threshold (Otsu, or fixed with an "invert" option for light text on dark).
5. `pytesseract.image_to_string(img, config="--psm <n>")`.
6. Normalise whitespace and strip.
7. Log the raw OCR string for tuning.

Presets (inspector dropdown): `auto`, `single-line` (`--psm 7`), `block`
(`--psm 6`), `light-on-dark` (invert before threshold). Default `auto` uses
`--psm 6` and Otsu.

---

## 14. Persistence

- Flows: `flows/<name>.json` in the project/working directory; schema version
  checked on load; unknown versions refuse to load with a clear message.
- Regions live inside the flow.
- App config: `config.json` next to the app (or
  `~/.config/flow/config.json`): backend override, capture backend, OCR
  defaults, emergency-stop hotkey, portal `restore_token`.
- Autosave is **out of scope**; unsaved changes prompt on close.

---

## 15. Testing strategy

- **Unit:** graph validation (single start, port existence, dangling edges),
  scheduler traversal including cycles and the step limit, Decide routing and
  exception→`error` port, Wait matching (contains/regex/nonempty), region
  mapping, JSON round-trip.
- **Integration, no game needed:** a `FakeCaptureBackend` returns frames
  generated with Pillow that render changing text; the real OCR pipeline reads
  them. This exercises grab → OCR → Wait → Decide → Click (with a
  `RecordingInputBackend` that records clicks instead of sending them).
- **Manual smoke:** portal consent, live game capture, real click in Sober.
- CI-less environment; tests run with `pytest` locally.

---

## 16. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Portal consent prompt each launch | Persist `restore_token`; document it; KWin fast path exists |
| PipeWire/GStreamer pipeline stalls | Rebuild once on stall, then surface error |
| OCR misreads | Preprocessing presets, raw-text monitor to tune, exact log |
| Clicks land wrong (safety) | Prominent Dry-run mode, armed indicator, global `F12` kill switch, click-point picker instead of typed coords |
| Coordinate drift (resolution/scale/window move) | Warn when monitor size changes; coordinates are monitor-space, documented |
| Decide runs arbitrary code | It is the user's own local code; execute in a fresh namespace, catch exceptions, never eval external input |
| Anti-cheat / ToS | Explicit warning in README/UI; outside-process automation only; user's responsibility |
| Qt event loop blocked by OCR | Engine/OCR on a worker thread; signals to UI |
| Python 3.14 / PySide6 compatibility | Verify at setup; PySide6 is already importable on this machine |

---

## 17. Decisions made as the agent's call (check these)

1. **PySide6** for the GUI (installed; cross-platform).
2. **Custom `QGraphicsScene` canvas** over `NodeGraphQt`.
3. **Single process**, UI + worker thread, not a separate engine process.
4. **Single-monitor, physical-pixel coordinates**; the flow records the
   monitor geometry and warns on mismatch.
5. **App-wide portal session** shared by picker, Monitor, and runs.
6. **Real clicks by default**, with a prominent Dry-run toggle and a 3-second
   arming countdown.
7. **Focused, stationary game during runs** (windowed or fullscreen); no
   background/unfocused operation.
8. **Global `F12` kill switch via `evdev`** (user is in the `input` group).
9. **Uniform `error` port** on every runnable block (implicit, wired or stop).
10. **One flow at a time**, one active block at a time.
11. **Config in `config.json`** beside the app rather than XDG paths for v1.
12. **`Decide` has no separate `params` field**: its ports are declared
    explicitly in `ports`; `error` is implicit.

---

## 18. Left to the builder

- Exact Qt class structure and styling implementation for the canvas.
- GStreamer pipeline details (caps negotiation, buffer mapping) and DBus call
  plumbing library choice (`jeepney` vs `dbus-python`).
- Decide-sandbox strictness (which names are exposed).
- Log panel layout and log retention.
- Whether the KWin fast path is needed after measuring portal latency.
- Multi-monitor selection (deferred; `list_monitors()` is already in the
  interface).
- Packaging/run instructions (`uv`/`venv`, `requirements.txt`).
