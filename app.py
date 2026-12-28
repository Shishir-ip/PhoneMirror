# PhoneMirror - single-file Android screen mirror & control for Windows
# Bundles scrcpy + adb. Device picker, phone-shaped windows, hardware buttons.
import sys, os, re, time, subprocess, ctypes, threading, json
from ctypes import wintypes

from PySide6.QtCore import (Qt, QThread, Signal, QTimer, QSize, QThreadPool, QRunnable, QObject,
                            QPropertyAnimation, QEasingCurve, QPoint, QEvent, QRect, QRectF, QUrl)
from PySide6.QtGui import (QPainter, QColor, QPen, QFont, QIcon, QPixmap, QBrush,
                           QPainterPath, QKeyEvent, QDesktopServices)
from PySide6.QtWidgets import (QApplication, QWidget, QMainWindow, QLabel, QPushButton,
                               QToolButton, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QScrollArea, QFrame, QSizePolicy, QDialog)

APP_NAME = "PhoneMirror"
APP_VERSION = "1.0.0"
DEVELOPER = "Shishir"
GITHUB_OWNER = "Shishir-ip"
GITHUB_REPO = "PhoneMirror"
REPO_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}"
PROFILE_URL = f"https://github.com/{GITHUB_OWNER}"
NO_WINDOW = 0x08000000
U32 = ctypes.windll.user32
GDI = ctypes.windll.gdi32
U32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
U32.FindWindowW.restype = wintypes.HWND
U32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
U32.GetWindowLongW.restype = wintypes.LONG
U32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
U32.SetWindowLongW.restype = wintypes.LONG
U32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
U32.SetParent.restype = wintypes.HWND
U32.MoveWindow.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.BOOL]
U32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
U32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
U32.IsIconic.argtypes = [wintypes.HWND]
U32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
U32.SetForegroundWindow.argtypes = [wintypes.HWND]
U32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.BOOL]
U32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
U32.IsChild.argtypes = [wintypes.HWND, wintypes.HWND]
GDI.CreateRoundRectRgn.argtypes = [ctypes.c_int] * 6
GDI.CreateRoundRectRgn.restype = wintypes.HANDLE
U32.GetForegroundWindow.restype = wintypes.HWND
U32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
U32.GetWindow.restype = wintypes.HWND
U32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
U32.GetWindowLongPtrW.restype = ctypes.c_void_p
U32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
U32.SetWindowLongPtrW.restype = ctypes.c_void_p
U32.IsWindow.argtypes = [wintypes.HWND]

class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]
HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
U32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
U32.SetWindowsHookExW.restype = wintypes.HANDLE
U32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
U32.CallNextHookEx.restype = ctypes.c_ssize_t
U32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
U32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
U32.LoadCursorW.restype = wintypes.HANDLE
U32.SetCursor.argtypes = [wintypes.HANDLE]
U32.SetCursor.restype = wintypes.HANDLE
U32.WindowFromPoint.argtypes = [wintypes.POINT]
U32.WindowFromPoint.restype = wintypes.HWND

def round_hwnd(hwnd, w, h, diameter):
    # native windows are in physical pixels; Qt sizes are logical (DPI-scaled).
    # Use the real window rect so the region never clips the content.
    r = wintypes.RECT()
    scale = 1.0
    if U32.GetWindowRect(hwnd, ctypes.byref(r)):
        pw, ph = r.right - r.left, r.bottom - r.top
        if pw > 0 and ph > 0:
            scale = pw / w if w else 1.0
            w, h = pw, ph
    d = max(2, int(diameter * scale))
    rgn = GDI.CreateRoundRectRgn(0, 0, w + 1, h + 1, d, d)
    U32.SetWindowRgn(hwnd, rgn, True)

def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "scrcpy")
    # source run: a scrcpy bundle next to this script, else rely on PATH
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "scrcpy"), os.path.join(here, "bundle", "scrcpy")):
        if os.path.exists(os.path.join(cand, "scrcpy.exe")):
            return cand
    return ""

BASE = base_dir()
ADB = os.path.join(BASE, "adb.exe")
SCRCPY = os.path.join(BASE, "scrcpy.exe")

ACCENT = "#3ddc84"
BG = "#0e1116"
CARD = "#161b22"
CARD2 = "#1d242e"
TEXT = "#e6edf3"
DIM = "#8b949e"
BORDER = "#2a313c"

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-family: 'Segoe UI'; font-size: 13px; }}
QLabel {{ background: transparent; }}
QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 16px; }}
QFrame#card:hover {{ border: 1px solid {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; color: #06130b; font-weight: 600;
    border: none; border-radius: 10px; padding: 9px 18px; }}
QPushButton#primary:hover {{ background: #5fe89d; }}
QPushButton#primary:disabled {{ background: {CARD2}; color: {DIM}; }}
QPushButton#ghost {{ background: {CARD2}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 8px 14px; }}
QPushButton#ghost:hover {{ border-color: {ACCENT}; }}
QToolButton#hw {{ background: {CARD2}; border: 1px solid {BORDER}; border-radius: 24px;
    color: {TEXT}; font-size: 17px; }}
QToolButton#hw:hover {{ border-color: {ACCENT}; background: #232c38; }}
QToolButton#hw:pressed {{ background: {ACCENT}; color: #06130b; }}
QToolButton#tb {{ background: transparent; border: none; border-radius: 8px;
    color: {DIM}; font-size: 14px; padding: 4px 8px; }}
QToolButton#tb:hover {{ background: {CARD2}; color: {TEXT}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: {BG}; width: 8px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""

def adb(*args, serial=None, timeout=8, binary=False):
    cmd = [ADB] + (["-s", serial] if serial else []) + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout,
                           creationflags=NO_WINDOW, cwd=BASE)
        return p.stdout if binary else p.stdout.decode("utf-8", "replace")
    except Exception:
        return b"" if binary else ""

# ---------------- persisted settings ----------------
def _settings_path():
    d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "PhoneMirror")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "settings.json")

def load_settings():
    try:
        with open(_settings_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_settings(s):
    try:
        with open(_settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f)
    except Exception:
        pass

def audio_setting():
    # "laptop" is the legacy name of the "pc" mode
    return "pc" if load_settings().get("audio") in ("laptop", "pc") else "phone"

# ---------------- updates (GitHub releases) ----------------
def _ver_tuple(v):
    nums = [int(x) for x in re.findall(r"\d+", v.lstrip("vV"))][:3]
    return tuple(nums + [0] * (3 - len(nums)))

def fetch_latest_release():
    import urllib.request, json
    api = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(api, headers={"User-Agent": "PhoneMirror",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rel = json.load(r)
    assets = rel.get("assets", [])
    setup = next((a for a in assets if "setup" in a["name"].lower()
                  or "installer" in a["name"].lower()), None)
    portable = next((a for a in assets if a["name"].lower().endswith(".exe")
                     and a is not setup), None)
    chosen = setup or portable
    return {"tag": rel.get("tag_name", ""),
            "version": rel.get("tag_name", "").lstrip("vV"),
            "url": rel.get("html_url", REPO_URL + "/releases/latest"),
            "asset_name": chosen["name"] if chosen else "",
            "asset_url": chosen["browser_download_url"] if chosen else "",
            "asset_size": chosen.get("size", 0) if chosen else 0,
            "is_setup": bool(chosen is setup and setup is not None)}

def download_file(url, dest, progress=None):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "PhoneMirror"})
    with urllib.request.urlopen(req, timeout=120) as r:
        total = int(r.headers.get("Content-Length", 0))
        done = 0
        with open(dest, "wb") as f:
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress and total:
                    progress(done, total)
    return dest

def phone_pixmap(w, h, color=ACCENT):
    pm = QPixmap(w, h); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color)); pen.setWidthF(max(2.0, w * 0.045))
    p.setPen(pen); p.setBrush(QColor(CARD2))
    m = w * 0.16
    p.drawRoundedRect(int(m), int(h * 0.05), int(w - 2 * m), int(h * 0.9), w * 0.12, w * 0.12)
    p.setBrush(QColor(color)); p.setPen(Qt.NoPen)
    p.drawRoundedRect(int(w * 0.40), int(h * 0.10), int(w * 0.20), int(h * 0.025), 2, 2)
    p.drawEllipse(int(w * 0.46), int(h * 0.865), int(w * 0.08), int(w * 0.08))
    p.end(); return pm

def app_icon():
    pm = QPixmap(256, 256); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#10151c")); p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, 256, 256, 56, 56)
    p.drawPixmap(48, 28, phone_pixmap(160, 200))
    p.end(); return QIcon(pm)

