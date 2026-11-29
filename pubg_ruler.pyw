"""
PUBG Map Ruler v4 - โปรแกรมวัดระยะบนแมพ PUBG (แยกจากตัวเกม 100%)
- ไม่อ่านหน่วยความจำเกม ไม่ฉีดโค้ด ไม่ทับหน้าจอเกม
- แค่จับภาพหน้าจอ (แบบเดียวกับ Print Screen / OBS) แล้วคลิกวัดในหน้าต่างของโปรแกรมเอง

ปุ่มลัดทั่วระบบ (ตั้งค่าที่ไอคอนเฟือง): ค่าเริ่มต้น F8 = จับแมพ, F9 = ซ่อน/แสดง
ในโปรแกรม:
  คลิกซ้าย = ปักจุด | ลากซ้าย = เลื่อน | ล้อเมาส์ = ซูม
  ค่าเริ่มต้น (เปลี่ยนได้ทั้งหมดที่ ตั้งค่า > ปุ่มลัด):
  คลิกขวา = ย้อน | Ctrl+คลิกขวา = จุดโดด | 1/2/3 = หลายจุด/2 จุด/เส้นบิน | C = ปรับสเกล | G = กริด
  S = ตั้งค่า | F = พอดีจอ | Esc = ยกเลิก/ล้างจุด | Ctrl+Z = ย้อน | = / - = ซูม

ต้องมี: Python 3.9+ และ Pillow  (pip install pillow)
"""
import hashlib, json, math, os, queue, subprocess, sys, threading, time, urllib.request
import tkinter as tk
from tkinter import filedialog, font as tkfont

try:
    from PIL import Image, ImageTk, ImageGrab, ImageDraw, ImageFont
except ImportError:
    Image = None

IS_WIN = sys.platform.startswith("win")
if IS_WIN:
    import ctypes, ctypes.wintypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass

VERSION = "4.2.0"
# อัปเดตอัตโนมัติ: ดึงจาก GitHub Releases ของ repo นี้ (ไฟล์ .exe + .sha256 สำหรับตรวจความถูกต้อง)
UPDATE_REPO = "Cinnammonmio/pubg-map-ruler"
UPDATE_ASSET = "PUBG_Map_Ruler.exe"
# ภาพแมพทางการของ PUBG (github.com/pubg/api-assets) — โหลดในโปรแกรม ไม่แจกไปกับ exe
MAP_URL = "https://media.githubusercontent.com/media/pubg/api-assets/master/Assets/Maps/{}_Main_High_Res.png"
UA = {"User-Agent": "PUBG-Map-Ruler-Updater"}


def vtuple(v):
    try: return tuple(int(x) for x in v.strip().lstrip("vV").split("."))
    except ValueError: return (0,)
MAPS = [("Erangel", 8), ("Miramar", 8), ("Taego", 8), ("Deston", 8), ("Rondo", 8),
        ("Vikendi", 8), ("Sanhok", 4), ("Paramo", 3), ("Karakin", 2)]
KM = dict(MAPS)
# ค่าการโดดต่อแมพ — ที่มา: ไกด์ชุมชน (bobdaget.github.io/starter.html, 2022) ไม่ใช่ค่าทางการ
# Deston / Rondo ไม่มีข้อมูล -> ใช้ค่าแบบ Erangel (แมพ 8x8 เหมือนกัน) · ความเร็วดิ่งสูงสุดราว 232-235 กม./ชม.
JUMP_FIELDS = {"jump": ("ระยะเริ่มโดด", "ม.", "กระโดดเมื่อจุดที่จะลงอยู่ห่างเท่านี้ (วัดเป็นเส้นตรง) แล้วดิ่งไปหา"),
               "dive": ("ระยะดิ่งตรงลง", "ม.", "เหลือระยะถึงจุดลงเท่านี้ ให้ก้มกล้องดิ่งตรงลง"),
               "speed": ("ความเร็วดิ่ง", "กม./ชม.", "ความเร็วตอนดิ่งเข้าหาจุดลง (ก้มกล้องลง + กด W ค้าง)"),
               "glide_speed": ("ความเร็วตอนร่อน", "กม./ชม.",
                               "จุดลงไกลกว่าระยะเริ่มโดด: คุมความเร็วนี้ระหว่างร่อน จนเหลือระยะดิ่งตรงลง "
                               "(เงยกล้องขึ้น + กด W = ร่อนได้ไกลสุด)"),
               "glide": ("ระยะร่อนไกลสุด", "ม.", "จุดลงไกลจากเส้นบินเกินนี้ จะเตือนว่าอาจร่อนไปไม่ถึง")}


def _jd(jump, dive):
    return {"jump": jump, "dive": dive, "speed": 234, "glide_speed": 126, "glide": 2500}


JUMP_DEFAULTS = {"Erangel": _jd(925, 165), "Miramar": _jd(925, 165), "Taego": _jd(925, 165),
                 "Deston": _jd(925, 165), "Rondo": _jd(925, 165), "Vikendi": _jd(1025, 165),
                 "Sanhok": _jd(1200, 165), "Paramo": _jd(250, 200), "Karakin": _jd(250, 200)}
BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]))
CFG_PATH = os.path.join(BASE, "pubg_ruler.json")
MAP_DIR = os.path.join(BASE, "maps")
THUMB_DIR = os.path.join(MAP_DIR, "_thumbs")
DIRS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

# ---------- สี ----------
BG, PANEL, CARD, HOVER, LINE = "#0d1014", "#14181d", "#1b2027", "#262d35", "#2a3139"
HUD = "#111418"
TEXT, MUTED = "#e8ecf1", "#8a95a2"
ACCENT, ACCENT_H, ON_ACCENT = "#f2a93b", "#ffbc5c", "#1b1305"
WARN, SKY, DANGER = "#ff9d7a", "#4fc3f7", "#e5484d"
BLANK = (34, 41, 37)

UI = "Segoe UI"   # เปลี่ยนเป็นฟอนต์ที่มีภาษาไทยตอนเริ่ม (pick_fonts)
ICON = None       # Segoe Fluent Icons / Segoe MDL2 Assets ถ้ามี
GLYPH = {"settings": ("", "⚙"), "camera": ("", "◉"), "fit": ("", "⤢"),
         "undo": ("", "↶"), "clear": ("", "⌫"), "min": ("", "—"),
         "close": ("", "✕"), "move": ("", "✥")}

