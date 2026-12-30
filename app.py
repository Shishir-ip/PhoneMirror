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
                               QScrollArea, QFrame, QSizePolicy, QDialog, QSlider,
                               QComboBox, QLineEdit, QColorDialog, QFileDialog, QInputDialog)

APP_NAME = "PhoneMirror"
APP_VERSION = "1.3.0"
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
U32.IsZoomed.argtypes = [wintypes.HWND]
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
U32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
U32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
U32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
U32.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]

class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]
class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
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

# DeX uses a real Android launcher on the virtual display so the tablet home has
# a wallpaper, an app dock and a swipe-up app drawer (the bare AOSP secondary
# launcher renders blank on many OEM builds). Fossify Home is small, open-source
# and works on secondary displays without becoming the phone's default home.
DEX_LAUNCHER_PKG = "org.fossify.home"
DEX_LAUNCHER_ACT = "org.fossify.home/.activities.SplashActivity.Green"
DEX_LAUNCHER_MAIN = "org.fossify.home/.activities.MainActivity"

def launcher_apk():
    if getattr(sys, "frozen", False):
        p = os.path.join(sys._MEIPASS, "launcher", "fossify_home.apk")
        return p if os.path.exists(p) else ""
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "launcher", "fossify_home.apk"),
                 os.path.join(here, "bundle", "launcher", "fossify_home.apk"),
                 os.path.join(here, "fossify_home.apk")):
        if os.path.exists(cand):
            return cand
    return ""

ACCENT_DEFAULT = "#3ddc84"
ACCENT = ACCENT_DEFAULT
BG = "#0e1116"
CARD = "#161b22"
CARD2 = "#1d242e"
TEXT = "#e6edf3"
DIM = "#8b949e"
BORDER = "#2a313c"

def palette(theme="dark"):
    if theme == "light":
        return {"bg": "#eef1f5", "card": "#ffffff", "card2": "#f3f5f8",
                "text": "#1a222c", "dim": "#5c6672", "border": "#d4dae3",
                "panel": "#ffffff", "hover": "#e8edf3"}
    return {"bg": BG, "card": CARD, "card2": CARD2, "text": TEXT,
            "dim": DIM, "border": BORDER, "panel": "#151b23", "hover": "#232c38"}

def build_style(theme="dark"):
    p = palette(theme)
    return f"""
QWidget {{ background: {p['bg']}; color: {p['text']}; font-family: 'Segoe UI'; font-size: 13px; }}
QLabel {{ background: transparent; }}
QFrame#card {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 16px; }}
QFrame#card:hover {{ border: 1px solid {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; color: #06130b; font-weight: 600;
    border: none; border-radius: 10px; padding: 9px 18px; }}
QPushButton#primary:hover {{ background: #5fe89d; }}
QPushButton#primary:disabled {{ background: {p['card2']}; color: {p['dim']}; }}
QPushButton#ghost {{ background: {p['card2']}; color: {p['text']}; border: 1px solid {p['border']};
    border-radius: 10px; padding: 8px 14px; }}
QPushButton#ghost:hover {{ border-color: {ACCENT}; }}
QToolButton#hw {{ background: {p['card2']}; border: 1px solid {p['border']}; border-radius: 24px;
    color: {p['text']}; font-size: 17px; }}
QToolButton#hw:hover {{ border-color: {ACCENT}; background: {p['hover']}; }}
QToolButton#hw:pressed {{ background: {ACCENT}; color: #06130b; }}
QToolButton#tb {{ background: transparent; border: none; border-radius: 8px;
    color: {p['dim']}; font-size: 14px; padding: 4px 8px; }}
QToolButton#tb:hover {{ background: {p['card2']}; color: {p['text']}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: {p['bg']}; width: 8px; }}
QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 4px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QLineEdit {{ background: {p['card2']}; border: 1px solid {p['border']}; border-radius: 8px;
    padding: 6px 10px; color: {p['text']}; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QComboBox {{ background: {p['card2']}; border: 1px solid {p['border']}; border-radius: 8px;
    padding: 6px 10px; color: {p['text']}; }}
QComboBox QAbstractItemView {{ background: {p['card']}; color: {p['text']};
    selection-background-color: {p['card2']}; }}
QSlider::groove:horizontal {{ background: {p['border']}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 16px; margin: -6px 0; border-radius: 8px; }}
"""

STYLE = build_style("dark")

# ---------------- appearance / hotkey settings helpers ----------------
def accent_color():
    return load_settings().get("accent", ACCENT_DEFAULT)

def apply_accent():
    global ACCENT
    ACCENT = accent_color()

def appearance_setting():
    s = load_settings()
    return {
        "theme": s.get("theme", "dark"),
        "opacity": max(40, min(100, int(s.get("bar_opacity", 100)))),
        "button_size": s.get("button_size", "medium"),
        "border_width": max(0, min(8, int(s.get("border_width", 0)))),
        "border_color": s.get("border_color", accent_color()),
        "accent": s.get("accent", ACCENT_DEFAULT),
        "bar_side": s.get("bar_side", "right"),
        "corner_radius": max(0, min(30, int(s.get("corner_radius", 12)))),
    }

# ---------------- device nicknames ----------------
def nickname(serial):
    return load_settings().get("nicknames", {}).get(serial, "")

def set_nickname(serial, name):
    s = load_settings()
    nn = s.get("nicknames", {})
    if name.strip():
        nn[serial] = name.strip()
    else:
        nn.pop(serial, None)
    s["nicknames"] = nn
    save_settings(s)

def display_name(serial, info):
    return nickname(serial) or (info.get("model") or serial)

HOTKEY_ACTIONS = ("power", "volup", "voldown", "rotate", "screen")
HOTKEY_LABELS = {"power": "Power / wake", "volup": "Volume up", "voldown": "Volume down",
                 "rotate": "Rotate screen", "screen": "Screen off / on"}
HOTKEY_DEFAULTS = {"power": {"vk": 112, "mods": 0}, "volup": {"vk": 113, "mods": 0},
                   "voldown": {"vk": 114, "mods": 0}, "rotate": {"vk": 115, "mods": 0},
                   "screen": {"vk": 116, "mods": 0}}

def hotkey_settings():
    s = load_settings().get("hotkeys", {})
    out = {}
    for a in HOTKEY_ACTIONS:
        b = s.get(a, HOTKEY_DEFAULTS[a])
        out[a] = {"vk": int(b.get("vk", 0)), "mods": int(b.get("mods", 0))} if b else None
    return out

def vk_name(vk):
    if 112 <= vk <= 123: return f"F{vk - 111}"
    if 65 <= vk <= 90: return chr(vk)
    if 48 <= vk <= 57: return chr(vk)
    names = {32: "Space", 13: "Enter", 9: "Tab", 27: "Esc", 8: "Backspace",
             37: "Left", 38: "Up", 39: "Right", 40: "Down", 45: "Insert",
             46: "Delete", 36: "Home", 35: "End", 33: "PgUp", 34: "PgDn",
             19: "Pause", 144: "NumLock", 145: "ScrollLock"}
    return names.get(vk, f"Key {vk}")

def hotkey_text(b):
    if not b or not b.get("vk"): return "None"
    m = b.get("mods", 0)
    return ("Ctrl+" if m & 1 else "") + ("Alt+" if m & 2 else "") + \
           ("Shift+" if m & 4 else "") + vk_name(b["vk"])

def adb(*args, serial=None, timeout=8, binary=False):
    cmd = [ADB] + (["-s", serial] if serial else []) + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout,
                           creationflags=NO_WINDOW, cwd=BASE)
        return p.stdout if binary else p.stdout.decode("utf-8", "replace")
    except Exception:
        return b"" if binary else ""

def safe_name(serial):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", serial)

# ---------------- wireless (adb over Wi-Fi) ----------------
def wifi_tcpip(serial):
    """Switch a USB-connected phone's adbd to TCP mode (port 5555)."""
    out = adb("tcpip", "5555", serial=serial, timeout=12)
    return "restarting" in out.lower() or "tcp mode" in out.lower(), out.strip()

def wifi_ip(serial):
    out = adb("shell", "ip", "route", serial=serial, timeout=6)
    m = re.search(r"src (\d+\.\d+\.\d+\.\d+)", out)
    if m: return m.group(1)
    out = adb("shell", "ip", "-f", "inet", "addr", "show", "wlan0",
              serial=serial, timeout=6)
    m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", out)
    return m.group(1) if m else ""

def wifi_connect(hostport, tries=3):
    # The phone's Wi-Fi radio can doze with the screen off, so the first connect
    # may time out (cold ARP / power-save). Retry a few times before giving up.
    out = ""
    for i in range(max(1, tries)):
        out = adb("connect", hostport, timeout=15).strip()
        ok = "connected to" in out.lower() and "cannot" not in out.lower() \
             and "failed" not in out.lower()
        if ok:
            return True, out
        if i < tries - 1:
            time.sleep(1.5)
    return False, out

def wifi_pair(hostport, code):
    """Android 11+ wireless-debugging pairing. adb pair reads the code from stdin."""
    try:
        p = subprocess.Popen([ADB, "pair", hostport], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=NO_WINDOW, cwd=BASE)
        out, _ = p.communicate((code.strip() + "\n").encode(), timeout=25)
        txt = out.decode("utf-8", "replace").strip()
        return "successfully paired" in txt.lower(), txt
    except Exception as e:
        return False, str(e)

def wifi_disconnect(hostport):
    return adb("disconnect", hostport, timeout=8).strip()

def wifi_mdns_services():
    """Auto-discover wireless-debugging phones on the LAN via adb mDNS.
    Returns a list of (service_name, hostport) for connectable adb services."""
    out = adb("mdns", "services", timeout=8)
    found = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("list of"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        name, hostport = parts[0], parts[-1]
        # only adb connect services (not pairing-only _adb-tls-pairing)
        if "_adb-tls-connect" in name or re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", hostport):
            if re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", hostport):
                label = name.split("._")[0] if "._" in name else name
                found.append((label, hostport))
    # de-dup by hostport, keep first label
    seen, uniq = set(), []
    for label, hp in found:
        if hp not in seen:
            seen.add(hp); uniq.append((label, hp))
    return uniq

def battery_info(serial):
    """(level 0-100 or None, charging bool) from dumpsys battery."""
    out = adb("shell", "dumpsys", "battery", serial=serial, timeout=5)
    m = re.search(r"level:\s*(\d+)", out)
    if not m: return None, False
    level = max(0, min(100, int(m.group(1))))
    st = re.search(r"status:\s*(\d+)", out)
    charging = bool(st and st.group(1) in ("2", "5"))
    if not charging:
        charging = bool(re.search(r"(AC|USB|Wireless) powered:\s*true", out))
    return level, charging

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

def phone_pixmap(w, h, color=None):
    color = color or ACCENT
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
        self.bat_cache = {}   # serial -> (timestamp, level, charging)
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
                    info = {"state": state, "model": "", "brand": "", "android": "",
                            "sdk": "", "wireless": ":" in serial,
                            "battery": None, "charging": False}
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
                        # battery: refresh every 5 s so detection stays fast
                        ts, lvl, chg = self.bat_cache.get(serial, (0, None, False))
                        if time.time() - ts > 5:
                            lvl, chg = battery_info(serial)
                            self.bat_cache[serial] = (time.time(), lvl, chg)
                        info["battery"], info["charging"] = lvl, chg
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

# ---------------- customizable border around the phone ----------------
class BorderFrame(QWidget):
    """Click-through colored ring around the phone screen; width/color come
    from Settings -> Appearance."""
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.radius = 24
        self.width_px = 0
        self.color = ACCENT
    def paintEvent(self, e):
        if self.width_px <= 0: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(self.color)); pen.setWidthF(self.width_px)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        off = self.width_px / 2 + 0.5
        p.drawRoundedRect(QRectF(self.rect()).adjusted(off, off, -off, -off),
                          self.radius, self.radius)
        p.end()

# ---------------- OLE drag & drop: APK install / file push ----------------
CF_HDROP = 15
TYMED_HGLOBAL = 1
DROPEFFECT_COPY = 1

class FORMATETC(ctypes.Structure):
    _fields_ = [("cfFormat", ctypes.c_ushort), ("ptd", ctypes.c_void_p),
                ("dwAspect", ctypes.c_uint), ("lindex", ctypes.c_int),
                ("tymed", ctypes.c_uint)]

class STGMEDIUM(ctypes.Structure):
    _fields_ = [("tymed", ctypes.c_uint), ("hGlobal", ctypes.c_void_p),
                ("pUnkForRelease", ctypes.c_void_p)]

ole32 = ctypes.windll.ole32
shell32 = ctypes.windll.shell32
ole32.RegisterDragDrop.argtypes = [wintypes.HWND, ctypes.c_void_p]
ole32.RegisterDragDrop.restype = ctypes.c_long
ole32.RevokeDragDrop.argtypes = [wintypes.HWND]
ole32.RevokeDragDrop.restype = ctypes.c_long
ole32.ReleaseStgMedium.argtypes = [ctypes.POINTER(STGMEDIUM)]
shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, wintypes.LPWSTR, ctypes.c_uint]
shell32.DragQueryFileW.restype = ctypes.c_uint

