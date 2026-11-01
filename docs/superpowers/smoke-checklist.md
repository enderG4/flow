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

## Start-up

- [ ] `.venv/bin/python -m flow.main` opens the dark window with palette,
      canvas, inspector, and log.
- [ ] Dragging a block from the palette places it on the canvas.
- [ ] Selecting a block shows its config; editing values changes the block.
- [ ] `Pick region` shows the consent dialog once; after approving, the drag
      overlay appears with a live screenshot.
- [ ] A region appears in the monitor panel with its captured text preview.

## Dry run

- [ ] Build: `start -> read text -> decide -> click -> exit`, wiring
      `decide.accept -> click`.
- [ ] Decide code:
      `def decide(ctx): return "accept" if "diamond" in ctx.text.lower() else "error"`.
- [ ] Dry run: the log shows steps and the OCR text; **no cursor movement**.

## Live run

- [ ] Focus the game during the 3-second countdown.
- [ ] The run reads the region, decides, and clicks at the configured point.
- [ ] Pressing `F12` stops the run immediately, even with the game focused.
- [ ] The log records the final status and step count.

## Failure paths

- [ ] Move the game window and reopen the flow: the app warns that the monitor
      geometry/coordinates may be stale.
- [ ] Revoke the portal permission (or deny at `Pick region`): the app logs a
      clear platform error and does not crash.
- [ ] Unplug/lose a keyboard: the run still starts and the button/`Esc` stop
      still works (the kill switch logs a warning if it finds no device).
