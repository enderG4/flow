BG = "#0b0d11"
PANEL = "#0e1014"
PANEL_ALT = "#101217"
BORDER = "#262b36"
BORDER_STRONG = "#2c3342"
TEXT = "#cdd3de"
MUTED = "#8b93a1"
DIM = "#4d5668"
ACCENT = "#48d1c2"
ACCENT2 = "#e0a458"
MONO_FONT = "ui-monospace, Menlo, monospace"
SANS_FONT = "ui-sans-serif, system-ui, sans-serif"

STYLESHEET = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-family: {SANS_FONT}; font-size: 12px; }}
QMainWindow, QSplitter {{ background: {BG}; }}
QFrame#TopBar {{ background: {PANEL_ALT}; border-bottom: 1px solid {BORDER}; }}
QLabel#Title {{ color: {ACCENT}; font-family: {MONO_FONT}; font-weight: 600; }}
QLabel#Status {{ color: {MUTED}; font-family: {MONO_FONT}; font-size: 11px; }}
QLabel#CanvasHint {{ color: {MUTED}; background: {PANEL}; border-bottom: 1px solid {BORDER};
                     padding: 4px 10px; font-family: {MONO_FONT}; font-size: 10px; }}
QPushButton {{ background: {PANEL}; border: 1px solid {BORDER_STRONG}; border-radius: 3px;
               padding: 4px 10px; color: {TEXT}; }}
QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton#Run {{ border-color: {ACCENT}; color: {ACCENT}; font-family: {MONO_FONT}; }}
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
  background: {PANEL}; border: 1px solid {BORDER_STRONG}; border-radius: 3px;
  color: {TEXT}; padding: 3px 5px; font-family: {MONO_FONT}; font-size: 11px; }}
QListWidget {{ background: {PANEL}; border: none; }}
QSplitter::handle {{ background: {BORDER}; }}
QCheckBox {{ color: {MUTED}; }}
"""