# ---------- ปุ่มลัด ----------
VK = {f"F{i}": 0x6F + i for i in range(1, 13)}
VK.update({c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"})
VK.update({f"Num{i}": 0x60 + i for i in range(10)})
VK.update({"Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23, "PageUp": 0x21,
           "PageDown": 0x22, "Pause": 0x13, "ScrollLock": 0x91, "`": 0xC0})
VK.update({"Esc": 0x1B, "Space": 0x20, "Tab": 0x09, "Enter": 0x0D, "Left": 0x25, "Up": 0x26, "Right": 0x27,
           "Down": 0x28, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE,
           "/": 0xBF, "\\": 0xDC, "NumAdd": 0x6B, "NumSub": 0x6D, "NumMul": 0x6A, "NumDiv": 0x6F, "NumDot": 0x6E})
VK_REV = {v: k for k, v in VK.items()}
# ปุ่มในโปรแกรม (ทำงานเมื่อหน้าต่างโปรแกรมโฟกัสอยู่) — เปลี่ยนได้ทั้งหมด
KEY_ACTIONS = {"mode_path": ("โหมดหลายจุด", "1"), "mode_two": ("โหมด 2 จุด", "2"), "mode_plane": ("วาดเส้นบิน", "3"),
               "cal": ("ปรับสเกล", "C"), "grid": ("เปิด/ปิดกริด", "G"), "settings": ("ตั้งค่า", "S"),
               "fit": ("พอดีจอ", "F"), "undo": ("ย้อน", "Ctrl+Z"), "escape": ("ยกเลิก / ล้างจุด", "Esc"),
               "zoom_in": ("ซูมเข้า", "="), "zoom_out": ("ซูมออก", "-"),
               "full_map": ("กลับไปภาพแมพเต็ม", "M")}
# ปุ่มเมาส์ (คลิกซ้ายเปล่า / ลาก / ล้อเมาส์ ใช้ปักจุด เลื่อน ซูม — ไม่ให้เปลี่ยน)
MOUSE_ACTIONS = {"undo_click": ("ย้อนจุดล่าสุด", "MouseR"), "target_click": ("ปัก/ลบจุดโดด", "Ctrl+MouseR")}
MOUSE_BTN = {1: "MouseL", 2: "MouseM", 3: "MouseR"}


def spec_text(s):
    """ข้อความแสดงผลของปุ่ม: 'Ctrl+MouseR' -> 'Ctrl+คลิกขวา'"""
    if not s: return "ไม่ใช้"
    return s.replace("MouseR", "คลิกขวา").replace("MouseM", "คลิกกลาง").replace("MouseL", "คลิกซ้าย")


def mods_now(e):
    """Ctrl/Alt/Shift ที่กดค้างอยู่ตอนเกิดเหตุการณ์"""
    if IS_WIN:
        gks = ctypes.windll.user32.GetKeyState
        return [m for m, v in (("Ctrl", 0x11), ("Alt", 0x12), ("Shift", 0x10)) if gks(v) & 0x8000]
    return [m for m, bit in (("Ctrl", 0x4), ("Alt", 0x8), ("Shift", 0x1)) if e.state & bit]
MODS = {"Ctrl": 0x2, "Alt": 0x1, "Shift": 0x4}
ACTIONS = {"capture": ("จับภาพแมพ", "F8"), "toggle": ("ซ่อน/แสดงโปรแกรม", "F9"),
           "clear": ("ล้างจุด", ""), "plane": ("เริ่มวาดเส้นเครื่องบิน", "")}
WM_HOTKEY, WM_RELOAD = 0x0312, 0x8001


def parse_hk(s):
    """'Ctrl+Alt+F8' -> (mods, vk) หรือ None"""
    if not s: return None
    parts = s.split("+"); key = parts[-1]
    if key not in VK: return None
    mods = 0
    for p in parts[:-1]:
        if p not in MODS: return None
        mods |= MODS[p]
    return mods, VK[key]


def load_cfg():
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def fmt(m):
    return f"{m/1000:.2f} กม." if m >= 1000 else f"{round(m)} ม."


def build_pyr(im):
    """ภาพย่อหลายระดับ เพื่อให้ซูมออก/ลากภาพแมพใหญ่ (เช่น 8192px) ได้ลื่น"""
    pyr = [im]
    while max(pyr[-1].size) > 1400:
        pyr.append(pyr[-1].reduce(2))
    return pyr


def is_admin():
    try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False


ADMIN = IS_WIN and is_admin()


def ensure_admin():
    """PUBG รันแบบ admin -> Windows จะไม่ส่งปุ่มลัด (RegisterHotKey) ให้โปรแกรมสิทธิ์ปกติตอนอยู่ในเกม
    จึงเปิดตัวเองใหม่แบบ admin (มีหน้าต่าง UAC ถาม) ปิดได้ในหน้าตั้งค่า"""
    if not IS_WIN or ADMIN or "--no-admin" in sys.argv: return
    if not load_cfg().get("run_as_admin", True): return
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, ""
    else:
        exe, params = sys.executable, f'"{os.path.abspath(sys.argv[0])}"'
    try:
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, BASE, 1)
    except Exception:
        r = 0
    if r > 32: sys.exit(0)  # ตัวใหม่แบบ admin เปิดแล้ว; ถ้าผู้ใช้กดไม่ยอม ก็รันต่อแบบปกติ


def log_error(*exc):
    import traceback
    try:
        with open(os.path.join(BASE, "pubg_ruler_error.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("\n[%Y-%m-%d %H:%M:%S]\n") + "".join(traceback.format_exception(*exc)))
    except Exception:
        pass


def pick_fonts(root):
    """Segoe UI ไม่มีตัวอักษรไทย -> ใช้ Leelawadee UI (มากับ Windows 10/11) ถ้ามี"""
    global UI, ICON
    fams = set(tkfont.families(root))
    for f in ("Leelawadee UI", "Leelawadee", "Tahoma", "Segoe UI"):
        if f in fams:
            UI = f; break
    for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if f in fams:
            ICON = f; break
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
        try: tkfont.nametofont(name).configure(family=UI)
        except tk.TclError: pass


def F(size, bold=False):
    return (UI, size, "bold") if bold else (UI, size)


def glyph(name):
    g = GLYPH[name]
    return g[0] if ICON else g[1]


def rrect(c, x0, y0, x1, y1, r, **kw):
    """สี่เหลี่ยมมุมมนบน Canvas"""
    r = max(0.5, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


_FONTS = {}


def pil_font(size, bold=True):
    key = (size, bold)
    if key not in _FONTS:
        names = ("LeelaUIb.ttf", "segoeuib.ttf", "arialbd.ttf") if bold else ("LeelawUI.ttf", "segoeui.ttf", "arial.ttf")
        f = None
        for n in names:
            try: f = ImageFont.truetype(n, size); break
            except Exception: pass
        if f is None:
            try: f = ImageFont.load_default(size)
            except TypeError: f = ImageFont.load_default()
        _FONTS[key] = f
    return _FONTS[key]


def set_appwindow(root):
    """หน้าต่างไร้ขอบ (overrideredirect) ให้ยังมีไอคอนบน taskbar / Alt+Tab ได้ + มุมมนบน Windows 11"""
    try:
        u = ctypes.windll.user32
        h = u.GetParent(root.winfo_id())
        st = u.GetWindowLongW(h, -20)
        u.SetWindowLongW(h, -20, (st & ~0x80) | 0x40000)  # -WS_EX_TOOLWINDOW +WS_EX_APPWINDOW
        try: ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 33, ctypes.byref(ctypes.c_int(2)), 4)
        except Exception: pass
    except Exception:
        pass
    root.withdraw(); root.after(10, root.deiconify)


def work_area():
    r = ctypes.wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


class Switch(tk.Canvas):
    def __init__(self, parent, get, set_, k, bg):
        self._ww, self._hh = int(40 * k), int(22 * k)
        super().__init__(parent, width=self._ww, height=self._hh, bg=bg, highlightthickness=0, cursor="hand2")
        self._get, self._set = get, set_
        self.bind("<Button-1>", lambda e: (self._set(not self._get()), self.draw()))
        self.draw()

    def draw(self):
        self.delete("all"); on = bool(self._get()); w, h = self._ww, self._hh
        rrect(self, 1, 1, w - 1, h - 1, (h - 2) / 2, fill=ACCENT if on else "#3a424c", outline="")
        r = h / 2 - 4; cx = w - h / 2 if on else h / 2
        self.create_oval(cx - r, h / 2 - r, cx + r, h / 2 + r, fill="white" if on else "#c9d1da", outline="")


class Slider(tk.Canvas):
    def __init__(self, parent, get, set_, k, bg, width):
        self.k, self._ww, self._hh = k, width, int(22 * k)
        super().__init__(parent, width=width, height=self._hh, bg=bg, highlightthickness=0, cursor="hand2")
        self._get, self._set = get, set_
        self.bind("<Button-1>", self._on); self.bind("<B1-Motion>", self._on)
        self.bind("<ButtonRelease-1>", lambda e: self._set(self._get(), True))
        self.draw()

    def _on(self, e):
        pad = self._hh / 2
        self._set(min(1.0, max(0.0, (e.x - pad) / (self._ww - 2 * pad)))); self.draw()

    def draw(self):
        self.delete("all"); pad = self._hh / 2; y = self._hh / 2; k = self.k
        x = pad + self._get() * (self._ww - 2 * pad)
        self.create_line(pad, y, self._ww - pad, y, fill="#3a424c", width=4 * k, capstyle="round")
        self.create_line(pad, y, x, y, fill=ACCENT, width=4 * k, capstyle="round")
        r = 7 * k; self.create_oval(x - r, y - r, x + r, y + r, fill="white", outline="")


class App:
    def __init__(self, root):
        self.root = root
        self.k = k = max(1.0, root.winfo_fpixels("1i") / 96)
        self.cfg = load_cfg()
        self.cfg.setdefault("calib", {})
        self._migrate_calib()
        hk = self.cfg.setdefault("hotkeys", {})
        for a, (_, d) in ACTIONS.items():
            hk.setdefault(a, d)
        for group, acts in (("keys", KEY_ACTIONS), ("mouse", MOUSE_ACTIONS)):
            g = self.cfg.setdefault(group, {})
            for a, (_, d) in acts.items():
                g.setdefault(a, d)
        for key, v in (("grid_alpha", 0.45), ("frameless", True), ("topmost", True), ("run_as_admin", True),
                       ("auto_update", True)):
            self.cfg.setdefault(key, v)
        self.map_name = self.cfg.get("map", "Erangel")
        if self.map_name not in KM: self.map_name = "Erangel"
        root.geometry(self.cfg.get("geom", f"{int(1200 * k)}x{int(820 * k)}"))
        root.minsize(int(640 * k), int(440 * k))
        root.configure(bg=BG)

        self.img = None; self._pyr = []; self.W = self.H = 1000; self.mpp = 8.0
        self.s, self.tx, self.ty = 1.0, 0.0, 0.0
        self.pts, self.cal_pts, self.plane = [], [], []
        self.target = None  # จุดโดด (Ctrl+คลิกขวา) แยกจากจุดวัดระยะ
        self.cal_mode = False; self.grid = True; self.source = "blank"; self.cal_guess = False
        m = self.cfg.get("mode", "path")
        self.mode = m if m in ("path", "two") else "path"; self.prev_mode = self.mode
        self._photo = None; self._drag = None; self._last = None; self._press = None
        self._wmove = self._wresize = None; self._move_click = 0.0
        self._auto_fit = True  # พอดีจอเองเมื่อย่อ/ขยายหน้าต่าง จนกว่าผู้ใช้จะซูม/เลื่อนเอง
        self._rid = self._hq_id = None; self._fast = False
        self._hits = []; self._hover = None; self._flash = None; self._max_geom = None
        self._mouse = None  # ตำแหน่งเมาส์บน canvas (ใช้วาดเส้นบินตัวอย่าง)
        self._restore_frameless = False; self._tb_bottom = 60
        self.q = queue.Queue(); self.hk_tid = None; self.hk_bad = []; self._load_token = None
        self._listening = None
        self.panel = None; self.panel_open = False
        self.thumb_src = {}; self._card_imgs = {}; self._card_hover = None
        self.cal_m = tk.StringVar(value="1000")
        jp = self.cfg.setdefault("jump", {})
        for name, d in JUMP_DEFAULTS.items():
            mm = jp.setdefault(name, {})
            for f_, v in d.items(): mm.setdefault(f_, v)
        self.cfg.pop("jump_dist", None)  # ค่าเดียวทุกแมพแบบเก่า -> ใช้ค่าต่อแมพแทน
        self.jump_edit = self.map_name; self._jv_lock = False
        self.jump_vars = {f_: tk.StringVar() for f_ in JUMP_FIELDS}
        for f_, var in self.jump_vars.items():
            var.trace_add("write", lambda *a, f_=f_: self._on_jump_var(f_))
        self._fbtn = tkfont.Font(family=UI, size=10, weight="bold")

        self.cv = tk.Canvas(root, bg=BG, highlightthickness=0, cursor="crosshair")
        self.cv.pack(fill="both", expand=True)
        c = self.cv
        c.bind("<Configure>", lambda e: self.fit() if self._auto_fit else self.render())
        c.bind("<ButtonPress-1>", self.on_down)
        c.bind("<B1-Motion>", self.on_drag)
        c.bind("<ButtonRelease-1>", self.on_up)
        c.bind("<ButtonPress-2>", self.on_mouse_btn)
        c.bind("<ButtonPress-3>", self.on_mouse_btn)
        c.bind("<Motion>", self.on_motion)
        c.bind("<Leave>", self.on_leave)
        root.bind_all("<MouseWheel>", self.on_wheel)
        root.bind("<KeyPress>", self.on_key)
        root.bind("<Map>", self.on_map)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self.apply_top(); self.refresh_titles()
        root.after(0, self.apply_frame)
        for ms in (500, 1500, 3000):  # บางครั้ง Windows เปิดหน้าต่างมาแบบย่อ -> คืนให้เอง
            root.after(ms, self.ensure_visible)
        if IS_WIN:
            threading.Thread(target=self.hotkey_loop, daemon=True).start()
        root.after(50, self.poll)
        root.after(80, self.load_map)
        root.after(2500, self.start_thumbs)
        self._upd = None; self._upd_busy = False   # ("ready", tag) เมื่อโหลดเวอร์ชันใหม่เสร็จ
        self._dl = None; self._dl_cancel = False   # สถานะดาวน์โหลดภาพแมพ
        self.cleanup_old_exe()
        if self.cfg.get("auto_update", True): root.after(4000, self.check_update)

    # ---------- calibration store: calib["1920x1080"] = {"Erangel": mpp, ...} ----------
    def _migrate_calib(self):
        cal = self.cfg["calib"]
        for res, v in list(cal.items()):
            if isinstance(v, (int, float)):  # รูปแบบเก่า v2 (ไม่แยกแมพ)
                cal[res] = {self.cfg.get("map", "Erangel"): float(v)}

    def res_key(self):
        return f"{self.W}x{self.H}"

    def get_calib(self):
        """คืน (mpp, เดา?) — ถ้าไม่เคยปรับแมพนี้แต่เคยปรับแมพอื่นที่ความละเอียดเดียวกัน
        ให้เทียบสัดส่วนจากขนาดแมพ (ใช้ได้เมื่อซูมออกสุดทั้งคู่)"""
        cal = self.cfg["calib"].get(self.res_key(), {})
        if self.map_name in cal: return cal[self.map_name], False
        for other, mpp in cal.items():
            if other in KM:
                return mpp * KM[self.map_name] / KM[other], True
        return None, False

    def set_calib(self, mpp):
        self.cfg["calib"].setdefault(self.res_key(), {})[self.map_name] = mpp
        self.save()

    def apply_capture_scale(self):
        self.mpp, self.cal_guess = self.get_calib()
        if not self.mpp:
            self.cal_mode = True; self.cal_pts = []

    # ---------- modes ----------
    def set_mode(self, m):
        if m == "plane":
            self.plane = []; self.mode = "plane"
        else:
            self.mode = self.prev_mode = m; self.cfg["mode"] = m
            if m == "two" and len(self.pts) > 2: self.pts = self.pts[-2:]
        self.update()

    def on_escape(self):
        if self.cal_mode:
            self.cal_mode = False; self.cal_pts = []; self.update()
        elif self.mode == "plane":
            self.clear_plane()
        elif self.panel_open:
            self.toggle_settings(False)
        elif self.pts or not self.target:
            self.clear()
        else:
            self.target = None; self.update()

    # ---------- map sources ----------
    def km(self):
        return KM.get(self.map_name, 8)

    def map_file(self, name=None):
        name = name or self.map_name
        if os.path.isdir(MAP_DIR):
            for f in os.listdir(MAP_DIR):
                p = os.path.join(MAP_DIR, f)
                if os.path.splitext(f)[0].lower() == name.lower() and os.path.isfile(p):
                    return p
        return None

    def select_map(self, name):
        self.map_name = name; self.cfg["map"] = name
        self.jump_edit = name
        if self.panel: self.load_jump_vars()
        if self.source == "capture":
            # เก็บภาพจับจอไว้ แค่เปลี่ยนสเกลตามแมพใหม่ (กด "ภาพแมพเต็ม" เพื่อสลับไปภาพแมพ)
            self.cal_mode = False; self.cal_pts = []
            self.apply_capture_scale(); self.update()
        else:
            self.load_map()

    def load_map(self):
        name = self.map_name; self.cfg["map"] = name
        path = self.map_file()
        self._load_token = None
        self.img = None; self._pyr = []; self._photo = None; self.W = self.H = 1000; self.source = "blank"
        self.mpp = self.km() * 1000 / self.W; self.grid = True; self.cal_mode = False
        if path and Image:
            # ภาพแมพเต็ม 8192px (~100 MB) เปิดนาน ~1 วิ -> โหลดเบื้องหลัง ระหว่างนั้นใช้กริดเปล่าได้เลย
            token = self._load_token = object()

            def work():
                try:
                    im = Image.open(path).convert("RGB")
                    self.q.put(("img", (token, im, build_pyr(im))))
                except Exception as ex:
                    self.q.put(("imgerr", (token, f"เปิดไฟล์แมพไม่ได้: {ex}")))
            threading.Thread(target=work, daemon=True).start()
        self.reset_view()

    def open_file(self):
        if not Image: return self.flash("ต้องติดตั้ง Pillow ก่อน: pip install pillow")
        p = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp")])
        if p:
            try: self.set_image(Image.open(p).convert("RGB"), "full")
            except Exception as ex: self.flash(f"เปิดไฟล์ไม่ได้: {ex}")

    def capture(self):
        if not Image: return self.flash("ต้องติดตั้ง Pillow ก่อน: pip install pillow")
        self.root.withdraw(); self.root.after(150, self._grab)

    def _grab(self):
        try:
            im = ImageGrab.grab().convert("RGB")
        except Exception as ex:
            self.show(); return self.flash(f"จับภาพไม่ได้: {ex}")
        self.show()
        self.set_image(im, "capture")

    def set_image(self, im, source, pyr=None):
        self._load_token = None  # ยกเลิกภาพแมพที่กำลังโหลดค้างอยู่ (ถ้ามี)
        self.img = im; self.W, self.H = im.size; self.source = source; self._photo = None
        self._pyr = pyr or build_pyr(im)
        self.cal_mode = False; self.cal_pts = []; self.cal_guess = False
        if source == "full":
            self.mpp = self.km() * 1000 / self.W; self.grid = True
        else:
            self.grid = False
            self.apply_capture_scale()
        self.reset_view()

    # ---------- view ----------
    def reset_view(self):
        self.pts = []; self.plane = []; self.target = None
        if self.mode == "plane": self.mode = self.prev_mode
        self.fit()

    def fit(self):
        cw, ch = max(self.cv.winfo_width(), 50), max(self.cv.winfo_height(), 50)
        self.s = min(cw / self.W, ch / self.H) * 0.98
        self.tx = (cw - self.W * self.s) / 2; self.ty = (ch - self.H * self.s) / 2
        self._auto_fit = True
        self.update()

    def zoom_at(self, x, y, f):
        self._auto_fit = False
        ns = min(max(self.s * f, 0.03), 40); f = ns / self.s
        self.tx = x - (x - self.tx) * f; self.ty = y - (y - self.ty) * f; self.s = ns
        self.request_render(fast=True)

    def on_wheel(self, e):
        w = e.widget
        if self.panel is not None and str(w).startswith(str(self.panel)):
            n = -int(e.delta / 120) or (-1 if e.delta > 0 else 1)
            self.panel_scroll.yview_scroll(n, "units"); return
        if w is self.cv:
            self.zoom_at(e.x, e.y, 1.2 ** (e.delta / 120))

    # ---------- mouse ----------
    def hit(self, x, y):
        for x0, y0, x1, y1, name in reversed(self._hits):
            if x0 <= x <= x1 and y0 <= y <= y1: return name
        return None

    def on_down(self, e):
        self.cv.focus_set()
        h = self.hit(e.x, e.y)
        self._press = h; self._drag = None
        if h == "move":
            now = time.time()
            if now - self._move_click < 0.35:  # ดับเบิลคลิกไอคอนย้าย = ขยายเต็มจอ/คืนขนาด
                self._move_click = 0; self._press = None; return self.toggle_max()
            self._move_click = now
            self._wmove = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y())
        elif h == "resize":
            self._wresize = (e.x_root, e.y_root, self.root.winfo_width(), self.root.winfo_height())
        elif not h:
            mods = mods_now(e)
            if mods and self.do_mouse("+".join(mods + ["MouseL"]), e):  # เช่นตั้งจุดโดดเป็น Shift+คลิกซ้าย
                return
            self._drag = (e.x, e.y, False); self._last = (e.x, e.y)

    def on_mouse_btn(self, e):
        if self.hit(e.x, e.y): return
        self.do_mouse("+".join(mods_now(e) + [MOUSE_BTN.get(e.num, "")]), e)

    def do_mouse(self, spec, e):
        act = next((a for a, s in self.cfg["mouse"].items() if s == spec), None)
        if act == "undo_click": self.undo()
        elif act == "target_click": self.on_target_click(e)
        return act is not None

    def kname(self, action, group="keys"):
        """ชื่อปุ่มที่ตั้งไว้ สำหรับแสดงในคำแนะนำ"""
        return spec_text(self.cfg[group].get(action, ""))

    def on_drag(self, e):
        if self._wmove:
            x0, y0, wx, wy = self._wmove; self._max_geom = None
            self.root.geometry(f"+{wx + e.x_root - x0}+{wy + e.y_root - y0}"); return
        if self._wresize:
            x0, y0, w, h = self._wresize; self._max_geom = None
            self.root.geometry(f"{max(int(640 * self.k), w + e.x_root - x0)}x{max(int(440 * self.k), h + e.y_root - y0)}")
            return
        if not self._drag: return
        x0, y0, moved = self._drag
        if not moved and math.hypot(e.x - x0, e.y - y0) > 5 * self.k:
            moved = True; self._drag = (x0, y0, True); self._auto_fit = False
        if moved:
            dx, dy = e.x - self._last[0], e.y - self._last[1]; self._last = (e.x, e.y)
            self.tx += dx; self.ty += dy
            self.cv.move("map", dx, dy); self.cv.move("world", dx, dy)  # เลื่อนภาพเดิมทันที แล้วค่อยวาดใหม่
            self._mouse = (e.x, e.y); self.draw_preview()
            self.request_render(fast=True, delay=40)

    def on_up(self, e):
        if self._wmove or self._wresize:
            self._wmove = self._wresize = None; return
        if self._press:
            if self.hit(e.x, e.y) == self._press: self.on_button(self._press)
            self._press = None; return
        if self._drag:
            if not self._drag[2]:
                self.click((e.x - self.tx) / self.s, (e.y - self.ty) / self.s)
            else:
                self.render()
        self._drag = None

    def on_motion(self, e):
        h = self.hit(e.x, e.y)
        cur = {"move": "fleur", "resize": "size_nw_se", "card": "arrow", None: "crosshair"}.get(h, "hand2")
        if self.cv.cget("cursor") != cur: self.cv.config(cursor=cur)
        self._mouse = None if h else (e.x, e.y)
        self.draw_preview()
        self.set_hover(h)

    def on_leave(self, e):
        self._mouse = None; self.draw_preview(); self.set_hover(None)

    def draw_preview(self):
        """เส้นบินตัวอย่าง: คลิกจุดแรกแล้ว เส้นจะตามเมาส์จนกว่าจะคลิกจุดที่ 2"""
        c = self.cv; c.delete("preview")
        if not (self.mode == "plane" and len(self.plane) == 1 and self._mouse): return
        k, s = self.k, self.s
        ax, ay = self.plane[0][0] * s + self.tx, self.plane[0][1] * s + self.ty
        mx, my = self._mouse
        L = math.hypot(mx - ax, my - ay)
        if L < 4 * k: return
        ux, uy = (mx - ax) / L, (my - ay) / L; ext = (c.winfo_width() + c.winfo_height()) * 2
        tg = "preview"
        c.create_line(ax - ux * ext, ay - uy * ext, ax + ux * ext, ay + uy * ext,
                      fill=SKY, width=1.2 * k, dash=(4, 8), tags=tg)
        c.create_line(ax, ay, mx, my, fill="#06141b", width=5 * k, tags=tg)
        c.create_line(ax, ay, mx, my, fill=SKY, width=2.5 * k, dash=(14, 8), arrow="last",
                      arrowshape=(16 * k, 20 * k, 7 * k), tags=tg)
        r = 6 * k
        c.create_oval(mx - r, my - r, mx + r, my + r, outline=SKY, width=2 * k, tags=tg)
        b = self.bearing((ax, ay), (mx, my))
        txt = f"ทิศ {b:.0f}°" + (f" · {fmt(L / s * self.mpp)}" if self.mpp else "")
        self._pill(mx + 16 * k, my + 18 * k, txt, "#06212e", SKY, F(9, True), tg, anchor="nw", padx=6, pady=2)
        if c.find_withtag("hud"): c.tag_lower(tg, "hud")

    def set_hover(self, h):
        if h != self._hover:
            self._hover = h; self.draw_hud()

    def on_button(self, name):
        if name.startswith("m:"): self.set_mode(name[2:])
        else:
            {"camera": self.capture, "fit": self.fit, "undo": self.undo, "clear": self.clear,
             "settings": self.toggle_settings, "min": self.minimize, "close": self.quit,
             "fullmap": self.back_to_full, "restart": self.restart, "dlmaps": self.download_maps,
             "dlstop": self.stop_download}.get(name, lambda: None)()

    def back_to_full(self):
        """หลังกดจับแมพ (F8) -> กลับไปหน้าปกติ (ภาพแมพเต็ม / กริด) ของแมพที่เลือก"""
        if self.source != "full" or self.img is None: self.load_map()

    # ---------- keys ----------
    def on_key(self, e):
        if self._listening: return self.hk_capture(e)
        if isinstance(e.widget, tk.Entry):
            if e.keysym in ("Return", "KP_Enter", "Escape"): self.cv.focus_set(); self.update()
            return
        name = VK_REV.get(e.keycode)
        if not name: return
        spec = "+".join(mods_now(e) + [name])
        act = next((a for a, s in self.cfg["keys"].items() if s == spec), None)
        cx, cy = self.cv.winfo_width() / 2, self.cv.winfo_height() / 2
        {"mode_path": lambda: self.set_mode("path"), "mode_two": lambda: self.set_mode("two"),
         "mode_plane": lambda: self.set_mode("plane"), "cal": self.toggle_cal,
         "grid": lambda: self.set_grid(not self.grid), "settings": self.toggle_settings, "fit": self.fit,
         "undo": self.undo, "escape": self.on_escape, "zoom_in": lambda: self.zoom_at(cx, cy, 1.3),
         "zoom_out": lambda: self.zoom_at(cx, cy, 1 / 1.3), "full_map": self.back_to_full}.get(act, lambda: None)()

    # ---------- measuring ----------
    def click(self, x, y):
        if self.cal_mode:
            self.cal_pts.append((x, y))
            if len(self.cal_pts) == 2:
                (ax, ay), (bx, by) = self.cal_pts
                u = math.hypot(bx - ax, by - ay)
                try: real = float(self.cal_m.get())
                except ValueError: real = 1000
                if u > 0 and real > 0:
                    self.mpp = real / u; self.cal_guess = False
                    if self.source == "capture": self.set_calib(self.mpp)
                    self.flash(f"บันทึกสเกลแล้ว: 1 พิกเซล = {self.mpp:.2f} ม. ({self.map_name})", warn=False)
                self.cal_mode = False; self.cal_pts = []
        elif self.mode == "plane":
            self.plane.append((x, y))
            if len(self.plane) == 2:
                self.mode = self.prev_mode
        elif self.mpp:
            if self.mode == "two" and len(self.pts) >= 2: self.pts = []
            self.pts.append((x, y))
        self.update()

    def toggle_cal(self):
        self.cal_mode = not self.cal_mode; self.cal_pts = []; self.update()

    def set_grid(self, v):
        self.grid = bool(v); self.update()

    def set_grid_alpha(self, v, final=False):
        self.cfg["grid_alpha"] = round(v, 2)
        if self.panel: self.lbl_alpha.config(text=f"{round(v * 100)}%")
        if final: self.render(); self.save()
        else: self.request_render(fast=True)

    def undo(self):
        if self.cal_mode and self.cal_pts: self.cal_pts.pop()
        elif self.mode == "plane" and self.plane: self.plane.pop()
        elif self.pts: self.pts.pop()
        self.update()

    def clear(self):
        self.pts = []; self.update()

    def clear_plane(self):
        self.plane = []
        if self.mode == "plane": self.mode = self.prev_mode
        self.update()

    def dist(self, a, b):
        return math.hypot(b[0] - a[0], b[1] - a[1]) * (self.mpp or 0)

    @staticmethod
    def bearing(a, b):
        return (math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1]))) + 360) % 360

    # ---------- จุดโดด ----------
    def on_target_click(self, e):
        """Ctrl+คลิกขวา = ปัก/ย้ายจุดโดด, Ctrl+คลิกขวาที่จุดเดิม = ลบ (ไม่ยุ่งกับจุดวัดระยะ)"""
        if self.hit(e.x, e.y): return "break"
        x, y = (e.x - self.tx) / self.s, (e.y - self.ty) / self.s
        if self.target and math.hypot((self.target[0] - x) * self.s, (self.target[1] - y) * self.s) < 12 * self.k:
            self.target = None
        else:
            self.target = (x, y)
        self.update()
        return "break"

    def jparams(self, name=None):
        name = name or self.map_name
        p = dict(JUMP_DEFAULTS.get(name, _jd(925, 165)))
        p.update(self.cfg["jump"].get(name, {}))
        return p

    def _on_jump_var(self, f_):
        if self._jv_lock: return
        try: v = float(self.jump_vars[f_].get())
        except ValueError: return
        if v <= 0: return
        self.cfg["jump"].setdefault(self.jump_edit, {})[f_] = v
        self.save()
        if self.jump_edit == self.map_name: self.render()
        self.refresh_jump_summary()

    def load_jump_vars(self):
        self._jv_lock = True
        p = self.jparams(self.jump_edit)
        for f_, var in self.jump_vars.items(): var.set(f"{p[f_]:g}")
        self._jv_lock = False

    def reset_jump(self, all_maps=False):
        for name in (JUMP_DEFAULTS if all_maps else [self.jump_edit]):
            self.cfg["jump"][name] = dict(JUMP_DEFAULTS[name])
        self.save(); self.load_jump_vars(); self.refresh_panel(); self.render()

    def jump_calc(self):
        """จุดกระโดดที่เร็วที่สุดบนเส้นบิน: กระโดดตอนจุดโดดอยู่ห่างเป็นแนวตรง = ระยะโดด (เช่น 800 ม.)
        แล้วดิ่งตรงไปหา -> เลือกจุดก่อนถึงจุดตั้งฉาก (ตามทิศเครื่องบิน)
        ถ้าจุดโดดอยู่ไกลจากเส้นบินกว่าระยะโดด -> กระโดดที่จุดตั้งฉาก (ใกล้สุด) แล้วร่อนไป"""
        if not (self.target and len(self.plane) == 2 and self.mpp): return None
        (ax, ay), (bx, by) = self.plane
        dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy)
        if L == 0: return None
        ux, uy = dx / L, dy / L; px, py = self.target
        t = (px - ax) * ux + (py - ay) * uy
        fx, fy = ax + t * ux, ay + t * uy
        perp = math.hypot(px - fx, py - fy) * self.mpp
        jp = self.jparams(); D = jp["jump"]
        back = math.sqrt(D * D - perp * perp) if perp < D else 0.0
        jx, jy = fx - ux * back / self.mpp, fy - uy * back / self.mpp
        return {"foot": (fx, fy), "jump": (jx, jy), "perp": perp, "back": back, "D": D,
                "glide": math.hypot(px - jx, py - jy) * self.mpp, "dive": jp["dive"],
                "speed": jp["speed"], "gspeed": jp["glide_speed"], "gmax": jp["glide"]}

    def plane_foot(self, p):
        """จุดบนเส้นบินที่ใกล้ p ที่สุด + ระยะตั้งฉาก (ม.)"""
        (ax, ay), (bx, by) = self.plane
        dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
        if L2 == 0: return None
        t = ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2
        f = (ax + t * dx, ay + t * dy)
        return f, self.dist(p, f)

    def update(self):
        self.render()
        self.refresh_panel()

    def flash(self, msg, warn=True):
        self._flash = (msg, time.time() + 5, warn)
        self.draw_hud(); self.root.after(5100, self.draw_hud)

    def notes(self):
        warn = []
        if self.hk_bad:
            warn.append("ตั้งปุ่มลัดไม่ได้ (มีโปรแกรมอื่นใช้อยู่): " + ", ".join(self.hk_bad))
        if IS_WIN and not ADMIN:
            warn.append("ไม่ได้รันแบบ admin — ปุ่มลัดจะไม่ทำงานตอนอยู่ใน PUBG · ปิดแล้วเปิดใหม่ กด Yes ที่ UAC")
        flash = None
        if self._flash and time.time() < self._flash[1]:
            flash = self._flash
        if self._dl:
            warn.append(self._dl)
        cap = self.cfg["hotkeys"].get("capture") or "-"
        if self._load_token:
            hint = f"กำลังโหลดภาพแมพ {self.map_name}…"
        elif self.source == "capture":
            hint = f"ภาพจับจอ {self.W}×{self.H} · {self.map_name}"
            if not self.mpp: hint += f" · ยังไม่ได้ปรับสเกล ({self.kname('cal')})"
            elif self.cal_guess: hint += f" · สเกลคำนวณจากแมพอื่น ถ้าไม่ตรงกด {self.kname('cal')}"
            hint += f" · กด {self.kname('full_map')} กลับแมพเต็ม"
        elif self.source == "full":
            hint = f"{self.map_name} · {self.km()}×{self.km()} กม. · กด {cap} ในเกมเพื่อจับแมพ"
        else:
            hint = f"{self.map_name} · กริดเปล่า · กด {cap} ในเกมเพื่อจับแมพ"
        return warn, flash, hint

    # ---------- rendering ----------
    def request_render(self, fast=True, delay=1):
        """รวบหลายเหตุการณ์ (ล้อเมาส์/ลาก) เป็นการวาดครั้งเดียว วาดแบบเร็วก่อน แล้ววาดคมชัดเมื่อหยุดนิ่ง"""
        if fast:
            self._fast = True
            if self._hq_id: self.root.after_cancel(self._hq_id)
            self._hq_id = self.root.after(220, self._hq)
        if self._rid is None:
            self._rid = self.root.after(delay, self._do_render)

    def _do_render(self):
        self._rid = None; self.render(fast=self._fast)

    def _hq(self):
        self._hq_id = None
        if self._drag and self._drag[2]:  # ยังลากอยู่ -> รอปล่อยเมาส์
            return
        self.render()

    def render(self, fast=False):
        if not fast:
            self._fast = False
            if self._rid: self.root.after_cancel(self._rid); self._rid = None
            if self._hq_id: self.root.after_cancel(self._hq_id); self._hq_id = None
        self.cv.delete("all")
        self._draw_map(fast)
        self._draw_world()
        self.draw_preview()
        self.draw_hud()

    def _draw_map(self, fast):
        c = self.cv; cw, ch = c.winfo_width(), c.winfo_height()
        s, tx, ty = self.s, self.tx, self.ty
        x0, y0 = max(0.0, -tx / s), max(0.0, -ty / s)
        x1, y1 = min(self.W, (cw - tx) / s), min(self.H, (ch - ty) / s)
        if x1 <= x0 or y1 <= y0: return
        if not Image:
            c.create_rectangle(x0 * s + tx, y0 * s + ty, x1 * s + tx, y1 * s + ty, fill="#222925", outline="", tags="map")
            return
        if self.img is not None:
            limit = 2.0 if fast else 1.0  # ตอนกำลังซูม/ลาก ใช้ภาพย่อที่เล็กกว่า (ขยายไม่เกิน 2 เท่า) เพื่อความเร็ว
            lvl = 0
            while lvl + 1 < len(self._pyr) and s * (2 ** (lvl + 1)) <= limit: lvl += 1
            f = 2 ** lvl; src = self._pyr[lvl]
            lx0, ly0 = int(x0) // f, int(y0) // f
            lx1 = min(src.width, -(-(int(x1) + 1) // f)); ly1 = min(src.height, -(-(int(y1) + 1) // f))
            if lx1 <= lx0 or ly1 <= ly0: return
            mx0, my0 = lx0 * f, ly0 * f
            dw, dh = max(1, round((lx1 - lx0) * f * s)), max(1, round((ly1 - ly0) * f * s))
            region = src.crop((lx0, ly0, lx1, ly1)).resize(
                (dw, dh), Image.NEAREST if s * f > 4 else Image.BILINEAR)
        else:
            mx0, my0 = x0, y0
            dw, dh = max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))
            region = Image.new("RGB", (dw, dh), BLANK)
        if self.grid and self.mpp:
            self._draw_grid(region, mx0, my0)
        if self._photo is not None and (self._photo.width(), self._photo.height()) == (dw, dh):
            self._photo.paste(region)
        else:
            self._photo = ImageTk.PhotoImage(region)
        c.create_image(mx0 * s + tx, my0 * s + ty, image=self._photo, anchor="nw", tags="map")

    def _draw_grid(self, region, mx0, my0):
        """กริดแบบโปร่งแสง ผสมลงในภาพ (สีขาวจางๆ ไม่ตัดกับสีแมพ)"""
        a = self.cfg.get("grid_alpha", 0.45)
        if a <= 0: return
        s = self.s; dw, dh = region.size; d = ImageDraw.Draw(region, "RGBA")
        minpx = 14 * self.k
        for step, alpha, skip10 in ((100 / self.mpp, int(55 * a), True), (1000 / self.mpp, int(140 * a), False)):
            if step * s < minpx or alpha <= 0: continue
            col = (255, 255, 255, alpha)
            n = math.ceil(mx0 / step - 1e-6)
            while n * step <= mx0 + dw / s:
                if not (skip10 and n % 10 == 0):
                    xd = round((n * step - mx0) * s); d.line([(xd, 0), (xd, dh)], fill=col)
                n += 1
            n = math.ceil(my0 / step - 1e-6)
            while n * step <= my0 + dh / s:
                if not (skip10 and n % 10 == 0):
                    yd = round((n * step - my0) * s); d.line([(0, yd), (dw, yd)], fill=col)
                n += 1

    def _pill(self, x, y, text, fg, bg, font, tags, anchor="center", padx=8, pady=3):
        c = self.cv; k = self.k
        t = c.create_text(x, y, text=text, fill=fg, font=font, anchor=anchor, tags=tags)
        b = c.bbox(t)
        r = rrect(c, b[0] - padx * k, b[1] - pady * k, b[2] + padx * k, b[3] + pady * k,
                  (b[3] - b[1]) / 2 + pady * k, fill=bg, outline="", tags=tags)
        c.tag_lower(r, t)
        return (b[0] - padx * k, b[1] - pady * k, b[2] + padx * k, b[3] + pady * k)

    def _draw_world(self):
        c = self.cv; s, tx, ty, k = self.s, self.tx, self.ty, self.k
        X = lambda x: x * s + tx; Y = lambda y: y * s + ty
        tg = "world"
        # เส้นเครื่องบิน
        for x, y in self.plane:
            c.create_oval(X(x) - 6 * k, Y(y) - 6 * k, X(x) + 6 * k, Y(y) + 6 * k, outline=SKY, width=3 * k, tags=tg)
        if len(self.plane) == 2:
            (ax, ay), (bx, by) = self.plane
            dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy)
            if L > 0:
                ux, uy = dx / L, dy / L; ext = (self.W + self.H) * 2
                pa = (X(ax - ux * ext), Y(ay - uy * ext)); pb = (X(ax + ux * ext), Y(ay + uy * ext))
                c.create_line(*pa, *pb, fill="#06141b", width=5 * k, tags=tg)
                c.create_line(*pa, *pb, fill=SKY, width=2.5 * k, dash=(14, 8), tags=tg)
                c.create_line(X(bx) - ux * 40 * k, Y(by) - uy * 40 * k, X(bx), Y(by),
                              fill=SKY, width=4 * k, arrow="last", arrowshape=(16 * k, 20 * k, 7 * k), tags=tg)
        # จุดโดด + จุดกระโดด
        if self.target:
            gx, gy = X(self.target[0]), Y(self.target[1])
            jc = self.jump_calc()
            nx, ny = 0.0, 1.0  # ทิศวางป้าย: ป้ายจุดโดดอยู่ฝั่งนอก ป้ายจุดกระโดดอยู่อีกฝั่งของเส้นบิน
            if jc:
                (fx, fy) = jc["foot"]; nx, ny = gx - X(fx), gy - Y(fy); nl = math.hypot(nx, ny)
                if nl < 1:
                    (ax, ay), (bx, by) = self.plane; L = math.hypot(bx - ax, by - ay)
                    nx, ny = -(by - ay) / L, (bx - ax) / L
                else:
                    nx, ny = nx / nl, ny / nl
            if self.mpp:  # วงระยะดิ่งตรงลง (และวงระยะเริ่มโดดถ้ามีเส้นบิน)
                rd = self.jparams()["dive"] / self.mpp * s
                c.create_oval(gx - rd, gy - rd, gx + rd, gy + rd, outline="#ffb3b5", width=1.5 * k, dash=(6, 4), tags=tg)
                if rd > 34 * k:
                    self._pill(gx, gy - rd, f"ดิ่งตรงลง {fmt(self.jparams()['dive'])}", "#3a0d10", "#ffb3b5", F(8, True), tg,
                               padx=6, pady=1)
            if jc:
                rD = jc["D"] / self.mpp * s
                c.create_oval(gx - rD, gy - rD, gx + rD, gy + rD, outline="#9fb3c2", width=1 * k, dash=(2, 6), tags=tg)
                (fx, fy), (jx, jy) = jc["foot"], jc["jump"]
                if jc["back"] > 0:  # เส้นตั้งฉากจางๆ เพื่อให้เห็นว่ากระโดดก่อนถึงจุดใกล้สุด
                    c.create_line(gx, gy, X(fx), Y(fy), fill="#9fb3c2", width=1 * k, dash=(2, 4), tags=tg)
                c.create_line(X(jx), Y(jy), gx, gy, fill="#0d1014", width=5 * k, tags=tg)
                c.create_line(X(jx), Y(jy), gx, gy, fill=DANGER, width=2.5 * k, dash=(10, 6), tags=tg)
                r = 9 * k
                c.create_oval(X(jx) - r, Y(jy) - r, X(jx) + r, Y(jy) + r, fill=SKY, outline="white", width=2.5 * k, tags=tg)
                self._pill(X(jx) - nx * 28 * k, Y(jy) - ny * 28 * k, f"กระโดดตรงนี้ · ไป {fmt(jc['glide'])}",
                           "#06212e", SKY, F(10, True), tg)
                if math.hypot(X(jx) - gx, Y(jy) - gy) > 170 * k:
                    self._pill((X(jx) + gx) / 2, (Y(jy) + gy) / 2, fmt(jc["glide"]), "white", DANGER, F(10, True), tg)
            for rr, w in ((13, 3), (6, 2.5)):
                c.create_oval(gx - rr * k, gy - rr * k, gx + rr * k, gy + rr * k, outline="#0d1014", width=(w + 2) * k, tags=tg)
                c.create_oval(gx - rr * k, gy - rr * k, gx + rr * k, gy + rr * k, outline=DANGER, width=w * k, tags=tg)
            c.create_oval(gx - 2 * k, gy - 2 * k, gx + 2 * k, gy + 2 * k, fill="white", outline="", tags=tg)
            self._pill(gx + nx * 30 * k, gy + ny * 30 * k, "จุดโดด", "white", DANGER, F(9, True), tg)

        # เส้นวัด
        P = [(X(x), Y(y)) for x, y in self.pts]
        if len(P) > 1:
            flat = [v for pt in P for v in pt]
            c.create_line(*flat, fill="#0d1014", width=6 * k, capstyle="round", joinstyle="round", tags=tg)
            c.create_line(*flat, fill="white", width=2.5 * k, capstyle="round", joinstyle="round", tags=tg)
            for i in range(1, len(P)):
                mx, my = (P[i - 1][0] + P[i][0]) / 2, (P[i - 1][1] + P[i][1]) / 2
                self._pill(mx, my, fmt(self.dist(self.pts[i - 1], self.pts[i])), TEXT, "#0d1014", F(10, True), tg)
        for i, (x, y) in enumerate(P):
            r = 6.5 * k
            c.create_oval(x - r, y - r, x + r, y + r, fill="white" if i == 0 else ACCENT,
                          outline="#0d1014", width=2 * k, tags=tg)
        for x, y in self.cal_pts:
            c.create_line(X(x) - 12 * k, Y(y), X(x) + 12 * k, Y(y), fill=ACCENT, width=2 * k, tags=tg)
            c.create_line(X(x), Y(y) - 12 * k, X(x), Y(y) + 12 * k, fill=ACCENT, width=2 * k, tags=tg)

    def draw_hud(self):
        """ข้อมูลและปุ่มที่ลอยอยู่บนแมพ (วาดใหม่ได้โดยไม่ต้องวาดแมพใหม่)"""
        c = self.cv; c.delete("hud"); self._hits = []
        cw, ch = c.winfo_width(), c.winfo_height()
        if cw < 50: return
        k = self.k; P = 12 * k; tg = "hud"
        frameless = bool(self.cfg.get("frameless")) and IS_WIN
        T = lambda *a, **kw: c.create_text(*a, tags=tg, **kw)

        # 1) การ์ดระยะ (มุมซ้ายบน)
        p = self.pts
        total = sum(self.dist(p[i - 1], p[i]) for i in range(1, len(p)))
        x, y = P, P
        items = [T(x + 16 * k, y + 12 * k, text="ระยะรวม", anchor="nw", fill=MUTED, font=F(9))]
        yy = c.bbox(items[-1])[3]
        items.append(T(x + 14 * k, yy - 2 * k, text=fmt(total) if self.mpp else "–", anchor="nw", fill=TEXT, font=F(24, True)))
        yy = c.bbox(items[-1])[3]
        if len(p) > 1:
            b = self.bearing(p[-2], p[-1])
            items.append(T(x + 16 * k, yy, anchor="nw", fill=TEXT, font=F(10, True),
                           text=f"ช่วงล่าสุด  {fmt(self.dist(p[-2], p[-1]))}   ·   {round(b)}° {DIRS[round(b / 45) % 8]}"))
        elif self.mpp:
            items.append(T(x + 16 * k, yy, anchor="nw", fill=MUTED, font=F(9), text="คลิกบนแมพเพื่อเริ่มวัด"))
        else:
            items.append(T(x + 16 * k, yy, anchor="nw", fill=ACCENT, font=F(9, True), text=f"ต้องปรับสเกลก่อน ({self.kname('cal')})"))
        if len(self.plane) == 2 and self.mpp:
            yy = c.bbox(items[-1])[3] + 2 * k
            b = self.bearing(*self.plane)
            t = f"เส้นบิน มุ่ง {round(b)}° {DIRS[round(b / 45) % 8]}"
            items.append(T(x + 16 * k, yy, anchor="nw", fill=SKY, font=F(10, True), text=t))
            if not self.target:
                items.append(T(x + 16 * k, c.bbox(items[-1])[3], anchor="nw", fill=MUTED, font=F(9),
                               text=f"{self.kname('target_click', 'mouse')} ที่จุดที่จะลง = คำนวณจุดกระโดด"))
        if self.target:
            jc = self.jump_calc()
            yy = c.bbox(items[-1])[3] + 6 * k
            c_ = c.create_line(x + 16 * k, yy, x + 200 * k - 16 * k, yy, fill=LINE, tags=tg); items.append(c_)
            items.append(T(x + 16 * k, yy + 6 * k, anchor="nw", fill="#ff8a8d", font=F(10, True), text="จุดโดด"))
            yy = c.bbox(items[-1])[3]
            if not jc:
                lines = [(f"วาดเส้นบินก่อน (กด {self.kname('mode_plane')}) เพื่อคำนวณจุดกระโดด", MUTED)] if self.mpp else [(f"ต้องปรับสเกลก่อน ({self.kname('cal')})", ACCENT)]
            elif jc["back"] > 0:
                lines = [(f"ห่างเส้นบิน {fmt(jc['perp'])}", TEXT),
                         (f"กระโดดก่อนถึงจุดใกล้สุด {fmt(jc['back'])}", SKY),
                         (f"= ตอนจุดโดดห่าง {fmt(jc['D'])} ({self.map_name})", MUTED),
                         (f"ดิ่ง {jc['speed']:g} กม./ชม. (ก้มกล้องลง + W)", ACCENT),
                         (f"ดิ่งตรงลงเมื่อเหลือ {fmt(jc['dive'])}", "#ffb3b5")]
            else:
                lines = [(f"ห่างเส้นบิน {fmt(jc['perp'])} (เกินระยะโดด {fmt(jc['D'])})", TEXT),
                         ("กระโดดที่จุดใกล้เส้นบินที่สุด แล้วร่อนไป", SKY),
                         (f"ร่อน {jc['gspeed']:g} กม./ชม. (เงยกล้อง + W)", ACCENT),
                         (f"จนเหลือ {fmt(jc['dive'])} แล้วดิ่งตรงลง", "#ffb3b5")]
                if jc["perp"] > jc["gmax"]:
                    lines.append((f"ไกลเกิน {fmt(jc['gmax'])} — อาจร่อนไปไม่ถึง", WARN))
            for text, col in lines:
                items.append(T(x + 16 * k, yy, anchor="nw", fill=col, font=F(9 if col == MUTED else 10, col != MUTED), text=text))
                yy = c.bbox(items[-1])[3]
        bb = c.bbox(*items)
        x1, y1 = max(bb[2] + 16 * k, x + 200 * k), bb[3] + 12 * k
        r = rrect(c, x, y, x1, y1, 12 * k, fill=HUD, outline=LINE, tags=tg); c.tag_lower(r, items[0])
        self._hits.append((x, y, x1, y1, "card"))

        # 2) แถบเครื่องมือ (มุมขวาบน)
        hk = self.cfg["hotkeys"]
        btns = [("m:path", "หลายจุด", "text"), ("m:two", "2 จุด", "text"), ("m:plane", "เส้นบิน", "text"), None,
                ("camera", glyph("camera"), "icon"), ("fit", glyph("fit"), "icon"), ("undo", glyph("undo"), "icon"),
                ("clear", glyph("clear"), "icon"), ("settings", glyph("settings"), "icon")]
        if self.source == "capture":  # หลังกดจับแมพ: ปุ่มกลับไปหน้าปกติ
            btns = [("fullmap", "← แมพเต็ม", "text"), None] + btns
        if frameless:
            btns += [None, ("move", glyph("move"), "icon"), ("min", glyph("min"), "icon"), ("close", glyph("close"), "icon")]
        ib, sep, bh, ip = 34 * k, 9 * k, 32 * k, 5 * k
        widths = [sep if b is None else (ib if b[2] == "icon" else self._fbtn.measure(b[1]) + 24 * k) for b in btns]
        bx1 = cw - P; bx0 = bx1 - sum(widths) - 2 * ip
        by0, by1 = P, P + bh + 2 * ip
        self._tb_bottom = by1
        r = rrect(c, bx0, by0, bx1, by1, 12 * k, fill=HUD, outline=LINE, tags=tg)
        self._hits.append((bx0, by0, bx1, by1, "card"))
        xx = bx0 + ip; tipx = None
        for b, w in zip(btns, widths):
            if b is None:
                c.create_line(xx + w / 2, by0 + ip + 7 * k, xx + w / 2, by1 - ip - 7 * k, fill=LINE, width=1, tags=tg)
                xx += w; continue
            name, label, kind = b
            active = name == "m:" + self.mode or (name == "settings" and self.panel_open)
            hov = self._hover == name
            fg = TEXT if kind == "text" else "#c9d1da"
            if active:
                rrect(c, xx, by0 + ip, xx + w, by0 + ip + bh, 8 * k, fill=ACCENT, outline="", tags=tg); fg = ON_ACCENT
            elif hov:
                rrect(c, xx, by0 + ip, xx + w, by0 + ip + bh, 8 * k, fill=DANGER if name == "close" else HOVER,
                      outline="", tags=tg)
                fg = "white"
            T(xx + w / 2, by0 + ip + bh / 2, text=label, fill=fg,
              font=(ICON, 11) if kind == "icon" and ICON else (F(12) if kind == "icon" else F(10, True)))
            self._hits.append((xx, by0 + ip, xx + w, by0 + ip + bh, name))
            if hov: tipx = xx + w / 2
            xx += w
        kn = self.kname
        tips = {"m:path": f"วัดหลายจุด ({kn('mode_path')})", "m:two": f"วัด 2 จุด ({kn('mode_two')})",
                "m:plane": f"วาดเส้นเครื่องบิน ({kn('mode_plane')})",
                "camera": f"จับภาพแมพจากจอ ({hk.get('capture') or 'ไม่มีปุ่มลัด'})", "fit": f"พอดีจอ ({kn('fit')})",
                "undo": f"ย้อน ({kn('undo')} / {kn('undo_click', 'mouse')})", "clear": f"ล้างจุด ({kn('escape')})",
                "settings": f"ตั้งค่า ({kn('settings')})", "fullmap": f"กลับไปภาพแมพเต็ม {self.map_name} ({kn('full_map')})",
                "move": "ลากเพื่อย้ายหน้าต่าง · ดับเบิลคลิก = เต็มจอ", "min": "ย่อหน้าต่าง", "close": "ปิดโปรแกรม"}
        if tipx is not None and self._hover in tips and not self.panel_open:
            t = T(tipx, by1 + 10 * k, text=tips[self._hover], anchor="n", fill=TEXT, font=F(9))
            tb = c.bbox(t); shift = min(0, cw - P - (tb[2] + 8 * k))
            c.move(t, shift, 0); tb = c.bbox(t)
            r = rrect(c, tb[0] - 8 * k, tb[1] - 4 * k, tb[2] + 8 * k, tb[3] + 4 * k, 6 * k, fill="#000000", outline="", tags=tg)
            c.tag_lower(r, t)

        # 3) แถบแนะนำกลางจอ (ปรับสเกล / เส้นบิน)
        msg = None
        if self.cal_mode:
            msg = (f"ปรับสเกล: คลิกจุดที่ {len(self.cal_pts) + 1}/2  ·  2 จุดที่ห่างกัน {self.cal_m.get()} ม. "
                   f"(เช่นเส้นกริดใหญ่ 2 เส้นที่ติดกัน)  ·  {self.kname('escape')} ยกเลิก", ACCENT, ON_ACCENT)
        elif self.mode == "plane":
            msg = (f"เส้นบิน: คลิกจุดที่ {len(self.plane) + 1}/2 บนเส้นเครื่องบิน  ·  จุดแรก = ด้านที่เครื่องบินมา",
                   SKY, "#06212e")
        if msg:
            self._pill(cw / 2, by1 + (40 if self._hover in tips else 18) * k, msg[0], msg[2], msg[1], F(10, True), tg,
                       anchor="n", padx=14, pady=6)

        # 4) ข้อความสถานะ (มุมซ้ายล่าง)
        warn, flash, hint = self.notes()
        lines = [(w, WARN) for w in warn]
        if flash: lines.append((flash[0], WARN if flash[2] else ACCENT))
        lines.append((f"{hint}  ·  v{VERSION}", MUTED))
        wrap = min(480 * k, cw * 0.55); yb = ch - P - 9 * k; its = []
        for text, col in reversed(lines):
            t = T(P + 12 * k, yb, text=text, anchor="sw", fill=col, font=F(9, col != MUTED), width=wrap)
            its.append(t); yb = c.bbox(t)[1] - 3 * k
        nb = c.bbox(*its)
        r = rrect(c, P, nb[1] - 8 * k, nb[2] + 12 * k, ch - P, 10 * k, fill=HUD, outline=LINE, tags=tg)
        c.tag_lower(r, its[0])
        self._hits.append((P, nb[1] - 8 * k, nb[2] + 12 * k, ch - P, "card"))
        # ปุ่มด่วน (อัปเดตพร้อม / โหลดภาพแมพ) เหนือกล่องสถานะ
        pills = []
        if self._upd and self._upd[0] == "ready":
            pills.append(("restart", f"⟳  รีสตาร์ทเพื่อใช้เวอร์ชันใหม่ {self._upd[1]}", ACCENT, ON_ACCENT))
        if self._dl:
            pills.append(("dlstop", "■  หยุดโหลดภาพแมพ", HOVER, TEXT))
        else:
            miss = self.missing_maps()
            if miss and Image:
                pills.append(("dlmaps", f"⬇  โหลดภาพแมพทางการ ({len(miss)} แมพ ≈ {len(miss) * 100} MB)", HOVER, TEXT))
        yb = nb[1] - 16 * k
        for name, text, bg, fg in pills:
            hov = self._hover == name
            bb = self._pill(P + 12 * k, yb, text, fg, ACCENT_H if hov and bg == ACCENT else ("#323a44" if hov else bg),
                            F(9, True), tg, anchor="sw", padx=10, pady=5)
            self._hits.append((bb[0], bb[1], bb[2], bb[3], name))
            yb = bb[1] - 6 * k

        # 5) มาตราส่วน (มุมขวาล่าง)
        if self.mpp:
            target = 110 * k * self.mpp / self.s
            e10 = 10 ** math.floor(math.log10(target))
            nice = max(n * e10 for n in (1, 2, 5) if n * e10 <= target)
            px = nice * self.s / self.mpp
            xr = cw - P - (16 * k if frameless else 0) - 12 * k; xl = xr - px; yl = ch - P - 9 * k
            t = T((xl + xr) / 2, yl - 6 * k, text=fmt(nice), anchor="s", fill=TEXT, font=F(9, True))
            l1 = c.create_line(xl, yl - 5 * k, xl, yl, xr, yl, xr, yl - 5 * k, fill=TEXT, width=2 * k, tags=tg)
            tb = c.bbox(t)
            r = rrect(c, xl - 12 * k, tb[1] - 6 * k, xr + 12 * k, ch - P, 10 * k, fill=HUD, outline=LINE, tags=tg)
            c.tag_lower(r, t)
            self._hits.append((xl - 12 * k, tb[1] - 6 * k, xr + 12 * k, ch - P, "card"))

        # 6) ขอบหน้าต่าง + มุมปรับขนาด (เมื่อซ่อนแถบหัวหน้าต่าง)
        if frameless:
            c.create_rectangle(0, 0, cw - 1, ch - 1, outline=LINE, tags=tg)
            for d in (6, 10, 14):
                c.create_line(cw - 4 * k - d * k, ch - 4 * k, cw - 4 * k, ch - 4 * k - d * k,
                              fill=MUTED, width=1.5 * k, tags=tg)
            self._hits.append((cw - 20 * k, ch - 20 * k, cw, ch, "resize"))

    # ---------- settings panel ----------
    def mkbtn(self, parent, text, cmd, primary=False, icon=False, bg=None):
        k = self.k
        l = tk.Label(parent, text=text, font=(ICON, 11) if icon and ICON else F(10, True),
                     padx=int(12 * k), pady=int(7 * k), cursor="hand2")
        l._base = bg
        self.style_btn(l, primary)
        l.bind("<Enter>", lambda e: l.config(bg=l._hv)); l.bind("<Leave>", lambda e: l.config(bg=l._bg))
        l.bind("<ButtonRelease-1>", lambda e: cmd())
        return l

    @staticmethod
    def style_btn(l, primary):
        if primary: l._bg, l._hv, fg = ACCENT, ACCENT_H, ON_ACCENT
        else: l._bg, l._hv, fg = (l._base or CARD), HOVER, TEXT
        l.config(bg=l._bg, fg=fg)

    def section(self, parent, title):
        l = tk.Label(parent, text=title, bg=PANEL, fg=MUTED, font=F(9, True))
        l.pack(anchor="w", pady=(int(14 * self.k), int(6 * self.k)))
        return l

    def toggle_settings(self, show=None):
        if self.panel is None: self.build_panel()
        show = (not self.panel_open) if show is None else show
        self.panel_open = show
        if show:
            k = self.k; top = int(self._tb_bottom + 8 * k)
            self.panel.place(relx=1.0, x=-int(12 * k), y=top, anchor="ne", width=int(372 * k),
                             relheight=1.0, height=-(top + int(12 * k)))
            self.panel.lift(); self.refresh_panel()
        else:
            self._listening and self.hk_done()
            self.panel.place_forget()
        self.draw_hud()

    def build_panel(self):
        k = self.k
        p = self.panel = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        head = tk.Frame(p, bg=PANEL); head.pack(fill="x", padx=int(16 * k), pady=(int(12 * k), int(8 * k)))
        tk.Label(head, text="ตั้งค่า", bg=PANEL, fg=TEXT, font=F(14, True)).pack(side="left")
        tk.Label(head, text=f"v{VERSION}", bg=HOVER, fg=MUTED, font=F(9, True), padx=int(6 * self.k)).pack(
            side="left", padx=int(8 * self.k), pady=(int(4 * self.k), 0))
        self.mkbtn(head, glyph("close"), lambda: self.toggle_settings(False), icon=True, bg=PANEL).pack(side="right")
        tabs = tk.Frame(p, bg=CARD); tabs.pack(fill="x", padx=int(16 * k), pady=(0, int(4 * k)))
        self.tab_lbls = {}
        for key, txt in (("map", "แมพ"), ("jump", "การโดด"), ("keys", "ปุ่มลัด"), ("gen", "ทั่วไป")):
            l = tk.Label(tabs, text=txt, bg=CARD, fg=MUTED, font=F(10, True), pady=int(6 * k), cursor="hand2")
            l.pack(side="left", fill="x", expand=True, padx=int(3 * k), pady=int(3 * k))
            l.bind("<Button-1>", lambda e, key=key: self.show_tab(key)); self.tab_lbls[key] = l
        sc = self.panel_scroll = tk.Canvas(p, bg=PANEL, highlightthickness=0, bd=0)
        sc.pack(fill="both", expand=True, pady=(0, int(10 * k)))
        inner = tk.Frame(sc, bg=PANEL); win = sc.create_window(0, 0, window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: sc.configure(scrollregion=(0, 0, e.width, e.height)))
        sc.bind("<Configure>", lambda e: sc.itemconfigure(win, width=e.width))
        self.switches = []
        self.tabs = {"map": self.build_map_tab(inner), "jump": self.build_jump_tab(inner),
                     "keys": self.build_keys_tab(inner), "gen": self.build_gen_tab(inner)}
        self.show_tab("map")

    def show_tab(self, key):
        for kk, f in self.tabs.items():
            f.pack_forget()
            self.tab_lbls[kk].config(bg=HOVER if kk == key else CARD, fg=TEXT if kk == key else MUTED)
        if key == "jump": self.load_jump_vars()
        self.tabs[key].pack(fill="x", padx=int(16 * self.k))
        self.panel_scroll.yview_moveto(0)

    def build_map_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.section(f, "เลือกแมพ")
        g = tk.Frame(f, bg=PANEL); g.pack(anchor="w")
        self.cards = {}; self.card_px = int(104 * k)
        for i, (name, _) in enumerate(MAPS):
            l = tk.Label(g, bg=PANEL, bd=0, cursor="hand2")
            l.grid(row=i // 3, column=i % 3, padx=int(3 * k), pady=int(3 * k))
            l.bind("<Button-1>", lambda e, n=name: self.select_map(n))
            l.bind("<Enter>", lambda e, n=name: self.card_hover(n))
            l.bind("<Leave>", lambda e: self.card_hover(None))
            self.cards[name] = l
        row = tk.Frame(f, bg=PANEL); row.pack(fill="x", pady=(int(10 * k), 0))
        for i, (t, cmd) in enumerate((("จับภาพจากจอ", self.capture), ("ภาพแมพเต็ม", self.load_map),
                                       ("เปิดไฟล์…", self.open_file))):
            self.mkbtn(row, t, cmd).pack(side="left", fill="x", expand=True, padx=(0 if i == 0 else int(3 * k), 0))
        row2 = tk.Frame(f, bg=PANEL); row2.pack(fill="x", pady=(int(4 * k), 0))
        self.btn_dl = self.mkbtn(row2, "", lambda: self.stop_download() if self._dl else self.download_maps())
        self.btn_dl.pack(side="left", fill="x", expand=True)
        self.lbl_dl = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=F(9), justify="left", wraplength=int(320 * k))
        self.lbl_dl.pack(anchor="w")

        self.section(f, "สเกล")
        box = tk.Frame(f, bg=CARD); box.pack(fill="x")
        self.lbl_scale = tk.Label(box, text="", bg=CARD, fg=TEXT, font=F(10), justify="left", anchor="w",
                                  wraplength=int(310 * k))
        self.lbl_scale.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(8 * k)))
        r = tk.Frame(box, bg=CARD); r.pack(fill="x", padx=int(12 * k), pady=(0, int(12 * k)))
        self.btn_cal = self.mkbtn(r, "ปรับสเกล", self.toggle_cal, bg=HOVER); self.btn_cal.pack(side="left")
        tk.Label(r, text="ม.", bg=CARD, fg=MUTED, font=F(10)).pack(side="right")
        tk.Entry(r, textvariable=self.cal_m, width=6, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                 font=F(11, True), justify="center", highlightthickness=1, highlightbackground=LINE,
                 highlightcolor=ACCENT).pack(side="right", padx=(0, int(6 * k)), ipady=int(4 * k))
        tk.Label(r, text="ระยะจริง", bg=CARD, fg=MUTED, font=F(10)).pack(side="right", padx=(0, int(6 * k)))

        self.lbl_jump_sec = self.section(f, "จุดโดด")
        box3 = tk.Frame(f, bg=CARD); box3.pack(fill="x")
        self.lbl_jump_sum = tk.Label(box3, text="", bg=CARD, fg=TEXT, font=F(10), justify="left", anchor="w",
                                     wraplength=int(310 * k))
        self.lbl_jump_sum.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(6 * k)))
        r3 = tk.Frame(box3, bg=CARD); r3.pack(fill="x", padx=int(12 * k), pady=(0, int(12 * k)))
        self.mkbtn(r3, "ปรับค่าการโดด…", lambda: self.show_tab("jump"), bg=HOVER).pack(side="left")

        self.section(f, "กริด")
        box2 = tk.Frame(f, bg=CARD); box2.pack(fill="x")
        r1 = tk.Frame(box2, bg=CARD); r1.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(6 * k)))
        self.lbl_grid = tk.Label(r1, text="", bg=CARD, fg=TEXT, font=F(10, True)); self.lbl_grid.pack(side="left")
        sw = Switch(r1, lambda: self.grid, self.set_grid, k, CARD); sw.pack(side="right"); self.switches.append(sw)
        r2 = tk.Frame(box2, bg=CARD); r2.pack(fill="x", padx=int(12 * k), pady=(0, int(12 * k)))
        tk.Label(r2, text="ความเข้ม", bg=CARD, fg=MUTED, font=F(10)).pack(side="left")
        self.lbl_alpha = tk.Label(r2, text="", bg=CARD, fg=TEXT, font=F(10, True), width=4, anchor="e")
        self.lbl_alpha.pack(side="right")
        self.slider = Slider(r2, lambda: self.cfg["grid_alpha"], self.set_grid_alpha, k, CARD, int(190 * k))
        self.slider.pack(side="right", padx=(int(8 * k), int(6 * k)))
        return f

    def build_jump_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.section(f, "เลือกแมพที่จะปรับ")
        g = tk.Frame(f, bg=PANEL); g.pack(fill="x")
        self.jump_chips = {}
        for i, (name, _) in enumerate(MAPS):
            l = tk.Label(g, text=name, bg=CARD, fg=TEXT, font=F(9, True), pady=int(5 * k), cursor="hand2")
            l.grid(row=i // 3, column=i % 3, sticky="ew", padx=int(2 * k), pady=int(2 * k))
            l.bind("<Button-1>", lambda e, n=name: self.set_jump_edit(n))
            self.jump_chips[name] = l
        for col in range(3): g.grid_columnconfigure(col, weight=1)
        self.lbl_jump_title = self.section(f, "")
        box = tk.Frame(f, bg=CARD); box.pack(fill="x")
        for i, (f_, (label, unit, desc)) in enumerate(JUMP_FIELDS.items()):
            r = tk.Frame(box, bg=CARD)
            r.pack(fill="x", padx=int(12 * k), pady=(int(10 * k) if i == 0 else int(5 * k), int(10 * k) if i == len(JUMP_FIELDS) - 1 else int(5 * k)))
            top = tk.Frame(r, bg=CARD); top.pack(fill="x")
            tk.Label(top, text=label, bg=CARD, fg=TEXT, font=F(10, True)).pack(side="left")
            tk.Label(top, text=unit, bg=CARD, fg=MUTED, font=F(9), width=6, anchor="w").pack(side="right")
            tk.Entry(top, textvariable=self.jump_vars[f_], width=7, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                     relief="flat", font=F(11, True), justify="center", highlightthickness=1, highlightbackground=LINE,
                     highlightcolor=ACCENT).pack(side="right", padx=(0, int(6 * k)), ipady=int(3 * k))
            tk.Label(r, text=desc, bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w",
                     wraplength=int(300 * k)).pack(anchor="w")
        r = tk.Frame(f, bg=PANEL); r.pack(fill="x", pady=(int(10 * k), 0))
        self.mkbtn(r, "คืนค่าเริ่มต้นแมพนี้", lambda: self.reset_jump(False)).pack(side="left", fill="x", expand=True)
        self.mkbtn(r, "คืนค่าทุกแมพ", lambda: self.reset_jump(True)).pack(side="left", fill="x", expand=True, padx=(int(4 * k), 0))
        tk.Label(f, text="ค่าเริ่มต้นมาจากไกด์ชุมชน (2022) ไม่ใช่ค่าทางการ — ควรลองในโหมดฝึกแล้วปรับให้ตรงกับที่ใช้จริง\n"
                         "Deston / Rondo ยังไม่มีข้อมูล ใช้ค่าเดียวกับ Erangel\n"
                         "วิธีคำนวณ: ถ้าจุดลงห่างเส้นบินน้อยกว่าระยะเริ่มโดด จะกระโดดก่อนถึงจุดใกล้สุด "
                         "ให้ห่างจุดลงเท่าระยะเริ่มโดดพอดี ถ้าไกลกว่า จะกระโดดที่จุดใกล้สุดแล้วร่อน",
                 bg=PANEL, fg=MUTED, font=F(9), justify="left", wraplength=int(320 * k)).pack(anchor="w", pady=(int(10 * k), 0))
        return f

    def set_jump_edit(self, name):
        self.jump_edit = name; self.load_jump_vars(); self.refresh_panel()

    def refresh_jump_summary(self):
        if not self.panel: return
        p = self.jparams()
        self.lbl_jump_sum.config(text=f"{self.map_name}: โดดเมื่อห่างจุดลง {fmt(p['jump'])} · ดิ่ง {p['speed']:g} กม./ชม.\n"
                                      f"ร่อน {p['glide_speed']:g} กม./ชม. · ดิ่งตรงลงเมื่อเหลือ {fmt(p['dive'])} · "
                                      f"ร่อนไกลสุด {fmt(p['glide'])}")

    def build_keys_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.chips = {}  # (กลุ่ม, action) -> ช่องแสดงปุ่ม
        tk.Label(f, text="คลิกช่อง แล้วกดปุ่มที่ต้องการ (กด Ctrl / Alt / Shift ค้างไว้ได้)\nBackspace = ไม่ใช้  ·  Esc = ยกเลิก",
                 bg=PANEL, fg=MUTED, font=F(9), justify="left").pack(anchor="w", pady=(int(10 * k), 0))
        self.lbl_hk_err = tk.Label(f, text="", bg=PANEL, fg=WARN, font=F(9, True), justify="left", wraplength=int(320 * k))
        self.lbl_hk_err.pack(anchor="w")

        def group_box(title, group, acts, note=None):
            self.section(f, title)
            box = tk.Frame(f, bg=CARD); box.pack(fill="x")
            n = len(acts)
            for i, (a, (label, _)) in enumerate(acts.items()):
                r = tk.Frame(box, bg=CARD)
                r.pack(fill="x", padx=int(12 * k), pady=(int(10 * k) if i == 0 else int(3 * k), int(10 * k) if i == n - 1 else int(3 * k)))
                tk.Label(r, text=label, bg=CARD, fg=TEXT, font=F(10, True)).pack(side="left")
                chip = tk.Label(r, text="", bg=PANEL, fg=TEXT, font=F(10, True), width=13, pady=int(4 * k),
                                cursor="hand2", highlightthickness=1, highlightbackground=LINE)
                chip.pack(side="right")
                chip.bind("<ButtonPress>", lambda e, g=group, a=a: self.chip_press(e, g, a))
                self.chips[(group, a)] = chip
            if note:
                tk.Label(f, text=note, bg=PANEL, fg=MUTED, font=F(9), justify="left",
                         wraplength=int(320 * k)).pack(anchor="w", pady=(int(4 * k), 0))
        group_box("ปุ่มลัดทั่วระบบ (ใช้ได้ขณะอยู่ในเกม)", "hotkeys", ACTIONS,
                  "ปุ่มที่ตั้งตรงนี้จะใช้ในเกมไม่ได้ ควรเลือกปุ่มที่เกมไม่ใช้")
        group_box("ปุ่มในโปรแกรม (เมื่อหน้าต่างโปรแกรมโฟกัสอยู่)", "keys", KEY_ACTIONS)
        group_box("เมาส์", "mouse", MOUSE_ACTIONS,
                  "คลิกซ้ายที่ช่อง แล้วคลิกที่ช่องเดิมอีกครั้งด้วยปุ่มที่ต้องการ (คลิกขวา / คลิกกลาง / "
                  "Ctrl·Shift·Alt + คลิก)\nคลิกซ้าย = ปักจุด · ลาก = เลื่อน · ล้อเมาส์ = ซูม (ไม่เปลี่ยน)")
        r = tk.Frame(f, bg=PANEL); r.pack(fill="x", pady=(int(12 * k), 0))
        self.mkbtn(r, "คืนค่าเริ่มต้นทั้งหมด", self.reset_keys).pack(side="left")
        return f

    def build_gen_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.section(f, "หน้าต่าง")
        box = tk.Frame(f, bg=CARD); box.pack(fill="x")

        def swrow(title, desc, get, set_):
            r = tk.Frame(box, bg=CARD); r.pack(fill="x", padx=int(12 * k), pady=int(9 * k))
            sw = Switch(r, get, set_, k, CARD); sw.pack(side="right", anchor="n"); self.switches.append(sw)
            t = tk.Frame(r, bg=CARD); t.pack(side="left", fill="x", expand=True)
            tk.Label(t, text=title, bg=CARD, fg=TEXT, font=F(10, True), anchor="w").pack(anchor="w")
            d = tk.Label(t, text=desc, bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(250 * k))
            d.pack(anchor="w")
            return d
        swrow("อยู่บนสุดเสมอ", "หน้าต่างลอยอยู่เหนือเกม (ใช้กับโหมดจอ Borderless)",
              lambda: self.cfg["topmost"], self.set_topmost)
        swrow("ซ่อนแถบหัวหน้าต่าง", "แสดงแต่แมพ · ย้ายหน้าต่างด้วยไอคอนลูกศร 4 ทางมุมขวาบน (ดับเบิลคลิก = เต็มจอ) · ปรับขนาดที่มุมขวาล่าง",
              lambda: self.cfg["frameless"], self.set_frameless)
        self.lbl_admin = swrow("เปิดแบบ admin อัตโนมัติ", "", lambda: self.cfg["run_as_admin"], self.set_admin)
        self.section(f, "อัปเดต")
        box2 = tk.Frame(f, bg=CARD); box2.pack(fill="x")
        ru = tk.Frame(box2, bg=CARD); ru.pack(fill="x", padx=int(12 * k), pady=(int(9 * k), int(4 * k)))
        sw = Switch(ru, lambda: self.cfg["auto_update"], self.set_auto_update, k, CARD)
        sw.pack(side="right", anchor="n"); self.switches.append(sw)
        tu = tk.Frame(ru, bg=CARD); tu.pack(side="left", fill="x", expand=True)
        tk.Label(tu, text="อัปเดตอัตโนมัติ", bg=CARD, fg=TEXT, font=F(10, True), anchor="w").pack(anchor="w")
        tk.Label(tu, text="ตรวจตอนเปิดโปรแกรม ถ้ามีเวอร์ชันใหม่จะโหลดและตรวจไฟล์ให้ เปิดครั้งหน้าก็เป็นตัวใหม่",
                 bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(250 * k)).pack(anchor="w")
        ru2 = tk.Frame(box2, bg=CARD); ru2.pack(fill="x", padx=int(12 * k), pady=(int(4 * k), int(10 * k)))
        self.mkbtn(ru2, "ตรวจหาอัปเดตตอนนี้", lambda: self.check_update(manual=True), bg=HOVER).pack(side="left")
        self.lbl_upd = tk.Label(ru2, text="", bg=CARD, fg=MUTED, font=F(9), justify="left", wraplength=int(150 * k))
        self.lbl_upd.pack(side="left", padx=int(8 * k))
        self.section(f, "ไฟล์")
        r = tk.Frame(f, bg=PANEL); r.pack(fill="x")
        self.mkbtn(r, "เปิดโฟลเดอร์ maps", self.open_maps_dir).pack(side="left")
        tk.Label(f, text=f"PUBG Map Ruler v{VERSION}  ·  ไม่แตะตัวเกม ใช้แค่ภาพหน้าจอ", bg=PANEL, fg=MUTED,
                 font=F(9)).pack(anchor="w", pady=(int(14 * k), 0))
        return f

    def refresh_panel(self):
        if not self.panel or not self.panel_open: return
        self.refresh_cards()
        km = self.km()
        if self.source == "full":
            t = f"ภาพแมพเต็ม {self.map_name} {km}×{km} กม.\nสเกลอัตโนมัติ · 1 ช่องใหญ่ = 1 กม."
        elif self.source == "blank":
            t = f"กริดเปล่า {self.map_name} {km}×{km} กม. · สเกลอัตโนมัติ"
        else:
            t = f"ภาพจับจอ {self.W}×{self.H} · {self.map_name}\n"
            if not self.mpp: t += "ยังไม่ได้ปรับสเกล — กดปรับสเกลแล้วคลิก 2 จุด"
            else: t += f"1 พิกเซล = {self.mpp:.2f} ม." + ("  (คำนวณจากแมพอื่น)" if self.cal_guess else "")
        self.lbl_scale.config(text=t)
        self.style_btn(self.btn_cal, self.cal_mode)
        self.btn_cal.config(text=f"ปรับสเกล ({self.kname('cal')})")
        self.lbl_grid.config(text=f"แสดงกริด 1 กม. / 100 ม.  ({self.kname('grid')})")
        self.lbl_jump_sec.config(text=f"จุดโดด  ({self.kname('target_click', 'mouse')})")
        self.refresh_jump_summary(); self.refresh_dl_label()
        for name, l in self.jump_chips.items():
            l.config(bg=ACCENT if name == self.jump_edit else CARD, fg=ON_ACCENT if name == self.jump_edit else TEXT)
        self.lbl_jump_title.config(text=f"ค่าการโดด — {self.jump_edit} ({KM[self.jump_edit]}×{KM[self.jump_edit]} กม.)")
        for sw in self.switches: sw.draw()
        self.slider.draw(); self.lbl_alpha.config(text=f"{round(self.cfg['grid_alpha'] * 100)}%")
        for (g, a), chip in self.chips.items():
            spec = self.cfg[g].get(a, "")
            if self._listening == (g, a):
                chip.config(text="คลิกที่นี่…" if g == "mouse" else "กดปุ่ม…", bg=ACCENT, fg=ON_ACCENT)
            else:
                bad = g == "hotkeys" and spec in self.hk_bad
                chip.config(text=spec_text(spec), bg=PANEL, fg=WARN if bad else (TEXT if spec else MUTED))
        self.lbl_admin.config(text="จำเป็นเพื่อให้ปุ่มลัดทำงานใน PUBG (เกมรันแบบ admin)\nตอนนี้: "
                                   + ("admin ✓" if ADMIN else "ไม่ใช่ admin — มีผลเมื่อเปิดโปรแกรมครั้งหน้า"))

    def card_hover(self, name):
        self._card_hover = name; self.refresh_cards()

    def refresh_cards(self):
        for name, l in self.cards.items():
            st = "sel" if name == self.map_name else ("hover" if name == self._card_hover else "")
            key = (name, st)
            if key not in self._card_imgs:
                self._card_imgs[key] = self.card_image(name, st)
            l.config(image=self._card_imgs[key])

    def card_image(self, name, st):
        """การ์ดเลือกแมพ: ภาพแมพเป็นพื้นหลัง + ชื่อแมพ"""
        k = self.k; cs = self.card_px; r = int(10 * k)
        if Image is None: return None
        src = self.thumb_src.get(name)
        if src is None:
            tp = os.path.join(THUMB_DIR, name + ".jpg")
            if os.path.exists(tp):
                try: src = self.thumb_src[name] = Image.open(tp).convert("RGB")
                except Exception: src = None
        has = src is not None
        if has:
            im = src.resize((cs, cs), Image.LANCZOS)
        else:
            im = Image.new("RGB", (cs, cs), BLANK); d = ImageDraw.Draw(im)
            for i in range(1, 8):
                d.line([(i * cs / 8, 0), (i * cs / 8, cs)], fill=(48, 57, 52))
                d.line([(0, i * cs / 8), (cs, i * cs / 8)], fill=(48, 57, 52))
        grad = Image.linear_gradient("L").resize((cs, cs)).point(lambda v: int(max(0, v - 100) * 1.5))
        im = Image.composite(Image.new("RGB", (cs, cs), (0, 0, 0)), im, grad)
        if st != "sel" and has:
            im = Image.blend(im, Image.new("RGB", (cs, cs), (0, 0, 0)), 0.0 if st == "hover" else 0.18)
        d = ImageDraw.Draw(im, "RGBA")
        d.text((int(9 * k), cs - int(8 * k)), name, font=pil_font(int(14 * k)), fill=(255, 255, 255, 255), anchor="ls")
        km = KM[name]; kt = f"{km}×{km} km"; f2 = pil_font(int(10 * k))
        tb = d.textbbox((cs - int(8 * k), int(8 * k)), kt, font=f2, anchor="ra")
        d.rounded_rectangle([tb[0] - 5 * k, tb[1] - 3 * k, tb[2] + 5 * k, tb[3] + 3 * k], radius=int(6 * k), fill=(0, 0, 0, 150))
        d.text((cs - int(8 * k), int(8 * k)), kt, font=f2, fill=(255, 255, 255, 220), anchor="ra")
        if not has:
            d.text((cs // 2, cs // 2 - int(6 * k)), "ยังไม่มีภาพ", font=pil_font(int(10 * k), False), fill=(160, 170, 180, 255), anchor="mm")
        oc = {"sel": ACCENT, "hover": "#6b7582"}.get(st, "#2a3139")
        d.rounded_rectangle([0, 0, cs - 1, cs - 1], radius=r, outline=oc, width=int(3 * k) if st == "sel" else max(1, int(k)))
        mask = Image.new("L", (cs, cs), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, cs - 1, cs - 1], radius=r, fill=255)
        im = im.convert("RGBA"); im.putalpha(mask)
        return ImageTk.PhotoImage(im)

    def start_thumbs(self):
        """ทำภาพย่อของแมพ (ครั้งแรกครั้งเดียว เก็บไว้ที่ maps/_thumbs)"""
        if not Image: return
        todo = []
        for name, _ in MAPS:
            src = self.map_file(name)
            if not src: continue
            tp = os.path.join(THUMB_DIR, name + ".jpg")
            if not os.path.exists(tp) or os.path.getmtime(tp) < os.path.getmtime(src):
                todo.append((name, src, tp))
        if not todo: return

        def work():
            os.makedirs(THUMB_DIR, exist_ok=True)
            for name, src, tp in todo:
                try:
                    im = Image.open(src); im.draft("RGB", (512, 512)); im = im.convert("RGB")
                    while max(im.size) >= 1024: im = im.reduce(2)
                    im.thumbnail((256, 256), Image.LANCZOS); im.save(tp, quality=90)
                    self.q.put(("thumb", name))
                except Exception:
                    pass
        threading.Thread(target=work, daemon=True).start()

    # ---------- ดาวน์โหลดภาพแมพ (สำหรับเพื่อนที่ได้แค่ไฟล์ exe) ----------
    def missing_maps(self):
        return [n for n, _ in MAPS if not self.map_file(n)]

    def refresh_dl_label(self):
        if not self.panel: return
        miss = self.missing_maps()
        if self._dl:
            self.btn_dl.config(text="หยุดโหลดภาพแมพ"); self.lbl_dl.config(text=self._dl, fg=ACCENT)
        elif miss:
            self.btn_dl.config(text=f"⬇  โหลดภาพแมพที่ยังไม่มี ({len(miss)} แมพ ≈ {len(miss) * 100} MB)")
            self.lbl_dl.config(text="ภาพแมพทางการจาก github.com/pubg/api-assets (8192×8192)", fg=MUTED)
        else:
            self.btn_dl.config(text="✓  มีภาพแมพครบทุกแมพแล้ว"); self.lbl_dl.config(text="", fg=MUTED)

    def stop_download(self):
        self._dl_cancel = True

    def download_maps(self):
        names = self.missing_maps()
        if self._dl or not names: return
        self._dl_cancel = False
        self._dl = f"กำลังเริ่มโหลดภาพแมพ {len(names)} แมพ…"; self.draw_hud(); self.refresh_dl_label()

        def work():
            err = None
            os.makedirs(MAP_DIR, exist_ok=True)
            for i, name in enumerate(names, 1):
                part = os.path.join(MAP_DIR, name + ".png.part")
                try:
                    with urllib.request.urlopen(urllib.request.Request(MAP_URL.format(name), headers=UA), timeout=30) as r:
                        total = int(r.headers.get("Content-Length") or 0); done = 0; last = 0
                        with open(part, "wb") as f:
                            while True:
                                if self._dl_cancel: raise InterruptedError
                                b = r.read(1 << 20)
                                if not b: break
                                f.write(b); done += len(b)
                                if time.time() - last > 0.3:
                                    last = time.time()
                                    pct = f"{done * 100 // total}%" if total else f"{done >> 20} MB"
                                    self.q.put(("dl", f"กำลังโหลดภาพแมพ {name} ({i}/{len(names)}) · {pct}"))
                    with open(part, "rb") as f:
                        if f.read(8) != b"\x89PNG\r\n\x1a\n": raise ValueError("ไฟล์ที่ได้ไม่ใช่ภาพ PNG")
                    os.replace(part, os.path.join(MAP_DIR, name + ".png"))
                    self.q.put(("dlmap", name))
                except InterruptedError:
                    err = "หยุดโหลดภาพแมพแล้ว"; break
                except Exception as ex:
                    err = f"โหลดภาพแมพ {name} ไม่สำเร็จ: {ex}"; break
                finally:
                    if os.path.exists(part):
                        try: os.remove(part)
                        except OSError: pass
            self.q.put(("dlend", err))
        threading.Thread(target=work, daemon=True).start()

    # ---------- อัปเดตอัตโนมัติ (GitHub Releases) ----------
    def set_auto_update(self, v):
        self.cfg["auto_update"] = bool(v); self.save()

    @staticmethod
    def cleanup_old_exe():
        if getattr(sys, "frozen", False):
            for ext in (".old", ".download"):
                try: os.remove(sys.executable + ext)
                except OSError: pass

    def check_update(self, manual=False):
        if self._upd_busy: return
        if not getattr(sys, "frozen", False):
            if manual: self.on_update_event(("error", "อัปเดตอัตโนมัติใช้ได้กับไฟล์ .exe เท่านั้น"))
            return
        if self._upd and self._upd[0] == "ready":
            if manual: self.on_update_event(self._upd)
            return
        self._upd_busy = True
        if manual and self.panel: self.lbl_upd.config(text="กำลังตรวจ…", fg=MUTED)

        def get(url, timeout=15):
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)

        def work():
            try:
                with get(f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest") as r:
                    rel = json.load(r)
                tag = rel.get("tag_name", "")
                if vtuple(tag) <= vtuple(VERSION):
                    if manual: self.q.put(("upd", ("latest", VERSION)))
                    return
                assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
                if UPDATE_ASSET not in assets or UPDATE_ASSET + ".sha256" not in assets:
                    raise ValueError("ไม่พบไฟล์ในรุ่นใหม่")
                with get(assets[UPDATE_ASSET + ".sha256"]) as r:
                    want = r.read().decode("utf-8", "ignore").split()[0].lower()
                cur = sys.executable; dl = cur + ".download"; h = hashlib.sha256()
                with get(assets[UPDATE_ASSET], 60) as r, open(dl, "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        f.write(b); h.update(b)
                if h.hexdigest() != want:
                    os.remove(dl); raise ValueError("ไฟล์ที่โหลดมาไม่ตรงกับ sha256 — ยกเลิกการอัปเดต")
                # Windows ให้เปลี่ยนชื่อไฟล์ exe ที่กำลังรันได้ -> สลับไฟล์ แล้วตัวใหม่มีผลเมื่อเปิดครั้งหน้า
                old = cur + ".old"
                if os.path.exists(old): os.remove(old)
                os.replace(cur, old); os.replace(dl, cur)
                self.q.put(("upd", ("ready", tag)))
            except Exception as ex:
                if manual: self.q.put(("upd", ("error", f"ตรวจอัปเดตไม่ได้: {ex}")))
            finally:
                self._upd_busy = False
        threading.Thread(target=work, daemon=True).start()

    def on_update_event(self, ev):
        if ev[0] == "ready":
            self._upd = ev
            self.flash(f"อัปเดตเป็นเวอร์ชัน {ev[1]} แล้ว — มีผลเมื่อเปิดโปรแกรมใหม่", warn=False)
            msg, col = f"โหลดเวอร์ชัน {ev[1]} แล้ว — รีสตาร์ทเพื่อใช้", ACCENT
        elif ev[0] == "latest":
            msg, col = f"เป็นเวอร์ชันล่าสุดแล้ว (v{ev[1]})", "#7bd88f"
        else:
            msg, col = ev[1], WARN
            self.flash(ev[1])
        if self.panel: self.lbl_upd.config(text=msg, fg=col)
        self.draw_hud()

    def restart(self):
        """เปิดตัวใหม่ (ไฟล์ exe ที่อัปเดตแล้ว) แล้วปิดตัวเก่า
        exe แบบ onefile ของ PyInstaller รันอยู่ใน Windows job ที่ถูกปิดพร้อมตัวเก่า -> โปรเซสลูกธรรมดาจะโดนฆ่าตาม
        จึงต้องแยกออกจาก job (CREATE_BREAKAWAY_FROM_JOB) หรือให้ WMI สร้างโปรเซสให้ (อยู่นอก job อยู่แล้ว)"""
        cmd = [sys.executable] + sys.argv[1:]
        env = dict(os.environ); env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # ให้ตัวใหม่แตกไฟล์เองไม่ใช้ของตัวเก่า
        ok, err = False, ""
        try:
            # ห้ามใช้ DETACHED_PROCESS: หน้าต่างตัวใหม่จะขึ้นแบบย่อและเสียโหมดไร้ขอบ (ทดสอบแล้ว)
            si = subprocess.STARTUPINFO(); si.dwFlags = 0x1; si.wShowWindow = 1  # STARTF_USESHOWWINDOW, SW_SHOWNORMAL
            subprocess.Popen(cmd, env=env, cwd=BASE, close_fds=True, startupinfo=si,
                             creationflags=0x00000200 | 0x01000000)  # NEW_PROCESS_GROUP | BREAKAWAY_FROM_JOB
            ok = True
        except OSError as ex:
            err = str(ex)
        if not ok and IS_WIN:
            line = subprocess.list2cmdline(cmd).replace("'", "''"); cwd = BASE.replace("'", "''")
            ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments "
                  "@{CommandLine='" + line + "'; CurrentDirectory='" + cwd + "'}; exit [int]$r.ReturnValue")
            try:
                r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                   creationflags=0x08000000, timeout=30)
                ok = r.returncode == 0; err = err or f"WMI code {r.returncode}"
            except Exception as ex:
                err = f"{err} / {ex}"
        if not ok:
            return self.flash(f"เปิดตัวใหม่ไม่ได้ ({err}) — ปิดแล้วเปิดโปรแกรมเองได้เลย ตัวใหม่ติดตั้งไว้แล้ว")
        self.quit()

    def open_maps_dir(self):
        os.makedirs(MAP_DIR, exist_ok=True)
        try: os.startfile(MAP_DIR)
        except Exception as ex: self.flash(str(ex))

    # ---------- hotkey editing ----------
    GROUPS = {"hotkeys": ACTIONS, "keys": KEY_ACTIONS, "mouse": MOUSE_ACTIONS}

    def chip_press(self, e, group, a):
        if group == "mouse" and self._listening == (group, a):
            btn = MOUSE_BTN.get(e.num)
            if not btn: return
            mods = mods_now(e)
            if btn == "MouseL" and not mods:
                self.lbl_hk_err.config(text="คลิกซ้ายเปล่าใช้ปักจุดอยู่แล้ว — ใช้คลิกขวา / คลิกกลาง หรือกด Ctrl / Shift / Alt ค้างไว้แล้วคลิก")
                return
            return self.assign(group, a, "+".join(mods + [btn]))
        if e.num == 1:
            self.hk_listen(group, a)

    def hk_listen(self, group, a):
        self._listening = (group, a); self.lbl_hk_err.config(text="")
        if IS_WIN and self.hk_tid:  # ปล่อยปุ่มลัดทั่วระบบชั่วคราว ไม่งั้นกดปุ่มเดิมแล้วโปรแกรมจะไม่เห็น
            ctypes.windll.user32.PostThreadMessageW(self.hk_tid, WM_RELOAD, 1, 0)
        self.root.focus_force(); self.cv.focus_set(); self.refresh_panel()

    def hk_done(self):
        self._listening = None
        if IS_WIN and self.hk_tid:
            ctypes.windll.user32.PostThreadMessageW(self.hk_tid, WM_RELOAD, 0, 0)
        self.refresh_titles(); self.refresh_panel(); self.draw_hud()

    def hk_capture(self, e):
        group, a = self._listening; vk = e.keycode
        if vk in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x14, 0x90):
            return "break"  # รอปุ่มหลัก
        if e.keysym == "Escape":
            self.hk_done(); return "break"
        if e.keysym == "BackSpace":
            return self.assign(group, a, "") or "break"
        if group == "mouse":
            return "break"  # ช่องเมาส์รอการคลิก
        name = VK_REV.get(vk)
        if not name:
            self.lbl_hk_err.config(text=f"ใช้ปุ่ม {e.keysym} ไม่ได้ — ใช้ F1–F12, A–Z, 0–9, Numpad, ลูกศร, Insert, Home ฯลฯ")
            return "break"
        self.assign(group, a, "+".join(mods_now(e) + [name]))
        return "break"

    def assign(self, group, a, spec):
        err = None
        if spec:
            for g in ([group] + (["keys"] if group == "hotkeys" else ["hotkeys"] if group == "keys" else [])):
                for b, s in self.cfg[g].items():
                    if s == spec and not (g == group and b == a):
                        where = "" if g == group else (" (ปุ่มในโปรแกรม)" if g == "keys" else " (ปุ่มลัดทั่วระบบ)")
                        err = f"ปุ่ม {spec_text(spec)} ซ้ำกับ \"{self.GROUPS[g][b][0]}\"{where}"
        if err:
            self.lbl_hk_err.config(text=err)
        else:
            self.cfg[group][a] = spec; self.save()
        self.hk_done()

    def reset_keys(self):
        for g, acts in self.GROUPS.items():
            self.cfg[g] = {a: d for a, (_, d) in acts.items()}
        self.save(); self.lbl_hk_err.config(text=""); self.hk_done()

    # ---------- hotkeys (global) ----------
    def refresh_titles(self):
        hk = self.cfg["hotkeys"]
        cap, tog = hk.get("capture") or "-", hk.get("toggle") or "-"
        self.root.title(f"PUBG Map Ruler v{VERSION}  ({cap} จับแมพ · {tog} ซ่อน/แสดง){'  [admin]' if ADMIN else ''}")

    def hotkey_loop(self):
        u = ctypes.windll.user32
        self.hk_tid = ctypes.windll.kernel32.GetCurrentThreadId()
        ids = {i + 1: a for i, a in enumerate(ACTIONS)}

        def register(suspend=False):
            bad = []
            for i, a in ids.items():
                u.UnregisterHotKey(None, i)
                if suspend: continue
                spec = self.cfg["hotkeys"].get(a, "")
                pk = parse_hk(spec)
                if pk and not u.RegisterHotKey(None, i, pk[0] | 0x4000, pk[1]):
                    bad.append(spec)
            if not suspend: self.q.put(("hkfail", bad))
        register()
        msg = ctypes.wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam in ids:
                self.q.put(("hk", ids[msg.wParam]))
            elif msg.message == WM_RELOAD:
                register(suspend=msg.wParam == 1)

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "hk":
                    {"capture": self.capture, "toggle": self.toggle_window,
                     "clear": self.clear, "plane": lambda: self.set_mode("plane")}[val]()
                elif kind == "hkfail":
                    self.hk_bad = val; self.draw_hud(); self.refresh_panel()
                elif kind == "img" and val[0] is self._load_token:
                    self.set_image(val[1], "full", val[2])
                elif kind == "imgerr" and val[0] is self._load_token:
                    self._load_token = None; self.flash(val[1])
                elif kind == "upd":
                    self.on_update_event(val)
                elif kind == "dl":
                    self._dl = val; self.draw_hud(); self.refresh_dl_label()
                elif kind == "dlmap":
                    self.start_thumbs()
                    if val == self.map_name and self.source == "blank": self.load_map()
                elif kind == "dlend":
                    self._dl = None; self.draw_hud(); self.refresh_dl_label(); self.start_thumbs()
                    if val: self.flash(val)
                elif kind == "thumb":
                    self.thumb_src.pop(val, None)
                    for key in [kk for kk in self._card_imgs if kk[0] == val]: del self._card_imgs[key]
                    if self.panel: self.refresh_cards()
        except queue.Empty:
            pass
        self.root.after(50, self.poll)

    # ---------- window ----------
    def apply_top(self):
        self.root.attributes("-topmost", bool(self.cfg.get("topmost", True)))

    def set_topmost(self, v):
        self.cfg["topmost"] = bool(v); self.apply_top(); self.save()

    def set_frameless(self, v):
        self.cfg["frameless"] = bool(v); self.save(); self.apply_frame()

    def set_admin(self, v):
        self.cfg["run_as_admin"] = bool(v); self.save()

    def ensure_visible(self):
        """ตอนเปิดโปรแกรม ถ้าหน้าต่างถูกย่อ (ไม่ใช่ผู้ใช้กดย่อเอง) หรือโหมดไร้ขอบไม่ติด -> คืนหน้าต่างแล้วตั้งใหม่"""
        if self._restore_frameless: return  # ผู้ใช้กดย่อเอง
        iconic = self.root.state() == "iconic"
        if IS_WIN and not iconic:
            try: iconic = bool(ctypes.windll.user32.IsIconic(ctypes.windll.user32.GetParent(self.root.winfo_id())))
            except Exception: pass
        lost = bool(self.cfg.get("frameless", True)) and IS_WIN and not self.root.overrideredirect()
        if iconic or lost:
            self.root.deiconify(); self.apply_frame()

    def apply_frame(self):
        fl = bool(self.cfg.get("frameless", True)) and IS_WIN
        if self.root.state() == "iconic": self.root.deiconify()
        try: self.root.overrideredirect(fl)
        except tk.TclError: pass
        self.root.update_idletasks()
        if fl: set_appwindow(self.root)
        else: self.root.withdraw(); self.root.after(10, self.root.deiconify)
        self.root.after(30, lambda: (self.root.focus_force(), self.draw_hud()))

    def minimize(self):
        if self.cfg.get("frameless") and IS_WIN:  # หน้าต่างไร้ขอบย่อไม่ได้ -> คืนขอบชั่วคราวแล้วย่อ
            self.root.overrideredirect(False); self._restore_frameless = True
        self.root.iconify()

    def on_map(self, e):
        if e.widget is self.root and self._restore_frameless and self.root.state() == "normal":
            self._restore_frameless = False; self.root.after(10, self.apply_frame)

    def toggle_max(self):
        if self._max_geom:
            self.root.geometry(self._max_geom); self._max_geom = None
        elif IS_WIN:
            self._max_geom = self.root.geometry()
            l, t, r, b = work_area(); self.root.geometry(f"{r - l}x{b - t}+{l}+{t}")

    def show(self):
        self.root.deiconify(); self.root.lift(); self.root.focus_force(); self.cv.focus_set()

    def toggle_window(self):
        if self.root.state() != "normal": self.show()
        else: self.root.withdraw()

    def save(self):
        try:
            with open(CFG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def quit(self):
        if self._max_geom: self.cfg["geom"] = self._max_geom
        elif self.root.state() == "normal": self.cfg["geom"] = self.root.geometry()
        if IS_WIN and self.hk_tid:
            ctypes.windll.user32.PostThreadMessageW(self.hk_tid, 0x0012, 0, 0)  # WM_QUIT -> ปล่อยปุ่มลัด
        self.save(); self.root.destroy()


if __name__ == "__main__":
    sys.excepthook = log_error
    ensure_admin()
    root = tk.Tk()
    root.report_callback_exception = log_error  # .exe ไม่มีหน้าต่าง console -> เขียน error ลงไฟล์ log
    pick_fonts(root)
    App(root)
    root.mainloop()
