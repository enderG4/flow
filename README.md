# flow

Visual flow automation for repetitive Roblox tasks on Linux/Wayland.

You drag blocks onto a canvas, wire their named output ports together, and the
app OCRs named screen regions, routes on the text with a Python `decide(ctx)`
function, and clicks screen coordinates. v1 detects **text only**.

```
[Pick region]  ->  read text  ->  decide (your Python)  ->  click  ->  exit
                          ^                                         |
                          +------------ wait / loop ----------------+
```

## Status

v1 targets **KDE Plasma 6 / Wayland** on one monitor. X11 and Windows backends
are stubs that raise `NotImplementedError`.

## Requirements

- Python 3.12+ with Tk-free Qt: `PySide6`
- `tesseract` 5.x with the English language data
- `numpy`, `Pillow`, `pytesseract`
- `evdev` (input + the global `F12` kill switch)
- `dbus-python` (XDG portal) and GStreamer with the `pipewire` plugin
  (`pipewiresrc`, `appsink`), plus PyGObject
- Access to `/dev/uinput` and `/dev/input/event*` (being in the `input` group is
  usually enough; check with `getfacl /dev/uinput`)

On Arch/KDE the system packages are roughly:

```bash
sudo pacman -S tesseract tesseract-data-eng gstreamer gst-plugin-pipewire python-gobject
```

## Install

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
```

`--system-site-packages` lets the venv reuse a distro-installed `PySide6`/`evdev`.

If your distro has no `tesseract-data-eng`, download `eng.traineddata` from
<https://github.com/tesseract-ocr/tessdata_fast> into `.tessdata/` at the repo
root; `tests/conftest.py` and the test suite point `TESSDATA_PREFIX` there.

## Run

```bash
.venv/bin/python -m flow.main
```

1. **Pick region** — the portal asks permission once, then you drag a box over
   the game. Regions are recorded in monitor pixels.
2. Drag blocks from the left palette; wire the named ports.
3. Select a block to edit its config on the right. A **Decide** block holds a
   `decide(ctx)` function that must `return` one of its declared port names.
4. Try **Dry run** first (OCR and decisions, no clicks).
5. **Start** — a 3-second countdown lets you focus the game.
6. **`F12`** stops the run from anywhere, even while the game has focus.

## IMPORTANT: game rules

Automating a game may violate its terms of service. This tool performs screen
capture and synthetic input from outside the process; it makes no attempt to
evade anti-cheat. Use it only where you are allowed to, and at your own risk.

## Limitations (v1)

- The game must be the **focused** window during a run; background clicking is
  not possible on Wayland.
- The game window must not move or resize: regions are monitor pixels.
- Single monitor.
- Text detection only; no template matching or timing bars.
- The app does not raise the game window or detect focus.

## Architecture

```
flow/
  app/        PySide6 UI: palette, canvas, inspector, region picker, panels
  engine/     Flow/Node/Edge model, scheduler, context, registry
  blocks/     start, read_text, wait, decide, click, exit
  vision/     OCR preprocessing + pytesseract
  regions/    Region model
  persistence/flow JSON + app config
  platform/   CaptureBackend/InputBackend; wayland/ (portal + uinput)
  runtime/    threaded run controller, evdev kill switch
```

The UI, engine, and blocks never import platform specifics — only
`platform/base.py` interfaces.

## Tests

```bash
.venv/bin/python -m pytest -q
```

The suite runs without the game: `FakeCapture` serves Pillow-rendered frames and
`RecordingInput` records clicks. A manual smoke checklist lives at
`docs/superpowers/smoke-checklist.md`.
