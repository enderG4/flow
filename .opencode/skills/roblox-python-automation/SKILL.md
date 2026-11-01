---
name: roblox-python-automation
description: Build Python screen-automation loops for Roblox or other games and desktop apps - clicking UI buttons, waiting for elements, reading on-screen text with OCR, and branching. Use when the user mentions Roblox, pyautogui, pydirectinput, mss, OpenCV template matching, pytesseract, clicking a button, or reading text from the screen.
---

# Roblox / Desktop Screen Automation with Python

Automate a UI loop entirely from outside the app: capture the screen, locate
widgets with template matching, read text with OCR, decide, click, repeat. No
process injection or memory reading is required.

## Standard stack

| Concern | Library | Why |
| --- | --- | --- |
| Fast capture | `mss` | Much faster than `pyautogui.screenshot()` |
| Find widgets | `opencv-python` | `matchTemplate` is robust to small shifts |
| OCR | `pytesseract` (+ Tesseract binary) | Simple; use `easyocr` for stylized fonts |
| Input | `pydirectinput` | Sends scancodes games accept; fall back to `pyautogui` |
| Focus window | `pygetwindow` | Ensure the game is foreground before clicking |

Install: `pip install mss opencv-python pytesseract pydirectinput pygetwindow numpy`
and the Tesseract system package (`apt install tesseract-ocr` / Windows installer).

## Core loop

```python
import time
import cv2
import numpy as np
import mss
import pytesseract
import pydirectinput

sct = mss.mss()

def grab(region=None):
    shot = sct.grab(region or sct.monitors[1])
    return cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)

def find(template_path, region=None, conf=0.8, timeout=10):
    tpl = cv2.imread(template_path)
    deadline = time.time() + timeout
    while time.time() < deadline:
        frame = grab(region)
        res = cv2.matchTemplate(frame, tpl, cv2.TM_CCOEFF_NORMED)
        _, maxv, _, maxloc = cv2.minMaxLoc(res)
        if maxv >= conf:
            x = maxloc[0] + tpl.shape[1] // 2
            y = maxloc[1] + tpl.shape[0] // 2
            if region:
                x += region["left"]; y += region["top"]
            return x, y
        time.sleep(0.2)
    return None

def click(x, y):
    pydirectinput.moveTo(x, y)
    pydirectinput.click()

def read_text(region):
    frame = grab(region)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
    return pytesseract.image_to_string(thresh).strip()

while True:
    btn = find("start_button.png")
    if not btn:
        continue
    click(*btn)

    panel = find("result_panel.png", timeout=15)
    if not panel:
        continue

    text = read_text({"left": panel[0] - 200, "top": panel[1] - 50,
                      "width": 400, "height": 150})
    print("Read:", text)

    if "target" in text.lower():
        nxt = find("ok_button.png")
        if nxt:
            click(*nxt)

    time.sleep(0.5)
```

## Workflow

1. **Capture templates.** Screenshot the game, crop each button/panel tightly,
   save as PNG. Template matching beats fixed coordinates.
2. **Restrict regions.** Pass an `mss` region dict around the relevant HUD to
   speed up capture and avoid false positives elsewhere.
3. **Detect, don't sleep blindly.** Poll with a timeout instead of `sleep(5)`.
4. **Read only the text area.** Crop tightly, upscale 2-4x, threshold, then OCR.
5. **Branch on parsed text.** Prefer normalized keyword checks; log raw OCR to
   tune preprocessing.
6. **Loop with a stop condition** (max iterations, hotkey, or state timeout) so
   failures do not spin forever.

## Pitfalls

- **Clicks ignored by Roblox:** use `pydirectinput` (scancodes), focus the window
  first, and add a small delay between move and click.
- **Coordinate drift:** set Windows display scaling to 100%, keep the game at a
  fixed size/position, and never mix window-relative and screen coordinates.
- **DPI / multi-monitor:** `mss.monitors` indexes change; select the right one
  and confirm with a test screenshot.
- **OCR noise:** `--psm 7` for single lines, `--psm 6` for blocks; invert if text
  is light-on-dark. Increase `fx`/`fy` before thresholding.
- **Anti-cheat:** screen capture and synthetic input are not injection, but
  automation may violate the game's rules. Confirm the user is allowed to do
  this before building.
- **Fragile confidence:** tune `conf` per template; log `maxv` while developing.

## Deliverables

When asked to build one of these, produce:
- `requirements.txt`
- a `config.py` or JSON with regions and template paths
- `templates/` folder with cropped PNGs (ask the user to supply screenshots)
- the main loop with logging, timeouts, and a clean exit path
