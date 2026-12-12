# Design: KWin capture and inspector-based region picking

Date: 2026-11-01
Status: approved in conversation

## Intent

Remove the KDE screen-share permission dialog from the common path and move
region/point picking out of the top bar and into the block inspector.

## Why

The XDG portal dialog is required only to **read pixels** (OCR). It is not
needed to choose coordinates, and `xdg-desktop-portal` 1.22.1 also crashed when
our `CreateSession` options omitted the required `session_handle_token`. KDE
exposes `org.kde.KWin.ScreenShot2`; `CaptureArea` was tested on this machine
and captures silently (no dialog).

## Decisions

- Add `flow/platform/wayland/capture_kwin.py` implementing `CaptureBackend`
  with KWin `ScreenShot2.CaptureArea` / `CaptureActiveScreen`.
- The capture backend defaults to `auto`: use KWin when
  `org.kde.KWin` owns a bus name, otherwise the portal. Config `capture` can
  force `kwin` or `portal`.
- KWin coordinates and returned frames are desktop logical pixels
  (1969×1108 on this 1.3× scaled monitor). Portal frames remain physical
  monitor pixels. Each backend is internally consistent.
- The picker keeps the frozen-screenshot overlay. The screenshot now comes
  from KWin by default, so no permission prompt.
- Region controls live in the inspector next to the region dropdown:
  `New` (drag a new box), `Re-pick`, and editable `x/y/w/h`.
- Click blocks get a `Pick point` button next to `x/y`.
- The top-bar `Pick region` button is removed.
- Portal stays as a fallback for non-KDE Wayland desktops; it may still prompt.

## Out of scope

- Native-resolution KWin capture (KWin returns logical-size images).
- Multi-monitor origins.
- A transparent no-capture overlay.
