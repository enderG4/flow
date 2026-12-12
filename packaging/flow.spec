# PyInstaller spec for a one-file flow bundle.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
datas = [(str(ROOT / ".tessdata"), ".tessdata")]
hiddenimports = sorted(
    set(
        collect_submodules("flow")
        + [
            "dbus",
            "dbus.mainloop.glib",
            "evdev",
            "evdev.ecodes",
            "gi",
            "gi.repository.GLib",
            "gi.repository.Gst",
            "gi.repository.GstApp",
        ]
    )
)

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="flow",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
