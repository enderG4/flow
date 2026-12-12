# flow

Visual flow automation for repetitive Linux Wayland tasks: OCR named screen
regions, branch on the text with Python, and click screen coordinates.

## Requirements

- Linux Wayland, one monitor. KDE/KWin works directly; GNOME/Sway via the XDG
  ScreenCast portal.
- tesseract 5 with English language data.
- `/dev/uinput` write access and `input` group (clicks and F5/F12).
- Non-KDE Wayland also needs an XDG ScreenCast portal, PipeWire, the GStreamer
  `pipewire` plugin, and PyGObject.
- The target window must be focused during a run. X11, Windows, and macOS are
  not supported.

Permissions:

```bash
sudo usermod -aG input "$USER"   # log out and back in
echo 'KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"' \
  | sudo tee /etc/udev/rules.d/99-uinput.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Tesseract:

```bash
sudo pacman -S tesseract tesseract-data-eng          # Arch
sudo apt install tesseract-ocr tesseract-ocr-eng     # Debian/Ubuntu
```

## AppImage

Bundles Python, PySide6, and OCR data. It uses the host tesseract, input
permissions, and (on non-KDE) the host portal/GStreamer.

```bash
chmod +x flow-x86_64.AppImage
./flow-x86_64.AppImage
# without FUSE: ./flow-x86_64.AppImage --appimage-extract-and-run
```

## Python

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m flow.main
```

Keys: **F5** start/stop, **F12** stop.
