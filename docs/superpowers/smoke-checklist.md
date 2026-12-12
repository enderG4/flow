# Manual smoke checklist

Run through this on the machine that plays the game. The automated suite covers
the engine, blocks, OCR, persistence, and canvas; the items below cover the
parts that touch the live desktop.

## Setup

- [ ] `.venv/bin/python -m pytest -q` is green.
- [ ] `tesseract --list-langs` includes `eng` (or `.tessdata/eng.traineddata`
      exists and `TESSDATA_PREFIX` points at it).
- [ ] `getfacl /dev/uinput` shows write access for your user.
- [ ] You are in the `input` group (for the `F12` kill switch).
- [ ] On KDE, `busctl --user list | grep org.kde.KWin` shows a KWin connection
      owner (KWin capture path, no portal dialog).

## Start-up

- [ ] `.venv/bin/python -m flow.main` opens the dark window with palette,
      canvas, inspector, and log.
- [ ] Clicking a block in the palette places it on the canvas.
- [ ] Nodes show an `in` socket on the left and labelled output sockets on the
      right; hollow sockets are unwired.
- [ ] Dragging from an output socket to another node creates a wire labelled
      with that signal name.
- [ ] Selecting a block shows its config; editing values changes the block.
- [ ] Select a **Read Text** block; next to `region`, click **New**. The app
      hides, then a frozen screenshot overlay appears **without a screen-share
      dialog**; drag a box over the game.
- [ ] The new region appears in the dropdown and the monitor panel with a
      **Preview** thumbnail and OCR text; `x/y/w/h` are editable.
- [ ] **Test** shows a large crop with the OCR text, contrast, and confidence;
      a blank/dark crop reports no text instead of garbage.
- [ ] **Re-pick** changes the box in place (same region id).
- [ ] Select a **Click** block and use **Pick point**; `x/y` update.

## Dry run

- [ ] Build: `start -> read text -> decide -> click -> exit`, wiring
      `decide.accept -> click`.
- [ ] Decide code:
      `def decide(ctx): return "accept" if "diamond" in ctx.text.lower() else "error"`.
- [ ] Dry run: the log shows steps and the OCR text; **no cursor movement**.
- [ ] With **Debug** on, the log shows each capture's region/size, the raw OCR
      text, the Decide result, and `dry-run click` / `click` lines.
- [ ] With the flow stopped, the monitor panel updates with a Preview thumbnail
      and the live OCR text.

## Live run

- [ ] Focus the game during the 3-second countdown.
- [ ] The run reads the region, decides, and clicks at the configured point.
- [ ] Pressing `F12` stops the run immediately, even with the game focused.
- [ ] `F5` toggles the run globally (armed countdown to focus the game); `F12` stops it.
- [ ] The log records the final status and step count; a failing node turns red.
- [ ] `F12` still works on a second run (the watcher is recreated per run).

## Persistence

- [ ] Change a block config, Save, reopen the flow: the change is present.
- [ ] Open a flow saved on a different monitor size: a warning appears in the log.

## Failure paths

- [ ] Move the game window and reopen the flow: the app warns that the monitor
      geometry/coordinates may be stale.
- [ ] Revoke the portal permission (or deny at `Pick region`): the app logs a
      clear platform error and does not crash.
- [ ] Unplug/lose a keyboard: the run still starts and the button/`Esc` stop
      still works (the kill switch logs a warning if it finds no device).