_QI = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p,
                         ctypes.POINTER(ctypes.c_void_p))
_REF = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
_ENTER = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p,
                            ctypes.c_uint, wintypes.POINT, ctypes.POINTER(ctypes.c_uint))
_OVER = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_uint,
                           wintypes.POINT, ctypes.POINTER(ctypes.c_uint))
_LEAVE = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)
_DROP = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p,
                           ctypes.c_uint, wintypes.POINT, ctypes.POINTER(ctypes.c_uint))
_GETDATA = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
                              ctypes.POINTER(FORMATETC), ctypes.POINTER(STGMEDIUM))

class DropTarget:
    """Our own IDropTarget on the scrcpy window. scrcpy's built-in APK install
    silently fails on OEMs that restrict USB installs, so we handle drops
    ourselves: APKs -> adb install, everything else -> phone Download folder."""
    def __init__(self, on_files):
        self.on_files = on_files
        self._refs = 1
        self._cbs = []
        self._vt_arr = (ctypes.c_void_p * 7)(*self._build_vt())
        class _Obj(ctypes.Structure):
            _fields_ = [("lpVtbl", ctypes.POINTER(ctypes.c_void_p))]
        self._obj = _Obj()
        self._obj.lpVtbl = self._vt_arr
        self.ptr = ctypes.addressof(self._obj)

    def _build_vt(self):
        def qi(this, iid, ppv):
            ppv[0] = this; self._refs += 1; return 0
        def addref(this):
            self._refs += 1; return self._refs
        def release(this):
            self._refs -= 1; return self._refs
        def enter(this, pdata, keys, pt, peff):
            peff[0] = DROPEFFECT_COPY; return 0
        def over(this, keys, pt, peff):
            peff[0] = DROPEFFECT_COPY; return 0
        def leave(this):
            return 0
        def drop(this, pdata, keys, pt, peff):
            peff[0] = DROPEFFECT_COPY
            files = self._files_from(pdata)
            if files: self.on_files(files)
            return 0
        self._cbs = [_QI(qi), _REF(addref), _REF(release), _ENTER(enter),
                     _OVER(over), _LEAVE(leave), _DROP(drop)]
        return [ctypes.cast(cb, ctypes.c_void_p).value for cb in self._cbs]

    def _files_from(self, pdata):
        if not pdata: return []
        vt = ctypes.cast(pdata, ctypes.POINTER(ctypes.c_void_p))[0]
        slots = ctypes.cast(vt, ctypes.POINTER(ctypes.c_void_p))
        getdata = _GETDATA(slots[3])  # IDataObject::GetData
        fe = FORMATETC(CF_HDROP, None, 1, -1, TYMED_HGLOBAL)
        med = STGMEDIUM()
        if getdata(pdata, ctypes.byref(fe), ctypes.byref(med)) != 0 or not med.hGlobal:
            return []
        files = []
        try:
            n = shell32.DragQueryFileW(med.hGlobal, 0xFFFFFFFF, None, 0)
            for i in range(n):
                buf = ctypes.create_unicode_buffer(1024)
                if shell32.DragQueryFileW(med.hGlobal, i, buf, 1024):
                    files.append(buf.value)
        finally:
            ole32.ReleaseStgMedium(ctypes.byref(med))
        return files