# ---------------- device scanning ----------------
class Scanner(QThread):
    devices = Signal(dict)
    def __init__(self):
        super().__init__()
        self.cache = {}
        self._stop = False
    def stop(self): self._stop = True
    def run(self):
        adb("start-server", timeout=20)
        while not self._stop:
            out = adb("devices", timeout=6)
            found = {}
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2:
                    serial, state = parts[0], parts[1]
                    info = {"state": state, "model": "", "brand": "", "android": "", "sdk": ""}
                    if state == "device":
                        if serial not in self.cache:
                            props = adb("shell",
                                "getprop ro.product.model; getprop ro.product.brand; "
                                "getprop ro.build.version.release; getprop ro.build.version.sdk",
                                serial=serial, timeout=6)
                            vals = [v.strip() for v in props.splitlines()]
                            vals += [""] * (4 - len(vals))
                            self.cache[serial] = vals[:4]
                        info["model"], info["brand"], info["android"], info["sdk"] = self.cache[serial]
                    found[serial] = info
            self.devices.emit(found)
            for _ in range(10):
                if self._stop: return
                time.sleep(0.1)

# ---------------- async adb job ----------------
class Job(QRunnable):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def run(self):
        try: self.fn()
        except Exception: pass

POOL = QThreadPool.globalInstance()

# ---------------- pin outline ----------------
class PinFrame(QWidget):
    """Click-through accent outline drawn around the phone while pinned."""
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.radius = 24
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(ACCENT)); pen.setWidthF(2.5)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), self.radius, self.radius)
        p.end()

# ---------------- corner resize handle ----------------
class CornerHandle(QWidget):
    """Curved white grab-band hugging the phone's top-right corner, like a
    bumper around the rounded corner. Drag it to resize; the screen ratio
    stays locked. Only the opaque band pixels receive clicks (transparent
    parts of a layered window are click-through)."""
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.ed = "tr"
        self.radius = 30
        self.setFixedSize(140, 140)
        self.setCursor(Qt.SizeBDiagCursor)
        self.setToolTip("Drag to resize \u2014 keeps the phone's screen ratio")
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#f2f5f9"))
        pen.setWidthF(max(6.0, self.radius * 0.16)); pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        R = self.radius + 4 + pen.widthF() / 2
        c = self.height()  # arc center = widget bottom-left = corner curve center
        p.drawArc(QRectF(-R, c - R, 2 * R, 2 * R), 0, 90 * 16)
        p.end()

