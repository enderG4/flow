# Packaging `flow` as an AppImage

## Does it work without KWin?

It depends on the **compositor**, not just the distro:

| Session | Status |
|---|---|
| KDE Plasma / KWin Wayland | **Yes** — uses `org.kde.KWin.ScreenShot2`, no share dialog |
| GNOME / Sway / wlroots Wayland with XDG ScreenCast portal | **Yes, fallback path** — `xdg-desktop-portal` asks for screen-share permission once |
| Other Wayland without a ScreenCast portal | No |
| X11 | **No** — the X11 backend is a stub (`NotImplementedError`) |
| Windows / macOS | **No** |

On the portal path you also need PipeWire, GStreamer with the `pipewire` plugin,
and PyGObject (`gi`). KWin capture needs none of those.

Input is always `/dev/uinput` (`evdev`), and the global F5/F12 keys read
`/dev/input/event*`. Neither can be granted by an AppImage — configure the host:

```bash
# read input events + use uinput (log out/in after adding the group)
sudo usermod -aG input "$USER"

# persistent write access to /dev/uinput (or distro-specific uinput group)
echo 'KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"' \
  | sudo tee /etc/udev/rules.d/99-uinput.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

OCR needs the host `tesseract` binary. The AppImage bundles
`.tessdata/eng.traineddata` and points `TESSDATA_PREFIX` at it, but not the
tesseract binary itself.

## Build

System prerequisites (Debian/Ubuntu names; use the equivalent for your distro):

```bash
sudo apt install tesseract-ocr gstreamer1.0-plugins-base \
  gstreamer1.0-pipewire python3-gi libfuse2 curl
```

Create the venv as usual, then:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
./packaging/build-appimage.sh
```

The script:

1. installs PyInstaller into the venv,
2. builds a one-file bundle from `packaging/flow.spec`,
3. assembles `build/flow.AppDir` with `AppRun`, the desktop file, icon, and `.tessdata`,
4. downloads `appimagetool` (if needed) and writes `build/flow-x86_64.AppImage`.

PyInstaller must support your Python version; if the build fails on a very new
Python, build with Python 3.12 or 3.13.

## Run

```bash
chmod +x build/flow-x86_64.AppImage
./build/flow-x86_64.AppImage
```

If FUSE is unavailable, use `./build/flow-x86_64.AppImage --appimage-extract-and-run`.

## Caveats

- The AppImage bundles Python, PySide6, numpy, Pillow, pytesseract, evdev, and
  dbus-python. It deliberately relies on the **host** for `tesseract`, the
  desktop portal, PipeWire, GStreamer, and `gi` typelibs, because bundling
  GStreamer plugins is fragile.
- The portal fallback (`PortalCapture` + GStreamer) is implemented and
  unit-tested but less smoke-tested than the KWin path. Test it on the target
  laptop.
- `appimagetool` produces an `x86_64` AppImage. For ARM, substitute the ARM
  tools and set `ARCH`.
- Global F5/F12 and clicks require the `/dev/input` + `/dev/uinput` permissions
  above; the app will log a clear error if input cannot be opened.
- `config.json` is written beside the process working directory. Launch the
  AppImage from a writable directory (e.g. your home) or copy the defaults you
  want. Flow files are saved where you choose in the Save dialog.
- The AppImage is not sandboxed; it needs D-Bus session access for KWin/portal.