# ---------------- phone window ----------------
class PhoneWindow(QObject):
    """Controls one mirrored phone. The scrcpy window IS the phone screen
    (rounded via a window region); all controls are separate floating windows.
    scrcpy geometry is only touched after its renderer is ready, and never
    reparented - both of those crash scrcpy."""

    def __init__(self, serial, info, on_closed, mode="mirror"):
        super().__init__()
        self.serial = serial
        self.info = info
        self.on_closed = on_closed
        self.mode = mode            # "mirror" = phone screen; "dex" = virtual tablet display
        # window registry key: one phone can run a mirror AND a DeX window at once
        self._key = serial if mode == "mirror" else serial + "::dex"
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
        self._droptarget = None
        self._drop_hr = None
        self._hw_buttons = []
        self._hotkeys = hotkey_settings()
        self._kb_hook = None
        self._kb_cb = None
        self._vd_id = None          # virtual-display id (DeX), parsed from scrcpy output
        self._dex_setup_done = False
        self._dex_watch_t = 0.0     # next launcher-watchdog check (DeX)
        self._dex_fixing = False    # a watchdog re-launch is in flight
        self._dex_left_at = None    # when the cursor last left the DeX window (auto-hide)
        self._dex_style = None      # saved window style for DeX fullscreen restore
        self._dex_norm_rect = None
        self._t_launch = time.time()
        self.title = f"PhoneMirror_{serial}_{os.getpid()}"
        self.model = display_name(serial, info)
        self.label = ("DeX · " if mode == "dex" else "") + self.model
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
        # DeX uses a fixed landscape tablet virtual display; mirror follows the
        # phone's real screen ratio.
        self.aspect = (1600 / 1000) if mode == "dex" else self._screen_aspect()

        scr = QApplication.primaryScreen().availableGeometry()
        if mode == "dex":
            w = min(1040, scr.width() - 120)
            h = int(w / self.aspect)
            if h > scr.height() - 120:
                h = scr.height() - 120; w = int(h * self.aspect)
        else:
            h = min(860, scr.height() - 100)
            w = int(h * self.aspect)
            if w > scr.width() - 60:
                w = scr.width() - 60; h = int(w / self.aspect)
        self._geo = QRect(scr.x() + (scr.width() - w) // 2,
                          scr.y() + (scr.height() - h) // 2 + 16, w, h)
        self._normal_geo = QRect(self._geo)
        ap0 = appearance_setting()
        self._bar_side = ap0["bar_side"]
        self._corner_pct = ap0["corner_radius"]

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
        pl.addWidget(QLabel(self.label))
        pl.addSpacing(4)
        b_full = QToolButton(); b_full.setText("\u26f6"); b_full.setToolTip("Fullscreen (click again to exit)")
        b_full.setCursor(Qt.PointingHandCursor); b_full.clicked.connect(self.toggle_full); pl.addWidget(b_full)
        b_min = QToolButton(); b_min.setText("\u2013"); b_min.setToolTip("Minimize")
        b_min.setCursor(Qt.PointingHandCursor); b_min.clicked.connect(self.minimize); pl.addWidget(b_min)
        b_close = QToolButton(); b_close.setText("\u2715"); b_close.setToolTip("Close mirror")
        b_close.setCursor(Qt.PointingHandCursor); b_close.clicked.connect(self.close); pl.addWidget(b_close)
        self.topbar.setFixedHeight(30)
        self.topbar.setFixedWidth(self.topbar.sizeHint().width())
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
        self._hw_list = []
        self.b_pin = QToolButton(); self.b_pin.setText("\U0001F4CC"); self.b_pin.setToolTip("Pin: keep window on top")
        self.b_pin.setFixedSize(36, 36); self.b_pin.setCursor(Qt.PointingHandCursor)
        self.b_pin.clicked.connect(self.toggle_pin)
        bl.addWidget(self.b_pin, 0, Qt.AlignHCenter)
        self.b_power = self._hw(bl, "\u23fb", "Power / wake screen", self.act_power, "#ff6b6b")
        self._hw(bl, "+", "Volume up", lambda: self.key(24))
        self._hw(bl, "\u2212", "Volume down", lambda: self.key(25))
        self._hw(bl, "\u25c1", "Back", lambda: self.nav(4))
        self._hw(bl, "\u25cb", "Home", lambda: self.nav(3))
        self._hw(bl, "\u25a1", "Recent apps",
                 lambda: self._dex_show_recents() if self.mode == "dex" else self.nav(187))
        self.b_rotate = self._hw(bl, "\u27f3", "Rotate screen", self.act_rotate)
        if self.mode == "dex":
            # the virtual tablet display is fixed landscape; rotating the phone
            # screen doesn't apply, so hide the rotate control in DeX mode
            self.b_rotate.hide()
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
        self.b_apk = QToolButton(); self.b_apk.setText("\U0001F4E6"); self.b_apk.setFixedSize(36, 36)
        self.b_apk.setToolTip("Install an APK on the phone (or drag && drop one onto the screen)")
        self.b_apk.setCursor(Qt.PointingHandCursor)
        self.b_apk.clicked.connect(self.act_install_apk)
        bl.addWidget(self.b_apk, 0, Qt.AlignHCenter)
        # explicit close/stop control in the nav bar (DeX hides the mirror pill,
        # so give it a discoverable way to end the session from the bar too)
        self.b_stop = QToolButton(); self.b_stop.setText("\u2715"); self.b_stop.setFixedSize(36, 36)
        self.b_stop.setToolTip("Stop and close this DeX window")
        self.b_stop.setCursor(Qt.PointingHandCursor)
        self.b_stop.setStyleSheet("QToolButton { color: #ff6b6b; }")
        self.b_stop.clicked.connect(self.close)
        bl.addWidget(self.b_stop, 0, Qt.AlignHCenter)
        if self.mode != "dex":
            self.b_stop.hide()
        self._hw_buttons = [self.b_pin, self.b_screen, self.b_audio, self.b_apk, self.b_stop] + self._hw_list
        self.bar.layout().activate()
        self.bar.setFixedWidth(52)
        self.bar.setFixedHeight(self.bar.sizeHint().height())
        self.bar.hide()
        if self.mode == "dex":
            # volume acts on the physical phone, which DeX leaves free for other
            # tasks; keep power (toggles the phone panel, DeX stays alive) plus
            # the tablet navigation + window controls here
            for b in self._hw_list[1:3]:
                b.hide()
            self.b_power.setToolTip("Power: toggle the phone screen — DeX keeps running")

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
        # The border-drag / Alt+drag move hook is only for the borderless mirror
        # window. DeX is a native decorated window: Windows already handles moving
        # (title bar), resizing (edges/corners) and the min/max/close buttons. The
        # hook would swallow those native clicks, so it must NOT be installed here.
        self._hook = None
        if self.mode != "dex":
            self._hook = U32.SetWindowsHookExW(14, self._hook_cb, None, 0)
        # customizable hotkeys (Settings -> Hotkeys), active while this mirror
        # is the foreground window
        self._kb_cb = HOOKPROC(self._kb_hook_fn)
        self._kb_hook = U32.SetWindowsHookExW(13, self._kb_cb, None, 0)

        # accent outline shown around the screen while pinned
        self.pin_frame = PinFrame()
        self.pin_frame.hide()
        # user-customizable border (Settings -> Appearance)
        self.border_frame = BorderFrame()
        self.border_frame.hide()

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
        self.arrow.hide()

        # black backdrop used only in fullscreen (behind the phone screen)
        self.backdrop = QWidget(None, Qt.FramelessWindowHint | Qt.Tool)
        self.backdrop.setAttribute(Qt.WA_ShowWithoutActivating)
        self.backdrop.setStyleSheet("background: #000;")
        self.backdrop.hide()

        # DeX: a small floating toggle INSIDE the window's top-right corner. Tap it
        # to expand the navigation bar (also inside). It appears while the mouse is
        # over the window and auto-hides a moment after the cursor leaves.
        self.dex_toggle = self._tool()
        self.dex_toggle.setObjectName("dextoggle")
        self.dex_toggle.setFixedSize(34, 34)
        self.dex_toggle.setCursor(Qt.PointingHandCursor)
        self.dex_toggle.setToolTip("Show / hide navigation buttons")
        self.dex_toggle_lbl = QLabel("\u2630", self.dex_toggle)
        self.dex_toggle_lbl.setGeometry(0, 0, 34, 34)
        self.dex_toggle_lbl.setAlignment(Qt.AlignCenter)
        self.dex_toggle_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.dex_toggle.mousePressEvent = lambda e: self.toggle_bar()
        self.dex_toggle.hide()

        # DeX "Recent apps" task-switcher: the system overview is bound to the
        # phone's own display, so in DeX we show our own panel listing the apps
        # running on the virtual tablet display; tapping one brings it forward.
        self.recents_panel = self._tool()
        self.recents_panel.setObjectName("recents")
        self.recents_panel.setStyleSheet(f"""
            QWidget#recents {{ background: #151b23; border: 1px solid {BORDER}; border-radius: 16px; }}
            QLabel {{ color: {TEXT}; font-size: 13px; font-weight: 600; background: transparent; }}
            QToolButton {{ background: {CARD2}; border: 1px solid {BORDER}; border-radius: 10px;
                color: {TEXT}; font-size: 13px; padding: 8px 10px; text-align: left; }}
            QToolButton:hover {{ border-color: {ACCENT}; background: #232c38; }}
            QToolButton#reclose {{ background: transparent; border: none; color: {DIM};
                font-size: 14px; padding: 2px; }}
            QToolButton#reclose:hover {{ color: #ff6b6b; }}
        """)
        rv = QVBoxLayout(self.recents_panel); rv.setContentsMargins(10, 10, 10, 10); rv.setSpacing(6)
        rh = QHBoxLayout(); rh.setSpacing(6)
        rh.addWidget(QLabel("Recent apps"))
        rh.addStretch(1)
        reclose = QToolButton(); reclose.setObjectName("reclose"); reclose.setText("\u2715")
        reclose.setFixedSize(22, 22); reclose.setCursor(Qt.PointingHandCursor)
        reclose.setToolTip("Close recent apps")
        reclose.clicked.connect(lambda: self._dex_hide_recents())
        rh.addWidget(reclose)
        rv.addLayout(rh)
        self._recents_apps = QVBoxLayout(); self._recents_apps.setSpacing(6)
        rv.addLayout(self._recents_apps)
        self.recents_panel.setFixedWidth(220)
        self._recents_on = False
        self.recents_panel.hide()

        self._style_overlays()
        self.apply_appearance()
        self._launch()
        self._set_status("Starting DeX\u2026" if self.mode == "dex" else "Starting mirror\u2026")

        self.t_find = QTimer(self); self.t_find.timeout.connect(self._find); self.t_find.start(120)
        self.t_place = QTimer(self); self.t_place.timeout.connect(self._place); self.t_place.start(150)
        self.t_tick = QTimer(self); self.t_tick.timeout.connect(self._tick); self.t_tick.start(300)
        self.t_alive = QTimer(self); self.t_alive.timeout.connect(self._alive); self.t_alive.start(800)
        self.t_orient = QTimer(self); self.t_orient.timeout.connect(self._poll_orient)
        if self.mode != "dex":
            self.t_orient.start(1200)
        else:
            self.t_dexhover = QTimer(self); self.t_dexhover.timeout.connect(self._dex_hover)
            self.t_dexhover.start(180)

    # ---- scrcpy lifecycle ----
    def _launch(self):
        # wake the phone first: on some devices scrcpy exits if the screen is off
        adb("shell", "input", "keyevent", "224", serial=self.serial, timeout=3)
        import tempfile
        self._log = open(os.path.join(tempfile.gettempdir(),
                                    f"phonemirror_{safe_name(self.serial)}.log"), "ab")
        self._t_launch = time.time()
        args = [SCRCPY, "-s", self.serial, f"--window-title={self.title}", "--stay-awake"]
        if self.mode == "dex":
            # DeX behaves like a normal Windows app window: keep scrcpy's native
            # title bar (min / max / close) and standard edge / corner resizing.
            # No borderless, no forced geometry, no aspect lock, no rounded corners.
            dpr = QApplication.primaryScreen().devicePixelRatio()
            iw = int(self._geo.width() * dpr); ih = int(self._geo.height() * dpr)
            args += [f"--window-x={int(self._geo.x() * dpr)}",
                     f"--window-y={int(self._geo.y() * dpr)}"]
            # a second, invisible tablet display inside the phone. A real Android
            # launcher (home + wallpaper + app drawer) is started on it, apps run
            # there in landscape tablet layout, and the phone's own screen stays free.
            # 160 dpi keeps launcher / app icons at a normal tablet size (a higher
            # density makes them render gigantic on this wide virtual display).
            # --flex-display continuously resizes the virtual display to match the
            # window, so maximizing / resizing fills the screen with NO black bars.
            # With flex-display the display (and initial window) size comes from
            # --new-display; --window-width/height are not allowed.
            args.append(f"--new-display={iw}x{ih}/160")
            args.append("--flex-display")
            # let apps fill the wide tablet screen even if they declare a fixed
            # phone orientation; the phone's own setting is restored on close.
            self._orig_fr = adb("shell", "settings", "get", "global",
                                "force_resizable_activities", serial=self.serial, timeout=4).strip()
            adb("shell", "settings", "put", "global", "force_resizable_activities", "1",
                serial=self.serial, timeout=4)
        else:
            # mirror mode: borderless phone-shaped window, positioned by the app
            args += ["--window-borderless", "--window-x=-32000", "--window-y=-32000"]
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
                    if self.mode == "dex" and b"New display:" in line:
                        m = re.search(rb"\(id=(\d+)\)", line)
                        if m:
                            self._vd_id = m.group(1).decode()
                            QTimer.singleShot(0, self, self._dex_launcher_setup)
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
        if self.mode == "dex":
            # a relaunch creates a NEW virtual display: re-run the launcher setup
            # on it, otherwise the new display shows the bare (blank) home.
            self._dex_setup_done = False
            self._vd_id = None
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

    # ---- DeX: real launcher on the virtual display ----
    def _dex_top_activity(self, vd):
        out = adb("shell", "dumpsys", "activity", "activities", serial=self.serial, timeout=8)
        headers = list(re.finditer(r"Display #(\d+) \(activities from top to bottom\):", out))
        for i, m in enumerate(headers):
            if m.group(1) != str(vd):
                continue
            end = headers[i + 1].start() if i + 1 < len(headers) else len(out)
            seg = out[m.start():end]
            tm = re.search(r"topResumedActivity=ActivityRecord\{\d+ u\d+ ([\w./$]+)", seg)
            if tm:
                return tm.group(1)
        return ""

    def _dex_launcher_setup(self):
        # runs once per DeX session after the virtual display id is known; the
        # heavy adb work happens on a worker so the UI never blocks
        if self.closing or self._dex_setup_done or not self._vd_id:
            return
        self._dex_setup_done = True
        vd = self._vd_id
        def work():
            try:
                installed = adb("shell", "pm", "list", "packages", DEX_LAUNCHER_PKG,
                                serial=self.serial, timeout=8)
                if DEX_LAUNCHER_PKG not in installed:
                    apk = launcher_apk()
                    if apk:
                        adb("install", "-r", "-d", apk, serial=self.serial, timeout=180)
                # start the launcher ON the virtual display (not as the phone's home)
                # and dismiss its "set as default home" dialog so the tablet home shows.
                self._dex_ensure_launcher(vd)
            except Exception:
                pass
        POOL.start(Job(work))

    def _dex_ensure_launcher(self, vd):
        # Launch the real tablet launcher on the virtual display and make sure the
        # tablet home ends up on top. Fossify shows a "set as default home" role
        # dialog whenever it is started fresh; dismiss it (BACK) until the home is
        # visible. Runs on a worker thread. The phone's own home is never changed.
        adb("shell", "am", "start", "--display", vd, "-n", DEX_LAUNCHER_MAIN,
            serial=self.serial, timeout=12)
        for _ in range(12):
            if self.closing:
                return
            time.sleep(0.5)
            top = self._dex_top_activity(vd)
            if top and "RequestRoleActivity" in top:
                adb("shell", "input", "-d", vd, "keyevent", "4",
                    serial=self.serial, timeout=6)
            elif top and DEX_LAUNCHER_PKG in top and "Splash" not in top:
                return

    def _dex_launcher_watch(self):
        # The virtual display's *default* home is the bare (blank) AOSP
        # SecondaryDisplayLauncher; Fossify is only launched on top of it. Any
        # system "go home" (nav-bar button / gesture) therefore lands on the blank
        # launcher. Keep the real tablet launcher on top: whenever the blank home
        # is detected, relaunch Fossify. Runs the adb check on a worker.
        if (self.closing or not self._placed or not self._vd_id
                or self._dex_fixing or time.time() < self._dex_watch_t):
            return
        self._dex_watch_t = time.time() + 1.0
        self._dex_fixing = True
        vd = self._vd_id
        def chk():
            try:
                top = self._dex_top_activity(vd)
                if top and "SecondaryDisplayLauncher" in top:
                    self._dex_ensure_launcher(vd)
            except Exception:
                pass
            finally:
                self._dex_fixing = False
        POOL.start(Job(chk))

    # ---- DeX "Recent apps" task-switcher ----
    # Android's system overview (Quickstep recents) is bound to the phone's own
    # display and is not exported, so it cannot be shown on the virtual tablet
    # display. Instead we list the app tasks running on that display and let the
    # user tap one to bring it forward (am start --display <vd> -n <component>).
    def _dex_show_recents(self):
        # runs on a worker (nav-bar handlers are wrapped in Job). Toggle the panel;
        # when opening, parse the tablet's tasks then populate it on the UI thread.
        if self.closing or not self._vd_id:
            return
        if self._recents_on:
            QTimer.singleShot(0, self, self._dex_hide_recents)
            return
        self._recents_on = True
        QTimer.singleShot(0, self, self._sync_overlays)
        vd = self._vd_id
        tasks = self._dex_tasks(vd)
        QTimer.singleShot(0, self, lambda: self._dex_populate_recents(tasks))

    def _dex_hide_recents(self):
        self._recents_on = False
        self.recents_panel.hide()
        self._sync_overlays()

    def _dex_tasks(self, vd):
        # app tasks (type=standard) on the virtual display, top-most first; the
        # launcher / home task is excluded. Runs on a worker thread.
        out = adb("shell", "dumpsys", "activity", "activities", serial=self.serial, timeout=10)
        headers = list(re.finditer(r"Display #(\d+) \(activities from top to bottom\):", out))
        for i, m in enumerate(headers):
            if m.group(1) != str(vd):
                continue
            end = headers[i + 1].start() if i + 1 < len(headers) else len(out)
            seg = out[m.start():end]
            res, seen = [], set()
            for tm in re.finditer(r"\* Task\{[^}]*#(\d+) type=(\w+)[^}]*\}", seg):
                tid, typ = tm.group(1), tm.group(2)
                if typ != "standard":
                    continue
                blk = seg[tm.start():tm.start() + 1200]
                am = re.search(r"ActivityRecord\{\w+ u\d+ ([\w./$]+) t" + tid + r"\}", blk)
                comp = am.group(1) if am else ""
                if not comp or comp in seen:
                    continue
                if DEX_LAUNCHER_PKG in comp or "SecondaryDisplayLauncher" in comp:
                    continue
                seen.add(comp)
                res.append((tid, comp))
            return res
        return []

    def _dex_switch(self, comp):
        # bring the chosen app task to the front on the tablet display (worker)
        if self.closing or not self._vd_id:
            return
        adb("shell", "am", "start", "--display", self._vd_id, "-n", comp,
            serial=self.serial, timeout=12)
        QTimer.singleShot(0, self, self._dex_hide_recents)

    def _dex_app_name(self, comp):
        pkg = comp.split("/")[0]
        known = {
            "com.android.settings": "Settings",
            "com.android.chrome": "Chrome",
            "com.android.camera": "Camera",
            "com.android.camera2": "Camera",
            "com.android.gallery3d": "Gallery",
            "com.android.calculator2": "Calculator",
            "com.android.deskclock": "Clock",
            "com.android.contacts": "Contacts",
            "com.android.dialer": "Phone",
            "com.android.mms": "Messages",
            "com.android.email": "Email",
            "com.android.calendar": "Calendar",
            "com.android.music": "Music",
            "com.android.vending": "Play Store",
            "com.miui.calculator": "Calculator",
            "com.miui.gallery": "Gallery",
            "com.miui.player": "Music",
            "com.miui.notes": "Notes",
            "com.miui.weather2": "Weather",
            "com.miui.securitycenter": "Security",
            "com.xiaomi.market": "GetApps",
        }
        if pkg in known:
            return known[pkg]
        parts = pkg.split(".")
        tail = parts[-1]
        if len(tail) <= 3 and len(parts) >= 2:
            tail = parts[-2]
        return tail[:1].upper() + tail[1:]

    def _dex_populate_recents(self, tasks):
        if self.closing:
            return
        while self._recents_apps.count():
            item = self._recents_apps.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        if not tasks:
            lbl = QLabel("No recent apps")
            lbl.setStyleSheet(f"color: {DIM}; font-weight: 400;")
            self._recents_apps.addWidget(lbl)
        else:
            for tid, comp in tasks[:8]:
                b = QToolButton()
                b.setText(self._dex_app_name(comp))
                b.setCursor(Qt.PointingHandCursor)
                b.setToolTip(comp)
                b.clicked.connect(lambda checked=False, c=comp:
                                  POOL.start(Job(lambda: self._dex_switch(c))))
                self._recents_apps.addWidget(b)
        # activate the layout so adjustSize() sees the new buttons' height
        self.recents_panel.layout().activate()
        self.recents_panel.adjustSize()
        self._recents_on = True
        self._sync_overlays()

    def _dex_cursor_over(self):
        if not self.hwnd:
            return False
        pt = wintypes.POINT()
        U32.GetCursorPos(ctypes.byref(pt))
        r = wintypes.RECT()
        if not U32.GetWindowRect(self.hwnd, ctypes.byref(r)):
            return False
        return r.left <= pt.x < r.right and r.top <= pt.y < r.bottom

    def _dex_hover(self):
        # fast poll: keep the inside controls tracking the cursor (show on hover,
        # auto-hide a moment after the cursor leaves). Visibility itself is decided
        # in _sync_dex_overlays so the 300ms tick and this poll stay consistent.
        if self.closing or not self.hwnd or not self._placed:
            return
        if U32.IsIconic(self.hwnd):
            return
        self._sync_overlays()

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
        if getattr(self, "t_dexhover", None): self.t_dexhover.stop()
        if self._hook:
            U32.UnhookWindowsHookEx(self._hook); self._hook = None
        if self._kb_hook:
            U32.UnhookWindowsHookEx(self._kb_hook); self._kb_hook = None
        if self.hwnd:
            try: ole32.RevokeDragDrop(self.hwnd)
            except Exception: pass
        for w in (self.topbar, self.toparrow, self.caption, self.bar, self.status,
                  *self.handles, self.arrow, self.backdrop, self.pin_frame,
                  self.border_frame, self.dex_toggle, self.recents_panel): w.close()
        if self.rotated:
            adb("shell", "wm", "set-user-rotation", "free", serial=self.serial)
            adb("shell", "wm", "set-fix-to-user-rotation", "disabled", serial=self.serial)
        if self.mode == "dex" and getattr(self, "_orig_fr", None) is not None:
            # restore the phone's own resizable-apps setting (keep the phone normal)
            if self._orig_fr in ("", "null"):
                adb("shell", "settings", "delete", "global", "force_resizable_activities",
                    serial=self.serial, timeout=4)
            else:
                adb("shell", "settings", "put", "global", "force_resizable_activities",
                    self._orig_fr, serial=self.serial, timeout=4)
        if self.proc and self.proc.poll() is None:
            if self.mode == "dex" and self.hwnd and U32.IsWindow(self.hwnd):
                # graceful close: let scrcpy exit cleanly so it destroys the virtual
                # display. A hard terminate would leave the display / server alive.
                U32.PostMessageW(self.hwnd, 0x0010, 0, 0)  # WM_CLOSE
                try: self.proc.wait(timeout=2)
                except Exception: pass
            if self.proc.poll() is None:
                self.proc.terminate()
                try: self.proc.wait(timeout=2)
                except Exception: self.proc.kill()
        try: self._log.close()
        except Exception: pass
        self.on_closed(self._key)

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
        self._hw_list.append(b)
        return b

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
        U32.SetWindowTextW(self.hwnd, self.label)
        self._placed = True
        self._own_overlays()
        self._register_drop()
        self._apply()
        self._set_status("")
        self._sync_overlays()
        self.raise_()

    def _overlays(self):
        return (self.topbar, self.toparrow, self.caption, self.bar, self.arrow,
                *self.handles, self.status, self.pin_frame, self.border_frame,
                self.dex_toggle, self.recents_panel)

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
        if self.mode != "dex":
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

    def _dex_client_rect(self):
        # client area (below the native caption) in logical screen coordinates
        pt = wintypes.POINT(0, 0)
        U32.ClientToScreen(self.hwnd, ctypes.byref(pt))
        cr = wintypes.RECT()
        U32.GetClientRect(self.hwnd, ctypes.byref(cr))
        dpr = QApplication.primaryScreen().devicePixelRatio()
        return (int(pt.x / dpr), int(pt.y / dpr),
                int((cr.right - cr.left) / dpr), int((cr.bottom - cr.top) / dpr))

    def _place_dex_overlays(self):
        if not self.hwnd:
            return
        cx, cy, cw, ch = self._dex_client_rect()
        # floating toggle hugs the top-right corner INSIDE the window
        self.dex_toggle.move(cx + cw - self.dex_toggle.width() - 10, cy + 10)
        # the navigation bar expands just below the toggle, also inside the window
        if self._bar_on:
            scr = QApplication.primaryScreen().availableGeometry()
            bx = cx + cw - self.bar.width() - 10
            by = cy + 10 + self.dex_toggle.height() + 8
            by = max(scr.top() + 4, min(by, scr.bottom() - self.bar.height() - 4))
            self.bar.move(bx, by)
        if self.status.isVisible():
            self.status.move(cx + (cw - self.status.width()) // 2,
                             cy + ch - self.status.height() - 12)
        # recent-apps panel: centered near the top of the tablet screen
        if self._recents_on and self.recents_panel.isVisible():
            scr = QApplication.primaryScreen().availableGeometry()
            rx = cx + (cw - self.recents_panel.width()) // 2
            ry = cy + 40
            ry = max(scr.top() + 4, min(ry, scr.bottom() - self.recents_panel.height() - 4))
            self.recents_panel.move(rx, ry)

    def _place_overlays(self):
        if self.mode == "dex":
            self._place_dex_overlays()
            return
        g = self._geo
        scr = QApplication.primaryScreen().availableGeometry()
        self.pin_frame.setGeometry(g)
        self.pin_frame.radius = self._radius()
        self.border_frame.setGeometry(g)
        self.border_frame.radius = self._radius()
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
        # arrow + button bar float OUTSIDE the phone, on the user-chosen side
        if self._bar_side == "left":
            ax = g.x() - self.arrow.width() - 2
            if ax < scr.left():
                ax = g.x() + 2
        else:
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
        if self._bar_side == "left":
            x = self.arrow.x() - self.bar.width() - 6
            if x < scr.left() + 4:
                x = scr.left() + 4
        else:
            x = self.arrow.x() + self.arrow.width() + 6
            if x + self.bar.width() > scr.right() - 4:
                x = scr.right() - self.bar.width() - 4
        y = g.y() + max(44, (g.height() - self.bar.height()) // 2)
        y = max(scr.top() + 4, min(y, scr.bottom() - self.bar.height() - 4))
        self.bar.move(x, y)

    def _sync_dex_overlays(self):
        # DeX is a normal Windows window: no phone-shaped chrome. Only a floating
        # nav toggle (top-right, inside) + the expanded nav bar + the status pill.
        for w in (self.topbar, self.toparrow, self.caption, self.arrow,
                  *self.handles, self.pin_frame, self.border_frame):
            w.hide()
        if not self._placed or not self.hwnd or U32.IsIconic(self.hwnd):
            self.dex_toggle.hide(); self.bar.hide(); self.status.hide()
            self.recents_panel.hide()
            return
        # show while the cursor is over the window; keep a short grace period after
        # it leaves, then auto-hide (and collapse the bar). Expanding the bar keeps
        # it alive; hovering the bar itself counts as "over the window". An open
        # recent-apps panel also keeps the controls alive while the user chooses.
        if self._dex_cursor_over() or self._recents_on:
            self._dex_left_at = None
            active = True
        else:
            if self._dex_left_at is None:
                self._dex_left_at = time.time()
            active = (time.time() - self._dex_left_at) < 2.0
        if not active:
            self._bar_on = False
        if active:
            self.dex_toggle.show()
        else:
            self.dex_toggle.hide()
        if self._bar_on:
            self.bar.show()
        else:
            self.bar.hide()
        if self._status_text:
            self.status.show()
        else:
            self.status.hide()
        # the recent-apps panel stays open until dismissed (independent of hover)
        if self._recents_on:
            self.recents_panel.show()
        else:
            self.recents_panel.hide()
        self._place_dex_overlays()
        self._own_overlays()
        # stack the inside controls directly above the native window (same z-band)
        prev = U32.GetWindow(self.hwnd, 3)  # GW_HWNDPREV
        for w in (self.status, self.bar, self.dex_toggle, self.recents_panel):
            if w.isVisible():
                h = int(w.winId())
                U32.SetWindowPos(h, prev if prev else 0, 0, 0, 0, 0,
                                 0x0001 | 0x0002 | 0x0010)
                prev = h

    def _sync_overlays(self):
        if self.closing or not self._visible: return
        if self.mode == "dex":
            self._sync_dex_overlays()
            return
        # status pill is independent - visible whenever there is something to say
        if self._status_text:
            self.status.show()
            self.status.move(self._geo.x() + (self._geo.width() - self.status.width()) // 2,
                             self._geo.bottom() - self.status.height() - 14)
        else:
            self.status.hide()
        if not self._placed or not self.hwnd:
            for w in (self.topbar, self.toparrow, self.caption, self.bar,
                      *self.handles, self.arrow, self.pin_frame, self.border_frame): w.hide()
            return
        if U32.IsIconic(self.hwnd):
            for w in (self.topbar, self.toparrow, self.caption, self.bar,
                      *self.handles, self.arrow, self.status, self.pin_frame,
                      self.border_frame): w.hide()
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
        if self.border_frame.width_px > 0:
            self.border_frame.show()
        else:
            self.border_frame.hide()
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
        for w in (self.border_frame, self.status, self.caption, self.topbar, self.toparrow,
                  self.bar, self.arrow, self.pin_frame, *self.handles):
            if w.isVisible():
                h = int(w.winId())
                U32.SetWindowPos(h, prev if prev else 0, 0, 0, 0, 0,
                                 0x0001 | 0x0002 | 0x0010)
                prev = h

    def _tick(self):
        if self.closing or not self.hwnd: return
        if self.mode == "dex":
            # DeX is a normal resizable window: follow its real rect (the user may
            # move / resize / maximize it freely) so the inside controls track it;
            # never force geometry. Keep _full in sync with the native maximize button.
            if self._placed and not U32.IsIconic(self.hwnd):
                r = wintypes.RECT()
                if U32.GetWindowRect(self.hwnd, ctypes.byref(r)):
                    dpr = QApplication.primaryScreen().devicePixelRatio()
                    self._geo = QRect(int(r.left / dpr), int(r.top / dpr),
                                      int((r.right - r.left) / dpr),
                                      int((r.bottom - r.top) / dpr))
                self._full = bool(U32.IsZoomed(self.hwnd))
            self._sync_overlays()
            self._dex_launcher_watch()
            return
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
        self._sync_overlays()

    # ---- interaction ----
    def toggle_pin(self):
        self._pinned = not self._pinned
        if self._pinned:
            self.b_pin.setStyleSheet(f"background: {ACCENT}; color: #06130b; "
                                     f"border-radius: {self.b_pin.width() // 2}px;")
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

    def _sync_arrow_glyph(self):
        # arrow points toward where the bar will slide out; flips when expanded
        if self._bar_side == "left":
            self.arrow_lbl.setText("\u203a" if self._bar_on else "\u2039")
        else:
            self.arrow_lbl.setText("\u2039" if self._bar_on else "\u203a")

    def toggle_bar(self):
        self._bar_on = not self._bar_on
        if self.mode == "dex":
            # inside controls: reset the auto-hide grace while the user interacts
            self._dex_left_at = None
            self._sync_overlays()
            return
        self._sync_arrow_glyph()
        if not self._bar_on:
            self.bar.hide(); return
        self._place_bar()
        target = self.bar.pos()
        off = -24 if self._bar_side == "left" else 24
        self.bar.move(target.x() + off, target.y())
        self.bar.show()
        a = QPropertyAnimation(self.bar, b"pos", self)
        a.setDuration(170); a.setStartValue(self.bar.pos()); a.setEndValue(target)
        a.setEasingCurve(QEasingCurve.OutCubic); a.start()

    def toggle_full(self):
        if self.mode == "dex":
            # DeX is a native decorated window: "fullscreen" is the standard Windows
            # maximize / restore (same as the title-bar maximize button). No forced
            # geometry, no aspect lock, no backdrop - Windows handles it natively.
            if self.hwnd:
                zoomed = U32.IsZoomed(self.hwnd)
                U32.ShowWindow(self.hwnd, 9 if zoomed else 3)  # SW_RESTORE / SW_MAXIMIZE
                self._full = not zoomed
            self._sync_overlays()
            return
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
        if self.mode == "dex":
            return False  # native window: Windows handles move/resize itself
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
        # rounded corners scaled with the window width; user-adjustable roundness
        # (Settings -> Appearance -> Corner roundness, 0 = sharp, default 12%)
        pct = getattr(self, "_corner_pct", 12)
        return int(self._geo.width() * pct / 100)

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
        rc = self.proc.poll()
        if rc is not None:
            self.t_alive.stop()
            try: self._log.close()
            except Exception: pass
            if self._full:
                self._full = False
                self._taskbar(True)
                self.backdrop.hide()
                self._geo = QRect(self._normal_geo)
            # DeX has a native close button: a clean exit (rc 0) means the user
            # closed the window -> close the mirror for good. Only an abnormal
            # exit (crash / device drop) should trigger the reconnect logic.
            if self.mode == "dex" and rc == 0:
                QTimer.singleShot(0, self, self.close)
                return
            POOL.start(Job(self._check_reconnect))

    # ---- hardware actions ----
    def key(self, code):
        adb("shell", "input", "keyevent", str(code), serial=self.serial)
    def nav(self, code):
        # Back / Home / Recents: in DeX mode these must go to the virtual tablet
        # display, not the phone's own screen (which the user is free to use).
        if self.mode == "dex" and self._vd_id:
            if code == 3:
                # HOME: re-launch the real tablet launcher and dismiss its role
                # dialog. A plain HOME keyevent resolves to the display's default
                # home (the bare AOSP launcher) -> a blank screen. (worker thread)
                self._dex_ensure_launcher(self._vd_id)
            else:
                adb("shell", "input", "-d", self._vd_id, "keyevent", str(code), serial=self.serial)
        else:
            self.key(code)
    def act_power(self):
        if self.mode == "dex":
            # A true sleep would doze the device and pause the virtual display,
            # so in DeX the power button toggles the physical panel through the
            # controlled screen-off path (device stays awake, DeX keeps running).
            # act_screen touches Qt widgets, so run it on the GUI thread.
            QTimer.singleShot(0, self, self.act_screen)
            return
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
        what = "DeX" if self.mode == "dex" else "mirror"
        if self._screen_off:
            self.b_screen.setText("\u2600")  # sun: tap to turn the screen on
            self.b_screen.setToolTip("Turn the phone screen on")
        else:
            self.b_screen.setText("\U0001F319")  # moon: tap to turn it off
            self.b_screen.setToolTip(f"Turn the phone screen off — {what} keeps running")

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
        what = "DeX" if self.mode == "dex" else "mirror"
        self._toast(f"Screen off — {what} keeps running" if self._screen_off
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

    # ---- drag & drop: APK install / file push ----
    def _register_drop(self):
        if not self.hwnd: return
        try:
            ole32.RevokeDragDrop(self.hwnd)  # replace scrcpy's own drop handler
            self._droptarget = DropTarget(self._on_dropped_files)
            self._drop_hr = ole32.RegisterDragDrop(self.hwnd, self._droptarget.ptr)
        except Exception:
            self._drop_hr = -1

    def _on_dropped_files(self, files):
        if self.closing: return
        POOL.start(Job(lambda: self._handle_dropped_files(files)))

    def _handle_dropped_files(self, files):
        for path in files:
            if self.closing: return
            if not os.path.isfile(path): continue
            name = os.path.basename(path)
            if path.lower().endswith(".apk"):
                self._install_apk(path, name)
            else:
                QTimer.singleShot(0, self, lambda n=name: self._toast(f"Copying {n} to phone\u2026", DIM))
                out = adb("push", path, "/sdcard/Download/", serial=self.serial, timeout=600)
                ok = "file pushed" in out.lower() or "files pushed" in out.lower()
                QTimer.singleShot(0, self, lambda n=name, ok=ok: self._toast(
                    f"{n} \u2192 phone's Download folder" if ok else f"Couldn't copy {n}",
                    ACCENT if ok else "#ffb020"))

    def _install_apk(self, path, name=None):
        name = name or os.path.basename(path)
        QTimer.singleShot(0, self, lambda n=name: self._toast(f"Installing {n}\u2026", DIM))
        out = adb("install", "-r", "-d", path, serial=self.serial, timeout=600)
        if "success" in out.lower():
            QTimer.singleShot(0, self, lambda n=name: self._toast(f"Installed {n} \u2713", ACCENT))
        else:
            low = out.lower()
            hint = ""
            if "user_restricted" in low or "install_failed" in low or "security" in low:
                hint = " \u2014 enable \u201cInstall via USB\u201d in Developer options"
            elif not out.strip():
                hint = " \u2014 phone not reachable"
            QTimer.singleShot(0, self, lambda h=hint: self._toast("APK install failed" + h, "#ffb020"))

    def act_install_apk(self):
        path, _ = QFileDialog.getOpenFileName(None, "Install APK on the phone", "",
                                              "Android apps (*.apk);;All files (*)")
        if path:
            POOL.start(Job(lambda: self._install_apk(path)))

    # ---- customizable hotkeys (active while this mirror is foreground) ----
    def apply_hotkeys(self):
        self._hotkeys = hotkey_settings()
        hk = self._hotkeys
        def tip(base, a):
            t = hotkey_text(hk.get(a))
            return base + (f"  ({t})" if t != "None" else "")
        self._hw_list[0].setToolTip(tip("Power / wake screen", "power"))
        self._hw_list[1].setToolTip(tip("Volume up", "volup"))
        self._hw_list[2].setToolTip(tip("Volume down", "voldown"))
        self._hw_list[6].setToolTip(tip("Rotate screen", "rotate"))
        self._sync_screen_btn()
        t = hotkey_text(hk.get("screen"))
        if t != "None":
            self.b_screen.setToolTip(self.b_screen.toolTip() + f"  ({t})")

    def _kb_hook_fn(self, nCode, wParam, lParam):
        if nCode >= 0 and self.hwnd and not self.closing and self._placed:
            if wParam in (0x100, 0x104) and U32.GetForegroundWindow() == self.hwnd:
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if not (kb.flags & 0x80):  # LLKHF_UP - ignore key-up
                    mods = ((1 if U32.GetAsyncKeyState(0x11) & 0x8000 else 0)
                            | (2 if U32.GetAsyncKeyState(0x12) & 0x8000 else 0)
                            | (4 if U32.GetAsyncKeyState(0x10) & 0x8000 else 0))
                    for act, b in self._hotkeys.items():
                        if b and b["vk"] and b["vk"] == kb.vkCode and b["mods"] == mods:
                            QTimer.singleShot(0, self, lambda a=act: self._hotkey_action(a))
                            return 1
        return U32.CallNextHookEx(None, nCode, wParam, lParam)

    def _hotkey_action(self, a):
        if self.closing: return
        if a == "power": POOL.start(Job(self.act_power))
        elif a == "volup": POOL.start(Job(lambda: self.key(24)))
        elif a == "voldown": POOL.start(Job(lambda: self.key(25)))
        elif a == "rotate": self.act_rotate()
        elif a == "screen": self.act_screen()

    # ---- appearance (theme / opacity / button size / border) ----
    def _style_overlays(self):
        ap = appearance_setting()
        p = palette(ap["theme"])
        a = int(ap["opacity"] * 255 / 100)
        c = QColor(p["panel"]); panel = f"rgba({c.red()},{c.green()},{c.blue()},{a})"
        c2 = QColor(p["card2"]); card2 = f"rgba({c2.red()},{c2.green()},{c2.blue()},{a})"
        txt, dim, brd = p["text"], p["dim"], p["border"]
        self.topbar.setStyleSheet(f"""
            QWidget#topbar {{ background: {panel}; border: 1px solid {brd}; border-radius: 15px; }}
            QLabel {{ color: {dim}; font-size: 11px; background: transparent; border: none; }}
            QToolButton {{ background: transparent; border: none; border-radius: 9px;
                color: {dim}; font-size: 13px; padding: 2px 6px; }}
            QToolButton:hover {{ background: {card2}; color: {txt}; }}
        """)
        self.toparrow.setStyleSheet(f"background: {panel}; border: 1px solid {brd}; border-radius: 11px;")
        self.toparrow_lbl.setStyleSheet(f"color: {txt}; font-size: 14px; background: transparent; border: none;")
        self.arrow.setStyleSheet(f"background: {panel}; border: 1px solid {brd}; border-radius: 11px;")
        self.arrow_lbl.setStyleSheet(f"color: {txt}; font-size: 18px; background: transparent; border: none;")
        self.caption.setStyleSheet(f"""
            QWidget#caption {{ background: {panel}; border: 1px solid {brd}; border-radius: 10px; }}
            QToolButton {{ background: transparent; border: none; border-radius: 8px;
                color: {dim}; font-size: 13px; padding: 4px 10px; }}
            QToolButton:hover {{ background: {card2}; color: {txt}; }}
            QToolButton#capclose:hover {{ background: #e81123; color: #fff; }}
        """)
        px = {"small": 30, "medium": 36, "large": 44}[ap["button_size"]]
        fs = {30: 13, 36: 15, 44: 18}[px]
        self.bar.setStyleSheet(f"""
            QWidget#sidebar {{ background: {panel}; border: 1px solid {brd}; border-radius: 20px; }}
            QToolButton {{ background: {card2}; border: 1px solid {brd}; border-radius: {px // 2}px;
                color: {txt}; font-size: {fs}px; }}
            QToolButton:hover {{ border-color: {ACCENT}; background: {p['hover']}; }}
            QToolButton:pressed {{ background: {ACCENT}; color: #06130b; }}
        """)

    def apply_appearance(self):
        ap = appearance_setting()
        self._bar_side = ap["bar_side"]
        self._corner_pct = ap["corner_radius"]
        self._style_overlays()
        px = {"small": 30, "medium": 36, "large": 44}[ap["button_size"]]
        for b in self._hw_buttons:
            b.setFixedSize(px, px)
        self.bar.layout().activate()
        self.bar.setFixedWidth(px + 16)
        self.bar.setFixedHeight(self.bar.sizeHint().height())
        self.border_frame.width_px = ap["border_width"]
        self.border_frame.color = ap["border_color"]
        self.border_frame.update()
        self._sync_arrow_glyph()
        self.apply_hotkeys()
        self._apply()
        self._sync_overlays()

# ---------------- device card ----------------
class DeviceCard(QFrame):
    def __init__(self, serial, info, open_fn, open_modes, stop_fn=None,
                 disconnect_fn=None, rename_fn=None):
        super().__init__()
        self.serial = serial
        self.setObjectName("card")
        wireless = info.get("wireless", False)
        open_modes = open_modes or set()
        h = 372
        if open_modes: h += 40
        if wireless and state_ok(info): h += 38
        self.setFixedSize(230, h)
        v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 14); v.setSpacing(5)
        icon = QLabel(); icon.setPixmap(phone_pixmap(56, 74)); icon.setAlignment(Qt.AlignCenter)
        v.addWidget(icon)
        state = info["state"]
        name = QLabel(display_name(serial, info)); name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet("font-size:16px; font-weight:600;"); name.setWordWrap(True)
        if rename_fn and state == "device":
            name.setToolTip("Double-click to rename this device")
            name.setCursor(Qt.PointingHandCursor)
            name.mouseDoubleClickEvent = lambda e: rename_fn(serial)
        v.addWidget(name)
        sub = info.get("brand", "")
        if info.get("android"): sub += f"  \u2022  Android {info['android']}"
        s = QLabel(sub.strip(" \u2022")); s.setAlignment(Qt.AlignCenter)
        p = palette(load_settings().get("theme", "dark"))
        s.setStyleSheet(f"color:{p['dim']}; font-size:12px;"); v.addWidget(s)
        ser = QLabel(("\U0001F4F6 " if wireless else "") + serial)
        ser.setAlignment(Qt.AlignCenter)
        ser.setStyleSheet(f"color:{p['dim']}; font-size:10px;"); v.addWidget(ser)
        self.bat_lbl = QLabel(""); self.bat_lbl.setAlignment(Qt.AlignCenter)
        self.set_battery(info.get("battery"), info.get("charging", False))
        v.addWidget(self.bat_lbl)
        v.addStretch()
        if state == "device":
            pill = QLabel("\u25cf Connected" + (" \u00b7 Wi-Fi" if wireless else ""))
            pill.setStyleSheet(f"color:{ACCENT}; font-size:12px;")
        elif state == "unauthorized":
            pill = QLabel("\u25cf Tap \u201cAllow USB debugging\u201d on the phone")
            pill.setStyleSheet("color:#f0b429; font-size:11px;"); pill.setWordWrap(True)
        else:
            pill = QLabel(f"\u25cf {state.capitalize()} \u2014 reconnect cable")
            pill.setStyleSheet("color:#ff6b6b; font-size:11px;"); pill.setWordWrap(True)
        pill.setAlignment(Qt.AlignCenter); v.addWidget(pill)
        # two ways to use the phone: mirror its real screen, or a private tablet desktop
        b_mirror = QPushButton("Focus mirror" if "mirror" in open_modes else "Mirror Mode")
        b_mirror.setObjectName("primary"); b_mirror.setEnabled(state == "device")
        b_mirror.setCursor(Qt.PointingHandCursor)
        b_mirror.setToolTip("Mirror the phone's actual screen \u2014 everything on the phone shows here.")
        b_mirror.clicked.connect(lambda: open_fn(serial, info, "mirror"))
        v.addWidget(b_mirror)
        b_dex = QPushButton("Focus DeX" if "dex" in open_modes else "DeX mode")
        b_dex.setObjectName("ghost"); b_dex.setEnabled(state == "device")
        b_dex.setCursor(Qt.PointingHandCursor)
        b_dex.setToolTip("Open a private Android tablet desktop \u2014 apps run here in tablet "
                         "layout while your phone stays free for other tasks.")
        b_dex.clicked.connect(lambda: open_fn(serial, info, "dex"))
        v.addWidget(b_dex)
        if open_modes and stop_fn:
            stop = QPushButton("Stop mirroring")
            stop.setObjectName("ghost"); stop.setCursor(Qt.PointingHandCursor)
            stop.setToolTip("End the stream and close this phone's window(s)")
            stop.clicked.connect(lambda: stop_fn(serial))
            v.addWidget(stop)
        if wireless and state == "device" and disconnect_fn:
            disc = QPushButton("Disconnect Wi-Fi")
            disc.setObjectName("ghost"); disc.setCursor(Qt.PointingHandCursor)
            disc.setToolTip("Disconnect this wireless device (adb disconnect)")
            disc.clicked.connect(lambda: disconnect_fn(serial))
            v.addWidget(disc)

    def set_battery(self, level, charging):
        if level is None:
            self.bat_lbl.setText("")
            return
        color = ACCENT if level > 50 else ("#f0b429" if level > 20 else "#ff6b6b")
        icon = "\u26a1" if charging else "\U0001F50B"
        self.bat_lbl.setText(f"{icon} {level}%" + (" \u00b7 charging" if charging else ""))
        self.bat_lbl.setStyleSheet(f"color:{color}; font-size:12px; font-weight:600;")

def state_ok(info):
    return info.get("state") == "device"

# ---------------- Wi-Fi connect dialog ----------------
class WifiDialog(QDialog):
    def __init__(self, parent=None, devices=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Connect over Wi-Fi")
        self.setWindowIcon(app_icon())
        self.setFixedSize(520, 640)
        th = load_settings().get("theme", "dark")
        p = palette(th)
        self.setStyleSheet(build_style(th) + f"""
            QFrame#sec {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 14px; }}
        """)
        v = QVBoxLayout(self); v.setContentsMargins(22, 18, 22, 16); v.setSpacing(10)
        t = QLabel("Connect over Wi-Fi"); t.setStyleSheet("font-size:18px; font-weight:700;")
        v.addWidget(t)
        sub = QLabel("Mirror without a cable. Both methods need USB debugging enabled; "
                     "the phone and this PC must be on the same Wi-Fi network.")
        sub.setWordWrap(True); sub.setStyleSheet(f"color:{DIM}; font-size:12px;")
        v.addWidget(sub)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        host = QWidget(); sv = QVBoxLayout(host); sv.setContentsMargins(0, 0, 6, 0); sv.setSpacing(10)

        # --- auto-discovered wireless-debugging phones (adb mDNS) ---
        f0 = QFrame(); f0.setObjectName("sec")
        z = QVBoxLayout(f0); z.setContentsMargins(16, 14, 16, 14); z.setSpacing(7)
        h0row = QHBoxLayout()
        h0 = QLabel("\U0001F50D Auto-discovered devices")
        h0.setStyleSheet("font-weight:600; font-size:13px;"); h0row.addWidget(h0)
        h0row.addStretch()
        b_ref = QPushButton("Refresh"); b_ref.setObjectName("ghost")
        b_ref.setCursor(Qt.PointingHandCursor); b_ref.clicked.connect(self._refresh_discovery)
        h0row.addWidget(b_ref); z.addLayout(h0row)
        d0 = QLabel("Phones with Wireless debugging turned on, on the same Wi-Fi, appear here "
                    "automatically \u2014 tap Connect, no IP typing needed.")
        d0.setWordWrap(True); d0.setStyleSheet(f"color:{DIM}; font-size:11px;"); z.addWidget(d0)
        self.disc_box = QVBoxLayout(); self.disc_box.setSpacing(6)
        z.addLayout(self.disc_box)
        self.disc_hint = QLabel("Scanning\u2026"); self.disc_hint.setStyleSheet(f"color:{DIM}; font-size:11px;")
        z.addWidget(self.disc_hint)
        sv.addWidget(f0)

        # --- method 1: quick connect via USB ---
        f1 = QFrame(); f1.setObjectName("sec")
        a = QVBoxLayout(f1); a.setContentsMargins(16, 14, 16, 14); a.setSpacing(7)
        h1 = QLabel("\u2460 Quick connect — phone plugged in via USB")
        h1.setStyleSheet("font-weight:600; font-size:13px;"); a.addWidget(h1)
        d1 = QLabel("Steps: keep the USB cable connected \u2192 pick the phone \u2192 tap "
                    "\u201cGo wireless\u201d. Once it shows as connected you can unplug the cable.")
        d1.setWordWrap(True); d1.setStyleSheet(f"color:{DIM}; font-size:11px;"); a.addWidget(d1)
        row = QHBoxLayout(); row.setSpacing(8)
        self.usb_combo = QComboBox()
        usb = [s for s, i in (devices or {}).items()
               if i.get("state") == "device" and ":" not in s]
        for s in usb:
            self.usb_combo.addItem((devices[s].get("model") or s) + f"  ({s})", s)
        if not usb: self.usb_combo.addItem("No USB phone connected", "")
        row.addWidget(self.usb_combo, 1)
        b_go = QPushButton("Go wireless"); b_go.setObjectName("primary")
        b_go.setCursor(Qt.PointingHandCursor); b_go.clicked.connect(self._quick)
        row.addWidget(b_go); a.addLayout(row)
        sv.addWidget(f1)

        # --- method 2: Android 11+ wireless debugging ---
        f2 = QFrame(); f2.setObjectName("sec")
        b = QVBoxLayout(f2); b.setContentsMargins(16, 14, 16, 14); b.setSpacing(7)
        h2 = QLabel("\u2461 Android 11+ — Wireless debugging (no cable)")
        h2.setStyleSheet("font-weight:600; font-size:13px;"); b.addWidget(h2)
        d2 = QLabel("On the phone: Settings \u2192 Developer options \u2192 Wireless debugging "
                    "\u2192 turn it on \u2192 \u201cPair device with pairing code\u201d. Enter the "
                    "IP:port and code shown there, tap Pair. Then connect using the IP:port "
                    "on the main Wireless debugging screen (a different port).")
        d2.setWordWrap(True); d2.setStyleSheet(f"color:{DIM}; font-size:11px;"); b.addWidget(d2)
        pr = QHBoxLayout(); pr.setSpacing(8)
        self.pair_host = QLineEdit(); self.pair_host.setPlaceholderText("Pairing IP:port (e.g. 192.168.1.42:37123)")
        self.pair_code = QLineEdit(); self.pair_code.setPlaceholderText("6-digit code")
        self.pair_code.setFixedWidth(110)
        b_pair = QPushButton("Pair"); b_pair.setObjectName("ghost")
        b_pair.setCursor(Qt.PointingHandCursor); b_pair.clicked.connect(self._pair)
        pr.addWidget(self.pair_host, 1); pr.addWidget(self.pair_code); pr.addWidget(b_pair)
        b.addLayout(pr)
        sv.addWidget(f2)

        # --- connect to an IP:port ---
        f3 = QFrame(); f3.setObjectName("sec")
        c = QVBoxLayout(f3); c.setContentsMargins(16, 14, 16, 14); c.setSpacing(7)
        h3 = QLabel("\u2462 Connect to the phone")
        h3.setStyleSheet("font-weight:600; font-size:13px;"); c.addWidget(h3)
        d3 = QLabel("After pairing (or after Quick connect), enter the phone's IP:port. "
                    "Classic mode uses port 5555; Wireless debugging shows its own port.")
        d3.setWordWrap(True); d3.setStyleSheet(f"color:{DIM}; font-size:11px;"); c.addWidget(d3)
        cr = QHBoxLayout(); cr.setSpacing(8)
        self.conn_host = QLineEdit(); self.conn_host.setPlaceholderText("IP:port (e.g. 192.168.1.42:5555)")
        b_conn = QPushButton("Connect"); b_conn.setObjectName("primary")
        b_conn.setCursor(Qt.PointingHandCursor); b_conn.clicked.connect(self._connect)
        cr.addWidget(self.conn_host, 1); cr.addWidget(b_conn); c.addLayout(cr)
        sv.addWidget(f3)
        sv.addStretch()
        scroll.setWidget(host); v.addWidget(scroll, 1)

        self.result = QLabel(""); self.result.setWordWrap(True)
        self.result.setStyleSheet(f"color:{DIM}; font-size:12px;")
        v.addWidget(self.result)
        row = QHBoxLayout(); row.addStretch()
        ok = QPushButton("Done"); ok.setObjectName("primary")
        ok.setCursor(Qt.PointingHandCursor); ok.clicked.connect(self.accept)
        row.addWidget(ok); v.addLayout(row)
        QTimer.singleShot(150, self, self._refresh_discovery)

    def _say(self, msg, ok=True):
        self.result.setStyleSheet(f"color:{ACCENT if ok else '#f0b429'}; font-size:12px;")
        self.result.setText(msg)

    def _quick(self):
        serial = self.usb_combo.currentData()
        if not serial:
            self._say("Connect a phone via USB first (with USB debugging allowed).", False); return
        self._say("Switching the phone to wireless mode\u2026")
        def work():
            ok, out = wifi_tcpip(serial)
            # adbd restarts in TCP mode; the device may be briefly unreachable
            ip = ""
            for _ in range(8):
                time.sleep(1.2)
                ip = wifi_ip(serial)
                if ip: break
            if not ip:
                QTimer.singleShot(0, self, lambda: self._say(
                    "Couldn't read the phone's Wi-Fi IP. Make sure Wi-Fi is on, then use method 2/3.", False))
                return
            hostport = f"{ip}:5555"
            # Wake the screen so the Wi-Fi radio stays active during connect.
            adb("shell", "input", "keyevent", "224", serial=serial)
            ok2, out2 = wifi_connect(hostport)
            QTimer.singleShot(0, self, lambda: (
                self.conn_host.setText(hostport),
                self._say(f"Connected to {hostport} \u2713 — it now appears in the device list. "
                          "You can unplug the USB cable." if ok2
                          else f"Phone is at {hostport} but connect failed: {out2}", ok2)))
        POOL.start(Job(work))

    def _pair(self):
        host = self.pair_host.text().strip()
        code = self.pair_code.text().strip()
        if not re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", host) or not code:
            self._say("Enter the pairing IP:port and the 6-digit code shown on the phone.", False); return
        self._say("Pairing\u2026")
        def work():
            ok, out = wifi_pair(host, code)
            QTimer.singleShot(0, self, lambda: self._say(
                "Paired \u2713 — now tap Connect with the IP:port from the Wireless debugging screen."
                if ok else f"Pairing failed: {out.splitlines()[-1] if out else 'unknown error'}", ok))
        POOL.start(Job(work))

    def _connect(self):
        host = self.conn_host.text().strip()
        if not re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", host):
            self._say("Enter a valid IP:port (e.g. 192.168.1.42:5555).", False); return
        self._say(f"Connecting to {host}\u2026")
        def work():
            ok, out = wifi_connect(host)
            QTimer.singleShot(0, self, lambda: self._say(
                f"Connected to {host} \u2713 — it now appears in the device list." if ok
                else f"Couldn't connect: {out}. Check the IP/port and that both devices are on the same Wi-Fi.", ok))
        POOL.start(Job(work))

    # ---- auto-discovery (adb mDNS) ----
    def _refresh_discovery(self):
        self.disc_hint.setText("Scanning\u2026")
        def work():
            try:
                found = wifi_mdns_services()
            except Exception:
                found = []
            QTimer.singleShot(0, self, lambda: self._render_discovery(found))
        POOL.start(Job(work))

    def _clear_box(self, box):
        while box.count():
            item = box.takeAt(0)
            w = item.widget()
            if w: w.deleteLater()
            elif item.layout(): self._clear_box(item.layout())

    def _render_discovery(self, found):
        self._clear_box(self.disc_box)
        th = load_settings().get("theme", "dark"); p = palette(th)
        if not found:
            self.disc_hint.setText("No wireless-debugging phones found yet. Turn on Wireless debugging "
                                   "on the phone (same Wi-Fi), then tap Refresh.")
            return
        self.disc_hint.setText(f"{len(found)} device{'s' if len(found) != 1 else ''} found \u2014 tap Connect.")
        for label, hp in found:
            row = QHBoxLayout(); row.setSpacing(8)
            nm = QLabel(label); nm.setStyleSheet(f"font-size:12px; font-weight:600; color:{p['text']};")
            addr = QLabel(hp); addr.setStyleSheet(f"font-size:11px; color:{p['dim']};")
            col = QVBoxLayout(); col.setSpacing(1); col.addWidget(nm); col.addWidget(addr)
            row.addLayout(col, 1)
            b = QPushButton("Connect"); b.setObjectName("primary")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, h=hp: self._disc_connect(h))
            row.addWidget(b)
            self.disc_box.addLayout(row)

    def _disc_connect(self, hostport):
        self._say(f"Connecting to {hostport}\u2026")
        def work():
            ok, out = wifi_connect(hostport)
            QTimer.singleShot(0, self, lambda: (
                self.conn_host.setText(hostport),
                self._say(f"Connected to {hostport} \u2713 — it now appears in the device list." if ok
                          else f"Couldn't connect: {out}. Make sure the phone is awake and on the same Wi-Fi.", ok)))
        POOL.start(Job(work))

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
                     "or in Developer options tap \u201cRevoke USB debugging authorizations\u201d and reconnect. "
                     "Prefer no cable? Use the \U0001F4F6 Wi-Fi button at the top to connect wirelessly.")
        tip.setWordWrap(True); tip.setStyleSheet(f"color:{DIM}; font-size:12px; background:{CARD2}; border-radius:10px; padding:10px;")
        v.addWidget(tip)

# ---------------- main window ----------------
# ---------------- settings dialog ----------------
class SettingsDialog(QDialog):
    def __init__(self, parent=None, on_change=None, on_appearance=None):
        super().__init__(parent)
        self.on_change = on_change
        self.on_appearance = on_appearance
        self._update = None
        self._capturing = None
        self.setWindowTitle(f"{APP_NAME} — Settings")
        self.setWindowIcon(app_icon())
        self.setFixedSize(500, 680)
        th = load_settings().get("theme", "dark")
        p = palette(th)
        self.setStyleSheet(build_style(th) + f"""
            QFrame#opt {{ background: {p['card2']}; border: 2px solid {p['border']}; border-radius: 14px; }}
            QFrame#opt:hover {{ border-color: {p['dim']}; }}
            QFrame#optsel {{ background: {'#10241a' if th == 'dark' else '#e2f7ec'};
                border: 2px solid {ACCENT}; border-radius: 14px; }}
            QPushButton#link {{ background: transparent; border: none; color: {ACCENT};
                font-size: 12px; padding: 2px 4px; }}
            QPushButton#link:hover {{ color: #5fe89d; }}
            QPushButton#key {{ background: {p['card2']}; border: 1px solid {p['border']};
                border-radius: 8px; padding: 5px 12px; font-weight: 600; color: {p['text']}; }}
            QPushButton#key:hover {{ border-color: {ACCENT}; }}
            QPushButton#sz {{ background: {p['card2']}; border: 1px solid {p['border']};
                border-radius: 8px; padding: 6px 14px; color: {p['text']}; }}
            QPushButton#szsel {{ background: {ACCENT}; border: none; border-radius: 8px;
                padding: 6px 14px; color: #06130b; font-weight: 600; }}
        """)
        v = QVBoxLayout(self); v.setContentsMargins(24, 18, 24, 16); v.setSpacing(9)
        t = QLabel("Settings"); t.setStyleSheet("font-size:18px; font-weight:700;")
        v.addWidget(t)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        host = QWidget(); sv = QVBoxLayout(host); sv.setContentsMargins(0, 0, 8, 0); sv.setSpacing(9)

        # ---- Audio ----
        a = QLabel("Audio output — tap to select"); a.setStyleSheet("font-size:13px; font-weight:600;")
        sv.addWidget(a)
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
            nm = QLabel(name); nm.setStyleSheet(f"font-size:14px; font-weight:600; background:transparent; border:none; color:{p['text']};")
            ds = QLabel(desc); ds.setStyleSheet(f"color:{p['dim']}; font-size:11px; background:transparent; border:none;")
            tv.addWidget(nm); tv.addWidget(ds); h.addLayout(tv, 1)
            chk = QLabel(); chk.setFixedSize(24, 24); chk.setAlignment(Qt.AlignCenter)
            h.addWidget(chk)
            f.mousePressEvent = lambda e, k=key: self._select(k)
            sv.addWidget(f)
            self.opts[key] = (f, nm, chk)
        note = QLabel("On phones older than Android 11 the sound always stays on the phone. "
                      "Changes apply to open mirrors immediately.")
        note.setWordWrap(True); note.setStyleSheet(f"color:{p['dim']}; font-size:11px;")
        sv.addWidget(note)

        # ---- Appearance ----
        sv.addWidget(self._line())
        ap = QLabel("Appearance"); ap.setStyleSheet("font-size:13px; font-weight:600;")
        sv.addWidget(ap)
        apset = appearance_setting()
        tr = QHBoxLayout(); tr.setSpacing(8)
        self.theme_opts = {}
        for key, icon, name in (("dark", "\U0001F319", "Dark"), ("light", "\u2600", "Light")):
            f = QFrame(); f.setObjectName("opt"); f.setFixedHeight(44)
            f.setCursor(Qt.PointingHandCursor)
            h = QHBoxLayout(f); h.setContentsMargins(12, 4, 12, 4); h.setSpacing(8)
            ic = QLabel(icon); ic.setStyleSheet("font-size:16px; background:transparent; border:none;")
            nm = QLabel(name); nm.setStyleSheet(f"font-size:13px; font-weight:600; background:transparent; border:none; color:{p['text']};")
            chk = QLabel(); chk.setFixedSize(20, 20); chk.setAlignment(Qt.AlignCenter)
            h.addWidget(ic); h.addWidget(nm); h.addStretch(); h.addWidget(chk)
            f.mousePressEvent = lambda e, k=key: self._select_theme(k)
            tr.addWidget(f)
            self.theme_opts[key] = (f, nm, chk)
        sv.addLayout(tr)

        orow = QHBoxLayout(); orow.setSpacing(10)
        ol = QLabel("Control-bar opacity"); ol.setStyleSheet("font-size:12px;")
        self.op_slider = QSlider(Qt.Horizontal); self.op_slider.setRange(40, 100)
        self.op_slider.setValue(apset["opacity"])
        self.op_val = QLabel(f"{apset['opacity']}%"); self.op_val.setFixedWidth(40)
        self.op_val.setStyleSheet(f"color:{p['dim']}; font-size:12px;")
        self.op_slider.valueChanged.connect(self._opacity_changed)
        orow.addWidget(ol); orow.addWidget(self.op_slider, 1); orow.addWidget(self.op_val)
        sv.addLayout(orow)

        srow = QHBoxLayout(); srow.setSpacing(8)
        sl = QLabel("Button size"); sl.setStyleSheet("font-size:12px;")
        srow.addWidget(sl); srow.addStretch()
        self.sz_btns = {}
        for key, name in (("small", "Small"), ("medium", "Medium"), ("large", "Large")):
            b = QPushButton(name); b.setObjectName("sz"); b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, k=key: self._select_size(k))
            srow.addWidget(b); self.sz_btns[key] = b
        sv.addLayout(srow)

        brow = QHBoxLayout(); brow.setSpacing(10)
        bl = QLabel("Phone border"); bl.setStyleSheet("font-size:12px;")
        self.bd_slider = QSlider(Qt.Horizontal); self.bd_slider.setRange(0, 8)
        self.bd_slider.setValue(apset["border_width"])
        self.bd_val = QLabel(f"{apset['border_width']} px"); self.bd_val.setFixedWidth(40)
        self.bd_val.setStyleSheet(f"color:{p['dim']}; font-size:12px;")
        self.bd_slider.valueChanged.connect(self._border_changed)
        self.bd_color = QPushButton(); self.bd_color.setFixedSize(28, 22)
        self.bd_color.setCursor(Qt.PointingHandCursor)
        self.bd_color.setToolTip("Border color")
        self.bd_color.clicked.connect(self._pick_border_color)
        brow.addWidget(bl); brow.addWidget(self.bd_slider, 1); brow.addWidget(self.bd_val)
        brow.addWidget(self.bd_color)
        sv.addLayout(brow)
        bnote = QLabel("Border draws a colored ring around the phone screen (0 = off).")
        bnote.setStyleSheet(f"color:{p['dim']}; font-size:11px;"); sv.addWidget(bnote)

        arow = QHBoxLayout(); arow.setSpacing(10)
        al = QLabel("Accent color"); al.setStyleSheet("font-size:12px;")
        arow.addWidget(al); arow.addStretch()
        self.ac_color = QPushButton(); self.ac_color.setFixedSize(28, 22)
        self.ac_color.setCursor(Qt.PointingHandCursor)
        self.ac_color.setToolTip("Pick the app accent color (buttons, highlights)")
        self.ac_color.clicked.connect(self._pick_accent)
        arow.addWidget(self.ac_color)
        sv.addLayout(arow)

        siderow = QHBoxLayout(); siderow.setSpacing(8)
        sidel = QLabel("Button bar side"); sidel.setStyleSheet("font-size:12px;")
        siderow.addWidget(sidel); siderow.addStretch()
        self.side_btns = {}
        for key, name in (("left", "Left"), ("right", "Right")):
            b = QPushButton(name); b.setObjectName("sz"); b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, k=key: self._select_side(k))
            siderow.addWidget(b); self.side_btns[key] = b
        sv.addLayout(siderow)

        crow = QHBoxLayout(); crow.setSpacing(10)
        cl = QLabel("Corner roundness"); cl.setStyleSheet("font-size:12px;")
        self.cr_slider = QSlider(Qt.Horizontal); self.cr_slider.setRange(0, 30)
        self.cr_slider.setValue(apset["corner_radius"])
        self.cr_val = QLabel(f"{apset['corner_radius']}%"); self.cr_val.setFixedWidth(40)
        self.cr_val.setStyleSheet(f"color:{p['dim']}; font-size:12px;")
        self.cr_slider.valueChanged.connect(self._corner_changed)
        crow.addWidget(cl); crow.addWidget(self.cr_slider, 1); crow.addWidget(self.cr_val)
        sv.addLayout(crow)

        # ---- Hotkeys ----
        sv.addWidget(self._line())
        hk = QLabel("Hotkeys — active while the mirror window is focused")
        hk.setStyleSheet("font-size:13px; font-weight:600;"); sv.addWidget(hk)
        self.hk_btns = {}
        hks = hotkey_settings()
        for act in HOTKEY_ACTIONS:
            row = QHBoxLayout(); row.setSpacing(8)
            lbl = QLabel(HOTKEY_LABELS[act]); lbl.setStyleSheet("font-size:12px;")
            btn = QPushButton(hotkey_text(hks[act])); btn.setObjectName("key")
            btn.setCursor(Qt.PointingHandCursor); btn.setFixedWidth(130)
            btn.setToolTip("Click, then press the key combination you want")
            btn.clicked.connect(lambda _, a=act: self._start_capture(a))
            row.addWidget(lbl); row.addStretch(); row.addWidget(btn)
            sv.addLayout(row)
            self.hk_btns[act] = btn
        hrow = QHBoxLayout(); hrow.addStretch()
        reset = QPushButton("Reset hotkeys to defaults"); reset.setObjectName("link")
        reset.setCursor(Qt.PointingHandCursor); reset.clicked.connect(self._reset_hotkeys)
        hrow.addWidget(reset); sv.addLayout(hrow)
        self.hk_hint = QLabel("Tip: click a key button, then press any key or combo "
                              "(e.g. F6 or Ctrl+Alt+P). Esc cancels.")
        self.hk_hint.setWordWrap(True); self.hk_hint.setStyleSheet(f"color:{p['dim']}; font-size:11px;")
        sv.addWidget(self.hk_hint)

        # ---- About ----
        sv.addWidget(self._line())
        ab = QLabel("About"); ab.setStyleSheet("font-size:13px; font-weight:600;")
        sv.addWidget(ab)
        info = QLabel(f"{APP_NAME}  ·  version {APP_VERSION}\nDeveloper: {DEVELOPER}")
        info.setStyleSheet(f"color:{p['text']}; font-size:12px;")
        sv.addWidget(info)
        links = QHBoxLayout(); links.setSpacing(6)
        b_prof = QPushButton("GitHub profile"); b_prof.setObjectName("link")
        b_prof.setCursor(Qt.PointingHandCursor)
        b_prof.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PROFILE_URL)))
        b_repo = QPushButton("Project repository"); b_repo.setObjectName("link")
        b_repo.setCursor(Qt.PointingHandCursor)
        b_repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        links.addWidget(b_prof); links.addWidget(b_repo); links.addStretch()
        sv.addLayout(links)
        upd = QHBoxLayout(); upd.setSpacing(8)
        self.b_check = QPushButton("Check for update"); self.b_check.setObjectName("ghost")
        self.b_check.setCursor(Qt.PointingHandCursor)
        self.b_check.clicked.connect(self._check_update)
        upd.addWidget(self.b_check)
        self.b_install = QPushButton("Download && install"); self.b_install.setObjectName("primary")
        self.b_install.setCursor(Qt.PointingHandCursor); self.b_install.hide()
        self.b_install.clicked.connect(self._download_install)
        upd.addWidget(self.b_install); upd.addStretch()
        sv.addLayout(upd)
        self.upd_lbl = QLabel(""); self.upd_lbl.setWordWrap(True)
        self.upd_lbl.setStyleSheet(f"color:{p['dim']}; font-size:11px;")
        sv.addWidget(self.upd_lbl)

        # ---- Reset ----
        sv.addWidget(self._line())
        rrow = QHBoxLayout(); rrow.setSpacing(8)
        rlbl = QLabel("Reset"); rlbl.setStyleSheet("font-size:13px; font-weight:600;")
        rrow.addWidget(rlbl); rrow.addStretch()
        self.b_reset = QPushButton("Reset all settings to defaults"); self.b_reset.setObjectName("ghost")
        self.b_reset.setCursor(Qt.PointingHandCursor)
        self.b_reset.setToolTip("Restore audio, appearance and hotkeys to defaults. Device nicknames are kept.")
        self.b_reset.clicked.connect(self._reset_all)
        rrow.addWidget(self.b_reset)
        sv.addLayout(rrow)
        sv.addStretch()
        scroll.setWidget(host); v.addWidget(scroll, 1)

        row = QHBoxLayout(); row.addStretch()
        ok = QPushButton("Done"); ok.setObjectName("primary")
        ok.setCursor(Qt.PointingHandCursor); ok.clicked.connect(self.accept)
        row.addWidget(ok); v.addLayout(row)
        self._select(audio_setting(), save=False)
        self._select_theme(apset["theme"], save=False)
        self._select_size(apset["button_size"], save=False)
        self._sync_border_color(apset["border_color"])
        self._select_side(apset["bar_side"], save=False)
        self._sync_accent(apset["accent"])

    def _line(self):
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet(f"background:{BORDER};")
        return line

    def _select(self, key, save=True):
        th = load_settings().get("theme", "dark")
        p = palette(th)
        for k, (f, nm, chk) in self.opts.items():
            on = k == key
            f.setObjectName("optsel" if on else "opt")
            f.style().unpolish(f); f.style().polish(f)
            nm.setStyleSheet(f"font-size:14px; font-weight:600; background:transparent; "
                             f"border:none; color:{ACCENT if on else p['text']};")
            chk.setText("\u2713" if on else "")
            chk.setStyleSheet(f"background:{ACCENT if on else p['card']}; "
                              f"color:{'#06130b' if on else p['dim']}; border-radius:10px; "
                              f"font-size:13px; font-weight:700;")
        if save:
            s = load_settings(); s["audio"] = key; save_settings(s)
            if self.on_change:
                self.on_change(key)

    # ---- appearance handlers ----
    def _select_theme(self, key, save=True):
        for k, (f, nm, chk) in self.theme_opts.items():
            on = k == key
            f.setObjectName("optsel" if on else "opt")
            f.style().unpolish(f); f.style().polish(f)
            chk.setText("\u2713" if on else "")
            chk.setStyleSheet(f"background:{ACCENT if on else 'transparent'}; "
                              f"color:{'#06130b' if on else '#8b949e'}; border-radius:10px; "
                              f"font-size:12px; font-weight:700;")
        if save:
            s = load_settings(); s["theme"] = key; save_settings(s)
            if self.on_appearance: self.on_appearance()

    def _opacity_changed(self, v):
        self.op_val.setText(f"{v}%")
        s = load_settings(); s["bar_opacity"] = v; save_settings(s)
        if self.on_appearance: self.on_appearance()

    def _select_size(self, key, save=True):
        for k, b in self.sz_btns.items():
            b.setObjectName("szsel" if k == key else "sz")
            b.style().unpolish(b); b.style().polish(b)
        if save:
            s = load_settings(); s["button_size"] = key; save_settings(s)
            if self.on_appearance: self.on_appearance()

    def _border_changed(self, v):
        self.bd_val.setText(f"{v} px")
        s = load_settings(); s["border_width"] = v; save_settings(s)
        if self.on_appearance: self.on_appearance()

    def _sync_border_color(self, color):
        self.bd_color.setStyleSheet(f"background:{color}; border:1px solid {BORDER}; border-radius:6px;")

    def _pick_border_color(self):
        cur = appearance_setting()["border_color"]
        c = QColorDialog.getColor(QColor(cur), self, "Phone border color")
        if c.isValid():
            s = load_settings(); s["border_color"] = c.name(); save_settings(s)
            self._sync_border_color(c.name())
            if self.on_appearance: self.on_appearance()

    def _sync_accent(self, color):
        self.ac_color.setStyleSheet(f"background:{color}; border:1px solid {BORDER}; border-radius:6px;")

    def _pick_accent(self):
        cur = appearance_setting()["accent"]
        c = QColorDialog.getColor(QColor(cur), self, "Accent color")
        if c.isValid():
            s = load_settings(); s["accent"] = c.name(); save_settings(s)
            apply_accent()
            self._sync_accent(c.name())
            if self.on_appearance: self.on_appearance()

    def _select_side(self, key, save=True):
        for k, b in self.side_btns.items():
            b.setObjectName("szsel" if k == key else "sz")
            b.style().unpolish(b); b.style().polish(b)
        if save:
            s = load_settings(); s["bar_side"] = key; save_settings(s)
            if self.on_appearance: self.on_appearance()

    def _corner_changed(self, v):
        self.cr_val.setText(f"{v}%")
        s = load_settings(); s["corner_radius"] = v; save_settings(s)
        if self.on_appearance: self.on_appearance()

    def _reset_all(self):
        s = load_settings()
        nn = s.get("nicknames", {})  # keep user nicknames
        s.clear()
        if nn: s["nicknames"] = nn
        save_settings(s)
        apply_accent()
        ap = appearance_setting()
        self._select(audio_setting(), save=False)
        self._select_theme(ap["theme"], save=False)
        self._select_size(ap["button_size"], save=False)
        self._select_side(ap["bar_side"], save=False)
        self._sync_border_color(ap["border_color"])
        self._sync_accent(ap["accent"])
        self.op_slider.setValue(ap["opacity"])
        self.bd_slider.setValue(ap["border_width"])
        self.cr_slider.setValue(ap["corner_radius"])
        hks = hotkey_settings()
        for act, btn in self.hk_btns.items():
            btn.setText(hotkey_text(hks[act]))
        self.hk_hint.setText("All settings restored to defaults (nicknames kept).")
        if self.on_change: self.on_change(audio_setting())
        if self.on_appearance: self.on_appearance()

    # ---- hotkey capture ----
    def _start_capture(self, act):
        self._capturing = act
        self.hk_btns[act].setText("Press a key\u2026")
        self.hk_hint.setText(f"Listening for a new key for \u201c{HOTKEY_LABELS[act]}\u201d — "
                             "press any key or combo. Esc cancels.")
        self.hk_btns[act].setFocus()

    def keyPressEvent(self, e):
        if self._capturing:
            act = self._capturing
            if e.key() == Qt.Key_Escape:
                self._capturing = None
                self.hk_btns[act].setText(hotkey_text(hotkey_settings()[act]))
                self.hk_hint.setText("Capture cancelled.")
                return
            if e.key() in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta):
                return  # wait for the actual key
            act = self._capturing
            self._capturing = None
            vk = int(e.nativeVirtualKey())
            mods = ((1 if e.modifiers() & Qt.ControlModifier else 0)
                    | (2 if e.modifiers() & Qt.AltModifier else 0)
                    | (4 if e.modifiers() & Qt.ShiftModifier else 0))
            s = load_settings()
            hks = s.get("hotkeys", {})
            hks[act] = {"vk": vk, "mods": mods}
            s["hotkeys"] = hks; save_settings(s)
            self.hk_btns[act].setText(hotkey_text(hks[act]))
            self.hk_hint.setText(f"{HOTKEY_LABELS[act]} \u2192 {hotkey_text(hks[act])} \u2713")
            if self.on_appearance: self.on_appearance()
            return
        super().keyPressEvent(e)

    def _reset_hotkeys(self):
        s = load_settings(); s["hotkeys"] = dict(HOTKEY_DEFAULTS); save_settings(s)
        for act, btn in self.hk_btns.items():
            btn.setText(hotkey_text(HOTKEY_DEFAULTS[act]))
        self.hk_hint.setText("Hotkeys reset to defaults (F1\u2013F5).")
        if self.on_appearance: self.on_appearance()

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
        self.cards = {}
        self.last_devices = {}
        self.last_sig = None
        self.setStyleSheet(build_style(load_settings().get("theme", "dark")))

        central = QWidget(); self.setCentralWidget(central)
        v = QVBoxLayout(central); v.setContentsMargins(28, 22, 28, 18); v.setSpacing(14)
        head = QHBoxLayout()
        logo = QLabel(); logo.setPixmap(phone_pixmap(30, 38)); head.addWidget(logo)
        title = QLabel(APP_NAME); title.setStyleSheet("font-size:24px; font-weight:700;")
        head.addWidget(title); head.addStretch()
        self.scan_lbl = QLabel("\u25cf Scanning for phones\u2026")
        self.scan_lbl.setStyleSheet(f"color:{ACCENT}; font-size:12px;")
        head.addWidget(self.scan_lbl)
        wifi = QToolButton(); wifi.setText("\U0001F4F6"); wifi.setToolTip("Connect a phone over Wi-Fi")
        wifi.setCursor(Qt.PointingHandCursor)
        wifi.setStyleSheet(f"QToolButton {{ background:{CARD2}; border:1px solid {BORDER}; "
                           f"border-radius:9px; color:{TEXT}; font-size:15px; padding:4px 9px; }} "
                           f"QToolButton:hover {{ border-color:{ACCENT}; }}")
        wifi.clicked.connect(self._open_wifi)
        head.addSpacing(8); head.addWidget(wifi)
        gear = QToolButton(); gear.setText("\u2699"); gear.setToolTip("Settings")
        gear.setCursor(Qt.PointingHandCursor)
        gear.setStyleSheet(f"QToolButton {{ background:{CARD2}; border:1px solid {BORDER}; "
                           f"border-radius:9px; color:{TEXT}; font-size:15px; padding:4px 9px; }} "
                           f"QToolButton:hover {{ border-color:{ACCENT}; }}")
        gear.clicked.connect(lambda: SettingsDialog(
            self, on_change=self._audio_changed,
            on_appearance=self._appearance_changed).exec())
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
        self.last_devices = devices
        sig = tuple(sorted((s, i["state"], i["model"]) for s, i in devices.items()))
        open_sig = tuple(sorted(self.windows.keys()))
        if (sig, open_sig) == self.last_sig:
            # same layout: refresh battery readouts in place (no card rebuild)
            for s, card in self.cards.items():
                i = devices.get(s)
                if i: card.set_battery(i.get("battery"), i.get("charging", False))
            return
        self.last_sig = (sig, open_sig)
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w: w.deleteLater()
        self.cards = {}
        if not devices:
            self.grid.addWidget(SetupGuide(), 0, 0)
            self.scan_lbl.setText("\u25cf Scanning for phones\u2026")
            return
        n = sum(1 for i in devices.values() if i["state"] == "device")
        self.scan_lbl.setText(f"\u25cf {n} phone{'s' if n != 1 else ''} ready \u2014 live detection on")
        for idx, (serial, info) in enumerate(sorted(devices.items())):
            card = DeviceCard(serial, info, self.open_mirror, self._modes_open(serial),
                              self.stop_mirror, self._wifi_disconnect, self._rename_device)
            self.grid.addWidget(card, idx // 3, idx % 3)
            self.cards[serial] = card

    def _modes_open(self, serial):
        m = set()
        if serial in self.windows: m.add("mirror")
        if serial + "::dex" in self.windows: m.add("dex")
        return m

    def _rename_device(self, serial):
        cur = nickname(serial)
        name, ok = QInputDialog.getText(self, "Rename device",
                                        "Nickname for this phone (leave blank to reset):", text=cur)
        if ok:
            set_nickname(serial, name)
            self.last_sig = None
            self.update_devices(self.last_devices)

    def _open_wifi(self):
        WifiDialog(self, getattr(self, "last_devices", {})).exec()

    def _wifi_disconnect(self, serial):
        def work():
            wifi_disconnect(serial)
        POOL.start(Job(work))

    def _appearance_changed(self):
        # re-theme the picker and apply appearance/hotkeys to every open mirror
        apply_accent()
        self.setStyleSheet(build_style(load_settings().get("theme", "dark")))
        for w in list(self.windows.values()):
            w.apply_appearance()
        self.last_sig = None  # rebuild cards so their colors follow the theme
        if getattr(self, "last_devices", None) is not None:
            self.update_devices(self.last_devices)

    def open_mirror(self, serial, info, mode="mirror"):
        key = serial if mode == "mirror" else serial + "::dex"
        if key in self.windows:
            w = self.windows[key]; w.show(); w.raise_(); w.activateWindow(); return
        w = PhoneWindow(serial, info, self._mirror_closed, mode=mode)
        self.windows[key] = w
        w.show()
        self.last_sig = None

    def stop_mirror(self, serial):
        for key in (serial, serial + "::dex"):
            w = self.windows.get(key)
            if w: w.close()

    def _audio_changed(self, mode):
        # apply the new routing to every open mirror right away
        for w in list(self.windows.values()):
            w.set_audio_mode(mode)

    def _mirror_closed(self, key):
        self.windows.pop(key, None)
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
    apply_accent()
    app = QApplication(sys.argv)
    app.setStyleSheet(build_style(load_settings().get("theme", "dark")))
    app.setWindowIcon(app_icon())
    w = MainWindow(); w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()