# ---------------- phone window ----------------
class PhoneWindow(QObject):
    """Controls one mirrored phone. The scrcpy window IS the phone screen
    (rounded via a window region); all controls are separate floating windows.
    scrcpy geometry is only touched after its renderer is ready, and never
    reparented - both of those crash scrcpy."""

    def __init__(self, serial, info, on_closed):
        super().__init__()
        self.serial = serial
        self.info = info
        self.on_closed = on_closed
        self.hwnd = None
        self.proc = None
        self.closing = False
        self.rotated = False
        self._ready_at = None
        self._placed = False
        self._visible = False
        self._full = False
        self._bar_on = False
        self._top_on = False
        self._pinned = False
        self._es = None
        self._hold_until = 0.0
        self._rot_busy = False
        self._screen_off = False
        self._status_text = ""
        self._drag = None
        self._t_launch = time.time()
        self.title = f"PhoneMirror_{serial}_{os.getpid()}"
        self.model = info.get("model") or serial
        # audio routing: "phone" (default) keeps sound on the phone; "pc"
        # forwards it to this PC (scrcpy audio, needs Android 11+)
        self.audio_mode = audio_setting()
        try:
            self.sdk = int(info.get("sdk") or 0)
        except ValueError:
            self.sdk = 0
        if not self.sdk:
            try:
                self.sdk = int(adb("shell", "getprop", "ro.build.version.sdk",
                                   serial=serial, timeout=5).strip() or 0)
            except ValueError:
                self.sdk = 0
        self.aspect = self._screen_aspect()

        scr = QApplication.primaryScreen().availableGeometry()
        h = min(860, scr.height() - 100)
        w = int(h * self.aspect)
        if w > scr.width() - 60:
            w = scr.width() - 60; h = int(w / self.aspect)
        self._geo = QRect(scr.x() + (scr.width() - w) // 2,
                          scr.y() + (scr.height() - h) // 2 + 16, w, h)
        self._normal_geo = QRect(self._geo)

        # window controls bar - floats OUTSIDE the top edge, expanded by the arrow tab
        self.topbar = self._tool()
        self.topbar.setObjectName("topbar")
        self.topbar.setStyleSheet(f"""
            QWidget#topbar {{ background: #151b23; border: 1px solid {BORDER}; border-radius: 15px; }}
            QLabel {{ color: {DIM}; font-size: 11px; background: transparent; border: none; }}
            QToolButton {{ background: transparent; border: none; border-radius: 9px;
                color: {DIM}; font-size: 13px; padding: 2px 6px; }}
            QToolButton:hover {{ background: {CARD2}; color: {TEXT}; }}
        """)
        pl = QHBoxLayout(self.topbar); pl.setContentsMargins(6, 2, 6, 2); pl.setSpacing(2)
        b_collapse = QToolButton(); b_collapse.setText("\u2303"); b_collapse.setToolTip("Hide window controls")
        b_collapse.setCursor(Qt.PointingHandCursor); b_collapse.clicked.connect(self.toggle_top); pl.addWidget(b_collapse)
        pl.addWidget(QLabel(self.model))
        pl.addSpacing(4)
        b_full = QToolButton(); b_full.setText("\u26f6"); b_full.setToolTip("Fullscreen (click again to exit)")
        b_full.setCursor(Qt.PointingHandCursor); b_full.clicked.connect(self.toggle_full); pl.addWidget(b_full)
        b_min = QToolButton(); b_min.setText("\u2013"); b_min.setToolTip("Minimize")
        b_min.setCursor(Qt.PointingHandCursor); b_min.clicked.connect(self.minimize); pl.addWidget(b_min)
        b_close = QToolButton(); b_close.setText("\u2715"); b_close.setToolTip("Close mirror")
        b_close.setCursor(Qt.PointingHandCursor); b_close.clicked.connect(self.close); pl.addWidget(b_close)
        self.topbar.setFixedHeight(30)
        self.topbar.setFixedWidth(self.topbar.sizeHint().width())
        round_hwnd(int(self.topbar.winId()), self.topbar.width(), self.topbar.height(), 30)
        self.topbar.mousePressEvent = self._drag_press
        self.topbar.mouseMoveEvent = self._drag_move
        self.topbar.mouseReleaseEvent = lambda e: setattr(self, "_drag", None)
        self.topbar.mouseDoubleClickEvent = lambda e: self.toggle_full()
        self.topbar.setCursor(Qt.SizeAllCursor)
        self.topbar.hide()

        # top arrow tab - tap to expand / collapse the window controls bar
        self.toparrow = self._tool()
        self.toparrow.setFixedSize(64, 22)
        self.toparrow.setStyleSheet(f"background: #151b23; border: 1px solid {BORDER}; border-radius: 11px;")
        self.toparrow.setToolTip("Show / hide window controls")
        self.toparrow_lbl = QLabel("\u2304", self.toparrow)
        self.toparrow_lbl.setGeometry(0, 0, 64, 22)
        self.toparrow_lbl.setAlignment(Qt.AlignCenter)
        self.toparrow_lbl.setStyleSheet(f"color: {TEXT}; font-size: 14px; background: transparent; border: none;")
        self.toparrow_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.toparrow.mousePressEvent = self._toparrow_press
        self.toparrow.mouseMoveEvent = self._drag_move
        self.toparrow.mouseReleaseEvent = self._toparrow_release
        self.toparrow.setCursor(Qt.SizeAllCursor)
        round_hwnd(int(self.toparrow.winId()), 64, 22, 22)
        self.toparrow.hide()

        # fullscreen caption buttons - Windows-style, top-right of the screen
        self.caption = self._tool()
        self.caption.setObjectName("caption")
        self.caption.setStyleSheet(f"""
            QWidget#caption {{ background: #151b23; border: 1px solid {BORDER}; border-radius: 10px; }}
            QToolButton {{ background: transparent; border: none; border-radius: 8px;
                color: {DIM}; font-size: 13px; padding: 4px 10px; }}
            QToolButton:hover {{ background: {CARD2}; color: {TEXT}; }}
            QToolButton#capclose:hover {{ background: #e81123; color: #fff; }}
        """)
        cl = QHBoxLayout(self.caption); cl.setContentsMargins(4, 2, 4, 2); cl.setSpacing(2)
        c_full = QToolButton(); c_full.setText("🗗"); c_full.setToolTip("Exit fullscreen")
        c_full.setCursor(Qt.PointingHandCursor); c_full.clicked.connect(self.toggle_full); cl.addWidget(c_full)
        c_min = QToolButton(); c_min.setText("–"); c_min.setToolTip("Minimize")
        c_min.setCursor(Qt.PointingHandCursor); c_min.clicked.connect(self.minimize); cl.addWidget(c_min)
        c_close = QToolButton(); c_close.setObjectName("capclose"); c_close.setText("✕"); c_close.setToolTip("Close mirror")
        c_close.setCursor(Qt.PointingHandCursor); c_close.clicked.connect(self.close); cl.addWidget(c_close)
        self.caption.setFixedHeight(32)
        self.caption.setFixedWidth(self.caption.sizeHint().width())
        round_hwnd(int(self.caption.winId()), self.caption.width(), self.caption.height(), 20)
        self.caption.hide()

        # slim hardware button bar - floats outside the phone, sidebar in fullscreen
        self.bar = self._tool()
        self.bar.setObjectName("sidebar")
        self.bar.setStyleSheet(f"""
            QWidget#sidebar {{ background: #151b23; border: 1px solid {BORDER}; border-radius: 20px; }}
            QToolButton {{ background: {CARD2}; border: 1px solid {BORDER}; border-radius: 18px;
                color: {TEXT}; font-size: 15px; }}
            QToolButton:hover {{ border-color: {ACCENT}; background: #232c38; }}
            QToolButton:pressed {{ background: {ACCENT}; color: #06130b; }}
        """)
        bl = QVBoxLayout(self.bar); bl.setContentsMargins(7, 10, 7, 10); bl.setSpacing(7)
        self.b_pin = QToolButton(); self.b_pin.setText("\U0001F4CC"); self.b_pin.setToolTip("Pin: keep window on top")
        self.b_pin.setFixedSize(36, 36); self.b_pin.setCursor(Qt.PointingHandCursor)
        self.b_pin.clicked.connect(self.toggle_pin)
        bl.addWidget(self.b_pin, 0, Qt.AlignHCenter)
        self._hw(bl, "\u23fb", "Power / wake screen", self.act_power, "#ff6b6b")
        self._hw(bl, "+", "Volume up", lambda: self.key(24))
        self._hw(bl, "\u2212", "Volume down", lambda: self.key(25))
        self._hw(bl, "\u25c1", "Back", lambda: self.key(4))
        self._hw(bl, "\u25cb", "Home", lambda: self.key(3))
        self._hw(bl, "\u25a1", "Recent apps", lambda: self.key(187))
        self._hw(bl, "\u27f3", "Rotate screen", self.act_rotate)
        self.b_screen = QToolButton(); self.b_screen.setFixedSize(36, 36)
        self.b_screen.setCursor(Qt.PointingHandCursor)
        self.b_screen.clicked.connect(self.act_screen)
        bl.addWidget(self.b_screen, 0, Qt.AlignHCenter)
        self._sync_screen_btn()
        self.b_audio = QToolButton(); self.b_audio.setFixedSize(36, 36)
        self.b_audio.setCursor(Qt.PointingHandCursor)
        self.b_audio.clicked.connect(self.act_audio)
        bl.addWidget(self.b_audio, 0, Qt.AlignHCenter)
        self._sync_audio_btn()
        self.bar.layout().activate()
        self.bar.setFixedWidth(52)
        self.bar.setFixedHeight(self.bar.sizeHint().height())
        round_hwnd(int(self.bar.winId()), self.bar.width(), self.bar.height(), 40)
        self.bar.hide()

        # status pill
        self.status = QLabel(None, Qt.FramelessWindowHint | Qt.Tool)
        self.status.setAttribute(Qt.WA_TranslucentBackground)
        self.status.setAttribute(Qt.WA_ShowWithoutActivating)
        self.status.hide()

        # one curved white grab-band on the top-right corner: drag to resize
        # (aspect locked). Real widget, so clicks on the band always land.
        h = CornerHandle()
        h.mousePressEvent = lambda e: (
            self._edge_start("tr", e.globalPosition().toPoint())
            if e.button() == Qt.LeftButton else None)
        h.mouseMoveEvent = lambda e: (
            self._edge_drag(e.globalPosition().toPoint())
            if self._es and e.buttons() & Qt.LeftButton else None)
        h.mouseReleaseEvent = lambda e: self._edge_end()
        h.hide()
        self.handles = [h]

        # window move: drag the border lip, or Alt+drag anywhere on the screen.
        # The hook only activates on those exact conditions, so no hover flicker.
        self._mv = None
        self._mv_last = None
        self._hook_cb = HOOKPROC(self._mouse_hook)
        self._move_cursor = U32.LoadCursorW(None, 32646)  # IDC_SIZEALL
        self._hook = U32.SetWindowsHookExW(14, self._hook_cb, None, 0)

        # accent outline shown around the screen while pinned
        self.pin_frame = PinFrame()
        self.pin_frame.hide()

        # right-edge arrow tab: tap to expand / collapse the floating button bar
        self.arrow = self._tool()
        self.arrow.setFixedSize(22, 64)
        self.arrow.setStyleSheet(f"background: #151b23; border: 1px solid {BORDER}; border-radius: 11px;")
        self.arrow.setCursor(Qt.PointingHandCursor)
        self.arrow.setToolTip("Show / hide buttons")
        self.arrow_lbl = QLabel("\u203a", self.arrow)
        self.arrow_lbl.setGeometry(0, 0, 22, 64)
        self.arrow_lbl.setAlignment(Qt.AlignCenter)
        self.arrow_lbl.setStyleSheet(f"color: {TEXT}; font-size: 18px; background: transparent; border: none;")
        self.arrow_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.arrow.mousePressEvent = lambda e: self.toggle_bar()
        round_hwnd(int(self.arrow.winId()), 22, 64, 22)
        self.arrow.hide()

        # black backdrop used only in fullscreen (behind the phone screen)
        self.backdrop = QWidget(None, Qt.FramelessWindowHint | Qt.Tool)
        self.backdrop.setAttribute(Qt.WA_ShowWithoutActivating)
        self.backdrop.setStyleSheet("background: #000;")
        self.backdrop.hide()

        self._launch()
        self._set_status("Starting mirror\u2026")

        self.t_find = QTimer(self); self.t_find.timeout.connect(self._find); self.t_find.start(120)
        self.t_place = QTimer(self); self.t_place.timeout.connect(self._place); self.t_place.start(150)
        self.t_tick = QTimer(self); self.t_tick.timeout.connect(self._tick); self.t_tick.start(300)
        self.t_alive = QTimer(self); self.t_alive.timeout.connect(self._alive); self.t_alive.start(800)
        self.t_orient = QTimer(self); self.t_orient.timeout.connect(self._poll_orient); self.t_orient.start(1200)

    # ---- scrcpy lifecycle ----
    def _launch(self):
        # wake the phone first: on some devices scrcpy exits if the screen is off
        adb("shell", "input", "keyevent", "224", serial=self.serial, timeout=3)
        import tempfile
        self._log = open(os.path.join(tempfile.gettempdir(),
                                    f"phonemirror_{self.serial}.log"), "ab")
        self._t_launch = time.time()
        args = [SCRCPY, "-s", self.serial, f"--window-title={self.title}", "--stay-awake",
                "--window-borderless", "--window-x=-32000", "--window-y=-32000"]
        # phone mode: no audio forwarding, sound stays on the phone.
        # pc mode: scrcpy forwards audio to this PC (Android 11+ only;
        # older devices fall back to phone audio with a notice).
        if self.audio_mode != "pc" or self.sdk < 30:
            args.append("--no-audio")
        # keep the phone's physical screen off across restarts (audio switch,
        # reconnect) if the user had turned it off - no flash of the screen
        if self._screen_off:
            args.append("--turn-screen-off")
        self.proc = subprocess.Popen(
            args, cwd=BASE, creationflags=NO_WINDOW,
            stdout=subprocess.PIPE, stderr=self._log)
        proc = self.proc

        def _reader():
            try:
                for line in proc.stdout:
                    if b"Texture (" in line or b"OpenGL" in line:
                        self._ready_at = time.time()
            except Exception:
                pass
        threading.Thread(target=_reader, daemon=True).start()

    def _relaunch(self):
        if self.closing: return
        self.hwnd = None
        self._placed = False
        self._ready_at = None
        self._tm = None
        self._hold_until = 0.0
        self._set_status("Reconnecting\u2026")
        self._launch()
        self.t_find.start(120); self.t_place.start(150); self.t_alive.start(800)

    def _check_reconnect(self):
        # runs on a worker thread - never touch widgets here, hop to the main thread
        if self.closing: return
        out = adb("devices", timeout=5)
        connected = any(l.split()[:2] == [self.serial, "device"]
                        for l in out.splitlines()[1:] if l.strip())
        if connected:
            # device still present (e.g. scrcpy crashed): restart the mirror
            QTimer.singleShot(0, self, self._relaunch)
        else:
            # device gone (cable pulled / USB debugging off): hide the controls
            # right away, confirm once more, then close the mirror completely.
            QTimer.singleShot(0, self, self._on_device_gone)

    def _on_device_gone(self):
        if self.closing: return
        self._set_status("")
        self._placed = False
        self._sync_overlays()
        QTimer.singleShot(1200, self, self._confirm_disconnect)

    def _confirm_disconnect(self):
        if self.closing: return
        out = adb("devices", timeout=5)
        connected = any(l.split()[:2] == [self.serial, "device"]
                        for l in out.splitlines()[1:] if l.strip())
        if connected:
            self._relaunch()
        else:
            self.close()

    # ---- window plumbing ----
    def _tool(self):
        w = QWidget(None, Qt.FramelessWindowHint | Qt.Tool)
        w.setAttribute(Qt.WA_TranslucentBackground)
        w.setAttribute(Qt.WA_ShowWithoutActivating)
        w.setAttribute(Qt.WA_StyledBackground)
        return w

    def show(self):
        self._visible = True
        self._sync_overlays()

    def raise_(self):
        if self.hwnd: U32.SetForegroundWindow(self.hwnd)

    def activateWindow(self):
        self.raise_()

    def minimize(self):
        if self.hwnd: U32.ShowWindow(self.hwnd, 6)
        self._sync_overlays()

    def close(self):
        if self.closing: return
        self.closing = True
        if self._full: self._taskbar(True)
        for t in (self.t_find, self.t_place, self.t_tick, self.t_alive, self.t_orient): t.stop()
        if self._hook:
            U32.UnhookWindowsHookEx(self._hook); self._hook = None
        for w in (self.topbar, self.toparrow, self.caption, self.bar, self.status,
                  *self.handles, self.arrow, self.backdrop, self.pin_frame): w.close()
        if self.rotated:
            adb("shell", "wm", "set-user-rotation", "free", serial=self.serial)
            adb("shell", "wm", "set-fix-to-user-rotation", "disabled", serial=self.serial)
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=2)
            except Exception: self.proc.kill()
        try: self._log.close()
        except Exception: pass
        self.on_closed(self.serial)

    def _screen_aspect(self):
        out = adb("shell", "dumpsys", "window", "displays", serial=self.serial, timeout=5)
        m = re.search(r"cur=(\d+)x(\d+)", out)
        if m:
            w, h = int(m.group(1)), int(m.group(2))
            if w and h: return w / h
        out = adb("shell", "wm", "size", serial=self.serial, timeout=5)
        m = re.findall(r"(\d+)x(\d+)", out)
        if m:
            w, h = map(int, m[-1])
            if w and h: return w / h
        return 9 / 19.5

    def _hw(self, layout, glyph, tip, fn, color=None):
        b = QToolButton(); b.setText(glyph)
        b.setFixedSize(36, 36); b.setToolTip(tip); b.setCursor(Qt.PointingHandCursor)
        if color: b.setStyleSheet(f"color: {color};")
        b.clicked.connect(lambda: POOL.start(Job(fn)))
        layout.addWidget(b, 0, Qt.AlignHCenter)

    def _find(self):
        if self.closing: return
        hwnd = U32.FindWindowW(None, self.title)
        if not hwnd: return
        self.t_find.stop()
        self.hwnd = hwnd

    def _place(self):
        if self.closing or not self.hwnd or self._placed: return
        if self._ready_at is None:
            if time.time() - self._t_launch < 8: return
        elif time.time() - self._ready_at < 0.8: return
        self.t_place.stop()
        U32.SetWindowTextW(self.hwnd, self.model)
        self._placed = True
        self._own_overlays()
        self._apply()
        self._set_status("")
        self._sync_overlays()
        self.raise_()

    def _overlays(self):
        return (self.topbar, self.toparrow, self.caption, self.bar, self.arrow,
                *self.handles, self.status, self.pin_frame)

    def _own_overlays(self):
        # make every control an OWNED window of the scrcpy screen: Windows then
        # treats them as one unit - always above the phone, sinking behind other
        # apps together with it, and pinning / unpinning together with it.
        if not self.hwnd: return
        for w in self._overlays():
            h = int(w.winId())
            if U32.IsWindow(h) and U32.GetWindowLongPtrW(h, -8) != self.hwnd:
                U32.SetWindowLongPtrW(h, -8, self.hwnd)

    def _apply(self):
        if not self.hwnd or not self._placed: return
        g = self._geo
        # scrcpy's native window takes physical pixels; Qt geometry is logical
        dpr = QApplication.primaryScreen().devicePixelRatio()
        U32.SetWindowPos(self.hwnd, None, int(g.x() * dpr), int(g.y() * dpr),
                         int(g.width() * dpr), int(g.height() * dpr), 0x0004 | 0x0010)
        if self._full:
            U32.SetWindowRgn(self.hwnd, None, True)
        else:
            round_hwnd(self.hwnd, g.width(), g.height(), self._radius() * 2)
        # pin = always on top (0x0001 NOSIZE | 0x0002 NOMOVE | 0x0010 NOACTIVATE)
        want = -1 if self._pinned else -2
        if getattr(self, "_tm", None) != want:
            U32.SetWindowPos(self.hwnd, want, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
            self._tm = want
        self._place_overlays()

    def _place_overlays(self):
        g = self._geo
        scr = QApplication.primaryScreen().availableGeometry()
        self.pin_frame.setGeometry(g)
        self.pin_frame.radius = self._radius()
        # window controls float above the top edge (inside it in fullscreen)
        ty = g.y() + 6 if self._full else g.y() - self.topbar.height() - 6
        if ty < scr.top() + 2: ty = g.y() + 6
        self.topbar.move(g.x() + (g.width() - self.topbar.width()) // 2, ty)
        ay2 = g.y() + 6 if self._full else g.y() - self.toparrow.height() - 6
        if ay2 < scr.top() + 2: ay2 = g.y() + 6
        self.toparrow.move(g.x() + (g.width() - self.toparrow.width()) // 2, ay2)
        # curved grab-band hugs the top-right corner curve
        r = self._radius()
        h = self.handles[0]
        h.radius = r
        h.move(g.x() + g.width() - r, g.y() + r - h.height())
        h.update()
        ay = g.y() + (g.height() - self.arrow.height()) // 2
        ay = max(scr.top() + 4, min(ay, scr.bottom() - self.arrow.height() - 4))
        # arrow + button bar stay OUTSIDE the phone's right edge in every mode
        ax = g.right() + 2
        if ax + self.arrow.width() > scr.right():
            ax = g.right() - self.arrow.width() - 2
        self.arrow.move(ax, ay)
        if self._full:
            s = QApplication.primaryScreen().geometry()
            self.caption.move(s.right() - self.caption.width() - 10, s.top() + 10)
        if self.status.isVisible():
            self.status.move(g.x() + (g.width() - self.status.width()) // 2,
                             g.bottom() - self.status.height() - 14)
        self._place_bar()

    def _place_bar(self):
        if not self._bar_on: return
        scr = QApplication.primaryScreen().availableGeometry()
        g = self._geo
        x = self.arrow.x() + self.arrow.width() + 6
        if x + self.bar.width() > scr.right() - 4:
            x = scr.right() - self.bar.width() - 4
        y = g.y() + max(44, (g.height() - self.bar.height()) // 2)
        y = max(scr.top() + 4, min(y, scr.bottom() - self.bar.height() - 4))
        self.bar.move(x, y)

    def _sync_overlays(self):
        if self.closing or not self._visible: return
        # status pill is independent - visible whenever there is something to say
        if self._status_text:
            self.status.show()
            self.status.move(self._geo.x() + (self._geo.width() - self.status.width()) // 2,
                             self._geo.bottom() - self.status.height() - 14)
        else:
            self.status.hide()
        if not self._placed or not self.hwnd:
            for w in (self.topbar, self.toparrow, self.caption, self.bar,
                      *self.handles, self.arrow, self.pin_frame): w.hide()
            return
        if U32.IsIconic(self.hwnd):
            for w in (self.topbar, self.toparrow, self.caption, self.bar,
                      *self.handles, self.arrow, self.status, self.pin_frame): w.hide()
            return
        # controls are always visible while the mirror is open
        self.arrow.show()
        if self._full:
            # Windows-style: no top bar over the phone; caption buttons top-right
            self.topbar.hide(); self.toparrow.hide(); self.caption.show()
            for h in self.handles: h.hide()
        else:
            self.caption.hide()
            for h in self.handles: h.show()
            if self._top_on:
                self.topbar.show(); self.toparrow.hide()
            else:
                self.toparrow.show(); self.topbar.hide()
        if self._bar_on: self.bar.show()
        if self._pinned:
            self.pin_frame.show()
        else:
            self.pin_frame.hide()
        self._place_overlays()
        # controls are owned by the scrcpy window (see _own_overlays), so they
        # live in exactly the same z-order band as the phone screen: above it,
        # but behind any other app the user brings to the front. Re-assert the
        # ownership in case a native window was recreated, and keep the outline
        # directly above the screen (below the buttons).
        self._own_overlays()
        # stack the whole control group directly above the phone window, in the
        # same z-band: above the screen, below any app the user brings to front,
        # topmost exactly when the phone is pinned. (SetWindowPos(x, H) places x
        # BELOW H, so insert against the window currently above the phone.)
        prev = U32.GetWindow(self.hwnd, 3)  # GW_HWNDPREV
        for w in (self.status, self.caption, self.topbar, self.toparrow, self.bar,
                  self.arrow, self.pin_frame, *self.handles):
            if w.isVisible():
                h = int(w.winId())
                U32.SetWindowPos(h, prev if prev else 0, 0, 0, 0, 0,
                                 0x0001 | 0x0002 | 0x0010)
                prev = h

    def _tick(self):
        if self.closing or not self.hwnd: return
        # geometry watchdog: scrcpy resizes/moves its own window on device rotation
        # (sometimes to a tiny rect); re-assert our geometry so the phone screen and
        # the floating controls never drift apart
        if (self._placed and not self._drag and not self._es
                and not U32.IsIconic(self.hwnd)
                and time.time() >= self._hold_until):
            dpr = QApplication.primaryScreen().devicePixelRatio()
            r = wintypes.RECT()
            if U32.GetWindowRect(self.hwnd, ctypes.byref(r)):
                ex, ey = int(self._geo.x() * dpr), int(self._geo.y() * dpr)
                ew, eh = int(self._geo.width() * dpr), int(self._geo.height() * dpr)
                if (abs(r.left - ex) > 3 or abs(r.top - ey) > 3
                        or abs((r.right - r.left) - ew) > 3
                        or abs((r.bottom - r.top) - eh) > 3):
                    self._apply()
        if self._full and self.backdrop.isVisible():
            U32.SetWindowPos(int(self.backdrop.winId()), 1, 0, 0, 0, 0,
                             0x0001 | 0x0002 | 0x0010)
        self._sync_overlays()

    def _set_status(self, text, color=DIM):
        self._status_text = text
        if not text:
            self.status.hide(); return
        self.status.setText(text)
        self.status.setStyleSheet(f"background: #151b23; color: {color}; "
                                  f"font-size: 12px; padding: 6px 14px; border-radius: 13px;")
        self.status.adjustSize()
        round_hwnd(int(self.status.winId()), self.status.width(), self.status.height(), 26)
        self._sync_overlays()

    # ---- interaction ----
    def toggle_pin(self):
        self._pinned = not self._pinned
        if self._pinned:
            self.b_pin.setStyleSheet(f"background: {ACCENT}; color: #06130b; border-radius: 18px;")
            self.b_pin.setToolTip("Unpin: stop keeping on top")
            msg = "\U0001F4CC Pinned — phone stays on top of other windows"
        else:
            self.b_pin.setStyleSheet("")
            self.b_pin.setToolTip("Pin: keep window on top")
            msg = "Unpinned — phone behaves like a normal window"
        self._set_status(msg, ACCENT if self._pinned else DIM)
        QTimer.singleShot(1800, self, lambda: None if self.closing else
                          (self._set_status("") if self._status_text == msg else None))
        self._apply()
        self._sync_overlays()

    def toggle_top(self):
        self._top_on = not self._top_on
        self._sync_overlays()

    def toggle_bar(self):
        self._bar_on = not self._bar_on
        self.arrow_lbl.setText("\u2039" if self._bar_on else "\u203a")
        if not self._bar_on:
            self.bar.hide(); return
        self._place_bar()
        round_hwnd(int(self.bar.winId()), self.bar.width(), self.bar.height(), 40)
        target = self.bar.pos()
        self.bar.move(target.x() + 24, target.y())
        self.bar.show()
        a = QPropertyAnimation(self.bar, b"pos", self)
        a.setDuration(170); a.setStartValue(self.bar.pos()); a.setEndValue(target)
        a.setEasingCurve(QEasingCurve.OutCubic); a.start()

    def toggle_full(self):
        if self._full:
            self._full = False
            self._taskbar(True)
            self.backdrop.hide()
            self._geo = QRect(self._normal_geo)
        else:
            self._normal_geo = QRect(self._geo)
            self._full = True
            self._taskbar(False)
            s = QApplication.primaryScreen().geometry()
            if s.width() / s.height() > self.aspect:
                h = s.height(); w = int(h * self.aspect)
            else:
                w = s.width(); h = int(w / self.aspect)
            self._geo = QRect(s.x() + (s.width() - w) // 2, s.y() + (s.height() - h) // 2, w, h)
            self.backdrop.setGeometry(s)
            self.backdrop.show()
            # backdrop must never cover the phone: keep it at the very bottom
            U32.SetWindowPos(int(self.backdrop.winId()), 1, 0, 0, 0, 0,
                             0x0001 | 0x0002 | 0x0010)
        self._apply()
        self.raise_()
        self._sync_overlays()

    def _taskbar(self, show):
        for cls in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            h = U32.FindWindowW(cls, None)
            if h: U32.ShowWindow(h, 5 if show else 0)

    def _drag_press(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = (e.globalPosition().toPoint(), QPoint(self._geo.topLeft()))
            self._ta_moved = False

    def _drag_move(self, e):
        if self._drag and e.buttons() & Qt.LeftButton:
            d = e.globalPosition().toPoint() - self._drag[0]
            if abs(d.x()) + abs(d.y()) > 4: self._ta_moved = True
            self._geo.moveTopLeft(self._drag[1] + d)
            self._apply()

    def _toparrow_press(self, e):
        self._drag_press(e)

    def _toparrow_release(self, e):
        moved = getattr(self, "_ta_moved", False)
        self._drag = None
        if not moved: self.toggle_top()

    def _edge_start(self, ed, p):
        self._es = (p, QRect(self._geo), ed)

    def _edge_end(self):
        self._es = None

    def _edge_drag(self, p):
        if not self._es: return
        p0, g0, ed = self._es
        d = p - p0
        dx, dy = d.x(), d.y()
        a = self.aspect
        w, h, x, y = g0.width(), g0.height(), g0.x(), g0.y()
        nw = w - dx if "l" in ed else (w + dx if "r" in ed else None)
        nh = h - dy if "t" in ed else (h + dy if "b" in ed else None)
        if nw is not None and nh is not None:
            if abs(nw - w) / max(1, w) >= abs(nh - h) / max(1, h): nh = nw / a
            else: nw = nh * a
        elif nw is not None: nh = nw / a
        elif nh is not None: nw = nh * a
        else: return
        nw, nh = self._fit_size(nw, nh)
        nx = x + (w - nw) if "l" in ed else x
        ny = y + (h - nh) if "t" in ed else y
        # never drag the window off-screen
        scr = QApplication.primaryScreen().availableGeometry()
        nx = max(scr.x() + 2, min(nx, scr.right() - nw - 2))
        ny = max(scr.y() + 2, min(ny, scr.bottom() - nh - 2))
        self._geo = QRect(nx, ny, nw, nh)
        self._apply()

    # ---- mouse hook: border-drag / Alt+drag moves the window ----
    def _move_zone(self, px, py):
        """True when a press at this physical point should move the window:
        on the opaque border lip, or Alt held over the screen. The hit-test
        keeps it inactive when another app (or our own controls) cover the
        point, so the cursor never flickers over foreign windows."""
        if not self._placed or not self.hwnd or self.closing or self._full:
            return False
        if U32.IsIconic(self.hwnd): return False
        r = wintypes.RECT()
        if not U32.GetWindowRect(self.hwnd, ctypes.byref(r)): return False
        if not (r.left <= px < r.right and r.top <= py < r.bottom): return False
        if U32.WindowFromPoint(wintypes.POINT(px, py)) != self.hwnd: return False
        T = 12  # border lip thickness, physical px
        border = (px - r.left < T or r.right - px < T
                  or py - r.top < T or r.bottom - py < T)
        alt = bool(U32.GetAsyncKeyState(0x12) & 0x8000)
        return border or alt

    def _mouse_hook(self, nCode, wParam, lParam):
        if nCode >= 0 and self.hwnd and not self.closing:
            ms = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
            px, py = ms.pt.x, ms.pt.y
            # SetCursorPos below re-injects a move at the same point; skip it
            if wParam == 0x200 and (px, py) == self._mv_last:
                return 1 if self._mv else U32.CallNextHookEx(None, nCode, wParam, lParam)
            if self._mv:
                if wParam == 0x200:  # WM_MOUSEMOVE
                    self._mv_last = (px, py)
                    dpr = QApplication.primaryScreen().devicePixelRatio()
                    p0, g0 = self._mv
                    d = QPoint(int((px - p0.x()) / dpr), int((py - p0.y()) / dpr))
                    self._geo.moveTopLeft(g0.topLeft() + d)
                    self._apply()
                    # we swallow the event, so move the cursor ourselves or it
                    # would freeze in place while the window follows the drag
                    U32.SetCursorPos(px, py)
                    U32.SetCursor(self._move_cursor)
                    return 1
                if wParam in (0x201, 0x202):  # L down / up
                    if wParam == 0x202:
                        self._mv = None; self._drag = None; self._mv_last = None
                    return 1
            elif wParam in (0x200, 0x201) and not self._es and not self._drag:
                if self._move_zone(px, py):
                    if wParam == 0x200:
                        self._mv_last = (px, py)
                        U32.SetCursorPos(px, py)
                        U32.SetCursor(self._move_cursor)
                    else:
                        self._mv = (QPoint(px, py), QRect(self._geo))
                        self._drag = self._mv  # pause the geometry watchdog
                        self._mv_last = (px, py)
                        U32.SetCursor(self._move_cursor)
                    return 1
        return U32.CallNextHookEx(None, nCode, wParam, lParam)

    # ---- device state ----
    def _poll_orient(self):
        if self.closing or self.proc is None: return
        def work():
            out = adb("shell", "dumpsys", "window", "displays", serial=self.serial, timeout=5)
            m = re.search(r"cur=(\d+)x(\d+)", out)
            if m:
                a = int(m.group(1)) / int(m.group(2))
                if abs(a - self.aspect) > 0.03:
                    QTimer.singleShot(0, self, lambda: self._set_aspect(a))
        POOL.start(Job(work))

    def _radius(self):
        # iPhone-style rounded corners, scaled with the window width
        return max(24, int(self._geo.width() * 0.12))

    def _fit_size(self, w, h):
        # keep the aspect exact, bound the long edge to a sane min/max
        a = self.aspect
        scr = QApplication.primaryScreen().availableGeometry()
        if w / h > a: w = h * a
        else: h = w / a
        L = max(w, h)
        if L < 260:
            s = 260 / L; w *= s; h *= s
        if w > scr.width() - 60: w = scr.width() - 60; h = w / a
        if h > scr.height() - 80: h = scr.height() - 80; w = h * a
        return int(w), int(h)

    def _set_aspect(self, a):
        if self.closing or abs(a - self.aspect) <= 0.03: return
        self.aspect = a
        # let scrcpy finish its own rotation resize before we re-assert geometry
        self._hold_until = time.time() + 0.7
        scr = QApplication.primaryScreen().availableGeometry()
        g = self._normal_geo if self._full else self._geo
        # orientation flip: keep the LONG edge the same size so the window neither
        # blows up nor collapses; short edge follows the new aspect
        L = max(g.width(), g.height())
        w, h = (L, L / a) if a >= 1 else (L * a, L)
        w, h = self._fit_size(w, h)
        cx, cy = g.center().x(), g.center().y()
        nx = max(scr.x() + 4, min(cx - w // 2, scr.right() - w - 4))
        ny = max(scr.y() + 40, min(cy - h // 2, scr.bottom() - h - 4))
        self._normal_geo = QRect(nx, ny, w, h)
        if self._full:
            s = QApplication.primaryScreen().geometry()
            if s.width() / s.height() > a:
                fh = s.height(); fw = int(fh * a)
            else:
                fw = s.width(); fh = int(fw / a)
            self._geo = QRect(s.x() + (s.width() - fw) // 2, s.y() + (s.height() - fh) // 2, fw, fh)
        else:
            self._geo = QRect(self._normal_geo)
        self._apply()

    def _alive(self):
        if self.closing or self.proc is None: return
        if self.proc.poll() is not None:
            self.t_alive.stop()
            try: self._log.close()
            except Exception: pass
            if self._full:
                self._full = False
                self._taskbar(True)
                self.backdrop.hide()
                self._geo = QRect(self._normal_geo)
            POOL.start(Job(self._check_reconnect))

    # ---- hardware actions ----
    def key(self, code):
        adb("shell", "input", "keyevent", str(code), serial=self.serial)
    def act_power(self):
        out = adb("shell", "dumpsys", "power", serial=self.serial)
        awake = "mWakefulness=Awake" in out
        adb("shell", "input", "keyevent", "26" if awake else "224", serial=self.serial)
    def act_rotate(self):
        if self._rot_busy: return
        self._rot_busy = True
        def work():
            try:
                out = adb("shell", "dumpsys", "window", "displays", serial=self.serial, timeout=5)
                m = re.search(r"cur=(\d+)x(\d+)", out)
                portrait = int(m.group(2)) >= int(m.group(1)) if m else True
                nxt = "1" if portrait else "0"
                # `settings put system` is blocked on some OEMs (Realme/ColorOS).
                # `wm set-user-rotation lock` alone is ignored there; enabling
                # fix-to-user-rotation forces the display to honour it instantly.
                # The lock stays until the mirror closes (auto-rotate restored then).
                adb("shell", "wm", "set-fix-to-user-rotation", "enabled", serial=self.serial)
                adb("shell", "wm", "set-user-rotation", "lock", nxt, serial=self.serial)
                self.rotated = True
                time.sleep(0.7)
                out2 = adb("shell", "dumpsys", "window", "displays", serial=self.serial, timeout=5)
                m2 = re.search(r"cur=(\d+)x(\d+)", out2)
                if m2 and (int(m2.group(2)) >= int(m2.group(1))) == portrait:
                    adb("shell", "input", "keyevent", "224", serial=self.serial)
            finally:
                self._rot_busy = False
            QTimer.singleShot(500, self, self._poll_orient)
        POOL.start(Job(work))
    # ---- phone screen off / on (mirror keeps running) ----
    def _sync_screen_btn(self):
        if self._screen_off:
            self.b_screen.setText("\u2600")  # sun: tap to turn the screen on
            self.b_screen.setToolTip("Turn the phone screen on")
        else:
            self.b_screen.setText("\U0001F319")  # moon: tap to turn it off
            self.b_screen.setToolTip("Turn the phone screen off — mirror keeps running")

    def act_screen(self):
        if self.closing or self.proc is None: return
        self._screen_off = not self._screen_off
        self._sync_screen_btn()
        # scrcpy ignores synthetic keypresses on some systems, so the reliable
        # way to drive its screen-power control is to (re)start it with/without
        # --turn-screen-off (same server-side call as the Alt+O shortcut).
        # _launch wakes the phone first, then applies the flag.
        if self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=2)
            except Exception: self.proc.kill()
        try: self._log.close()
        except Exception: pass
        self._relaunch()
        self._toast("Screen off — mirror keeps running" if self._screen_off
                    else "Screen on", ACCENT)

    # ---- audio routing ----
    def _sync_audio_btn(self):
        if self.audio_mode == "pc":
            self.b_audio.setText("\U0001F50A")  # speaker
            tip = "Audio: PC — click to play on the phone"
            if self.sdk < 30:
                tip += " (PC audio needs Android 11+; sound stays on the phone)"
        else:
            self.b_audio.setText("\U0001F4F1")  # phone
            tip = "Audio: phone — click to play on the PC"
        self.b_audio.setToolTip(tip)

    def _toast(self, msg, color=DIM):
        self._set_status(msg, color)
        QTimer.singleShot(2600, self, lambda: None if self.closing else
                          (self._set_status("") if self._status_text == msg else None))

    def set_audio_mode(self, mode):
        if self.closing or mode == self.audio_mode: return
        was_fwd = self.audio_mode == "pc" and self.sdk >= 30
        self.audio_mode = mode
        s = load_settings(); s["audio"] = mode; save_settings(s)
        self._sync_audio_btn()
        now_fwd = mode == "pc" and self.sdk >= 30
        if mode == "pc" and self.sdk < 30:
            self._toast("PC audio needs Android 11+ — sound stays on the phone", "#ffb020")
        if was_fwd == now_fwd:
            return  # effective routing unchanged (old phone) - no restart needed
        # restart the mirror so the new routing takes effect immediately
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=2)
            except Exception: self.proc.kill()
        try: self._log.close()
        except Exception: pass
        self._relaunch()
        self._toast("Audio \u2192 " + ("PC \U0001F50A" if mode == "pc"
                                       else "phone \U0001F4F1"), ACCENT)

    def act_audio(self):
        self.set_audio_mode("pc" if self.audio_mode == "phone" else "phone")

# ---------------- device card ----------------
class DeviceCard(QFrame):
    def __init__(self, serial, info, open_fn, is_open, stop_fn=None):
        super().__init__()
        self.setObjectName("card"); self.setFixedSize(230, 352 if is_open else 310)
        v = QVBoxLayout(self); v.setContentsMargins(18, 20, 18, 18); v.setSpacing(6)
        icon = QLabel(); icon.setPixmap(phone_pixmap(64, 84)); icon.setAlignment(Qt.AlignCenter)
        v.addWidget(icon)
        state = info["state"]
        model = info.get("model") or serial
        name = QLabel(model); name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet("font-size:16px; font-weight:600;"); name.setWordWrap(True)
        v.addWidget(name)
        sub = info.get("brand", "")
        if info.get("android"): sub += f"  \u2022  Android {info['android']}"
        s = QLabel(sub.strip(" \u2022")); s.setAlignment(Qt.AlignCenter)
        s.setStyleSheet(f"color:{DIM}; font-size:12px;"); v.addWidget(s)
        ser = QLabel(serial); ser.setAlignment(Qt.AlignCenter)
        ser.setStyleSheet(f"color:{DIM}; font-size:10px;"); v.addWidget(ser)
        v.addStretch()
        if state == "device":
            pill = QLabel("\u25cf Connected"); pill.setStyleSheet(f"color:{ACCENT}; font-size:12px;")
        elif state == "unauthorized":
            pill = QLabel("\u25cf Tap \u201cAllow USB debugging\u201d on the phone")
            pill.setStyleSheet("color:#f0b429; font-size:11px;"); pill.setWordWrap(True)
        else:
            pill = QLabel(f"\u25cf {state.capitalize()} \u2014 reconnect cable")
            pill.setStyleSheet("color:#ff6b6b; font-size:11px;"); pill.setWordWrap(True)
        pill.setAlignment(Qt.AlignCenter); v.addWidget(pill)
        btn = QPushButton("Open mirror" if not is_open else "Focus window")
        btn.setObjectName("primary"); btn.setEnabled(state == "device")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: open_fn(serial, info))
        v.addWidget(btn)
        if is_open and stop_fn:
            stop = QPushButton("Stop mirroring")
            stop.setObjectName("ghost"); stop.setCursor(Qt.PointingHandCursor)
            stop.setToolTip("End the stream and close the phone window")
            stop.clicked.connect(lambda: stop_fn(serial))
            v.addWidget(stop)

# ---------------- setup guide ----------------
class SetupGuide(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("card"); self.setMaximumWidth(640)
        v = QVBoxLayout(self); v.setContentsMargins(28, 24, 28, 24); v.setSpacing(10)
        t = QLabel("No phone detected yet"); t.setStyleSheet("font-size:18px; font-weight:600;")
        v.addWidget(t)
        sub = QLabel("Follow these steps once \u2014 detection is automatic afterwards.")
        sub.setStyleSheet(f"color:{DIM};"); v.addWidget(sub)
        steps = [
            ("1", "Enable Developer options", "On the phone: Settings \u2192 About phone \u2192 tap \u201cBuild number\u201d 7 times."),
            ("2", "Turn on USB debugging", "Settings \u2192 System \u2192 Developer options \u2192 enable \u201cUSB debugging\u201d."),
            ("3", "Connect with a USB cable", "Use a data cable (not charge-only). If asked on the phone, choose \u201cFile transfer\u201d mode."),
            ("4", "Allow the computer", "A prompt \u201cAllow USB debugging?\u201d appears on the phone \u2014 tick \u201cAlways allow\u201d and tap Allow."),
        ]
        for num, head, body in steps:
            row = QHBoxLayout(); row.setSpacing(12)
            n = QLabel(num); n.setFixedSize(28, 28); n.setAlignment(Qt.AlignCenter)
            n.setStyleSheet(f"background:{CARD2}; border:1px solid {BORDER}; border-radius:14px; color:{ACCENT}; font-weight:600;")
            row.addWidget(n, 0, Qt.AlignTop)
            col = QVBoxLayout(); col.setSpacing(2)
            h = QLabel(head); h.setStyleSheet("font-weight:600;"); col.addWidget(h)
            b = QLabel(body); b.setStyleSheet(f"color:{DIM};"); b.setWordWrap(True); col.addWidget(b)
            row.addLayout(col, 1); v.addLayout(row)
        tip = QLabel("Still nothing? Try another cable or USB port, install your phone brand's USB driver, "
                     "or in Developer options tap \u201cRevoke USB debugging authorizations\u201d and reconnect.")
        tip.setWordWrap(True); tip.setStyleSheet(f"color:{DIM}; font-size:12px; background:{CARD2}; border-radius:10px; padding:10px;")
        v.addWidget(tip)

# ---------------- main window ----------------
# ---------------- settings dialog ----------------
class SettingsDialog(QDialog):
    def __init__(self, parent=None, on_change=None):
        super().__init__(parent)
        self.on_change = on_change
        self._update = None
        self.setWindowTitle(f"{APP_NAME} — Settings")
        self.setWindowIcon(app_icon())
        self.setFixedSize(470, 600)
        self.setStyleSheet(STYLE + f"""
            QFrame#opt {{ background: {CARD2}; border: 2px solid {BORDER}; border-radius: 14px; }}
            QFrame#opt:hover {{ border-color: {DIM}; }}
            QFrame#optsel {{ background: #10241a; border: 2px solid {ACCENT}; border-radius: 14px; }}
            QPushButton#link {{ background: transparent; border: none; color: {ACCENT};
                font-size: 12px; padding: 2px 4px; }}
            QPushButton#link:hover {{ color: #5fe89d; }}
        """)
        v = QVBoxLayout(self); v.setContentsMargins(24, 20, 24, 18); v.setSpacing(9)
        t = QLabel("Settings"); t.setStyleSheet("font-size:18px; font-weight:700;")
        v.addWidget(t)
        a = QLabel("Audio output — tap to select"); a.setStyleSheet("font-size:13px; font-weight:600;")
        v.addWidget(a)
        self.opts = {}
        for key, icon, name, desc in (
                ("phone", "\U0001F4F1", "Phone", "Sound plays on the phone (default)"),
                ("pc", "\U0001F4BB", "PC", "Sound plays on this PC — needs Android 11+")):
            f = QFrame(); f.setObjectName("opt"); f.setFixedHeight(58)
            f.setCursor(Qt.PointingHandCursor)
            h = QHBoxLayout(f); h.setContentsMargins(14, 6, 14, 6); h.setSpacing(12)
            ic = QLabel(icon); ic.setStyleSheet("font-size:22px; background:transparent; border:none;")
            h.addWidget(ic)
            tv = QVBoxLayout(); tv.setSpacing(2)
            nm = QLabel(name); nm.setStyleSheet("font-size:14px; font-weight:600; background:transparent; border:none;")
            ds = QLabel(desc); ds.setStyleSheet(f"color:{DIM}; font-size:11px; background:transparent; border:none;")
            tv.addWidget(nm); tv.addWidget(ds); h.addLayout(tv, 1)
            chk = QLabel(); chk.setFixedSize(24, 24); chk.setAlignment(Qt.AlignCenter)
            h.addWidget(chk)
            f.mousePressEvent = lambda e, k=key: self._select(k)
            v.addWidget(f)
            self.opts[key] = (f, nm, chk)
        note = QLabel("On phones older than Android 11 the sound always stays on the phone. "
                      "Changes apply to open mirrors immediately.")
        note.setWordWrap(True); note.setStyleSheet(f"color:{DIM}; font-size:11px;")
        v.addWidget(note)

        # ---- About ----
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet(f"background:{BORDER};")
        v.addWidget(line)
        ab = QLabel("About"); ab.setStyleSheet("font-size:13px; font-weight:600;")
        v.addWidget(ab)
        info = QLabel(f"{APP_NAME}  ·  version {APP_VERSION}\nDeveloper: {DEVELOPER}")
        info.setStyleSheet(f"color:{TEXT}; font-size:12px;")
        v.addWidget(info)
        links = QHBoxLayout(); links.setSpacing(6)
        b_prof = QPushButton("GitHub profile"); b_prof.setObjectName("link")
        b_prof.setCursor(Qt.PointingHandCursor)
        b_prof.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PROFILE_URL)))
        b_repo = QPushButton("Project repository"); b_repo.setObjectName("link")
        b_repo.setCursor(Qt.PointingHandCursor)
        b_repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        links.addWidget(b_prof); links.addWidget(b_repo); links.addStretch()
        v.addLayout(links)
        upd = QHBoxLayout(); upd.setSpacing(8)
        self.b_check = QPushButton("Check for update"); self.b_check.setObjectName("ghost")
        self.b_check.setCursor(Qt.PointingHandCursor)
        self.b_check.clicked.connect(self._check_update)
        upd.addWidget(self.b_check)
        self.b_install = QPushButton("Download && install"); self.b_install.setObjectName("primary")
        self.b_install.setCursor(Qt.PointingHandCursor); self.b_install.hide()
        self.b_install.clicked.connect(self._download_install)
        upd.addWidget(self.b_install); upd.addStretch()
        v.addLayout(upd)
        self.upd_lbl = QLabel(""); self.upd_lbl.setWordWrap(True)
        self.upd_lbl.setStyleSheet(f"color:{DIM}; font-size:11px;")
        v.addWidget(self.upd_lbl)

        v.addStretch()
        row = QHBoxLayout(); row.addStretch()
        ok = QPushButton("Done"); ok.setObjectName("primary")
        ok.setCursor(Qt.PointingHandCursor); ok.clicked.connect(self.accept)
        row.addWidget(ok); v.addLayout(row)
        self._select(audio_setting(), save=False)

    def _select(self, key, save=True):
        for k, (f, nm, chk) in self.opts.items():
            on = k == key
            f.setObjectName("optsel" if on else "opt")
            f.style().unpolish(f); f.style().polish(f)
            nm.setStyleSheet(f"font-size:14px; font-weight:600; background:transparent; "
                             f"border:none; color:{ACCENT if on else TEXT};")
            chk.setText("\u2713" if on else "")
            chk.setStyleSheet(f"background:{ACCENT if on else CARD}; "
                              f"color:{'#06130b' if on else DIM}; border-radius:12px; "
                              f"font-size:13px; font-weight:700;")
        if save:
            s = load_settings(); s["audio"] = key; save_settings(s)
            if self.on_change:
                self.on_change(key)

    # ---- update checking ----
    def _check_update(self):
        self.b_check.setEnabled(False)
        self.b_install.hide()
        self.upd_lbl.setStyleSheet(f"color:{DIM}; font-size:11px;")
        self.upd_lbl.setText("Checking for updates…")
        def work():
            try:
                rel = fetch_latest_release()
                err = None
            except Exception as e:
                rel, err = None, str(e)
            QTimer.singleShot(0, self, lambda: self._update_result(rel, err))
        POOL.start(Job(work))

    def _update_result(self, rel, err):
        self.b_check.setEnabled(True)
        if err or not rel or not rel.get("version"):
            self.upd_lbl.setStyleSheet("color:#f0b429; font-size:11px;")
            self.upd_lbl.setText("Couldn't check for updates. Check your internet connection.")
            return
        self._update = rel
        if _ver_tuple(rel["version"]) > _ver_tuple(APP_VERSION):
            self.upd_lbl.setStyleSheet(f"color:{ACCENT}; font-size:11px;")
            self.upd_lbl.setText(f"Update available: {rel['tag']}  (you have {APP_VERSION}).")
            self.b_install.show()
        else:
            self.upd_lbl.setStyleSheet(f"color:{ACCENT}; font-size:11px;")
            self.upd_lbl.setText(f"You're using the latest version ({APP_VERSION}).")

    def _download_install(self):
        rel = self._update
        if not rel or not rel.get("asset_url"):
            self.upd_lbl.setText("No downloadable file found in the latest release.")
            return
        self.b_install.setEnabled(False); self.b_check.setEnabled(False)
        self.upd_lbl.setStyleSheet(f"color:{DIM}; font-size:11px;")
        self.upd_lbl.setText("Downloading update… 0%")
        import tempfile
        dest = os.path.join(tempfile.gettempdir(), rel["asset_name"])
        def prog(done, total):
            pct = int(done * 100 / total)
            QTimer.singleShot(0, self, lambda: self.upd_lbl.setText(f"Downloading update… {pct}%"))
        def work():
            try:
                download_file(rel["asset_url"], dest, prog)
                err = None
            except Exception as e:
                err = str(e)
            QTimer.singleShot(0, self, lambda: self._install_downloaded(dest, err, rel))
        POOL.start(Job(work))

    def _install_downloaded(self, dest, err, rel):
        self.b_check.setEnabled(True)
        if err:
            self.b_install.setEnabled(True)
            self.upd_lbl.setStyleSheet("color:#f0b429; font-size:11px;")
            self.upd_lbl.setText("Download failed. Check your connection and try again.")
            return
        self.upd_lbl.setStyleSheet(f"color:{ACCENT}; font-size:11px;")
        if rel.get("is_setup"):
            self.upd_lbl.setText("Download complete — launching the installer…")
            subprocess.Popen([dest], creationflags=NO_WINDOW)
        else:
            self.upd_lbl.setText(f"Downloaded to {dest}")
            os.startfile(os.path.dirname(dest))
        self.b_install.hide()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(900, 640)
        self.windows = {}
        self.last_sig = None

        central = QWidget(); self.setCentralWidget(central)
        v = QVBoxLayout(central); v.setContentsMargins(28, 22, 28, 18); v.setSpacing(14)
        head = QHBoxLayout()
        logo = QLabel(); logo.setPixmap(phone_pixmap(30, 38)); head.addWidget(logo)
        title = QLabel(APP_NAME); title.setStyleSheet("font-size:24px; font-weight:700;")
        head.addWidget(title); head.addStretch()
        self.scan_lbl = QLabel("\u25cf Scanning for phones\u2026")
        self.scan_lbl.setStyleSheet(f"color:{ACCENT}; font-size:12px;")
        head.addWidget(self.scan_lbl)
        gear = QToolButton(); gear.setText("\u2699"); gear.setToolTip("Settings")
        gear.setCursor(Qt.PointingHandCursor)
        gear.setStyleSheet(f"QToolButton {{ background:{CARD2}; border:1px solid {BORDER}; "
                           f"border-radius:9px; color:{TEXT}; font-size:15px; padding:4px 9px; }} "
                           f"QToolButton:hover {{ border-color:{ACCENT}; }}")
        gear.clicked.connect(lambda: SettingsDialog(self, on_change=self._audio_changed).exec())
        head.addSpacing(8); head.addWidget(gear)
        v.addLayout(head)
        sub = QLabel("Pick a phone to mirror and control it from this PC. Multiple phones can run at the same time.")
        sub.setStyleSheet(f"color:{DIM};"); v.addWidget(sub)

        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget(); self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(16); self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.scroll.setWidget(self.grid_host); v.addWidget(self.scroll, 1)

        self.scanner = Scanner(); self.scanner.devices.connect(self.update_devices)
        self.scanner.start()
        self.pulse = QTimer(self); self.pulse.timeout.connect(self._pulse); self.pulse.start(700)
        self._pulse_on = True

    def _pulse(self):
        self._pulse_on = not self._pulse_on
        self.scan_lbl.setStyleSheet(f"color:{ACCENT if self._pulse_on else DIM}; font-size:12px;")

    def update_devices(self, devices):
        sig = tuple(sorted((s, i["state"], i["model"]) for s, i in devices.items()))
        open_sig = tuple(sorted(self.windows.keys()))
        if (sig, open_sig) == self.last_sig: return
        self.last_sig = (sig, open_sig)
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w: w.deleteLater()
        if not devices:
            self.grid.addWidget(SetupGuide(), 0, 0)
            self.scan_lbl.setText("\u25cf Scanning for phones\u2026")
            return
        n = sum(1 for i in devices.values() if i["state"] == "device")
        self.scan_lbl.setText(f"\u25cf {n} phone{'s' if n != 1 else ''} ready \u2014 live detection on")
        for idx, (serial, info) in enumerate(sorted(devices.items())):
            card = DeviceCard(serial, info, self.open_mirror, serial in self.windows,
                              self.stop_mirror)
            self.grid.addWidget(card, idx // 3, idx % 3)

    def open_mirror(self, serial, info):
        if serial in self.windows:
            w = self.windows[serial]; w.show(); w.raise_(); w.activateWindow(); return
        w = PhoneWindow(serial, info, self._mirror_closed)
        self.windows[serial] = w
        w.show()
        self.last_sig = None

    def stop_mirror(self, serial):
        w = self.windows.get(serial)
        if w: w.close()

    def _audio_changed(self, mode):
        # apply the new routing to every open mirror right away
        for w in list(self.windows.values()):
            w.set_audio_mode(mode)

    def _mirror_closed(self, serial):
        self.windows.pop(serial, None)
        self.last_sig = None

    def closeEvent(self, e):
        for w in list(self.windows.values()): w.close()
        self.scanner.stop(); self.scanner.wait(2000)
        super().closeEvent(e)

# ---------------- self test ----------------
def selftest():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    out = adb("devices", timeout=15)
    print("ADB DEVICES:\n" + out)
    serials = [l.split()[0] for l in out.splitlines()[1:] if len(l.split()) >= 2 and l.split()[1] == "device"]
    if "--mirror" in sys.argv and serials:
        s = serials[0]
        props = adb("shell", "getprop ro.product.model", serial=s).strip()
        win = PhoneWindow(s, {"model": props, "state": "device"}, lambda x: None)
        win._geo = QRect(120, 60, 361, 804)
        win._normal_geo = QRect(win._geo)
        win.show()
        def check1():
            print("PLACED:", win._placed, "hwnd:", win.hwnd, "proc alive:", win.proc.poll() is None,
                  "model:", props, "aspect:", round(win.aspect, 3))
            win.toggle_bar()
            win.toggle_top()
            QTimer.singleShot(1500, check2)
        def check2():
            import tempfile
            rep = os.path.join(tempfile.gettempdir(), "phonemirror_selftest.txt")
            with open(rep, "w", encoding="utf-8") as f:
                f.write(f"PLACED={win._placed} ALIVE={win.proc.poll() is None} "
                        f"BAR={win.bar.isVisible()} TOP={win.topbar.isVisible()} "
                        f"MODEL={props} ASPECT={round(win.aspect,3)} AUDIO={win.audio_mode}\n")
            print("BAR VISIBLE:", win.bar.isVisible(), "TOP VISIBLE:", win.topbar.isVisible())
            win.close(); app.quit()
        QTimer.singleShot(9000, check1)
        app.exec()
    else:
        print("SELFTEST OK, devices:", serials)

def main():
    if "--selftest" in sys.argv:
        selftest(); return
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())
    w = MainWindow(); w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()