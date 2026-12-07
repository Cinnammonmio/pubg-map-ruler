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
import hashlib, io, json, math, os, queue, secrets, socket, subprocess, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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

VERSION = "5.1.1"
# อัปเดตอัตโนมัติ: ดึงจาก GitHub Releases ของ repo นี้ (ไฟล์ .exe + .sha256 สำหรับตรวจความถูกต้อง)
UPDATE_REPO = "Cinnammonmio/pubg-map-ruler"
UPDATE_ASSET = "PUBG_Map_Ruler.exe"
# ภาพแมพทางการของ PUBG (github.com/pubg/api-assets) — โหลดในโปรแกรม ไม่แจกไปกับ exe
MAP_URL = "https://media.githubusercontent.com/media/pubg/api-assets/master/Assets/Maps/{}_Main_High_Res.png"
UA = {"User-Agent": "PUBG-Map-Ruler-Updater"}
# สถิติวงจากแมตช์จริง (สร้างโดย tools/collect_zones.py บน GitHub Actions) — release tag แยก ไม่ใช่ตัวโปรแกรม
ZSTATS_URL = f"https://github.com/{UPDATE_REPO}/releases/download/zone-stats/zone_stats.json"


# ---------- ภาษา (ไทย / English) ----------
LANG = "th"
EN = {
    "ไม่ใช้": "None",
    "คลิกซ้าย": "Left click",
    "{0:.2f} กม.": "{0:.2f} km",
    "{0} ม.": "{0} m",
    "กำลังเริ่มโหลดภาพแมพ {0} แมพ…": "Starting map download ({0} maps)…",
    "ทิศ {0:.0f}°": "Heading {0:.0f}°",
    "กำลังโหลดภาพแมพ {0}…": "Loading {0} map image…",
    "เส้นบิน มุ่ง {0}° {1}": "Flight path heading {0}° {1}",
    "วัดหลายจุด ({0})": "Multi-point ({0})",
    "วัด 2 จุด ({0})": "2 points ({0})",
    "วาดเส้นเครื่องบิน ({0})": "Draw flight path ({0})",
    "จับภาพแมพจากจอ ({0})": "Capture map from screen ({0})",
    "พอดีจอ ({0})": "Fit to window ({0})",
    "ย้อน ({0} / {1})": "Undo ({0} / {1})",
    "ล้างจุด ({0})": "Clear points ({0})",
    "ตั้งค่า ({0})": "Settings ({0})",
    "ดูภาพจับจอเต็มๆ": "View the full capture",
    "แสดง/ซ่อนภาพจับจอที่ซ้อนบนแมพ": "Show/hide the capture overlaid on the map",
    "ลากเพื่อย้ายหน้าต่าง · ดับเบิลคลิก = เต็มจอ": "Drag to move the window · double-click = maximize",
    "ย่อหน้าต่าง": "Minimize",
    "ปิดโปรแกรม": "Close",
    "เลือกแมพ": "Choose map",
    "สเกล": "Scale",
    "ปรับสเกล": "Calibrate",
    "ภาพจับจอ (F8)": "Screen capture (F8)",
    "รู้แมพและสเกลอัตโนมัติ": "Auto-detect map and scale",
    "หาเส้นกริดในภาพเพื่อคำนวณสเกล และเทียบกับภาพแมพเพื่อรู้ว่าเป็นแมพไหน (ต้องมีภาพแมพ)": "Finds the grid lines to compute the scale, and compares with the map images to know which map it is (needs map images)",
    "วางภาพจับลงบนแมพเต็ม": "Place capture on full map",
    "เมื่อรู้ตำแหน่งแล้ว จะแสดงบนภาพแมพเต็มที่คมกว่า โดยซ้อนภาพจับจอไว้ (ปุ่ม ← ภาพจับจอ เพื่อดูภาพเดิม)": "Once the position is found, show it on the sharper full map with the capture overlaid (← Capture button shows the original)",
    "จุดโดด": "Drop point",
    "กริด": "Grid",
    "เลือกแมพที่จะปรับ": "Map to edit",
    "ปุ่มลัดทั่วระบบ (ใช้ได้ขณะอยู่ในเกม)": "Global hotkeys (work in-game)",
    "ปุ่มที่ตั้งตรงนี้จะใช้ในเกมไม่ได้ ควรเลือกปุ่มที่เกมไม่ใช้": "Keys set here can't be used in the game — pick keys the game doesn't use",
    "ปุ่มในโปรแกรม (เมื่อหน้าต่างโปรแกรมโฟกัสอยู่)": "In-app keys (when the window is focused)",
    "เมาส์": "Mouse",
    "คลิกซ้ายที่ช่อง แล้วคลิกที่ช่องเดิมอีกครั้งด้วยปุ่มที่ต้องการ (คลิกขวา / คลิกกลาง / Ctrl·Shift·Alt + คลิก)\nคลิกซ้าย = ปักจุด · ลาก = เลื่อน · ล้อเมาส์ = ซูม (ไม่เปลี่ยน)": "Left-click the box, then click the same box again with the button you want (right / middle / Ctrl·Shift·Alt + click)\nLeft click = place point · drag = pan · wheel = zoom (fixed)",
    "หน้าต่าง": "Window",
    "อยู่บนสุดเสมอ": "Always on top",
    "หน้าต่างลอยอยู่เหนือเกม (ใช้กับโหมดจอ Borderless)": "Window floats above the game (use with Borderless display mode)",
    "ซ่อนแถบหัวหน้าต่าง": "Hide title bar",
    "แสดงแต่แมพ · ย้ายหน้าต่างด้วยไอคอนลูกศร 4 ทางมุมขวาบน (ดับเบิลคลิก = เต็มจอ) · ปรับขนาดที่มุมขวาล่าง": "Map only · move the window with the 4-arrow icon top-right (double-click = maximize) · resize from the bottom-right corner",
    "เปิดแบบ admin อัตโนมัติ": "Run as admin automatically",
    "อัปเดต": "Updates",
    "ไฟล์": "Files",
    "ภาพแมพเต็ม {0} {1}×{2} กม.\nสเกลอัตโนมัติ · 1 ช่องใหญ่ = 1 กม.": "Full map {0} {1}×{2} km\nAutomatic scale · 1 big square = 1 km",
    "PUBG Map Ruler v{0}  ({1} จับแมพ · {2} ซ่อน/แสดง){3}": "PUBG Map Ruler v{0}  ({1} capture · {2} hide/show){3}",
    "คลิกกลาง": "Middle click",
    "ต้องติดตั้ง Pillow ก่อน: pip install pillow": "Pillow is required: pip install pillow",
    "ตรวจพบแมพ {0} · ปรับสเกลอัตโนมัติแล้ว": "Detected {0} · scale set automatically",
    "ไม่ได้รันแบบ admin — ปุ่มลัดจะไม่ทำงานตอนอยู่ใน PUBG · ปิดแล้วเปิดใหม่ กด Yes ที่ UAC": "Not running as admin — hotkeys won't work while in PUBG · reopen and click Yes on UAC",
    "ภาพจับจอ {0}×{1} · {2}": "Capture {0}×{1} · {2}",
    " · กด {0} กลับแมพเต็ม": " · press {0} for full map",
    "หลายจุด": "Multi",
    "2 จุด": "2 points",
    "เส้นบิน": "Flight",
    "วางภาพจับลงบนภาพแมพเต็ม {0} ({1})": "Place the capture on the full {0} map ({1})",
    "กลับไปภาพแมพเต็ม {0} ({1})": "Back to the full {0} map ({1})",
    "ปรับสเกล: คลิกจุดที่ {0}/2  ·  2 จุดที่ห่างกัน {1} ม. (เช่นเส้นกริดใหญ่ 2 เส้นที่ติดกัน)  ·  {2} ยกเลิก": "Calibrate: click point {0}/2  ·  2 points {1} m apart (e.g. 2 adjacent big grid lines)  ·  {2} cancel",
    "แมพ": "Map",
    "การโดด": "Jump",
    "ปุ่มลัด": "Hotkeys",
    "ทั่วไป": "General",
    "{0}: โดดเมื่อห่างจุดลง {1} · ดิ่ง {2:g} กม./ชม.\nร่อน {3:g} กม./ชม. · ดิ่งตรงลงเมื่อเหลือ {4} · ร่อนไกลสุด {5}": "{0}: jump when {1} from landing · dive {2:g} km/h\nglide {3:g} km/h · dive straight down at {4} · max glide {5}",
    "กริดเปล่า {0} {1}×{2} กม. · สเกลอัตโนมัติ": "Blank grid {0} {1}×{2} km · automatic scale",
    "ภาพจับจอ {0}×{1} · {2}\n": "Capture {0}×{1} · {2}\n",
    "ปรับสเกล ({0})": "Calibrate ({0})",
    "แสดงกริด 1 กม. / 100 ม.  ({0})": "Show grid 1 km / 100 m  ({0})",
    "จุดโดด  ({0})": "Drop point  ({0})",
    "ค่าการโดด — {0} ({1}×{2} กม.)": "Jump settings — {0} ({1}×{2} km)",
    "ยังไม่มีภาพ": "No image yet",
    "อัปเดตเป็นเวอร์ชัน {0} แล้ว — มีผลเมื่อเปิดโปรแกรมใหม่": "Updated to {0} — takes effect when you reopen the app",
    "โหลดเวอร์ชัน {0} แล้ว — รีสตาร์ทเพื่อใช้": "Downloaded {0} — restart to use it",
    "เปิดตัวใหม่ไม่ได้ ({0}) — ปิดแล้วเปิดโปรแกรมเองได้เลย ตัวใหม่ติดตั้งไว้แล้ว": "Couldn't start the new version ({0}) — just close and reopen the app, it's already installed",
    "จับภาพไม่ได้: {0}": "Couldn't capture the screen: {0}",
    "ปรับสเกลจากเส้นกริดแล้ว (1 กม. = {0:.0f} px) — ถ้าไม่ตรงกด {1}": "Scale set from grid lines (1 km = {0:.0f} px) — if it's off, press {1}",
    "โหลดทุกแมพ (≈ {0} MB)": "Download all maps (≈ {0} MB)",
    "ไว้ทีหลัง": "Later",
    "ตั้งปุ่มลัดไม่ได้ (มีโปรแกรมอื่นใช้อยู่): ": "Couldn't register hotkeys (used by another program): ",
    " · กำลังหาแมพและสเกล…": " · detecting map and scale…",
    "{0} · {1}×{2} กม. · กด {3} ในเกมเพื่อจับแมพ": "{0} · {1}×{2} km · press {3} in game to capture the map",
    "{0} · กริดเปล่า · กด {1} ในเกมเพื่อจับแมพ": "{0} · blank grid · press {1} in game to capture the map",
    "กระโดดตรงนี้ · ไป {0}": "Jump here · {0} to go",
    "ระยะรวม": "Total distance",
    "เส้นบิน: คลิกจุดที่ {0}/2 บนเส้นเครื่องบิน  ·  จุดแรก = ด้านที่เครื่องบินมา": "Flight path: click point {0}/2 on the plane's path  ·  first point = where the plane comes from",
    "⟳  รีสตาร์ทเพื่อใช้เวอร์ชันใหม่ {0}": "⟳  Restart to use new version {0}",
    "■  หยุดโหลดภาพแมพ": "■  Stop map download",
    "จับภาพจากจอ": "Capture screen",
    "ภาพแมพเต็ม": "Full map",
    "เปิดไฟล์…": "Open file…",
    "ปรับค่าการโดด…": "Jump settings…",
    "คืนค่าเริ่มต้นแมพนี้": "Reset this map",
    "คืนค่าทุกแมพ": "Reset all maps",
    "คืนค่าเริ่มต้นทั้งหมด": "Reset all to default",
    "ตรวจหาอัปเดตตอนนี้": "Check for updates now",
    "เปิดโฟลเดอร์ maps": "Open maps folder",
    "ยังไม่ได้ปรับสเกล — กดปรับสเกลแล้วคลิก 2 จุด": "Not calibrated — press Calibrate and click 2 points",
    "จำเป็นเพื่อให้ปุ่มลัดทำงานใน PUBG (เกมรันแบบ admin)\nตอนนี้: ": "Needed for hotkeys to work in PUBG (the game runs as admin)\nNow: ",
    "เฉพาะ {0}": "Only {0}",
    "หยุดโหลดภาพแมพ": "Stop map download",
    "กำลังตรวจ…": "Checking…",
    "เป็นเวอร์ชันล่าสุดแล้ว (v{0})": "You're on the latest version (v{0})",
    "ใช้ปุ่ม {0} ไม่ได้ — ใช้ F1–F12, A–Z, 0–9, Numpad, ลูกศร, Insert, Home ฯลฯ": "Key {0} can't be used — use F1–F12, A–Z, 0–9, Numpad, arrows, Insert, Home, etc.",
    "คลิกขวา": "Right click",
    "เปิดไฟล์ไม่ได้: {0}": "Couldn't open file: {0}",
    "หาเส้นกริดในภาพไม่เจอ — ปรับสเกลเองโดยคลิก 2 จุดที่รู้ระยะ": "No grid lines found in the capture — calibrate by clicking 2 points a known distance apart",
    "ยังไม่มีภาพแมพ": "No map images yet",
    "โหลดภาพแมพทางการของ PUBG (8192×8192) เพื่อดูแมพแบบคมชัด\nและให้โปรแกรมรู้เองว่าภาพที่จับเป็นแมพไหน พร้อมวางลงบนแมพเต็ม\nโหลดครั้งเดียว เก็บไว้ในโฟลเดอร์ maps ข้างโปรแกรม": "Download the official PUBG map images (8192×8192) for a sharp map\nand so the app can tell which map a capture is and place it on the full map\nOne-time download, saved in the maps folder next to the app",
    "เฉพาะ {0} (≈ 100 MB)": "Only {0} (≈ 100 MB)",
    "บันทึกสเกลแล้ว: 1 พิกเซล = {0:.2f} ม. ({1})": "Scale saved: 1 pixel = {0:.2f} m ({1})",
    " · รู้แมพและสเกลอัตโนมัติ": " · map and scale detected automatically",
    "{0} · ซ้อนภาพจับจอไว้แล้ว · กด {1} จับใหม่": "{0} · capture overlaid · press {1} to capture again",
    "ดิ่งตรงลง {0}": "Dive straight down {0}",
    "ช่วงล่าสุด  {0}   ·   {1}° {2}": "Last segment  {0}   ·   {1}° {2}",
    "ไม่มีปุ่มลัด": "no hotkey",
    "⬇  โหลดภาพแมพทางการ ({0} แมพ ≈ {1} MB)": "⬇  Download official map images ({0} maps ≈ {1} MB)",
    "ตั้งค่า": "Settings",
    "ม.": "m",
    "ระยะจริง": "Real distance",
    "ความทึบภาพจับ": "Capture opacity",
    "ความเข้ม": "Opacity",
    "ค่าเริ่มต้นมาจากไกด์ชุมชน (2022) ไม่ใช่ค่าทางการ — ควรลองในโหมดฝึกแล้วปรับให้ตรงกับที่ใช้จริง\nDeston / Rondo ยังไม่มีข้อมูล ใช้ค่าเดียวกับ Erangel\nวิธีคำนวณ: ถ้าจุดลงห่างเส้นบินน้อยกว่าระยะเริ่มโดด จะกระโดดก่อนถึงจุดใกล้สุด ให้ห่างจุดลงเท่าระยะเริ่มโดดพอดี ถ้าไกลกว่า จะกระโดดที่จุดใกล้สุดแล้วร่อน": "Defaults come from a community guide (2022), not official values — try them in training mode and adjust\nDeston / Rondo have no data yet, they use the Erangel values\nHow it works: if the landing spot is closer to the flight path than the jump distance, jump before the closest point so the landing spot is exactly the jump distance away; if it's farther, jump at the closest point and glide",
    "คลิกช่อง แล้วกดปุ่มที่ต้องการ (กด Ctrl / Alt / Shift ค้างไว้ได้)\nBackspace = ไม่ใช้  ·  Esc = ยกเลิก": "Click a box, then press the key you want (you can hold Ctrl / Alt / Shift)\nBackspace = none  ·  Esc = cancel",
    "อัปเดตอัตโนมัติ": "Auto update",
    "ตรวจตอนเปิดโปรแกรม ถ้ามีเวอร์ชันใหม่จะโหลดและตรวจไฟล์ให้ เปิดครั้งหน้าก็เป็นตัวใหม่": "Checks when the app opens; a new version is downloaded and verified, and the next launch uses it",
    "PUBG Map Ruler v{0}  ·  ไม่แตะตัวเกม ใช้แค่ภาพหน้าจอ": "PUBG Map Ruler v{0}  ·  never touches the game, only screen captures",
    "1 พิกเซล = {0:.2f} ม.": "1 pixel = {0:.2f} m",
    "ไม่ใช่ admin — มีผลเมื่อเปิดโปรแกรมครั้งหน้า": "not admin — takes effect next time the app opens",
    "⬇  โหลดภาพแมพที่ยังไม่มี ({0} แมพ ≈ {1} MB)": "⬇  Download missing map images ({0} maps ≈ {1} MB)",
    "ภาพแมพทางการจาก github.com/pubg/api-assets (8192×8192)": "Official map images from github.com/pubg/api-assets (8192×8192)",
    "✓  มีภาพแมพครบทุกแมพแล้ว": "✓  All map images downloaded",
    "หยุดโหลดภาพแมพแล้ว": "Map download stopped",
    "โหลดภาพแมพ {0} ไม่สำเร็จ: {1}": "Downloading {0} failed: {1}",
    "อัปเดตอัตโนมัติใช้ได้กับไฟล์ .exe เท่านั้น": "Auto update only works for the .exe",
    "ไม่พบไฟล์ในรุ่นใหม่": "Files not found in the new release",
    "ไฟล์ที่โหลดมาไม่ตรงกับ sha256 — ยกเลิกการอัปเดต": "Downloaded file doesn't match sha256 — update cancelled",
    "คลิกซ้ายเปล่าใช้ปักจุดอยู่แล้ว — ใช้คลิกขวา / คลิกกลาง หรือกด Ctrl / Shift / Alt ค้างไว้แล้วคลิก": "Plain left click already places points — use right / middle click, or hold Ctrl / Shift / Alt and click",
    "ปุ่ม {0} ซ้ำกับ \"{1}\"{2}": "{0} is already used by \"{1}\"{2}",
    " · สเกลจากเส้นกริด ถ้าไม่ตรงกด {0}": " · scale from grid lines, if it's off press {0}",
    "คลิกบนแมพเพื่อเริ่มวัด": "Click on the map to start measuring",
    "ต้องปรับสเกลก่อน ({0})": "Calibrate first ({0})",
    "{0} ที่จุดที่จะลง = คำนวณจุดกระโดด": "{0} on your landing spot = compute the jump point",
    "วาดเส้นบินก่อน (กด {0}) เพื่อคำนวณจุดกระโดด": "Draw the flight path first (press {0}) to compute the jump point",
    "ห่างเส้นบิน {0}": "{0} from the flight path",
    "กระโดดก่อนถึงจุดใกล้สุด {0}": "Jump {0} before the closest point",
    "= ตอนจุดโดดห่าง {0} ({1})": "= when the landing spot is {0} away ({1})",
    "ดิ่ง {0:g} กม./ชม. (ก้มกล้องลง + W)": "Dive {0:g} km/h (look down + W)",
    "ดิ่งตรงลงเมื่อเหลือ {0}": "Dive straight down at {0} left",
    "ห่างเส้นบิน {0} (เกินระยะโดด {1})": "{0} from the flight path (beyond jump distance {1})",
    "กระโดดที่จุดใกล้เส้นบินที่สุด แล้วร่อนไป": "Jump at the closest point to the flight path, then glide",
    "ร่อน {0:g} กม./ชม. (เงยกล้อง + W)": "Glide {0:g} km/h (look up + W)",
    "จนเหลือ {0} แล้วดิ่งตรงลง": "until {0} left, then dive straight down",
    "วางบนแมพเต็ม": "Place on full map",
    "← แมพเต็ม": "← Full map",
    "← ภาพจับจอ": "← Capture",
    "ภาพจับ": "Capture",
    "คลิกที่นี่…": "Click here…",
    "กดปุ่ม…": "Press a key…",
    " · ยังไม่ได้ปรับสเกล ({0})": " · not calibrated ({0})",
    "ไกลเกิน {0} — อาจร่อนไปไม่ถึง": "Farther than {0} — you may not reach it",
    "ไฟล์ที่ได้ไม่ใช่ภาพ PNG": "Downloaded file is not a PNG image",
    " (ปุ่มในโปรแกรม)": " (in-app key)",
    " (ปุ่มลัดทั่วระบบ)": " (global hotkey)",
    "เปิดไฟล์แมพไม่ได้: {0}": "Couldn't open map file: {0}",
    " · สเกลคำนวณจากแมพอื่น ถ้าไม่ตรงกด {0}": " · scale estimated from another map, if it's off press {0}",
    "  (คำนวณจากแมพอื่น)": "  (estimated from another map)",
    "  (อัตโนมัติ: ตรวจพบแมพ)": "  (auto: map detected)",
    "  (อัตโนมัติ: จากเส้นกริด)": "  (auto: from grid lines)",
    "ตรวจอัปเดตไม่ได้: {0}": "Couldn't check for updates: {0}",
    "กำลังโหลดภาพแมพ {0} ({1}/{2}) · {3}": "Downloading {0} ({1}/{2}) · {3}",
    "ระยะเริ่มโดด": "Jump distance",
    "กระโดดเมื่อจุดที่จะลงอยู่ห่างเท่านี้ (วัดเป็นเส้นตรง) แล้วดิ่งไปหา": "Jump when the landing spot is this far away (straight line), then dive to it",
    "ระยะดิ่งตรงลง": "Straight-down distance",
    "เหลือระยะถึงจุดลงเท่านี้ ให้ก้มกล้องดิ่งตรงลง": "With this much distance left, look straight down and dive",
    "ความเร็วดิ่ง": "Dive speed",
    "กม./ชม.": "km/h",
    "ความเร็วตอนดิ่งเข้าหาจุดลง (ก้มกล้องลง + กด W ค้าง)": "Speed while diving toward the landing spot (look down + hold W)",
    "ความเร็วตอนร่อน": "Glide speed",
    "จุดลงไกลกว่าระยะเริ่มโดด: คุมความเร็วนี้ระหว่างร่อน จนเหลือระยะดิ่งตรงลง (เงยกล้องขึ้น + กด W = ร่อนได้ไกลสุด)": "Landing spot farther than the jump distance: hold this speed while gliding until the straight-down distance (look up + W = longest glide)",
    "ระยะร่อนไกลสุด": "Max glide distance",
    "จุดลงไกลจากเส้นบินเกินนี้ จะเตือนว่าอาจร่อนไปไม่ถึง": "Warn when the landing spot is farther than this from the flight path",
    "โหมดหลายจุด": "Multi-point mode",
    "โหมด 2 จุด": "2-point mode",
    "วาดเส้นบิน": "Draw flight path",
    "เปิด/ปิดกริด": "Toggle grid",
    "พอดีจอ": "Fit to window",
    "ย้อน": "Undo",
    "ยกเลิก / ล้างจุด": "Cancel / clear points",
    "ซูมเข้า": "Zoom in",
    "ซูมออก": "Zoom out",
    "กลับไปภาพแมพเต็ม": "Back to full map",
    "ย้อนจุดล่าสุด": "Undo last point",
    "ปัก/ลบจุดโดด": "Set/remove drop point",
    "จับภาพแมพ": "Capture map",
    "ซ่อน/แสดงโปรแกรม": "Hide/show app",
    "ล้างจุด": "Clear points",
    "เริ่มวาดเส้นเครื่องบิน": "Start drawing flight path",
    "วาดวงโซน": "Draw zone circle",
    "โซน": "Zone",
    "วาดวงโซน 3 จุดบนขอบวง ({0})": "Draw zone: 3 points on the circle edge ({0})",
    "วงโซน: คลิกจุดที่ {0}/3 บนขอบวงขาว  ·  วาดอีกวง (วงฟ้า) เพื่อวัดอัตราย่อจริง": "Zone: click point {0}/3 on the white circle edge  ·  draw another (blue) circle to measure the real shrink ratio",
    "3 จุดเกือบเป็นเส้นตรง — คลิกให้ห่างกันรอบขอบวง": "The 3 points are almost in a line — spread them around the circle edge",
    "วงโซน": "Zone",
    "วงขาว รัศมี {0}": "White circle radius {0}",
    "วงถัดไป ~{0} (ย่อ ×{1:.2f} วัดจาก 2 วง)": "Next circle ~{0} (×{1:.2f}, measured from 2 circles)",
    "วงถัดไป ~{0} (ย่อ ×{1:.2f} ค่าตั้งต้น)": "Next circle ~{0} (×{1:.2f}, default)",
    "วงเขียวทึบ = อยู่ในวงถัดไปแน่นอน": "Solid green = surely inside the next circle",
    "เส้นประเขียว = โอกาสอยู่ในวงถัดไป": "Green dashed rings = chance to be inside the next circle",
    "{0}: โอกาสอยู่ในวงถัดไป {1:.0f}%": "{0}: {1:.0f}% chance to be inside the next circle",
    "จุดล่าสุด": "Last point",
    "ห่างขอบวงขาว {0} (อยู่ในวง)": "{0} inside the white circle edge",
    "อยู่นอกวงขาว {0}": "{0} outside the white circle",
    "วาดวงฟ้า (วงเดิม) เพิ่ม = วัดอัตราย่อจริง": "Also draw the blue (old) circle = measure the real shrink ratio",
    "วงถัดไป ~{0}": "Next ~{0}",
    "ปลอดภัยแน่นอน": "Surely safe",
    "อัตราย่อวงถัดไป": "Next circle shrink ratio",
    "ขนาดวงถัดไป = วงขาว × ค่านี้ (ใช้เมื่อวาดวงเดียว) · ถ้าวาดวงฟ้าเดิมด้วย จะใช้อัตราที่วัดได้แทน\nสมมติว่าศูนย์กลางวงถัดไปสุ่มได้ทุกที่ที่วงยังอยู่ในวงขาวทั้งวง (ยังไม่คิดเรื่องน้ำ)": "Next circle size = white circle × this (when only one circle is drawn) · if you also draw the old blue circle, the measured ratio is used instead\nAssumes the next center can be anywhere that keeps the whole circle inside the white one (water not considered)",
    "Esc = ล้างวงโซน": "Esc = clear zone",
    "วงถัดไป ~{0} (สถิติ {1} แมตช์ · เฟส {2}→{3})": "Next circle ~{0} ({1} matches of stats · phase {2}→{3})",
    "ล่วงหน้า {0} เฟส · วงสุดท้ายที่คาด ~{1}": "{0} phases ahead · predicted last circle ~{1}",
    "สีเขียว = โอกาสอยู่ในวง · ชี้เมาส์ดู %": "Green = chance to be inside · hover to see %",
    "การกระจายตำแหน่งวงจากสถิติจริง": "Circle placement from real match stats",
    "โอกาสอยู่ในวง {0:.0f}%": "In-circle chance {0:.0f}%",
    "วงสุดท้ายครอบที่นี่ {0:.0f}% ของแมตช์": "Final circle covered here in {0:.0f}% of matches",
    "แสดงล่วงหน้า": "Predict ahead",
    "{0} เฟส": "{0} phase(s)",
    "แผนที่โอกาส (heatmap)": "Chance heatmap",
    "ระบายสีตามโอกาสที่แต่ละจุดจะอยู่ในวงที่คาด ชี้เมาส์บนแมพเพื่อดูเปอร์เซ็นต์": "Shade each spot by its chance to be inside the predicted circle; hover on the map to see the %",
    "ความเข้ม heatmap": "Heatmap opacity",
    "ใช้สถิติวงจากแมตช์จริง": "Use real match zone stats",
    "ขนาดวงแต่ละเฟสและทิศที่วงชอบขยับ จากแมตช์จริงย้อนหลัง (PUBG API) โหลดอัตโนมัติเมื่อมีไฟล์ใหม่": "Circle size per phase and how circles tend to move, from past real matches (PUBG API) — downloaded automatically when updated",
    "จุดที่วงสุดท้ายชอบไป (ก่อนโดด)": "Where the final circle tends to be (before drop)",
    "แสดงบนแมพเต็มเมื่อยังไม่ได้วาดวง ใช้วางแผนจุดลง": "Shown on the full map while no circle is drawn — for planning where to land",
    "สถิติวง: ยังไม่มี (ยังไม่ได้เปิดระบบเก็บข้อมูล)": "Zone stats: none yet (data collection not set up)",
    "สถิติวง: {0} แมพ · {1} แมตช์ · ข้อมูลถึง {2}": "Zone stats: {0} maps · {1} matches · data up to {2}",
    "สถิติวง: ยังไม่มีข้อมูลแมพ {0}": "Zone stats: no data for {0} yet",
    "วงสุดท้ายแล้ว (ตามสถิติ)": "This is the last circle (per stats)",
    "วงสุดท้าย — หดเป็นจุด": "Final circle — shrinks to a point",
    "วงสุดท้ายแล้ว — จะหดเป็นจุดในวงนี้ (ตามสถิติ)": "Final circle — it shrinks to a point inside this one (per stats)",
    "สลับทิศเส้นบิน": "Flip flight direction",
    "{0} = สลับทิศเส้นบิน": "{0} = flip flight direction",
    "สลับทิศเส้นบินแล้ว": "Flight direction flipped",
    "มาร์ก {0} จุด": "{0} marker(s)",
    "วงขาว": "white circle",
    "วงฟ้า": "blue circle",
    "วาดให้แล้ว: {0}": "Drawn for you: {0}",
    "วางวงเฟส {0} (รัศมี {1}) — เลื่อนให้ทับวงในเกมแล้วคลิก  ·  กด 1–{2} เปลี่ยนเฟส  ·  {3} ยกเลิก": "Place phase {0} circle (radius {1}) — move it over the in-game circle and click  ·  press 1–{2} to change phase  ·  {3} cancel",
    "เฟส {0} · รัศมี {1}": "Phase {0} · radius {1}",
    "วางวงตามเฟส ({0}) · กด 1–8 เลือกเฟส": "Place a circle by phase ({0}) · press 1–8 to pick the phase",
    "วงขาว เฟส {0} · รัศมี {1}": "White circle phase {0} · radius {1}",
    "เฟส {0}: ~{1} · ขยับไป {2} {3}": "Phase {0}: ~{1} · moves {2} {3}",
    "เฟส {0}: ~{1} · กลางวงเดิม": "Phase {0}: ~{1} · stays centered",
    "วงถัดไป: ~{0} · ขยับไป {1} {2}": "Next circle: ~{0} · moves {1} {2}",
    "วงถัดไป: ~{0} · กลางวงเดิม": "Next circle: ~{0} · stays centered",
    "เฟส {0} (คาด)": "Phase {0} (predicted)",
    "วงถัดไป (คาด)": "Next (predicted)",
    "ขนาดวงและทิศที่วงชอบขยับ จากสถิติ {0} แมตช์": "Circle size and drift from {0} matches of stats",
    "ขนาดวงจากข้อมูลจริง · ตำแหน่งสุ่ม (ยังไม่มีสถิติแมพนี้)": "Real circle sizes · random placement (no stats for this map yet)",
    "วงประ = วงที่คาดว่าจะเป็น (ค่ากลางของตำแหน่งที่เป็นไปได้)": "Dashed = predicted circle (average of the possible positions)",
    "วาดเส้นบิน มาร์ก และวงให้อัตโนมัติ": "Draw flight path, markers and circles automatically",
    "หาเส้นบิน หมุดมาร์กสีทีม และวงขาว/วงฟ้าในภาพที่จับ แล้ววาดเครื่องมือให้ตรงตำแหน่งบนแมพจริง (ถ้าทิศเส้นบินผิด กด R)": "Finds the flight path, team marker pins and the white/blue circles in the capture and draws the tools at the same spots on the real map (press R if the flight direction is wrong)",
    "แสดงโอกาสเป็นสีบนแมพแทนการวาดวงที่คาด ชี้เมาส์ดูเปอร์เซ็นต์": "Shade the chance on the map instead of drawing the predicted circle; hover to see the %",
    "วงเลี่ยงน้ำ": "Circles avoid water",
    "ตำแหน่งที่วงจะทับน้ำเยอะมีโอกาสน้อยลง (ดูน้ำจากสีภาพแมพ) ความแรงปรับตามสถิติจริงเมื่อมีข้อมูลพอ": "Positions where the circle would cover a lot of water get less weight (water is read from the map colors); the strength follows real stats once there is enough data",
    "คิดเรื่องวงเลี่ยงน้ำแล้ว (ความแรง {0:g} จากสถิติ)": "Water avoidance applied (strength {0:g} from stats)",
    "คิดเรื่องวงเลี่ยงน้ำแล้ว (ความแรง {0:g} ค่าตั้งต้น)": "Water avoidance applied (default strength {0:g})",
    "วงถัดไป{0} ~{1} ไปทางไหน:": "Where the next circle{0} (~{1}) goes:",
    " (เฟส {0})": " (phase {0})",
    "ขยับจากกลางวงเดิมราว {0} (ไกลสุด {1})": "Usually moves ~{0} from the current center (max {1})",
    "ทุกทิศโอกาสพอๆ กัน — ทิศที่สูงกว่าเล็กน้อยยังไม่ชัด": "All directions are about equally likely — small differences aren't meaningful yet",
    "ลูกศร = โอกาสแต่ละทิศ · วงประ = ตำแหน่งตัวอย่าง 3 ทิศที่น่าจะเป็นที่สุด": "Arrows = chance per direction · dashed = example spots for the 3 most likely directions",
    "วงถัดไป{0} ~{1}": "Next circle{0} ~{1}",
    "เส้นยิ่งเข้มหนา = วงถัดไปมีโอกาสไปตรงนั้นมาก (ทุกตำแหน่งที่เป็นไปได้)": "Darker, thicker line = more likely spot for the next circle (all possible spots shown)",
    "ระยะ/ทิศที่วงขยับ: สถิติเฟส {0} ({1} ครั้ง) · ขนาดวงจาก {2} แมตช์": "Move distance/direction: phase {0} stats ({1} moves) · sizes from {2} matches",
    "ทุกทิศโอกาสพอๆ กัน": "All directions are about equally likely",
    "วงประ = ตำแหน่งที่วงถัดไปน่าจะไปมากที่สุด · เส้นเข้มหนากว่า = โอกาสสูงกว่า": "Circles = where the next circle most likely goes · darker, thicker = more likely",
    "ชิดขอบวงเดิม": "Near the old edge",
    "เพิ่มโอกาสที่วงถัดไปอยู่ใกล้/ชิดขอบวงเดิม (0% = ตามสถิติจริง ซึ่งวงมักค่อนมาทางกลาง)": "Raise the chance that the next circle sits near/touching the old edge (0% = follow real stats, where circles lean to the middle)",
    "จอที่สอง (iPhone)": "Second screen (iPhone)",
    "เปิดให้ iPhone ดูแมพ": "Show the map on iPhone",
    "iPhone ต่อ Wi-Fi เดียวกับคอม แล้วสแกน QR · ซูมตามที่ทำอยู่ (จุดโดด / วงโซน / 2 จุด) · แตะจอ = ซูมวงโซน": "Connect the iPhone to the same Wi-Fi as the PC and scan the QR · zooms to what you're doing (drop point / zone / 2 points) · tap = zoom to the zone",
    "เปิดไม่ได้: {0}": "Couldn't start: {0}",
    "ครั้งแรก Windows อาจถามเรื่อง Firewall — กดอนุญาต (Private networks)": "The first time, Windows may ask about the firewall — allow it (Private networks)",
    "iPhone ที่ต่ออยู่: {0}": "iPhones connected: {0}",
    "กระโดดตรงนี้ · ไป {0}": "Jump here · {0} to go",
    "กระโดด": "Jump",
    "แตะจอ = ซูมวงโซน": "Tap = zoom to zone",
    "ไม่พบเส้นบิน วงโซน หรือมาร์กในภาพ": "No flight path, zone or markers found in the capture",
    "วาดลงบนแมพของโปรแกรม": "Redraw on the app's map",
    "เมื่อรู้ตำแหน่งแล้ว จะไปที่แมพเต็มของโปรแกรม (คมกว่า) แล้ววาดเส้นบิน วงโซน และมาร์กที่หาเจอให้ใหม่ ไม่ใช้ภาพจากเกม": "Once the position is known, switch to the app's sharp full map and redraw the flight path, zones and markers found — the game image isn't used",
    "ซ้อนภาพจากเกมไว้ด้วย": "Also overlay the game image",
    "ปกติปิดไว้ · เปิดเมื่ออยากเทียบกับภาพจริงในเกม (ปุ่ม \"ภาพจับ\" บนแถบบนก็เปิด/ปิดได้)": "Off by default · turn on to compare with the real game image (the \"Capture\" button on the top bar also toggles it)",
    "กำลังสแกนภาพจากเกม…": "Scanning the game image…",
    "สแกนแล้วหาตำแหน่งบนแมพไม่เจอ — จับใหม่ตอนเปิดแมพในเกมให้เห็นเส้นกริดชัดๆ · ปุ่ม \"← ภาพจับจอ\" = ดูภาพที่จับได้": "Scanned, but couldn't find the position on the map — capture again with the in-game map showing clear grid lines · \"← Capture\" button = view the captured image",
    "สแกนภาพแล้ว · {0}": "Scanned · {0}",
    "เส้นบิน (ทิศไม่แน่ใจ — กด {0} ถ้าผิด)": "flight path (direction unsure — press {0} if wrong)",
}


def T(s):
    """ข้อความตามภาษาที่เลือก (ข้อความไทยเป็นคีย์)"""
    return EN.get(s, s) if LANG == "en" else s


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
KEY_ACTIONS = {"mode_path": ("โหมดหลายจุด", "1"), "mode_two": ("โหมด 2 จุด", "2"), "mode_plane": ("วาดเส้นบิน", "3"), "mode_zone": ("วาดวงโซน", "4"), "plane_flip": ("สลับทิศเส้นบิน", "R"),
               "cal": ("ปรับสเกล", "C"), "grid": ("เปิด/ปิดกริด", "G"), "settings": ("ตั้งค่า", "S"),
               "fit": ("พอดีจอ", "F"), "undo": ("ย้อน", "Ctrl+Z"), "escape": ("ยกเลิก / ล้างจุด", "Esc"),
               "zoom_in": ("ซูมเข้า", "="), "zoom_out": ("ซูมออก", "-"),
               "full_map": ("กลับไปภาพแมพเต็ม", "M")}
# ปุ่มเมาส์ (คลิกซ้ายเปล่า / ลาก / ล้อเมาส์ ใช้ปักจุด เลื่อน ซูม — ไม่ให้เปลี่ยน)
MOUSE_ACTIONS = {"undo_click": ("ย้อนจุดล่าสุด", "MouseR"), "target_click": ("ปัก/ลบจุดโดด", "Ctrl+MouseR")}
MOUSE_BTN = {1: "MouseL", 2: "MouseM", 3: "MouseR"}


def spec_text(s):
    """ข้อความแสดงผลของปุ่ม: 'Ctrl+MouseR' -> 'Ctrl+คลิกขวา'"""
    if not s: return T("ไม่ใช้")
    return s.replace("MouseR", T("คลิกขวา")).replace("MouseM", T("คลิกกลาง")).replace("MouseL", T("คลิกซ้าย"))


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
    return T("{0:.2f} กม.").format(m/1000) if m >= 1000 else T("{0} ม.").format(round(m))


def circumcircle(a, b, c):
    """วงกลมที่ผ่าน 3 จุด -> (cx, cy, r) หรือ None ถ้าเกือบเป็นเส้นตรง"""
    (ax, ay), (bx, by), (cx, cy) = a, b, c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9: return None
    a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    ux = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
    uy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
    return ux, uy, math.hypot(ax - ux, ay - uy)


def circle_overlap(r1, r2, d):
    """พื้นที่ที่วงกลม 2 วงซ้อนกัน"""
    if d >= r1 + r2: return 0.0
    if d <= abs(r1 - r2): return math.pi * min(r1, r2) ** 2
    cl = lambda v: max(-1.0, min(1.0, v))
    a1 = r1 * r1 * math.acos(cl((d * d + r1 * r1 - r2 * r2) / (2 * d * r1)))
    a2 = r2 * r2 * math.acos(cl((d * d + r2 * r2 - r1 * r1) / (2 * d * r2)))
    k = (-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2)
    return a1 + a2 - 0.5 * math.sqrt(max(0.0, k))


def zone_prob(d, a, rn):
    """โอกาสที่จุดห่างศูนย์กลางวงขาว d จะอยู่ในวงถัดไป (รัศมี rn)
    เมื่อศูนย์กลางวงถัดไปสุ่มได้เท่าๆ กันในวงรัศมี a = รัศมีวงขาว - rn (วงถัดไปต้องอยู่ในวงขาวทั้งวง)"""
    if a <= 1e-9: return 1.0 if d <= rn else 0.0
    return min(1.0, circle_overlap(a, rn, d) / (math.pi * a * a))


def zone_contour(q, a, rn):
    """ระยะจากศูนย์กลางวงขาวที่โอกาสเท่ากับ q (โอกาสลดลงเมื่อไกลออกไป)"""
    lo, hi = 0.0, a + rn
    for _ in range(40):
        mid = (lo + hi) / 2
        if zone_prob(mid, a, rn) >= q: lo = mid
        else: hi = mid
    return lo


def _sample_hist(rng, hist, n):
    """สุ่มค่า 0..1 ตาม histogram (สม่ำเสมอภายในแต่ละช่อง)"""
    w = np.asarray(hist, float); w = w / w.sum()
    b = rng.choice(len(w), size=n, p=w)
    return (b + rng.random(n)) / len(w)


def zone_heat(cur, radii, shift=None, toward=None, n=24000, grid=200, seed=7):
    """คาดการณ์วงล่วงหน้าด้วย Monte Carlo -> (P, bbox)
    cur = (cx, cy, R) วงขาว (พิกเซล), radii = รัศมีวงถัดๆ ไป (พิกเซล)
    shift = {"radial": [...], "angle": [...]} จากสถิติ (ระยะเลื่อน / (R - r) และมุมเทียบทิศเข้ากลางแมพ)
            หรือ None = จุดกลางสุ่มสม่ำเสมอในพื้นที่ที่วงใหม่ยังอยู่ในวงเดิมทั้งวง
    P[i, j] = โอกาสที่จุดนั้นอยู่ในวงสุดท้ายของ radii, bbox = (x0, y0, x1, y1) ของกริดในพิกเซลภาพ"""
    rng = np.random.default_rng(seed)
    cx, cy, R = cur[:3]
    xs = np.full(n, float(cx)); ys = np.full(n, float(cy)); Rc = float(R)
    rad = shift.get("radial") if shift else None
    angh = shift.get("angle") if shift else None
    for r in radii:
        a = max(Rc - r, 0.0)
        rho = _sample_hist(rng, rad, n) if rad and sum(rad) > 0 else np.sqrt(rng.random(n))
        if angh and sum(angh) > 0 and toward is not None:
            base = np.arctan2(toward[1] - ys, toward[0] - xs)  # 0 = หันเข้ากลางแมพ
            th = base + (_sample_hist(rng, angh, n) * 2 - 1) * np.pi
        else:
            th = rng.random(n) * 2 * np.pi
        xs = xs + a * rho * np.cos(th); ys = ys + a * rho * np.sin(th); Rc = r
    rf = radii[-1]
    x0, y0, cell = cx - R, cy - R, 2 * R / grid
    H, _, _ = np.histogram2d(ys, xs, bins=grid, range=[[y0, y0 + 2 * R], [x0, x0 + 2 * R]])
    H /= n
    # ความน่าจะเป็นที่จุดอยู่ในวงสุดท้าย = การกระจายจุดกลาง * แผ่นวงกลมรัศมี rf
    kr = rf / cell
    m = int(np.ceil(kr)); yy, xx = np.mgrid[-m:m + 1, -m:m + 1]
    K = ((xx * xx + yy * yy) <= kr * kr).astype(float)
    fs = [int(2 ** np.ceil(np.log2(grid + 2 * m + 1)))] * 2
    out = np.fft.irfft2(np.fft.rfft2(H, fs) * np.fft.rfft2(K, fs), fs)[m:m + grid, m:m + grid]
    return np.clip(out, 0, 1).astype(np.float32), (x0, y0, x0 + 2 * R, y0 + 2 * R)


def heat_image(P, rgb, amax):
    """กริดความน่าจะเป็น -> ภาพ RGBA โปร่งแสง (ยิ่งโอกาสสูงยิ่งทึบ)"""
    a = (np.clip(P, 0, 1) ** 0.8 * amax * 255).astype(np.uint8)
    h, w = P.shape
    im = Image.new("RGBA", (w, h), rgb + (0,))
    im.putalpha(Image.fromarray(a, "L"))
    return im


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


# ---------- วิเคราะห์ภาพจับจอ: เส้นกริด -> สเกล, เทียบภาพแมพ -> แมพไหน + ตำแหน่งบนแมพเต็ม ----------
try:
    import numpy as np
except ImportError:
    np = None
try:
    from PIL import ImageFilter
except ImportError:
    ImageFilter = None

MATCH_PPK = 128  # ภาพแมพขาวดำย่อสำหรับเทียบ: 128 พิกเซลต่อ กม. (Erangel 1024×1024)


WATER_GAMMA = 2.0  # ความแรงที่วงเลี่ยงน้ำ (ค่าตั้งต้น) — สถิติจริง (zone_stats.json "water.gamma") ใช้แทนเมื่อมีข้อมูลพอ


def water_cache_path(name):
    return os.path.join(THUMB_DIR, f"{name}_water.png")


def make_water_mask(im, size=512):
    """ภาพแมพ (PIL RGB) -> mask น้ำ size×size (255 = น้ำ) จากสี: ทะเล/แม่น้ำสีน้ำเงินเข้ม, น้ำตื้นสีฟ้าอมเขียว, ทะเลลึกเกือบดำ
    (tools/water/*.png ใน repo สร้างด้วยฟังก์ชันนี้ ใช้คู่กับ tools/collect_zones.py)"""
    im = im.convert("RGB")
    while im.width >= size * 4: im = im.reduce(2)
    im = im.resize((size, size), Image.LANCZOS)
    hsv = np.asarray(im.convert("HSV")).astype(np.float32)
    h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1], hsv[..., 2]
    w = (((h >= 165) & (h <= 235) & (s >= 80) & (v >= 15))
         | ((h >= 150) & (h <= 200) & (s >= 45) & (v >= 90))
         | ((v <= 22) & (h >= 150) & (h <= 240) & (s >= 60)))
    return Image.fromarray((w * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(7))


_DISK = None


def land_fraction(water_at, xs, ys, r):
    """สัดส่วนพื้นดินของวงกลมรัศมี r ที่จุดกลาง (xs, ys) — ตัวอย่าง 32 จุดในวงแบบดอกทานตะวัน"""
    global _DISK
    if _DISK is None:
        i = np.arange(32) + 0.5; ang = i * math.pi * (3 - math.sqrt(5))
        _DISK = (np.sqrt(i / 32) * np.cos(ang), np.sqrt(i / 32) * np.sin(ang))
    wx = xs[:, None] + r * _DISK[0][None, :]; wy = ys[:, None] + r * _DISK[1][None, :]
    return 1.0 - water_at(wx, wy).mean(axis=1)


def match_cache_path(name):
    return os.path.join(THUMB_DIR, f"{name}_g{MATCH_PPK}.png")


def make_match_image(im, km):
    """ภาพแมพขาวดำ 128 px/กม. จากภาพแมพเต็ม (PIL RGB)"""
    g = im.convert("L")
    side = km * MATCH_PPK
    while g.width >= side * 2: g = g.reduce(2)
    return g.resize((side, side), Image.LANCZOS)


def map_mask(gray):
    """พื้นที่ที่เป็นภาพแมพ (มีลายพื้นผิว) ภายในหน้าต่างแมพของเกม — ตัดแถบ UI สีเรียบ/ดำออก"""
    im = Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8))
    small = im.reduce(4) if min(im.size) > 400 else im
    a = np.asarray(small, np.float32)
    hp = np.abs(a - np.asarray(small.filter(ImageFilter.BoxBlur(2)), np.float32))
    e = np.asarray(Image.fromarray(np.clip(hp * 8, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(4)), np.float32)
    m = (e > 10) & (a > 18)
    # หน้าต่างแมพ = ช่วงคอลัมน์/แถวต่อเนื่องที่ยาวที่สุดที่เป็นภาพแมพ (ตัดแถบคำอธิบายข้างๆ ออก)
    for axis in (0, 1):
        good = list(m.mean(axis=axis) > 0.35) + [False]
        best, cur, s0, bs = 0, 0, 0, (0, len(good) - 1)
        for i, gd in enumerate(good):
            if gd:
                if cur == 0: s0 = i
                cur += 1
            else:
                if cur > best: best, bs = cur, (s0, i)
                cur = 0
        if best > 0:
            sl = np.zeros(len(good) - 1, bool); sl[bs[0]:bs[1]] = True
            m &= sl[None, :] if axis == 0 else sl[:, None]
    mm = Image.fromarray((m * 255).astype(np.uint8)).resize(im.size, Image.NEAREST)
    return np.asarray(mm) > 127


def _find_period(prof, pmin, pmax, edges):
    """คาบของเส้นกริดจากโปรไฟล์ 1 มิติ -> (คาบ, เฟส, ความชัด, จำนวนเส้น) หรือ None
    edges = ขอบหน้าต่างแมพ (ยอดที่ชิดขอบไม่นับ เพราะเป็นขอบภาพ ไม่ใช่เส้นกริด)"""
    n = len(prof)
    best = None
    for sign in (1, -1):  # เส้นกริดสว่าง (หรือมืด) กว่าพื้น
        p = np.maximum(sign * prof, 0)
        p = np.maximum(p - np.median(p), 0)
        peaks = [i for i in range(3, n - 3) if p[i] > 0 and p[i] == p[i - 3:i + 4].max()
                 and all(abs(i - e) > 5 for e in edges)]
        if len(peaks) < 2: continue
        vals = sorted((p[i] for i in peaks), reverse=True)
        thr = max(np.percentile(p, 75) * 4, 0.22 * vals[0], 1e-3)
        peaks = [i for i in peaks if p[i] >= thr]
        if len(peaks) < 2: continue
        tr = np.zeros(n, np.float32)
        tr[peaks] = p[peaks]
        tr = np.convolve(tr, [0.25, 0.6, 1, 0.6, 0.25], "same")
        f = np.fft.rfft(tr, 2 * n)
        ac = np.fft.irfft(f * np.conj(f))[:n]
        ac /= ac[0] + 1e-9
        lo, hi = int(pmin), min(int(pmax), n - 1)
        if hi <= lo + 2: continue
        seg = ac[lo:hi]
        pk = [i for i in range(1, len(seg) - 1) if seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1] and seg[i] > 0.05]
        if not pk: continue
        top = max(seg[i] for i in pk)
        P = lo + next(i for i in pk if seg[i] >= 0.55 * top)
        # เส้นแต่ละเส้นที่ตรงกับคาบนี้ (ตำแหน่งละเอียดกว่าพิกเซล)
        pos = []
        for i in peaks:
            y0, y1, y2 = p[i - 1], p[i], p[i + 1]; d = y0 - 2 * y1 + y2
            pos.append(i + (0.5 * (y0 - y2) / d if d != 0 else 0.0))
        pos = np.array(pos)
        ref = pos[int(np.argmax([p[i] for i in peaks]))]
        k = np.round((pos - ref) / P)
        ok = np.abs(pos - ref - k * P) < max(2.0, 0.06 * P)
        if ok.sum() < 2: continue
        ks, xs = k[ok], pos[ok]
        if len(np.unique(ks)) < 2: continue
        for _ in range(2):  # ตัดเส้นที่เพี้ยนแล้วคำนวณใหม่
            A = np.vstack([ks, np.ones(len(ks))]).T
            (P2, phi2), *_ = np.linalg.lstsq(A, xs, rcond=None)
            resid = np.abs(A @ np.array([P2, phi2]) - xs)
            if len(xs) < 4: break
            keep = resid <= max(0.35, 2 * np.median(resid))
            if keep.all() or keep.sum() < 4: break
            ks, xs = ks[keep], xs[keep]
        if P2 < pmin * 0.9 or np.median(resid) > max(1.0, P2 * 0.03): continue
        nl = len(np.unique(ks))
        noise = np.percentile(p, 75) + 1e-6
        amps = p[np.clip(np.round(xs).astype(int), 0, n - 1)]
        strong = nl >= 5 and float(amps.max()) > 1.8 * float(np.median(amps))  # มีเส้นใหญ่ทุก 10 เส้น = เส้นถี่คือ 100 ม.
        cand = (float(P2), float(phi2 % P2), float(np.median(amps) / noise) * nl ** 0.5, nl, strong)
        if best is None or cand[2] > best[2]: best = cand
    return best


def detect_grid(gray, valid):
    """เส้นกริดในภาพจับจอ -> dict(period, phx, phy) หรือ None
    period = ระยะห่างเส้นกริดที่ถี่สุดที่เห็น (พิกเซล) อาจเป็น 1 กม. หรือ 100 ม."""
    H, W = gray.shape
    rx = np.zeros_like(gray); ry = np.zeros_like(gray)
    rx[:, 2:-2] = 2 * gray[:, 2:-2] - gray[:, :-4] - gray[:, 4:]  # เส้นบาง 1-3 px ตอบสนองแรง
    ry[2:-2, :] = 2 * gray[2:-2, :] - gray[:-4, :] - gray[4:, :]
    cols = np.where(valid.any(axis=0))[0]; rows = np.where(valid.any(axis=1))[0]
    if len(cols) < 40 or len(rows) < 40: return None
    wc = valid.sum(axis=0).astype(np.float32); wr = valid.sum(axis=1).astype(np.float32)
    px = _find_period((rx * valid).sum(axis=0) / np.maximum(wc, 1), 20, W / 2 + 1, (cols[0], cols[-1]))
    py = _find_period((ry * valid).sum(axis=1) / np.maximum(wr, 1), 20, H / 2 + 1, (rows[0], rows[-1]))
    agree = px and py and abs(px[0] - py[0]) / max(px[0], py[0]) < 0.04
    if px and py and not agree:
        r = max(px[0], py[0]) / min(px[0], py[0])
        if abs(r - round(r)) < 0.04 * round(r) and min(px[3], py[3]) >= 3:  # แกนหนึ่งเห็นแต่เส้นใหญ่
            agree = True
        else:  # ไม่ตรงกัน: เชื่อแกนที่ชัดกว่า ถ้าเห็นอย่างน้อย 3 เส้น
            v = px if px[2] >= py[2] else py
            if v[3] < 3: return None
            px, py = (v, None) if v is px else (None, v)
    if not agree:
        v = px or py
        if not v or v[3] < 3: return None
    vs = [v for v in (px, py) if v]
    P = min(v[0] for v in vs)
    same = [v[0] for v in vs if abs(v[0] - P) / P < 0.04]
    P = float(np.mean(same))
    ph = lambda v: (v[1] % P) if v and abs(v[0] - P) / P < 0.04 else None
    strong = any(v[4] for v in vs if abs(v[0] - P) / P < 0.04)
    return {"period": P, "phx": ph(px), "phy": ph(py), "fine": bool(strong or P < 60)}


def _highpass(a, r):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return a.astype(np.float32) - np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32)


def _ncc(I, T, M, min_overlap):
    """normalized cross-correlation ด้วย FFT -> (คะแนน, dy, dx) ตำแหน่งมุมซ้ายบนของ T บน I"""
    hi, wi = I.shape; ht, wt = T.shape
    fs = [int(2 ** np.ceil(np.log2(s))) for s in (hi + ht, wi + wt)]
    TM = T * M
    FT = np.conj(np.fft.rfft2(TM, fs)); FM = np.conj(np.fft.rfft2(M, fs))
    num = np.fft.irfft2(np.fft.rfft2(I, fs) * FT, fs)
    e2 = np.fft.irfft2(np.fft.rfft2(I * I, fs) * FM, fs)
    ov = np.fft.irfft2(np.fft.rfft2(np.ones_like(I), fs) * FM, fs)
    sc = num / (np.sqrt(np.maximum(e2, 1e-6)) * (np.sqrt((TM * TM).sum()) + 1e-6))
    sc[ov < min_overlap] = 0
    j = np.unravel_index(np.argmax(sc), sc.shape)
    dy = j[0] if j[0] < hi else j[0] - fs[0]
    dx = j[1] if j[1] < wi else j[1] - fs[1]
    return float(sc[j]), int(dy), int(dx)


class _Matcher:
    def __init__(self, cap, vm, load_match):
        self.capL = cap.convert("L"); self.W, self.H = cap.size
        self.vmi = Image.fromarray((vm * 255).astype(np.uint8)); self.load = load_match
        self.cache = {}

    def run(self, pkm, maps, step):
        """เทียบที่สเกล pkm (พิกเซลจับจอต่อ กม.) กับแมพที่ให้มา"""
        R = float(np.clip(260 * pkm / self.W, 20, MATCH_PPK))
        c = R / pkm
        tw, th = max(8, int(round(self.W * c))), max(8, int(round(self.H * c)))
        T = _highpass(np.asarray(self.capL.resize((tw, th), Image.BOX), np.float32), 1.5)
        M = (np.asarray(self.vmi.resize((tw, th), Image.BOX), np.float32) > 200).astype(np.float32)
        if M.sum() < 150: return []
        T = (T - (T * M).sum() / M.sum()) * M
        out = []
        for name, km in maps:
            side = max(8, int(round(km * R)))
            key = (name, side)
            if key not in self.cache:
                g = self.load(name)
                if g is None: continue
                self.cache[key] = _highpass(np.asarray(g.resize((side, side), Image.BOX if side < g.width else Image.BILINEAR),
                                                       np.float32), 1.5)
            score, dy, dx = _ncc(self.cache[key], T, M, 0.35 * M.sum())
            out.append({"map": name, "km": km, "score": score, "pkm": pkm, "step": step, "R": R, "dx": dx, "dy": dy})
        return out


def analyze_capture(cap, maps, load_match, extra_pkm=()):
    """cap: PIL RGB ภาพจับจอ, maps: [(ชื่อ, กม.)] ที่มีภาพ, load_match(ชื่อ) -> PIL L 128 px/กม.
    คืน dict: grid = สเกลจากเส้นกริด, match = แมพ + mpp + ตำแหน่ง (ox, oy เมตรของพิกเซล 0,0) หรือ None"""
    if np is None or ImageFilter is None: return {"grid": None, "match": None, "err": "numpy"}
    gray = np.asarray(cap.convert("L"), np.float32)
    H, W = gray.shape
    valid = map_mask(gray)
    out = {"grid": None, "match": None, "view": None}
    if valid.mean() < 0.08: return out  # แทบไม่มีส่วนที่เป็นภาพแมพ (เช่นจับหน้าเดสก์ท็อป)
    grid = out["grid"] = detect_grid(gray, valid)
    cols = np.where(valid.any(axis=0))[0]; rows = np.where(valid.any(axis=1))[0]
    if len(cols) and len(rows): out["view"] = (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1)
    if not maps: return out
    vm = valid.copy()
    if grid:  # ตัดเส้นกริดออกจากการเทียบ (ภาพแมพทางการไม่มีเส้นกริด)
        P = grid["period"]
        for ph, axis in ((grid["phx"], 1), (grid["phy"], 0)):
            if ph is None: continue
            for cpos in np.arange(ph, W if axis == 1 else H, P):
                a, b = int(max(0, cpos - 2)), int(cpos + 3)
                if axis == 1: vm[:, a:b] = False
                else: vm[a:b, :] = False
    mt = _Matcher(cap, vm, load_match)
    results = []
    if grid:
        P = grid["period"]
        hyps = [(P, 1000.0)] if P >= 20 else []
        if 8 <= P and P * 10 <= 15000: hyps.append((P * 10, 100.0))
        if grid.get("fine"): hyps.reverse()  # เส้นถี่ = 100 ม. น่าจะใช่กว่า ลองก่อน
        for j, (pkm, step) in enumerate(hyps):
            results += mt.run(pkm, maps, step)
            rs = sorted(results, key=lambda r_: -r_["score"])
            if j == 0 and rs and rs[0]["score"] >= 0.35 and rs[0]["score"] >= 1.6 * max(
                    [r_["score"] for r_ in rs if r_["map"] != rs[0]["map"]] + [1e-6]):
                break  # สมมติฐานแรกเข้าชัดแล้ว ไม่ต้องลองอีกแบบ (เร็วขึ้น)
    else:
        # ไม่เห็นเส้นกริด (เช่นแมพเล็กตอนซูมออกสุด): ลองสเกลที่แมพพอดีหน้าต่าง + สเกลที่เคยปรับไว้
        vh = (rows[-1] - rows[0] + 1) if len(rows) else H
        for name, km in maps:
            cands = set(round(H * f / km, 1) for f in (0.84, 0.88, 0.92, 0.96, 1.0))
            cands |= set(round(vh * f / km, 1) for f in (0.98, 1.02))
            for pk in cands: results += mt.run(pk, [(name, km)], 0.0)
        for pk in extra_pkm: results += mt.run(pk, maps, 0.0)
        if results:  # ปรับสเกลละเอียดรอบค่าที่ดีที่สุด
            b = max(results, key=lambda r: r["score"])
            for f in (0.97, 0.98, 0.99, 1.01, 1.02, 1.03):
                results += mt.run(b["pkm"] * f, [(b["map"], b["km"])], 0.0)
    if not results: return out
    results.sort(key=lambda r: -r["score"])
    best = results[0]
    second = next((r["score"] for r in results if r["map"] != best["map"]), 0.0)
    out["scores"] = [(r["map"], round(r["score"], 3), round(r["pkm"], 1)) for r in results[:5]]
    if best["score"] < 0.2 or best["score"] < second * 1.25:
        return out
    mpp = 1000.0 / best["pkm"]
    ox = best["dx"] / best["R"] * 1000.0; oy = best["dy"] / best["R"] * 1000.0
    step = best["step"]
    if grid and step:
        for key, ph in (("x", grid["phx"]), ("y", grid["phy"])):
            if ph is None: continue
            line_m = (ox if key == "x" else oy) + ph * mpp  # เส้นกริดต้องอยู่ที่ระยะเป็นจำนวนเท่าของ step พอดี
            corr = round(line_m / step) * step - line_m
            if abs(corr) < 0.4 * step:
                if key == "x": ox += corr
                else: oy += corr
    out["match"] = {"map": best["map"], "mpp": mpp, "ox": ox, "oy": oy, "score": best["score"], "second": second,
                    "grid": bool(grid and step)}
    return out


# ---------- หาเครื่องมือในภาพจับจอ: เส้นบิน, มาร์ก, วงขาว/วงฟ้า ----------
# รัศมีวงแต่ละเฟสของแมพ 8x8 (ม.) จากสถิติแมตช์จริง (PUBG API, พ.ย. 2026) — ใช้เมื่อยังไม่มี zone_stats.json
PHASE_R_8KM = [1920.6, 1056.3, 633.8, 380.3, 247.2, 160.7, 104.4, 67.9]
# หน่วยในเกม (telemetry) ใหญ่กว่าช่องกริดบนแมพ 2%: แมพ 8x8 กว้าง 8,160 ม. แต่มี 8 ช่อง -> 1 ช่อง = 1,020 ม.
# โปรแกรมวัดระยะตามช่องกริด (1 ช่อง = 1 กม.) จึงต้องหารรัศมีวงจาก API ด้วยค่านี้ (ยืนยันจากภาพเกมจริง: วงเฟส 1 = 338 px ไม่ใช่ 345)
WORLD_SCALE = 1.02
MARK_COLORS = {"yellow": (40, 66), "orange": (16, 38), "green": (85, 160), "blue": (195, 235)}  # สีทีม (องศา hue)
MARK_RGB = {"yellow": "#ffd23f", "orange": "#ff8c2b", "green": "#4cd964", "blue": "#3d9bff"}


def _blur(a, r):
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32)


def _pool(a, k, fn):
    h, w = (a.shape[0] // k) * k, (a.shape[1] // k) * k
    return fn(a[:h, :w].reshape(h // k, k, w // k, k), axis=(1, 3))


def _components(mask, max_pixels=60000):
    """กลุ่มพิกเซลที่ติดกัน (4 ทิศ) -> [(ys, xs), ...]"""
    ys, xs = np.nonzero(mask)
    n = len(ys)
    if n == 0 or n > max_pixels: return []
    W = mask.shape[1]
    lin = (ys.astype(np.int64) * W + xs).tolist()
    pos = {v: i for i, v in enumerate(lin)}
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i, v in enumerate(lin):
        for nb, ok in ((v + 1, xs[i] + 1 < W), (v + W, True)):
            j = pos.get(nb) if ok else None
            if j is not None:
                a, b = find(i), find(j)
                if a != b: parent[a] = b
    groups = {}
    for i in range(n): groups.setdefault(find(i), []).append(i)
    return [(ys[np.array(g)], xs[np.array(g)]) for g in groups.values()]


def _find_line(white, view):
    """เส้นตรงยาวสีขาวที่ไม่ใช่แนวตั้ง/แนวนอน (เส้นกริด) -> ((x1, y1), (x2, y2)) หรือ None"""
    ys0, xs0 = np.nonzero(white)
    if len(ys0) < 80: return None
    ys, xs = ys0, xs0
    if len(ys) > 40000:
        sel = np.random.default_rng(0).choice(len(ys), 40000, replace=False); ys, xs = ys[sel], xs[sel]
    h, w = white.shape; diag = int(math.hypot(h, w)) + 2; nb = 2 * diag + 1
    deg = np.arange(0, 180, 0.5)
    deg = deg[(np.minimum(deg, 180 - deg) > 0.6) & (np.abs(deg - 90) > 0.6)]  # เส้นบินเกือบแนวตั้งก็มี (ภาพเกมจริง ~2°)
    th_all = np.deg2rad(deg)
    xf, yf = xs.astype(np.float32), ys.astype(np.float32)
    best = (0, 0.0, 0)
    for c0 in range(0, len(th_all), 48):
        th = th_all[c0:c0 + 48]
        rho = np.rint(xf[:, None] * np.cos(th)[None] + yf[:, None] * np.sin(th)[None]).astype(np.int64) + diag
        acc = np.bincount((np.arange(len(th))[None, :] * nb + rho).ravel(), minlength=len(th) * nb).reshape(len(th), nb)
        acc = acc + np.roll(acc, 1, axis=1) + np.roll(acc, -1, axis=1)
        i = np.unravel_index(np.argmax(acc), acc.shape)
        if acc[i] > best[0]: best = (int(acc[i]), float(th[i[0]]), int(i[1]) - diag)
    _, t, rho = best
    ct, st = math.cos(t), math.sin(t)
    on = np.abs(xs0 * ct + ys0 * st - rho) <= 2.0
    if on.sum() < 50: return None
    tt = np.sort(-xs0[on] * st + ys0[on] * ct)
    breaks = np.where(np.diff(tt) > max(12.0, 0.025 * diag))[0]
    starts, ends = np.r_[0, breaks + 1], np.r_[breaks, len(tt) - 1]
    lens = tt[ends] - tt[starts]; j = int(np.argmax(lens)); L = float(lens[j])
    count = int(ends[j] - starts[j] + 1)
    # เส้นบินพาดผ่านทั้งแมพ: ต้องยาวเกินครึ่งหน้าต่างแมพ (กันถนนตรงยาวๆ)
    if L < 0.55 * min(view[2] - view[0], view[3] - view[1]) or count < 0.6 * L: return None
    p = lambda s: (rho * ct - s * st, rho * st + s * ct)
    return p(tt[starts[j]]), p(tt[ends[j]])


def _ring_check(mask, valid, cx, cy, r):
    """ตรวจว่ามีเส้นจริงรอบวง (ไม่ใช่แค่ตัวหนังสือกองอยู่ด้านเดียว): ต้องเจอเส้นเกือบทุกช่วงมุมที่มองเห็น"""
    H, W = mask.shape; sec_vis = [0] * 12; sec_hit = [0] * 12
    for i, a in enumerate(np.linspace(0, 2 * math.pi, 144, endpoint=False)):
        x, y = int(round(cx + r * math.cos(a))), int(round(cy + r * math.sin(a)))
        if not (1 <= x < W - 1 and 1 <= y < H - 1) or not valid[y, x]: continue
        s = i * 12 // 144; sec_vis[s] += 1
        if mask[y - 1:y + 2, x - 1:x + 2].any(): sec_hit[s] += 1
    vis = [j for j in range(12) if sec_vis[j] >= 4]
    if len(vis) < 3: return False
    good = sum(1 for j in vis if sec_hit[j] >= 0.6 * sec_vis[j])
    if not (good >= 0.75 * len(vis) and sum(sec_hit) >= 0.65 * sum(sec_vis)): return False
    inner = n_in = 0  # ข้างในวงต้องโล่ง (ตัวหนังสือ/ไอคอนทึบ จะโดนตัดทิ้ง)
    for f in (0.35, 0.65):
        for a in np.linspace(0, 2 * math.pi, 48, endpoint=False):
            x, y = int(round(cx + f * r * math.cos(a))), int(round(cy + f * r * math.sin(a)))
            if 1 <= x < W - 1 and 1 <= y < H - 1 and valid[y, x]:
                n_in += 1; inner += bool(mask[y - 1:y + 2, x - 1:x + 2].any())
    return n_in == 0 or inner / n_in < 0.3


def _center_runs(m, hw, minw, k):
    """แถบตามแนวเส้น (แถว = ระยะตามเส้น, คอลัมน์ = ระยะตั้งฉาก) -> ช่วงแถวติดกันที่มีก้อนพิกเซลต่อเนื่องคร่อมกลางเส้น
    กว้าง >= minw -> [(แถวแรก, แถวสุดท้าย+1, ความกว้างแต่ละแถว)]"""
    n = m.shape[0]; w = np.zeros(n, np.float32); cen = np.zeros(n, np.float32)
    for cc in range(hw - 2, hw + 3):  # เส้นที่หาได้อาจเยื้องจากกลางสัญลักษณ์ 1–2 px
        on = m[:, cc]
        left = np.cumprod(m[:, cc::-1], axis=1).sum(1); right = np.cumprod(m[:, cc:], axis=1).sum(1)
        ww = np.where(on, left + right - 1, 0).astype(np.float32)
        better = ww > w
        w[better] = ww[better]; cen[better] = (cc + (right - left) / 2.0 - hw)[better]
    good = (w >= minw) & (np.abs(cen) <= 3 * k) & (w < m.shape[1])  # กว้างเต็มแถบ = พื้นสว่างทั้งแถบ ไม่ใช่สัญลักษณ์
    runs, i = [], 0
    while i < n:
        if not good[i]: i += 1; continue
        j = i
        while j + 1 < n and good[j + 1]: j += 1
        runs.append((i, j + 1, w[i:j + 1]))
        i = j + 1
    return runs


def _flight_dir_votes(g, sat, valid, a, b, k):
    """หลักฐานทิศเส้นบินจากสัญลักษณ์บนเส้น -> ({+1: คะแนน a->b, -1: คะแนน b->a}, รายละเอียด)
    - หัวลูกศร (ปลายทาง): สามเหลี่ยมขาวทึบ ฐานกว้าง ~19 px ยาว ~18 px ที่ 1440p — ดูจากความกว้างที่แคบลงเรื่อยๆ ไปทางปลายแหลม
    - จุดเริ่ม (ต้นทาง): วงกลมทึบสีเทา ~14 px มีเส้นบินต่อออกไปด้านเดียว"""
    (ax, ay), (bx, by) = a, b
    L = math.hypot(bx - ax, by - ay)
    votes, info = {1: 0.0, -1: 0.0}, []
    if L < 1: return votes, info
    ux, uy = (bx - ax) / L, (by - ay) / L; nx, ny = -uy, ux
    H, W = g.shape
    hw = int(round(16 * k))
    ts = np.arange(-0.15 * L, 1.15 * L, 1.0); ss = np.arange(-hw, hw + 1)
    X = ax + ts[:, None] * ux + ss[None] * nx; Y = ay + ts[:, None] * uy + ss[None] * ny
    xi, yi = np.rint(X).astype(int), np.rint(Y).astype(int)
    ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
    xi, yi = xi.clip(0, W - 1), yi.clip(0, H - 1)
    G, SA, V = g[yi, xi], sat[yi, xi], valid[yi, xi] & ok
    # หัวลูกศร
    for i0, i1, w in _center_runs((G > 200) & (SA < 50) & V, hw, 5 * k, k):
        n = i1 - i0
        if not (7 * k <= n <= 34 * k) or not (10 * k <= w.max() <= 30 * k): continue
        tt = np.arange(n, dtype=np.float32)
        if w.std() < 1e-3: continue
        r = float(np.corrcoef(tt, w)[0, 1]); slope = float(np.polyfit(tt, w, 1)[0])
        head, tail = float(w[:2].mean()), float(w[-2:].mean())
        if abs(r) < 0.85 or not (0.45 <= abs(slope) <= 2.4) or max(head, tail) < 2.0 * min(head, tail): continue
        d = 1 if slope < 0 else -1  # แคบลงตามแนว a->b = ปลายแหลมอยู่ทาง b = บินไปทาง b
        votes[d] += abs(r); info.append(("arrow", round(float(ts[i0]), 1), d, round(abs(r), 2)))
    # จุดเริ่มสีเทา
    grey = (SA < 30) & (G > 95) & (G < 215) & V
    for i0, i1, w in _center_runs(grey, hw, 9 * k, k):
        n = i1 - i0; wm = float(w.max())
        if not (7 * k <= n <= 19 * k) or not (10 * k <= wm <= 20 * k): continue
        pk = int(np.argmax(w))
        if not (0.15 * n <= pk <= 0.85 * n) or max(w[0], w[-1]) > 0.9 * wm: continue  # กลม: กว้างสุดตรงกลาง
        if abs(float(w[:n // 2].mean()) - float(w[n - n // 2:].mean())) > 0.25 * wm: continue
        c = grey[:, hw - int(2 * k):hw + int(2 * k) + 1].any(axis=1)  # มีเส้นบินต่อออกไปฝั่งไหน
        gap, span = int(3 * k), int(24 * k)
        fwd = c[i1 + gap:i1 + gap + span]; back = c[max(0, i0 - gap - span):max(0, i0 - gap)]
        f_on = float(fwd.mean()) if len(fwd) else 0.0; b_on = float(back.mean()) if len(back) else 0.0
        td = float(ts[(i0 + i1) // 2])
        if f_on >= 0.6 and b_on <= 0.25: d, sc = 1, 0.8
        elif b_on >= 0.6 and f_on <= 0.25: d, sc = -1, 0.8
        elif td < 0.15 * L: d, sc = 1, 0.4  # ไม่เห็นเส้นต่อชัดๆ: ดูว่าอยู่ปลายไหน
        elif td > 0.85 * L: d, sc = -1, 0.4
        else: continue
        votes[d] += sc; info.append(("dot", round(td, 1), d, sc))
    return votes, info


def _arrow_dir(g, sat, valid, a, b, k):
    """ทิศเส้นบิน: +1 = บินจาก a ไป b, -1 = จาก b ไป a, 0 = ไม่แน่ใจ (หลักฐานน้อยหรือขัดกัน)"""
    v, _ = _flight_dir_votes(g, sat, valid, a, b, k)
    hi, lo = max(v.values()), min(v.values())
    if hi < 0.5 or lo > 0.5 * hi: return 0
    return 1 if v[1] > v[-1] else -1


def _refine_circle(mask, valid, cx, cy, r, span=5):
    """ปรับจุดกลาง/รัศมีที่ความละเอียดเต็ม (การค้นหาย่อภาพทำให้คลาด 2–3 px ซึ่งพอให้เส้นวงบางๆ หลุด)"""
    H, W = mask.shape
    ang = np.linspace(0, 2 * math.pi, 240, endpoint=False); ca, sa = np.cos(ang), np.sin(ang)
    best = (-1.0, cx, cy, r)
    for dr in range(-span, span + 1):
        rr = r + dr
        for dy in range(-span, span + 1):
            ys = np.rint(cy + dy + rr * sa).astype(int)
            for dx in range(-span, span + 1):
                xs = np.rint(cx + dx + rr * ca).astype(int)
                ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
                if ok.sum() < 30: continue
                okv = ok.copy(); okv[ok] = valid[ys[ok], xs[ok]]
                if okv.sum() < 30: continue
                f = mask[ys[okv], xs[okv]].mean()
                if f > best[0]: best = (f, cx + dx, cy + dy, rr)
    return best[1], best[2], best[3]


def _find_circle(mask, valid, radii, min_score=0.3, tol=0.8, top=None, cbox=None):
    """วงกลมที่ขอบตรงกับพิกเซลใน mask มากที่สุด ลองตามรัศมีที่ให้ -> (cx, cy, r, label, score) หรือ None
    top = n: คืนผู้สมัคร n อันดับแรกโดยไม่ตรวจรอบวง (ใช้ตอนกวาดหยาบ)
    cbox = (x0, y0, x1, y1): จุดกลางวงต้องอยู่ในกรอบนี้ (วงโซนมีจุดกลางอยู่ในแมพเสมอ)"""
    cands = []
    base = float(mask[valid].mean()) if valid.any() else 0.0
    mf, vf = mask.astype(np.float32), valid.astype(np.float32)
    groups = {}  # ย่อภาพตามขนาดวง; รัศมีที่ย่อเท่ากันใช้ FFT ของภาพร่วมกัน (เร็วขึ้นมาก)
    for lab, r in radii:
        if r < 25: continue  # วงเล็กกว่านี้แยกจากตัวหนังสือ/ไอคอนไม่ออก
        groups.setdefault(max(3, int(math.ceil(r / 90))), []).append((lab, r))
    for k, items in groups.items():
        m, v = _pool(mf, k, np.max), _pool(vf, k, np.mean)
        h, w = m.shape
        Rm = int(math.ceil(max(r for _, r in items) / k + 2))
        fs = [int(2 ** math.ceil(math.log2(s_))) for s_ in (h + 2 * Rm + 1, w + 2 * Rm + 1)]
        FM, FV = np.fft.rfft2(m, fs), np.fft.rfft2(v, fs)
        for lab, r in items:
            rk = r / k; R = int(math.ceil(rk + 2))
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
            K = (np.abs(np.sqrt(xx * xx + yy * yy) - rk) <= tol).astype(np.float32)
            FK = np.fft.rfft2(K, fs)
            cm = np.fft.irfft2(FM * FK, fs)[:h + 2 * R, :w + 2 * R]
            cv = np.fft.irfft2(FV * FK, fs)[:h + 2 * R, :w + 2 * R]
            sc = np.where(cv / K.sum() > 0.3, cm / np.maximum(cv, 1e-6), 0)
            if cbox:  # ตัดจุดกลางที่อยู่นอกแมพ (เศษโค้งเล็กๆ ที่ขอบจอ/แถบงาน)
                cy_ = (np.arange(sc.shape[0]) - R + 0.5) * k - 0.5; cx_ = (np.arange(sc.shape[1]) - R + 0.5) * k - 0.5
                sc[(cy_ < cbox[1]) | (cy_ > cbox[3]), :] = 0; sc[:, (cx_ < cbox[0]) | (cx_ > cbox[2])] = 0
            i = np.unravel_index(np.argmax(sc), sc.shape)
            cands.append(((i[1] - R + 0.5) * k - 0.5, (i[0] - R + 0.5) * k - 0.5, float(r), lab, float(sc[i])))
    if top: return sorted(cands, key=lambda c: -c[4])[:top]
    thr = max(min_score, min(3 * base, 0.6))
    for c in sorted(cands, key=lambda c: -c[4]):
        if c[4] < thr: break
        x_, y_, r_ = _refine_circle(mask, valid, c[0], c[1], c[2])
        if _ring_check(mask, valid, x_, y_, r_): return (x_, y_, r_, c[3], c[4])
    return None


def detect_overlays(cap, view, grid=None, mpp=None, phase_radii_m=None, want_marks=False, want_blue=False):
    """ภาพจับจอ -> สิ่งที่ผู้เล่นเห็นบนแมพในเกม (พิกัดพิกเซลของภาพจับ)
    plane = ((x1, y1), (x2, y2)) เส้นบิน (ยังไม่รู้ทิศ), marks = [(x, y, สี)], white / blue = (cx, cy, r, เฟส)"""
    out = {"plane": None, "marks": [], "white": None, "blue": None}
    if np is None or ImageFilter is None: return out
    W, H = cap.size
    x0, y0, x1, y1 = view or (0, 0, W, H)
    valid = np.zeros((H, W), bool); valid[y0:y1, x0:x1] = True
    g = np.asarray(cap.convert("L"), np.float32)
    hsv = np.asarray(cap.convert("HSV"), np.int16)
    hue, sat, val = hsv[..., 0] * (360 / 255), hsv[..., 1], hsv[..., 2]
    hp = g - _blur(g, 1.6)
    white = (hp > 14) & (g > 170) & (sat < 60) & valid
    lw = (hp > 15) & (g > 150) & (sat < 70) & valid  # เส้นบินในเกมเป็นสีขาวโปร่ง (ทับทะเลจะจางลง)
    if grid:  # ตัดเส้นกริดออก
        P = grid["period"]
        for ph, axis in ((grid.get("phx"), 1), (grid.get("phy"), 0)):
            if ph is None: continue
            for c in np.arange(ph, W if axis == 1 else H, P):
                a, b = int(max(0, c - 3)), int(c + 4)
                if axis == 1: white[:, a:b] = False; lw[:, a:b] = False
                else: white[a:b, :] = False; lw[a:b, :] = False
    # 1) เส้นบิน (+ ทิศจากหัวลูกศรที่ปลายเส้น)
    ln = _find_line(lw, (x0, y0, x1, y1))
    if ln:
        d = _arrow_dir(g, sat, valid, ln[0], ln[1], H / 1440)
        out["plane"] = (ln[1], ln[0]) if d < 0 else ln
        out["plane_dir"] = d
        (ax, ay), (bx, by) = ln; L = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / L, (bx - ax) / L
        yy, xx = np.nonzero(white)
        near = np.abs((xx - ax) * nx + (yy - ay) * ny) <= 4
        white[yy[near], xx[near]] = False
    # 2) มาร์ก (หมุดสีทีม) — ปิดไว้ตอนนี้ (ผู้ใช้ให้หาแค่เส้นบินกับวงปัจจุบัน)
    vivid = (sat > 150) & (val > 165) & valid & want_marks
    area_min, area_max = 40 * (W / 1920) ** 2, 3000 * (W / 1920) ** 2
    for name, (h0, h1) in MARK_COLORS.items():
        for ys, xs in _components(vivid & (hue >= h0) & (hue <= h1)):
            a = len(ys)
            if not (area_min <= a <= area_max): continue
            bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
            if a / (bw * bh) < 0.35 or not (0.5 <= bh / bw <= 2.6): continue
            out["marks"].append((float(xs.mean()), float(ys.max()), name, a))
    out["marks"].sort(key=lambda m: -m[3])
    out["marks"] = [m[:3] for m in out["marks"][:6]]
    # 3) วงขาว / วงฟ้า
    known = bool(mpp and phase_radii_m)
    if known:
        radii = [(i + 1, rm / mpp) for i, rm in enumerate(phase_radii_m) if 10 <= rm / mpp <= 3 * max(W, H)]
    else:
        radii = [(None, float(r)) for r in np.geomspace(25, 1.5 * max(W, H), 36)]

    def sweep(mask, rr):
        """ไม่รู้รัศมีเฟส: กวาดหยาบ (เส้นหนา) แล้วปรับละเอียดรอบผู้สมัครที่ดีสุด 3 อันดับ"""
        for c in _find_circle(mask, valid, rr, tol=1.8, top=3):
            got = _find_circle(mask, valid, [(None, c[2] * f) for f in np.linspace(0.9, 1.1, 21)])
            if got: return got
        return None
    if known:  # หยาบ (เส้นหนาขึ้น) ตามรัศมีเฟส -> ละเอียด ±3% รอบ 3 เฟสที่เข้าที่สุด (สเกลจากภาพคลาดได้เล็กน้อย)
        cb = (x0, y0, x1, y1)
        best = _find_circle(white, valid, radii, tol=1.6, top=3, cbox=cb)
        wc = _find_circle(white, valid, [(c[3], c[2] * f) for c in best for f in (0.97, 0.985, 1.0, 1.015, 1.03)], cbox=cb)
    else:
        wc = sweep(white, radii)
    if wc: out["white"] = wc[:4]
    if not want_blue: return out
    bhue = (hue >= 195) & (hue <= 240) & valid
    bline = bhue & (sat > 150) & (val > 150)  # เส้นขอบวงฟ้า (สีสด)
    # สำรอง: ขอบของพื้นที่ย้อมสีฟ้านอกวง
    reg = _blur((bhue & (sat > 60)).astype(np.float32) * 255, 4) > 127
    er = np.asarray(Image.fromarray((reg * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 0
    edge = reg & ~er
    if wc and wc[3] is not None:
        bradii = [(lab, r) for lab, r in radii if lab is not None and lab == wc[3] - 1]
    else:
        bradii = [(lab, r) for lab, r in radii if not wc or r > wc[2] * 1.2]
    bc = None
    for bm in (bline, edge):
        if bradii: bc = _find_circle(bm, valid, bradii) if known else sweep(bm, bradii)
        if bc: break
    if bc: out["blue"] = bc[:4]
    return out


def mix_hex(c1, c2, t):
    """ผสมสี #rrggbb สองสีตามสัดส่วน t (0 = c1, 1 = c2)"""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def zone_predict(cur, radii, shift=None, toward=None, n=8000, seed=11, water_at=None, gamma=0.0, edge=0.0):
    """วงที่คาดว่าจะเป็นแต่ละเฟส = ค่ากลางของตำแหน่งจุดกลางที่เป็นไปได้ (Monte Carlo ตามสถิติ หรือสุ่มสม่ำเสมอ)
    water_at(xs, ys) -> 1 = น้ำ/นอกแมพ: ถ่วงน้ำหนักแต่ละตำแหน่งด้วย (สัดส่วนพื้นดิน)^gamma (วงเลี่ยงน้ำ)
    คืน (รายการ (cx, cy, r), จุดกลางที่สุ่มได้ของเฟสถัดไป (xs, ys) ไว้คิดโอกาส)"""
    cx, cy, R = cur[:3]
    if np is None:
        return [(cx, cy, r) for r in radii], None
    rng = np.random.default_rng(seed)
    xs = np.full(n, float(cx)); ys = np.full(n, float(cy)); Rc = float(R)
    rad = shift.get("radial") if shift else None
    angh = shift.get("angle") if shift else None
    out, first = [], None
    for r in radii:
        a = max(Rc - r, 0.0)
        rho = _sample_hist(rng, rad, n) if rad and sum(rad) > 0 else np.sqrt(rng.random(n))
        if angh and sum(angh) > 0 and toward is not None:
            th = np.arctan2(toward[1] - ys, toward[0] - xs) + (_sample_hist(rng, angh, n) * 2 - 1) * np.pi
        else:
            th = rng.random(n) * 2 * np.pi
        xs = xs + a * rho * np.cos(th); ys = ys + a * rho * np.sin(th); Rc = r
        w = np.ones(n)
        if water_at is not None and gamma > 0:  # ตำแหน่งที่ทับน้ำเยอะเหลือน้อยลง
            w *= np.power(np.clip(land_fraction(water_at, xs, ys, r), 1e-3, 1.0), gamma)
        if edge > 0:  # ชิดขอบวงเดิม: ยิ่งไกลกลาง (ใกล้ขอบ) น้ำหนักยิ่งมาก
            w *= np.power(np.clip(rho, 1e-3, 1.0), 4.0 * edge)
        if (water_at is not None and gamma > 0) or edge > 0:
            if w.sum() > 0:
                idx = rng.choice(n, n, p=w / w.sum()); xs, ys = xs[idx], ys[idx]
        if first is None: first = (xs.copy(), ys.copy())
        out.append((float(xs.mean()), float(ys.mean()), float(r)))
    return out, first


PHONE_HTML = r"""<!doctype html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#0d1014">
<title>PUBG Map Ruler</title>
<style>
html,body{margin:0;height:100%;background:#0d1014;overflow:hidden;touch-action:manipulation;-webkit-user-select:none;user-select:none;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
canvas{position:fixed;inset:0;width:100vw;height:100vh;display:block}
#bar{position:fixed;left:0;right:0;top:0;padding:calc(env(safe-area-inset-top) + 10px) 16px 18px;color:#e8ecf1;font-weight:700;
  font-size:22px;line-height:1.25;background:linear-gradient(#0d1014f0,#0d101400);pointer-events:none}
#bar small{display:block;font-size:15px;color:#9aa5b1;font-weight:600;margin-top:3px}
#st{position:fixed;right:12px;bottom:calc(env(safe-area-inset-bottom) + 12px);width:10px;height:10px;border-radius:5px;background:#e5484d}
#hint{position:fixed;left:0;right:0;bottom:calc(env(safe-area-inset-bottom) + 10px);text-align:center;color:#6b7684;font-size:13px;pointer-events:none}
</style></head>
<body><canvas id="c"></canvas><div id="bar">PUBG Map Ruler<small>กำลังเชื่อมต่อคอม…</small></div><div id="hint">แตะจอ = ซูมวงโซน</div><div id="st"></div>
<script>
"use strict";
const K = new URLSearchParams(location.search).get("k");
const cv = document.getElementById("c"), ctx = cv.getContext("2d");
const bar = document.getElementById("bar"), stDot = document.getElementById("st"), hint = document.getElementById("hint");
let S = null, img = null, imgV = null, view = null, goal = null, anim = 0, seq = -1, manual = false, lastBox = "";
const esc = t => String(t).replace(/[&<>]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c]));

function resize() {
  const d = window.devicePixelRatio || 1;
  cv.width = Math.round(innerWidth * d); cv.height = Math.round(innerHeight * d);
  if (S) { view = fit(currentBox()); } draw();
}
addEventListener("resize", resize);

function currentBox() {
  if (!S) return [0, 0, 1, 1];
  if (manual && S.zonebox) return S.zonebox;
  return S.focus.box;
}
function fit(b) {  // กรอบ (พิกเซลภาพบนคอม) -> สเกล/เลื่อน ให้พอดีจอมือถือ (เว้นที่แถบบน)
  const W = innerWidth, H = innerHeight, top = 70, m = 14;
  const bw = Math.max(b[2] - b[0], 1), bh = Math.max(b[3] - b[1], 1);
  const s = Math.min((W - 2 * m) / bw, (H - top - 2 * m) / bh);
  return {s, tx: W / 2 - (b[0] + b[2]) / 2 * s, ty: top + (H - top) / 2 - (b[1] + b[3]) / 2 * s};
}
function goTo(v) {  // เลื่อน/ซูมแบบเร็ว (~150 ms) ซูมแบบลอการิทึมให้ดูลื่น
  if (!view) { view = v; draw(); return; }
  const a = {...view}, t0 = performance.now(); goal = v; cancelAnimationFrame(anim);
  const cx = innerWidth / 2, cy = innerHeight / 2;
  const wa = {x: (cx - a.tx) / a.s, y: (cy - a.ty) / a.s}, wb = {x: (cx - v.tx) / v.s, y: (cy - v.ty) / v.s};
  const step = t => {
    const u = Math.min(1, (t - t0) / 150), e = 1 - Math.pow(1 - u, 3);
    const s = Math.exp(Math.log(a.s) + (Math.log(v.s) - Math.log(a.s)) * e);
    const wx = wa.x + (wb.x - wa.x) * e, wy = wa.y + (wb.y - wa.y) * e;
    view = {s, tx: cx - wx * s, ty: cy - wy * s}; draw();
    if (u < 1) anim = requestAnimationFrame(step);
  };
  anim = requestAnimationFrame(step);
}

function draw() {
  const d = window.devicePixelRatio || 1;
  ctx.setTransform(d, 0, 0, d, 0, 0);
  ctx.fillStyle = "#0d1014"; ctx.fillRect(0, 0, innerWidth, innerHeight);
  if (!S || !view) return;
  const {s, tx, ty} = view, X = x => x * s + tx, Y = y => y * s + ty;
  if (img && img.complete && img.naturalWidth) {
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, tx, ty, S.W * s, S.H * s);
  } else {  // ยังไม่มีภาพ: กริด 1 กม.
    ctx.fillStyle = "#222925"; ctx.fillRect(tx, ty, S.W * s, S.H * s);
    if (S.mpp) { const st = 1000 / S.mpp * s; ctx.strokeStyle = "rgba(255,255,255,.12)"; ctx.lineWidth = 1;
      for (let x = tx; x <= tx + S.W * s + 1; x += st) { ctx.beginPath(); ctx.moveTo(x, ty); ctx.lineTo(x, ty + S.H * s); ctx.stroke(); }
      for (let y = ty; y <= ty + S.H * s + 1; y += st) { ctx.beginPath(); ctx.moveTo(tx, y); ctx.lineTo(tx + S.W * s, y); ctx.stroke(); } }
  }
  const circle = (x, y, r, col, w, dash) => { ctx.beginPath(); ctx.setLineDash(dash || []); ctx.lineWidth = w; ctx.strokeStyle = col;
    ctx.arc(X(x), Y(y), Math.max(r * s, 1), 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]); };
  const dot = (x, y, r, fill, line) => { ctx.beginPath(); ctx.arc(X(x), Y(y), r, 0, Math.PI * 2); ctx.fillStyle = fill; ctx.fill();
    if (line) { ctx.lineWidth = 2; ctx.strokeStyle = line; ctx.stroke(); } };
  const pill = (x, y, text, fg, bg, size) => { ctx.font = "700 " + (size || 14) + "px -apple-system,system-ui,sans-serif";
    const w = ctx.measureText(text).width + 14, h = (size || 14) + 10; ctx.fillStyle = bg;
    ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(x - w / 2, y - h / 2, w, h, h / 2); else ctx.rect(x - w / 2, y - h / 2, w, h); ctx.fill();
    ctx.fillStyle = fg; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(text, x, y + 1); };
  // วงโซน: วงใหญ่ = วงฟ้าเดิม, วงเล็กสุด = วงขาว
  const zs = [...S.zones].sort((a, b) => b[2] - a[2]);
  zs.forEach((z, i) => { const white = i === zs.length - 1;
    if (!white) {  // วงเก่า = บลูโซนแบบในเกม: นอกวงเป็นสีฟ้าโปร่ง
      ctx.beginPath(); ctx.rect(0, 0, innerWidth, innerHeight); ctx.arc(X(z[0]), Y(z[1]), Math.max(z[2] * s, 1), 0, Math.PI * 2, true);
      ctx.fillStyle = "rgba(28,78,255,0.30)"; ctx.fill("evenodd");
      circle(z[0], z[1], z[2], "#1d5bff", 3.5);
    }
    else { circle(z[0], z[1], z[2], "#0d1014", 6); circle(z[0], z[1], z[2], "#ffffff", 3); } });
  // วงที่คาด: อันดับ 1 เส้นทึบสว่าง, อันดับ 2–3 เส้นประจาง
  S.picks.forEach((p, i) => { if (i === 0) { circle(p[0], p[1], p[2], "#0d1014", 6); circle(p[0], p[1], p[2], "#e6ffee", 3.5); }
    else circle(p[0], p[1], p[2], "rgba(156,196,170," + (i === 1 ? 0.7 : 0.42) + ")", 2, [9, 7]); });
  // เส้นบิน (ยืดยาวสุดแมพ) + ลูกศรทิศ
  if (S.plane.length === 2) {
    const [a, b] = S.plane, dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, e = (S.W + S.H) * 2;
    ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(X(a[0] - ux * e), Y(a[1] - uy * e)); ctx.lineTo(X(a[0] + ux * e), Y(a[1] + uy * e));
    ctx.lineWidth = 6; ctx.strokeStyle = "#06141b"; ctx.stroke();
    ctx.setLineDash([16, 9]); ctx.lineWidth = 3; ctx.strokeStyle = "#4fc3f7"; ctx.stroke(); ctx.setLineDash([]);
    const hx = X(b[0]), hy = Y(b[1]); ctx.beginPath(); ctx.moveTo(hx, hy);
    ctx.lineTo(hx - ux * 18 - uy * 8, hy - uy * 18 + ux * 8); ctx.lineTo(hx - ux * 18 + uy * 8, hy - uy * 18 - ux * 8); ctx.closePath();
    ctx.fillStyle = "#4fc3f7"; ctx.fill();
  }
  // เส้นวัดระยะ
  if (S.pts.length > 1) {
    ctx.beginPath(); S.pts.forEach((p, i) => i ? ctx.lineTo(X(p[0]), Y(p[1])) : ctx.moveTo(X(p[0]), Y(p[1])));
    ctx.lineJoin = ctx.lineCap = "round"; ctx.lineWidth = 7; ctx.strokeStyle = "#0d1014"; ctx.stroke();
    ctx.lineWidth = 3; ctx.strokeStyle = "#ffffff"; ctx.stroke();
    for (let i = 1; i < S.pts.length; i++) { const a = S.pts[i - 1], b = S.pts[i];
      pill((X(a[0]) + X(b[0])) / 2, (Y(a[1]) + Y(b[1])) / 2, S.seg[i - 1] || "", "#e8ecf1", "#0d1014", 14); }
  }
  S.pts.forEach((p, i) => dot(p[0], p[1], 7, i ? "#f2a93b" : "#ffffff", "#0d1014"));
  // หมุดมาร์กจากในเกม
  S.marks.forEach(m => { ctx.beginPath(); ctx.moveTo(X(m[0]), Y(m[1])); ctx.lineTo(X(m[0]), Y(m[1]) - 12); ctx.lineWidth = 3; ctx.strokeStyle = "#0d1014"; ctx.stroke();
    ctx.beginPath(); ctx.arc(X(m[0]), Y(m[1]) - 12, 7, 0, Math.PI * 2); ctx.fillStyle = m[2]; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = "#0d1014"; ctx.stroke(); });
  // จุดโดด + จุดกระโดด
  if (S.target) {
    const t = S.target, j = S.jump;
    if (j) {
      circle(t[0], t[1], j.D, "rgba(159,179,194,.8)", 1.5, [3, 6]);
      ctx.beginPath(); ctx.moveTo(X(j.x), Y(j.y)); ctx.lineTo(X(t[0]), Y(t[1])); ctx.lineWidth = 6; ctx.strokeStyle = "#0d1014"; ctx.stroke();
      ctx.setLineDash([11, 7]); ctx.lineWidth = 3; ctx.strokeStyle = "#e5484d"; ctx.stroke(); ctx.setLineDash([]);
      dot(j.x, j.y, 11, "#4fc3f7", "#ffffff");
      pill(X(j.x), Y(j.y) - 26, S.lbl.jump, "#06212e", "#4fc3f7", 15);
      circle(t[0], t[1], j.dive, "#ffb3b5", 2, [7, 5]);
    }
    circle(t[0], t[1], 14 / s, "#0d1014", 6); circle(t[0], t[1], 14 / s, "#e5484d", 3.5);
    dot(t[0], t[1], 3, "#ffffff");
    pill(X(t[0]), Y(t[1]) + 28, S.lbl.target, "#ffffff", "#e5484d", 14);
  }
}

function onState(st) {
  S = st;
  if (st.v !== imgV) {
    imgV = st.v; img = null;
    if (st.v) { const im = new Image(), v = st.v; im.onload = () => { if (imgV === v) { img = im; draw(); } };
      im.onerror = () => setTimeout(() => { if (imgV === v) im.src = "/img?k=" + K + "&v=" + encodeURIComponent(v) + "&r=" + Date.now(); }, 800);
      im.src = "/img?k=" + K + "&v=" + encodeURIComponent(v); }
  }
  setBar();
  hint.style.display = st.zonebox ? "block" : "none"; hint.textContent = st.lbl.hint;
  if (st.focus.seq !== seq) { seq = st.focus.seq; manual = false; }   // คอมเปลี่ยนสิ่งที่ทำ -> ซูมตามคอม
  setBar();
  const box = JSON.stringify(currentBox());
  if (box !== lastBox || !view) { lastBox = box; goTo(fit(currentBox())); } else draw();
}

function setBar() {  // แถบบน: ข้อมูลของสิ่งที่กำลังดู (แตะจอแล้ว = ข้อมูลวง)
  const lines = (manual && S.zinfo && S.zinfo.length) ? S.zinfo : S.info;
  bar.innerHTML = lines.map((t, i) => i ? "<small>" + esc(t) + "</small>" : esc(t)).join("") || "PUBG Map Ruler";
}
// แตะจอ = ซูมไปวงโซน (กดอีกทีก็ยังเป็นวงโซน จนกว่าคอมจะเปลี่ยนสิ่งที่ทำ)
cv.addEventListener("click", () => {
  if (!S) return;
  manual = !!S.zonebox; lastBox = JSON.stringify(currentBox()); setBar();
  goTo(fit(manual ? S.zonebox : [0, 0, S.W, S.H]));
});

function connect() {
  const es = new EventSource("/events?k=" + encodeURIComponent(K));
  es.onopen = () => { stDot.style.background = "#4cd964"; };
  es.onmessage = e => { stDot.style.background = "#4cd964"; try { onState(JSON.parse(e.data)); } catch (_) {} };
  es.onerror = () => { stDot.style.background = "#e5484d"; };
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && S) draw(); });
resize(); connect();
</script>
</body></html>
"""


def local_ip():
    """IP ของคอมในวง Wi-Fi บ้าน (ไม่ได้ส่งข้อมูลออกเน็ต แค่ให้ระบบเลือกการ์ดเครือข่าย)"""
    s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s_.connect(("10.255.255.255", 1)); return s_.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s_.close()


class _ExclusiveHTTPServer(ThreadingHTTPServer):
    """ไม่ยอมใช้พอร์ตร่วมกับโปรแกรมอื่น (Windows ยอมให้ SO_REUSEADDR แย่งพอร์ตที่มีคนใช้อยู่ได้
    -> iPhone อาจไปต่อโปรแกรมอื่นแทน) ถ้าพอร์ตไม่ว่างจะ error แล้วไปลองพอร์ตถัดไป"""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        import socketserver
        socketserver.TCPServer.server_bind(self)  # ข้ามการหาชื่อเครื่อง (getfqdn) ที่อาจช้า
        self.server_name, self.server_port = self.server_address[:2]


class PhoneServer:
    """เว็บเซิร์ฟเวอร์เล็กๆ ในวงแลน ให้ iPhone เปิดดู: หน้าเว็บ + ภาพแมพ (JPEG) + สถานะแบบ push (Server-Sent Events)
    ต้องมีรหัส (token) ใน URL ทุกครั้ง"""

    def __init__(self, token, on_change=None, port=48765, host="0.0.0.0"):
        self.token, self.port0, self.on_change, self.host = token, port, on_change, host
        self.clients = []; self.lock = threading.Lock()
        self.state = "{}"; self.img_v = None; self.img = b""; self.img_ready = threading.Condition()
        self.httpd = None; self.port = port

    def url(self):
        return f"http://{local_ip()}:{self.port}/?k={self.token}"

    def start(self):
        srv = self
        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def _ok(self):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if q.get("k", [""])[0] != srv.token:
                    self.send_response(403); self.send_header("Content-Length", "0"); self.end_headers(); return None
                return q
            def do_GET(self):
                q = self._ok()
                if q is None: return
                path = urllib.parse.urlparse(self.path).path
                if path == "/":
                    b = PHONE_HTML.encode("utf-8")
                    self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(b)))
                    self.end_headers(); self.wfile.write(b)
                elif path == "/img":
                    want = q.get("v", [""])[0]
                    with srv.img_ready:
                        srv.img_ready.wait_for(lambda: srv.img_v == want and srv.img, timeout=20)
                        b = srv.img if srv.img_v == want else b""
                    if not b:
                        self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
                    self.send_response(200); self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Cache-Control", "max-age=86400"); self.send_header("Content-Length", str(len(b)))
                    self.end_headers(); self.wfile.write(b)
                elif path == "/events":
                    self.send_response(200); self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache"); self.send_header("Connection", "keep-alive")
                    self.send_header("X-Accel-Buffering", "no"); self.end_headers()
                    mq = queue.Queue()
                    with srv.lock: srv.clients.append(mq)
                    if srv.on_change: srv.on_change()
                    try:
                        if srv.state != "{}":
                            self.wfile.write(f"data: {srv.state}\n\n".encode("utf-8")); self.wfile.flush()
                        while True:
                            try: msg = mq.get(timeout=15)
                            except queue.Empty: msg = ""
                            if msg is None: break
                            # ส่งแค่สถานะล่าสุด (ทิ้งที่ค้างคิว) -> iPhone ตามทันเสมอ
                            while not mq.empty():
                                nxt = mq.get_nowait()
                                if nxt is None: msg = None; break
                                msg = nxt
                            if msg is None: break
                            self.wfile.write((f"data: {msg}\n\n" if msg else ": ping\n\n").encode("utf-8")); self.wfile.flush()
                    except Exception:
                        pass
                    finally:
                        with srv.lock:
                            if mq in srv.clients: srv.clients.remove(mq)
                        if srv.on_change: srv.on_change()
                    self.close_connection = True
                else:
                    self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers()
        last = None
        for port in range(self.port0, self.port0 + 20):
            try:
                self.httpd = _ExclusiveHTTPServer((self.host, port), H); self.port = port; break
            except OSError as ex:
                last = ex
        if not self.httpd: raise last or OSError("no port")
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        with self.lock:
            for mq in self.clients: mq.put(None)
        if self.httpd:
            threading.Thread(target=lambda h=self.httpd: (h.shutdown(), h.server_close()), daemon=True).start()

    def publish(self, state):
        self.state = state
        with self.lock:
            for mq in self.clients: mq.put(state)

    def prepare_image(self, v, pyr):
        """ภาพสำหรับ iPhone: ย่อไม่เกิน 4096 px แล้วเข้ารหัส JPEG (เบื้องหลัง ไม่ให้โปรแกรมค้าง)"""
        def work():
            im = next((lv for lv in pyr if max(lv.size) <= 4096), pyr[-1])
            buf = io.BytesIO(); im.convert("RGB").save(buf, "JPEG", quality=82)
            with self.img_ready:
                self.img_v, self.img = v, buf.getvalue(); self.img_ready.notify_all()
        with self.img_ready:
            self.img_v, self.img = v, b""
        threading.Thread(target=work, daemon=True).start()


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
        global LANG
        LANG = "en" if self.cfg.get("lang") == "en" else "th"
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
                       ("auto_update", True), ("auto_detect", True), ("auto_overlay", True), ("overlay_alpha", 0.75)):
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
        self.zones, self.zone_pts = [], []  # วงโซนที่วาด (cx, cy, r[, เฟส]) สูงสุด 2 วง / จุดที่กำลังคลิก
        self.marks = []  # หมุดมาร์กที่เจอในภาพจับ (x, y, สี)
        self.plane_auto = False; self._zpred = None; self._water = {}
        self.hist = []  # ประวัติสำหรับย้อน (จุดวัด / เส้นบิน / จุดโดด / วงโซน / มาร์ก)
        self.focus_kind, self.focus_seq = "map", 0  # สิ่งที่ผู้ใช้กำลังทำ (ให้ iPhone ซูมตาม)
        self.phone = None; self._phone_job = None; self._phone_img_v = None
        self.cfg.setdefault("zone_ratio", 0.6)
        self.zone_ratio_var = tk.StringVar(value=f"{self.cfg['zone_ratio']:g}")
        self.zone_ratio_var.trace_add("write", lambda *a: self._on_zone_ratio())
        for key, v in (("zone_ahead", 1), ("zone_heatmap", False), ("zone_alpha", 0.5), ("zone_use_stats", True),
                       ("zone_phase", 3), ("auto_tools", True), ("zone_water", True), ("zone_edge", 0.5),
                       ("phone_on", False), ("show_capture", False),
                       ("zone_final_heat", False)):
            self.cfg.setdefault(key, v)
        self._zheat = None  # (key, P, bbox, ภาพ RGBA, ชนิด)
        self.zstats = self.load_zone_stats()
        self.cal_mode = False; self.grid = True; self.source = "blank"; self.cal_guess = False
        self.scale_src = None          # ที่มาของสเกล: full / match / grid / calib / guess
        self.overlay = None            # ภาพจับจอที่รู้ตำแหน่งบนแมพแล้ว (สำหรับซ้อนบนแมพเต็ม)
        self.overlay_on = True; self._carry = None; self._full = None
        self._an_token = None; self._analyzing = False; self.dl_card = None
        self._cap_pending = None; self._last_cap = None  # ภาพที่จับแล้วกำลังสแกน / ภาพล่าสุด (ไว้ดูเมื่ออยาก)
        m = self.cfg.get("mode", "path")
        self.mode = m if m in ("path", "two") else "path"; self.prev_mode = self.mode
        self._photo = None; self._drag = None; self._last = None; self._press = None
        self._wmove = self._wresize = None; self._move_click = 0.0
        self._auto_fit = True  # พอดีจอเองเมื่อย่อ/ขยายหน้าต่าง จนกว่าผู้ใช้จะซูม/เลื่อนเอง
        self._rid = self._hq_id = None; self._fast = False
        self._tiles = {}; self._map_cov = None; self._fill_id = None; self._settle_id = None; self._zh_on = False; self._map_lim = 1.0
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
        root.after(1500, self.maybe_prompt_maps)
        self._upd = None; self._upd_busy = False   # ("ready", tag) เมื่อโหลดเวอร์ชันใหม่เสร็จ
        self._dl = None; self._dl_cancel = False   # สถานะดาวน์โหลดภาพแมพ
        self.cleanup_old_exe()
        if self.cfg.get("auto_update", True): root.after(4000, self.check_update)
        root.after(7000, self.fetch_zone_stats)
        if self.cfg.get("phone_on"): root.after(1200, lambda: self.set_phone(True))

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

    def apply_capture_scale(self, ask=True):
        self.mpp, self.cal_guess = self.get_calib()
        self.scale_src = ("guess" if self.cal_guess else "calib") if self.mpp else None
        if not self.mpp and ask:
            self.cal_mode = True; self.cal_pts = []

    # ---------- modes ----------
    def set_mode(self, m):
        if m == "plane":
            if self.plane: self.push()
            self.plane = []; self.mode = "plane"
        elif m == "zone":
            self.zone_pts = []; self.mode = "zone"
        else:
            self.mode = self.prev_mode = m; self.cfg["mode"] = m
            if m == "two" and len(self.pts) > 2: self.pts = self.pts[-2:]
        self.update()

    def on_escape(self):
        if self.cal_mode:
            self.cal_mode = False; self.cal_pts = []; self.update()
        elif self.mode == "plane":
            self.clear_plane()
        elif self.mode == "zone":
            self.zone_pts = []; self.mode = self.prev_mode; self.update()
        elif self.panel_open:
            self.toggle_settings(False)
        elif self.pts or not (self.target or self.zones or self.marks):
            self.clear()
        elif self.target:
            self.push(); self.target = None; self.update()
        else:
            self.push(); self.zones = []; self.marks = []; self.update()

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
            self.overlay_on = self.overlay_on and bool(self.overlay and self.overlay["map"] == name)
            self.load_map()

    def load_map(self):
        name = self.map_name; self.cfg["map"] = name
        path = self.map_file()
        self._load_token = None
        if path and self._full and self._full[0] == name and self.source != "full":
            self.set_image(self._full[1], "full", self._full[2]); self.apply_carry(); return
        self.img = None; self._pyr = []; self._photo = None; self.W = self.H = 1000; self.source = "blank"
        self.mpp = self.km() * 1000 / self.W; self.grid = True; self.cal_mode = False
        if path and Image:
            # ภาพแมพเต็ม 8192px (~100 MB) เปิดนาน ~1 วิ -> โหลดเบื้องหลัง ระหว่างนั้นใช้กริดเปล่าได้เลย
            token = self._load_token = object()

            def work():
                try:
                    im = Image.open(path).convert("RGB")
                    self.q.put(("img", (token, im, build_pyr(im), name)))
                except Exception as ex:
                    self.q.put(("imgerr", (token, T("เปิดไฟล์แมพไม่ได้: {0}").format(ex))))
            threading.Thread(target=work, daemon=True).start()
        self.reset_view()

    def open_file(self):
        if not Image: return self.flash(T("ต้องติดตั้ง Pillow ก่อน: pip install pillow"))
        p = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp")])
        if p:
            try: self.set_image(Image.open(p).convert("RGB"), "full")
            except Exception as ex: self.flash(T("เปิดไฟล์ไม่ได้: {0}").format(ex))

    def capture(self):
        if not Image: return self.flash(T("ต้องติดตั้ง Pillow ก่อน: pip install pillow"))
        self.root.withdraw(); self.root.after(150, self._grab)

    def _grab(self):
        try:
            im = ImageGrab.grab().convert("RGB")
        except Exception as ex:
            self.show(); return self.flash(T("จับภาพไม่ได้: {0}").format(ex))
        self.show()
        if self.can_analyze() and self.cfg.get("auto_overlay", True) and any(self.map_file(n) for n, _ in MAPS):
            # สแกนเบื้องหลังแล้ววาดใหม่บนแมพของโปรแกรม — ไม่เอาภาพจากเกมมาแสดง
            self._cap_pending = self._last_cap = im
            self.flash(T("กำลังสแกนภาพจากเกม…"), warn=False)
            self.analyze(im)
        else:  # ไม่มีภาพแมพ/ปิดการสแกน: แสดงภาพที่จับแบบเดิม
            self.set_image(im, "capture")
            self.analyze(im)

    def set_image(self, im, source, pyr=None):
        self._load_token = None  # ยกเลิกภาพแมพที่กำลังโหลดค้างอยู่ (ถ้ามี)
        self.img = im; self.W, self.H = im.size; self.source = source; self._photo = None
        self._pyr = pyr or build_pyr(im)
        self.cal_mode = False; self.cal_pts = []; self.cal_guess = False
        if source == "full":
            self.mpp = self.km() * 1000 / self.W; self.grid = True; self.scale_src = "full"
        else:
            self.grid = False
            self.apply_capture_scale(ask=not self.can_analyze())
        self.reset_view()

    # ---------- view ----------
    def reset_view(self):
        self.pts = []; self.plane = []; self.target = None; self.zones = []; self.zone_pts = []; self.marks = []
        self.plane_auto = False; self.hist = []
        if self.mode in ("plane", "zone"): self.mode = self.prev_mode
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
            if self._settle_id: self.root.after_cancel(self._settle_id); self._settle_id = None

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
            # ไม่วาดทั้งจอใหม่ระหว่างลาก (ช้า ทำให้กระตุก) — วาดเพิ่มเฉพาะส่วนที่เพิ่งโผล่เข้ามา
            if self._fill_id: self.root.after_cancel(self._fill_id); self._fill_id = None
            self._drag_fill()

    def on_up(self, e):
        if self._wmove or self._wresize:
            self._wmove = self._wresize = None; return
        if self._press:
            if self.hit(e.x, e.y) == self._press: self.on_button(self._press)
            self._press = None; return
        if self._drag:
            if not self._drag[2]:
                self.click((e.x - self.tx) / self.s, (e.y - self.ty) / self.s)
            else:  # วาดทั้งจอให้คมเมื่อปล่อยเมาส์แล้วครู่หนึ่ง (ลากต่อทันทีจะไม่สะดุด)
                if self._settle_id: self.root.after_cancel(self._settle_id)
                self._settle_id = self.root.after(300, self._settle)
        self._drag = None

    def _settle(self):
        self._settle_id = None
        if not self._drag: self.render()

    def _drag_fill(self):
        """ระหว่างลาก: วาดแมพเพิ่มเป็นแผ่นเล็กๆ เฉพาะส่วนที่เพิ่งโผล่ (+ล่วงหน้ารอบจอครึ่งแผ่น) ไว้ใต้ภาพเดิม"""
        self._fill_id = None
        if self.img is None or not Image or not getattr(self, "_pyr", None): return
        cov = self._map_cov or (0, 0, 0, 0)  # ก่อนลาก แมพอาจอยู่นอกจอทั้งหมด
        c = self.cv; cw, ch = c.winfo_width(), c.winfo_height()
        s, tx, ty = self.s, self.tx, self.ty
        T_ = max(128, int(256 * self.k)); pre = T_ // 2
        MW, MH = self.W * s, self.H * s
        ex0, ey0, ex1, ey1 = max(0.0, -tx - pre), max(0.0, -ty - pre), min(MW, cw - tx + pre), min(MH, ch - ty + pre)
        if ex1 <= ex0 or ey1 <= ey0: return
        todo = []
        for j in range(int(ey0 // T_), int(math.ceil(ey1 / T_))):
            for i in range(int(ex0 // T_), int(math.ceil(ex1 / T_))):
                if (i, j) in self._tiles: continue
                b = (i * T_, j * T_, min((i + 1) * T_, MW), min((j + 1) * T_, MH))
                if b[2] - b[0] < 1 or b[3] - b[1] < 1 or (cov[0] <= b[0] and cov[1] <= b[1] and b[2] <= cov[2] and b[3] <= cov[3]):
                    self._tiles[(i, j)] = None; continue  # ภาพเดิมครอบอยู่แล้ว
                b = self._uncovered(b, cov)  # วาดเฉพาะส่วนที่ภาพเดิมไม่ครอบ (ทับกันน้อย = จอวาดเร็วขึ้น)
                vis = b[0] < cw - tx and b[2] > -tx and b[1] < ch - ty and b[3] > -ty
                todo.append((not vis, (i, j), b))
        todo.sort(key=lambda t: t[0])  # ส่วนที่เห็นบนจอก่อน
        t0 = time.perf_counter()
        for later, key, b in todo:
            if later and time.perf_counter() - t0 > 0.012:  # ส่วนนอกจอทยอยวาด ไม่ให้ค้าง
                self._fill_id = self.root.after(10, self._drag_fill); return
            try:
                self._tiles[key] = self._make_tile(*b)
            except Exception:
                log_error(*sys.exc_info()); self._tiles[key] = None

    @staticmethod
    def _uncovered(b, cov):
        """ส่วนของแผ่น b ที่ภาพเดิม (cov) ไม่ได้ครอบ ถ้าเป็นสี่เหลี่ยมเดียว (ซ้อนเข้าไป 1 px กันรอยต่อ) ไม่งั้นทั้งแผ่น"""
        x0, y0, x1, y1 = b; c0, c1, c2, c3 = cov
        if x1 <= c0 or x0 >= c2 or y1 <= c1 or y0 >= c3: return b
        if c1 <= y0 and c3 >= y1:
            if c0 <= x0: return (max(x0, c2 - 1), y0, x1, y1)
            if c2 >= x1: return (x0, y0, min(x1, c0 + 1), y1)
        if c0 <= x0 and c2 >= x1:
            if c1 <= y0: return (x0, max(y0, c3 - 1), x1, y1)
            if c3 >= y1: return (x0, y0, x1, min(y1, c1 + 1))
        return b

    def _make_tile(self, bx0, by0, bx1, by1):
        s = self.s; dw, dh = max(1, round(bx1 - bx0)), max(1, round(by1 - by0))
        mx0, my0 = bx0 / s, by0 / s
        lvl = 0
        while lvl + 1 < len(self._pyr) and s * (2 ** (lvl + 1)) <= self._map_lim: lvl += 1
        f = 2 ** lvl; src = self._pyr[lvl]
        box = (mx0 / f, my0 / f, min(src.width, bx1 / s / f), min(src.height, by1 / s / f))
        region = src.resize((dw, dh), Image.NEAREST if s * f > 4 else Image.BILINEAR, box=box)
        self._compose(region, mx0, my0, self._map_lim > 1)
        ph = ImageTk.PhotoImage(region)
        it = self.cv.create_image(bx0 + self.tx, by0 + self.ty, image=ph, anchor="nw", tags="map")
        self.cv.tag_lower(it)  # ใต้ภาพเดิม (รอยต่อไม่ทับของที่คมกว่า)
        return ph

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
        if self.mode == "zone" and self._mouse and self.phase_table(): return self._preview_phase()
        if self.mode == "zone" and self.zone_pts and self._mouse: return self._preview_zone()
        if self._zheat and self._mouse and self.mode != "plane" and not self.cal_mode:
            mx, my = self._mouse; pr = self.zheat_at((mx - self.tx) / self.s, (my - self.ty) / self.s)
            if pr is not None:
                txt = (T("โอกาสอยู่ในวง {0:.0f}%") if self._zheat[4] == "zone" else T("วงสุดท้ายครอบที่นี่ {0:.0f}% ของแมตช์")).format(pr * 100)
                self._pill(mx + 16 * self.k, my + 18 * self.k, txt, "#0d2414", "#c8f7d5" if self._zheat[4] == "zone" else "#ffd9a0",
                           F(9, True), "preview", anchor="nw", padx=6, pady=2)
                if c.find_withtag("hud"): c.tag_lower("preview", "hud")
            return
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
        txt = T("ทิศ {0:.0f}°").format(b) + (f" · {fmt(L / s * self.mpp)}" if self.mpp else "")
        self._pill(mx + 16 * k, my + 18 * k, txt, "#06212e", SKY, F(9, True), tg, anchor="nw", padx=6, pady=2)
        if c.find_withtag("hud"): c.tag_lower(tg, "hud")

    def _preview_phase(self):
        """โหมดวางวง: วงขนาดตามเฟสที่เลือกตามเมาส์ เลื่อนให้ทับวงในเกมแล้วคลิก"""
        c = self.cv; k = self.k; tg = "preview"
        mx, my = self._mouse; ph = self.zone_phase_sel(); r = dict(self.phase_table())[ph] * self.s
        c.create_oval(mx - r, my - r, mx + r, my + r, outline="#0d1014", width=4 * k, tags=tg)
        c.create_oval(mx - r, my - r, mx + r, my + r, outline="white", width=2 * k, dash=(8, 5), tags=tg)
        c.create_line(mx - 7 * k, my, mx + 7 * k, my, fill="white", width=1.5 * k, tags=tg)
        c.create_line(mx, my - 7 * k, mx, my + 7 * k, fill="white", width=1.5 * k, tags=tg)
        self._pill(mx, my - r - 4 * k, T("เฟส {0} · รัศมี {1}").format(ph, fmt(self.phase_radii_m()[ph - 1])),
                   "#0d2414", "#c8f7d5", F(9, True), tg, anchor="s", padx=6, pady=2)
        if c.find_withtag("hud"): c.tag_lower(tg, "hud")

    def _preview_zone(self):
        """วงโซนตัวอย่าง: ผ่านจุดที่คลิกแล้ว + ตำแหน่งเมาส์"""
        c = self.cv; k, s = self.k, self.s; tg = "preview"
        mx, my = self._mouse
        P = self.zone_pts + [((mx - self.tx) / s, (my - self.ty) / s)]
        if len(P) == 3:
            cc = circumcircle(*P)
            if cc and cc[2] < 3 * max(self.W, self.H):
                x, y, r = cc[0] * s + self.tx, cc[1] * s + self.ty, cc[2] * s
                c.create_oval(x - r, y - r, x + r, y + r, outline="white", width=2 * k, dash=(8, 6), tags=tg)
        else:
            (ax, ay) = P[0]
            c.create_line(ax * s + self.tx, ay * s + self.ty, mx, my, fill="white", width=1.5 * k, dash=(4, 6), tags=tg)
        if c.find_withtag("hud"): c.tag_lower(tg, "hud")

    def set_hover(self, h):
        if h != self._hover:
            self._hover = h; self.draw_hud()

    def on_button(self, name):
        if name.startswith("m:"): self.set_mode(name[2:])
        elif name.startswith("zph:"): self.set_zone_phase(int(name[4:]))
        else:
            {"camera": self.capture, "fit": self.fit, "undo": self.undo, "clear": self.clear,
             "settings": self.toggle_settings, "min": self.minimize, "close": self.quit,
             "fullmap": self.back_to_full, "restart": self.restart, "dlmaps": self.download_maps,
             "dlstop": self.stop_download, "ov": self.toggle_overlay, "rawcap": self.show_capture}.get(name, lambda: None)()

    def back_to_full(self):
        """หลังกดจับแมพ (F8) -> กลับไปหน้าปกติ (ภาพแมพเต็ม / กริด) ของแมพที่เลือก"""
        if self.overlay_ready(): return self.show_on_full()
        if self.source != "full" or self.img is None: self.load_map()

    # ---------- ภาพจับจอ: รู้แมพ/สเกลเอง + วางลงบนแมพเต็ม ----------
    def can_analyze(self):
        return np is not None and ImageFilter is not None and bool(self.cfg.get("auto_detect", True))

    def load_match(self, name):
        """ภาพแมพขาวดำย่อสำหรับเทียบ (สร้างครั้งแรกแล้วเก็บไว้ที่ maps/_thumbs)"""
        p = match_cache_path(name)
        try:
            if os.path.exists(p): return Image.open(p).convert("L")
            src = self.map_file(name)
            if not src: return None
            g = make_match_image(Image.open(src), KM[name])
            os.makedirs(THUMB_DIR, exist_ok=True); g.save(p)
            return g
        except Exception:
            return None

    def analyze(self, im):
        if self._cap_pending is not im: self.overlay = None
        if not self.can_analyze(): return
        token = self._an_token = object(); self._analyzing = True
        maps = [(n, km) for n, km in MAPS if self.map_file(n)]
        cal = self.cfg["calib"].get(f"{im.width}x{im.height}", {})
        extra = [1000 / v for v in cal.values() if isinstance(v, (int, float)) and v > 0]
        tools = bool(self.cfg.get("auto_tools", True))
        radii_by_map = {n: self.phase_radii_m(n) for n, _ in MAPS}; cur_map, cur_mpp = self.map_name, self.mpp

        def work():
            try:
                r = analyze_capture(im, maps, self.load_match, extra)
                if tools and r is not None:  # หาเส้นบิน / มาร์ก / วงในภาพ
                    m, g = r.get("match"), r.get("grid")
                    mpp = m["mpp"] if m else (1000 / (g["period"] * (10 if g["fine"] else 1)) if g else cur_mpp)
                    view = r.get("view")
                    if m:  # พื้นที่แมพในภาพ (จากตำแหน่งที่หาเจอ) รวมทะเลด้วย
                        ext = KM[m["map"]] * 1000
                        view = (max(0, int(-m["ox"] / m["mpp"])), max(0, int(-m["oy"] / m["mpp"])),
                                min(im.width, int((ext - m["ox"]) / m["mpp"]) + 1), min(im.height, int((ext - m["oy"]) / m["mpp"]) + 1))
                    r["overlays"] = detect_overlays(im, view, g, mpp, radii_by_map.get(m["map"] if m else cur_map))
            except Exception:
                log_error(*sys.exc_info()); r = None
            try:  # เก็บภาพจับ + ผลสแกน 8 ครั้งล่าสุดไว้ในโฟลเดอร์ captures ข้างโปรแกรม (ใช้ปรับการตรวจให้ตรงกับเกมจริง)
                cdir = os.path.join(BASE, "captures"); os.makedirs(cdir, exist_ok=True)
                stem = os.path.join(cdir, time.strftime("scan_%Y%m%d_%H%M%S"))
                im.save(stem + ".jpg", quality=92)
                with open(stem + ".json", "w", encoding="utf-8") as f:
                    json.dump({k: (r or {}).get(k) for k in ("match", "grid", "scores", "view", "overlays")}, f,
                              default=float, ensure_ascii=False, indent=1)
                old = sorted(n for n in os.listdir(cdir) if n.startswith("scan_") and n.endswith(".jpg"))[:-8]
                for n in old:
                    for ext_ in (".jpg", ".json"):
                        try: os.remove(os.path.join(cdir, n[:-4] + ext_))
                        except OSError: pass
            except Exception:
                pass
            self.q.put(("an", (token, im, r)))
        threading.Thread(target=work, daemon=True).start()
        self.draw_hud()

    def on_analysis(self, val):
        token, im, r = val
        if token is not self._an_token: return
        self._analyzing = False
        if self._cap_pending is im:
            self._cap_pending = None
            return self.apply_scan(im, r)
        if self.source != "capture" or self.img is not im:
            return self.draw_hud()
        m = r.get("match") if r else None
        g = r.get("grid") if r else None
        got = self.apply_detected(r.get("overlays")) if r and r.get("overlays") else []
        extra = (" · " + T("วาดให้แล้ว: {0}").format(", ".join(got))) if got else (
            " · " + T("ไม่พบเส้นบิน วงโซน หรือมาร์กในภาพ") if r and r.get("overlays") is not None else "")
        if m:
            if m["map"] != self.map_name:
                self.map_name = self.jump_edit = self.cfg["map"] = m["map"]
                if self.panel: self.load_jump_vars()
            self.mpp = m["mpp"]; self.cal_guess = False; self.cal_mode = False; self.cal_pts = []
            self.scale_src = "match"
            self.overlay = {"img": im, "map": m["map"], "mpp": m["mpp"], "ox": m["ox"], "oy": m["oy"],
                            "view": r.get("view") or (0, 0, im.width, im.height)}
            self.overlay_on = bool(self.cfg.get("show_capture", False))
            self.flash(T("ตรวจพบแมพ {0} · ปรับสเกลอัตโนมัติแล้ว").format(m['map']) + extra, warn=False)
            if self.cfg.get("auto_overlay", True) and self.map_file(m["map"]):
                return self.show_on_full()
        elif g:
            pkm = g["period"] * (10 if g["fine"] else 1)
            self.mpp = 1000 / pkm; self.cal_guess = False; self.cal_mode = False; self.cal_pts = []
            self.scale_src = "grid"
            self.flash(T("ปรับสเกลจากเส้นกริดแล้ว (1 กม. = {0:.0f} px) — ถ้าไม่ตรงกด {1}").format(pkm, self.kname('cal')) + extra, warn=False)
        elif not self.mpp:
            self.cal_mode = True; self.cal_pts = []
            self.flash(T("หาเส้นกริดในภาพไม่เจอ — ปรับสเกลเองโดยคลิก 2 จุดที่รู้ระยะ"))
        self.update()

    def apply_scan(self, im, r):
        """ผลสแกนภาพในเกม -> วาดเส้นบิน / วง / มาร์ก ใหม่บนแมพเต็มของโปรแกรม (พิกัดผ่านเมตรบนแมพ)"""
        m = r.get("match") if r else None
        if not m or not self.map_file(m["map"]):
            self.flash(T("สแกนแล้วหาตำแหน่งบนแมพไม่เจอ — จับใหม่ตอนเปิดแมพในเกมให้เห็นเส้นกริดชัดๆ · ปุ่ม \"← ภาพจับจอ\" = ดูภาพที่จับได้"))
            return self.update()
        mpp, ox, oy = m["mpp"], m["ox"], m["oy"]
        tom = lambda p: (ox + p[0] * mpp, oy + p[1] * mpp)  # พิกเซลภาพจับ -> เมตรบนแมพ
        ov = r.get("overlays") or {}
        got = []
        plane = [tom(q) for q in ov["plane"]] if ov.get("plane") else []
        if plane:
            got.append(T("เส้นบิน") if ov.get("plane_dir") else T("เส้นบิน (ทิศไม่แน่ใจ — กด {0} ถ้าผิด)").format(self.kname("plane_flip")))
        marks = [tom((x, y)) + (c,) for x, y, c in ov.get("marks", [])]
        target = None
        if marks:
            got.append(T("มาร์ก {0} จุด").format(len(marks)))
            pick = next((mk for mk in marks if mk[2] == "yellow"), marks[0]); target = (pick[0], pick[1])
        zones = []
        for key, label in (("blue", T("วงฟ้า")), ("white", T("วงขาว"))):
            c = ov.get(key)
            if c:
                c0 = tom(c[:2]); zones.append((c0[0], c0[1], c[2] * mpp) + ((int(c[3]),) if c[3] is not None else ()))
                got.append(label)
        view = r.get("view") or (0, 0, im.width, im.height)
        self.overlay = {"img": im, "map": m["map"], "mpp": mpp, "ox": ox, "oy": oy, "view": view}
        self.overlay_on = bool(self.cfg.get("show_capture", False))
        self._carry = {"a": ([], plane, target, zones, marks), "view": (*tom(view[:2]), *tom(view[2:])),
                       "auto": bool(plane), "undo": bool(got)}
        self.set_focus("jump" if target and plane else ("zone" if zones else "map"))
        extra = (" · " + T("วาดให้แล้ว: {0}").format(", ".join(got))) if got else (" · " + T("ไม่พบเส้นบิน วงโซน หรือมาร์กในภาพ"))
        self.flash(T("สแกนภาพแล้ว · {0}").format(m["map"]) + extra, warn=False)
        same = self.source == "full" and self.map_name == m["map"] and self.img is not None
        self.map_name = self.jump_edit = self.cfg["map"] = m["map"]
        if self.panel: self.load_jump_vars()
        if same:  # อยู่แมพนี้อยู่แล้ว: ล้างของเดิมแล้ววาดผลสแกนทันที
            self.pts, self.plane, self.target, self.zones, self.marks, self.zone_pts = [], [], None, [], [], []
            if self.mode in ("plane", "zone"): self.mode = self.prev_mode
            self.apply_carry()
        else:
            self.load_map()

    def apply_detected(self, ov):
        """ใส่เครื่องมือที่เจอในภาพจับ (เฉพาะที่ผู้ใช้ยังไม่ได้วาดเอง) -> รายชื่อสิ่งที่วาดให้"""
        got = []
        self.push()
        if ov.get("plane") and not self.plane:
            (ax, ay), (bx, by) = ov["plane"]
            self.plane = [(float(ax), float(ay)), (float(bx), float(by))]; self.plane_auto = True
            got.append(T("เส้นบิน"))
        marks = [(float(x), float(y), c) for x, y, c in ov.get("marks", [])]
        if marks:
            self.marks = marks; got.append(T("มาร์ก {0} จุด").format(len(marks)))
            if not self.target:  # มาร์กสีเหลือง (หรืออันแรก) = จุดโดด
                pick = next((mk for mk in marks if mk[2] == "yellow"), marks[0]); self.target = (pick[0], pick[1])
        if not self.zones:
            zs = []
            for key, label in (("blue", T("วงฟ้า")), ("white", T("วงขาว"))):
                c = ov.get(key)
                if c:
                    zs.append((float(c[0]), float(c[1]), float(c[2])) + ((int(c[3]),) if c[3] is not None else ()))
                    got.append(label)
            self.zones = zs
        if got:  # ให้ iPhone ซูมไปสิ่งที่สำคัญที่สุดที่เพิ่งวาด
            self.set_focus("jump" if self.target and len(self.plane) == 2 else ("zone" if self.zones else "map"))
        return got

    def flip_plane(self):
        if len(self.plane) == 2:
            self.push(); self.plane.reverse(); self.flash(T("สลับทิศเส้นบินแล้ว"), warn=False); self.update()

    # ---------- วงโซนตามขนาดเฟส ----------
    def phase_radii_m(self, name=None):
        """รัศมีวงแต่ละเฟส (ม.) ของแมพ: จากสถิติ ถ้าไม่มีใช้ค่าจริงของแมพ 8x8"""
        name = name or self.map_name
        ms = (self.zstats or {}).get("maps", {}).get(name) if self.cfg.get("zone_use_stats", True) else None
        if ms:
            d = {q["phase"]: q["radius_m"]["median"] for q in ms.get("phases", [])
                 if q.get("radius_m", {}).get("median", 0) >= 10}
            out = []
            for ph in range(1, 20):
                if ph not in d: break
                out.append(d[ph])
            if len(out) >= 3: return [r / WORLD_SCALE for r in out]
        return [r / WORLD_SCALE for r in PHASE_R_8KM] if KM.get(name) == 8 else None

    def phase_table(self):
        """[(เฟส, รัศมีเป็นพิกเซลของภาพที่แสดง)] หรือ None ถ้ายังไม่รู้สเกล/ไม่มีข้อมูลแมพนี้"""
        rm = self.phase_radii_m()
        if not rm or not self.mpp: return None
        return [(i + 1, r / self.mpp) for i, r in enumerate(rm)]

    def zone_phase_sel(self):
        t = self.phase_table() or [(1, 0)]
        return min(max(1, int(self.cfg.get("zone_phase", 3))), len(t))

    def set_zone_phase(self, ph):
        self.cfg["zone_phase"] = ph; self.save(); self.draw_preview(); self.draw_hud()

    def water_mask(self, name=None):
        """mask น้ำของแมพ (bool, จาก maps/_thumbs/<Map>_water.png ที่ start_thumbs สร้าง) หรือ None"""
        name = name or self.map_name
        if name not in self._water:
            m = None
            try:
                if np is not None and os.path.exists(water_cache_path(name)):
                    m = np.asarray(Image.open(water_cache_path(name)).convert("L")) > 127
            except Exception:
                m = None
            self._water[name] = m
        return self._water[name]

    def water_fn(self):
        """ฟังก์ชัน (xs, ys) พิกเซลภาพที่แสดง -> 1 ถ้าเป็นน้ำหรืออยู่นอกแมพ (None ถ้าไม่รู้ตำแหน่งบนแมพ)"""
        wm = self.water_mask()
        if wm is None: return None
        ov = self.overlay
        if self.source in ("full", "blank"):
            ax, bx, ay, by = 1 / self.W, 0.0, 1 / self.H, 0.0
        elif ov and self.img is ov["img"]:
            ext = self.km() * 1000.0
            ax, bx, ay, by = ov["mpp"] / ext, ov["ox"] / ext, ov["mpp"] / ext, ov["oy"] / ext
        else:
            return None
        n = wm.shape[0]

        def f(xs, ys):
            ix = np.floor((xs * ax + bx) * n).astype(np.int64); iy = np.floor((ys * ay + by) * n).astype(np.int64)
            ok = (ix >= 0) & (ix < n) & (iy >= 0) & (iy < n)
            out = np.ones(ix.shape, np.float32)
            out[ok] = wm[iy[ok], ix[ok]]
            return out
        return f

    def water_gamma(self):
        """ความแรงที่วงเลี่ยงน้ำ: จากสถิติ (ถ้ามีข้อมูลพอ) ไม่งั้นค่าตั้งต้น -> (gamma, จากสถิติไหม)"""
        ms = self.zone_stats_map()
        wd = (ms or {}).get("water") or {}
        if wd.get("gamma") is not None and wd.get("n", 0) >= 100: return float(wd["gamma"]), True
        return WATER_GAMMA, False

    def zone_pred(self, zc):
        """วงที่คาด (เก็บผลไว้ จนกว่าวง/ค่าตั้งจะเปลี่ยน)"""
        tw = tuple(round(v, 1) for v in zc["toward"]) if zc["toward"] else None
        wf = self.water_fn() if self.cfg.get("zone_water", True) else None
        gamma = zc["water_gamma"] = self.water_gamma()[0] if wf else 0.0
        key = (tuple(round(v, 2) for v in zc["cur"][:3]), tuple(round(r, 2) for r in zc["radii"]),
               json.dumps(zc["shift"], sort_keys=True) if zc["shift"] else None, tw, self.map_name, self.source,
               id(self.img), gamma, round(float(self.cfg.get("zone_edge", 0.5)), 2))
        if not self._zpred or self._zpred[0] != key:
            self._zpred = (key,) + zone_predict(zc["cur"], zc["radii"], zc["shift"], zc["toward"], water_at=wf, gamma=gamma,
                                                edge=float(self.cfg.get("zone_edge", 0.5)))
        return self._zpred[1], self._zpred[2]

    def overlay_ready(self):
        ov = self.overlay
        return bool(ov and self.source == "capture" and self.img is ov["img"] and self.map_file(ov["map"]))

    def overlay_here(self):
        ov = self.overlay
        return bool(ov and self.source == "full" and self.img is not None and ov["map"] == self.map_name)

    def _annots(self, f):
        def fz(z):
            c0 = f((z[0], z[1])); c1 = f((z[0] + z[2], z[1]))
            return (c0[0], c0[1], math.hypot(c1[0] - c0[0], c1[1] - c0[1]))
        return ([f(p) for p in self.pts], [f(p) for p in self.plane], f(self.target) if self.target else None,
                [fz(z) + tuple(z[3:]) for z in self.zones], [f(m[:2]) + (m[2],) for m in self.marks])

    def show_on_full(self):
        """ภาพจับจอ -> ภาพแมพเต็ม (คมกว่า) ซ้อนภาพจับไว้ตรงตำแหน่งจริง พร้อมย้ายจุด/เส้นบินที่วัดไว้ไปด้วย"""
        ov = self.overlay
        if not ov: return self.load_map()
        mpp, ox, oy = ov["mpp"], ov["ox"], ov["oy"]
        tom = lambda p: (ox + p[0] * mpp, oy + p[1] * mpp)  # พิกเซลภาพจับ -> เมตรบนแมพ
        x0, y0, x1, y1 = ov["view"]
        self._carry = {"a": self._annots(tom), "view": (*tom((x0, y0)), *tom((x1, y1))), "auto": self.plane_auto,
                       "undo": bool(self.hist)}
        self.overlay_on = bool(self.cfg.get("show_capture", False))  # ปกติไม่ใช้ภาพจากเกม: วาดเครื่องมือใหม่บนแมพของโปรแกรม
        self.map_name = self.jump_edit = self.cfg["map"] = ov["map"]
        if self.panel: self.load_jump_vars()
        self.load_map()

    def apply_carry(self):
        c, self._carry = self._carry, None
        if not c or self.source != "full": return
        fpm = self.W / (self.km() * 1000)
        f = lambda p: (p[0] * fpm, p[1] * fpm)
        pts, plane, target, zones, marks = c["a"]
        self.pts = [f(p) for p in pts]; self.plane = [f(p) for p in plane]; self.target = f(target) if target else None
        self.zones = [(z[0] * fpm, z[1] * fpm, z[2] * fpm) + tuple(z[3:]) for z in zones]
        self.marks = [f(m[:2]) + (m[2],) for m in marks]
        self.plane_auto = bool(c.get("auto"))
        self.hist = [([], [], None, [], [], False)] if c.get("undo") else []  # ย้อนสิ่งที่วาดไว้ได้ (ย้อนครั้งเดียวกลับเป็นว่าง)
        vx0, vy0 = [max(0.0, v * fpm) for v in c["view"][:2]]
        vx1, vy1 = min(self.W, c["view"][2] * fpm), min(self.H, c["view"][3] * fpm)
        if vx1 - vx0 > 10 and vy1 - vy0 > 10:
            cw, ch = max(self.cv.winfo_width(), 50), max(self.cv.winfo_height(), 50)
            self.s = min(cw / (vx1 - vx0), ch / (vy1 - vy0)) * 0.98
            self.tx = cw / 2 - (vx0 + vx1) / 2 * self.s; self.ty = ch / 2 - (vy0 + vy1) / 2 * self.s
            self._auto_fit = False
        self.update()

    def show_capture(self):
        """กลับไปดูภาพจับจอเต็มๆ (ย้ายจุด/เส้นที่วัดไว้กลับมาด้วย)"""
        ov = self.overlay
        if not ov:
            if self._last_cap is not None: self.set_image(self._last_cap, "capture")
            return
        if self.source == "full":
            fpm = self.W / (self.km() * 1000); mpp, ox, oy = ov["mpp"], ov["ox"], ov["oy"]
            a = self._annots(lambda p: ((p[0] / fpm - ox) / mpp, (p[1] / fpm - oy) / mpp))
        else:
            a = self._annots(lambda p: p)
        auto = self.plane_auto
        self.set_image(ov["img"], "capture"); self.plane_auto = auto
        self.mpp = ov["mpp"]; self.cal_guess = False; self.cal_mode = False; self.scale_src = "match"
        self.pts, self.plane, self.target, self.zones, self.marks = list(a[0]), list(a[1]), a[2], list(a[3]), list(a[4])
        self.update()

    def toggle_overlay(self):
        self.overlay_on = not self.overlay_on; self.render()

    def set_overlay_alpha(self, v, final=False):
        self.cfg["overlay_alpha"] = round(v, 2)
        if self.panel: self.lbl_ov_alpha.config(text=f"{round(v * 100)}%")
        if final: self.render(); self.save()
        else: self.request_render(fast=True)

    def _draw_overlay(self, region, mx0, my0, fast):
        ov = self.overlay; s = self.s
        fpm = self.W / (self.km() * 1000); a = ov["mpp"] * fpm  # พิกเซลแมพเต็มต่อพิกเซลภาพจับ
        X0, Y0 = ov["ox"] * fpm, ov["oy"] * fpm
        vx0, vy0, vx1, vy1 = ov["view"]
        dw, dh = region.size
        ix0, iy0 = max(X0 + vx0 * a, mx0, 0), max(Y0 + vy0 * a, my0, 0)
        ix1, iy1 = min(X0 + vx1 * a, mx0 + dw / s, self.W), min(Y0 + vy1 * a, my0 + dh / s, self.H)
        px0, py0 = round((ix0 - mx0) * s), round((iy0 - my0) * s)
        pw, ph = min(dw - px0, round((ix1 - ix0) * s)), min(dh - py0, round((iy1 - iy0) * s))
        if pw < 2 or ph < 2: return
        box = ((ix0 - X0) / a, (iy0 - Y0) / a, (ix1 - X0) / a, (iy1 - Y0) / a)
        part = ov["img"].resize((pw, ph), Image.NEAREST if fast else Image.BILINEAR, box=box)
        al = float(self.cfg.get("overlay_alpha", 0.75))
        if al < 1: part = Image.blend(region.crop((px0, py0, px0 + pw, py0 + ph)), part, al)
        region.paste(part, (px0, py0))

    # ---------- ภาพแมพยังไม่มี: ถามตอนเปิดครั้งแรก ----------
    def maybe_prompt_maps(self):
        miss = self.missing_maps()
        if not miss or self.cfg.get("maps_prompted") or not Image or self._dl or self.dl_card: return
        k = self.k
        card = self.dl_card = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(card, text=T("ยังไม่มีภาพแมพ"), bg=PANEL, fg=TEXT, font=F(14, True)).pack(
            anchor="w", padx=int(20 * k), pady=(int(18 * k), int(4 * k)))
        tk.Label(card, text=T("โหลดภาพแมพทางการของ PUBG (8192×8192) เพื่อดูแมพแบบคมชัด\nและให้โปรแกรมรู้เองว่าภาพที่จับเป็นแมพไหน พร้อมวางลงบนแมพเต็ม\nโหลดครั้งเดียว เก็บไว้ในโฟลเดอร์ maps ข้างโปรแกรม"),
                 bg=PANEL, fg=MUTED, font=F(10), justify="left").pack(anchor="w", padx=int(20 * k))
        row = tk.Frame(card, bg=PANEL); row.pack(fill="x", padx=int(20 * k), pady=(int(14 * k), int(18 * k)))

        def go(names):
            self.cfg["maps_prompted"] = True; self.save()
            card.destroy(); self.dl_card = None
            if names: self.download_maps(names)
        self.mkbtn(row, T("โหลดทุกแมพ (≈ {0} MB)").format(len(miss) * 100), lambda: go(miss), primary=True).pack(side="left")
        if self.map_name in miss and len(miss) > 1:
            self.mkbtn(row, T("เฉพาะ {0} (≈ 100 MB)").format(self.map_name), lambda: go([self.map_name]), bg=HOVER).pack(
                side="left", padx=(int(6 * k), 0))
        self.mkbtn(row, T("ไว้ทีหลัง"), lambda: go([]), bg=HOVER).pack(side="left", padx=(int(6 * k), 0))
        card.place(relx=0.5, rely=0.5, anchor="center"); card.lift()

    # ---------- keys ----------
    def on_key(self, e):
        if self._listening: return self.hk_capture(e)
        if isinstance(e.widget, tk.Entry):
            if e.keysym in ("Return", "KP_Enter", "Escape"): self.cv.focus_set(); self.update()
            return
        name = VK_REV.get(e.keycode)
        if not name: return
        if self.mode == "zone" and self.phase_table() and not mods_now(e):  # โหมดวางวง: ปุ่มตัวเลข = เลือกเฟส
            dg = name[3:] if name.startswith("Num") else name
            if dg.isdigit() and 1 <= int(dg) <= len(self.phase_table()):
                return self.set_zone_phase(int(dg))
        spec = "+".join(mods_now(e) + [name])
        act = next((a for a, s in self.cfg["keys"].items() if s == spec), None)
        cx, cy = self.cv.winfo_width() / 2, self.cv.winfo_height() / 2
        {"mode_path": lambda: self.set_mode("path"), "mode_two": lambda: self.set_mode("two"),
         "mode_plane": lambda: self.set_mode("plane"), "mode_zone": lambda: self.set_mode("zone"), "cal": self.toggle_cal,
         "grid": lambda: self.set_grid(not self.grid), "settings": self.toggle_settings, "fit": self.fit,
         "undo": self.undo, "escape": self.on_escape, "zoom_in": lambda: self.zoom_at(cx, cy, 1.3),
         "zoom_out": lambda: self.zoom_at(cx, cy, 1 / 1.3), "full_map": self.back_to_full,
         "plane_flip": self.flip_plane}.get(act, lambda: None)()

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
                    self.mpp = real / u; self.cal_guess = False; self.scale_src = "calib"
                    if self.source == "capture": self.set_calib(self.mpp)
                    self.flash(T("บันทึกสเกลแล้ว: 1 พิกเซล = {0:.2f} ม. ({1})").format(self.mpp, self.map_name), warn=False)
                self.cal_mode = False; self.cal_pts = []
        elif self.mode == "plane":
            self.push(); self.plane.append((x, y)); self.plane_auto = False
            if len(self.plane) == 2:
                self.mode = self.prev_mode; self.set_focus("jump" if self.target else "map")
        elif self.mode == "zone" and self.phase_table():
            self.push()
            ph = self.zone_phase_sel(); r = dict(self.phase_table())[ph]
            self.zones = [z for z in self.zones if not (len(z) > 3 and z[3] == ph)] + [(x, y, r, ph)]
            self.zones = self.zones[-2:]; self.mode = self.prev_mode; self.set_focus("zone")
        elif self.mode == "zone":
            self.zone_pts.append((x, y))
            if len(self.zone_pts) == 3:
                cc = circumcircle(*self.zone_pts); self.zone_pts = []; self.mode = self.prev_mode
                if cc is None or cc[2] > 3 * max(self.W, self.H):
                    self.flash(T("3 จุดเกือบเป็นเส้นตรง — คลิกให้ห่างกันรอบขอบวง"))
                else:
                    self.push(); self.zones = (self.zones + [cc])[-2:]; self.set_focus("zone")
        elif self.mpp:
            self.push()
            if self.mode == "two" and len(self.pts) >= 2: self.pts = []
            self.pts.append((x, y)); self.set_focus("pts")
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

    def _snap(self):
        return (list(self.pts), list(self.plane), self.target, list(self.zones), list(self.marks), self.plane_auto)

    def push(self):
        """จำสถานะก่อนแก้ไข เพื่อให้ย้อนได้ทีละขั้น"""
        self.hist.append(self._snap())
        del self.hist[:-60]

    def undo(self):
        """ย้อนขั้นล่าสุด: จุดปรับสเกล / จุดวงที่กำลังคลิก ก่อน แล้วค่อยย้อนทุกอย่างที่วาดตามลำดับ"""
        if self.cal_mode and self.cal_pts: self.cal_pts.pop()
        elif self.mode == "zone" and self.zone_pts: self.zone_pts.pop()
        elif self.hist:
            self.pts, self.plane, self.target, self.zones, self.marks, self.plane_auto = self.hist.pop()
            self.pts, self.plane, self.zones, self.marks = list(self.pts), list(self.plane), list(self.zones), list(self.marks)
            if len(self.plane) == 1: self.mode = "plane"  # กำลังวาดเส้นบินค้างไว้
            elif self.mode == "plane": self.mode = self.prev_mode
        self.update()

    def clear(self):
        if self.pts: self.push()
        self.pts = []; self.update()

    def clear_plane(self):
        if self.plane: self.push()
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
        self.push()
        if self.target and math.hypot((self.target[0] - x) * self.s, (self.target[1] - y) * self.s) < 12 * self.k:
            self.target = None
        else:
            self.target = (x, y); self.set_focus("jump")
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

    def _on_zone_ratio(self):
        try: v = float(self.zone_ratio_var.get())
        except ValueError: return
        if 0.1 <= v <= 0.95:
            self.cfg["zone_ratio"] = v; self.save(); self.render()

    def zone_stats_map(self):
        if not (self.zstats and self.cfg.get("zone_use_stats", True)): return None
        ms = self.zstats.get("maps", {}).get(self.map_name)
        return ms if ms and ms.get("matches") else None

    def map_center_px(self):
        """จุดกลางแมพในพิกเซลของภาพที่แสดง (ใช้กับสถิติทิศการขยับของวง)"""
        if self.source in ("full", "blank"): return (self.W / 2, self.H / 2)
        ov = self.overlay
        if ov and self.img is ov["img"] and self.mpp:
            half = self.km() * 500
            return ((half - ov["ox"]) / ov["mpp"], (half - ov["oy"]) / ov["mpp"])
        return None

    def zone_calc(self):
        """วงขาว (วงเล็กสุดที่วาด) + วงฟ้าเดิม (ถ้ามี) + สถิติ (ถ้ามี) -> รัศมีวงถัดๆ ไป และการกระจายตำแหน่ง"""
        if not self.zones: return None
        cur = min(self.zones, key=lambda z: z[2]); R = cur[2]
        prev = max(self.zones, key=lambda z: z[2]) if len(self.zones) == 2 else None
        measured = prev is not None and prev[2] > R * 1.05
        ahead = 1  # ทายเฉพาะวงถัดไป (ทิศที่ไปได้) — ไกลกว่านั้นตำแหน่งกระจายจนบอกทิศไม่ได้
        ms = self.zone_stats_map(); radii, src, last = [], "default", False
        table = self.phase_table()  # รัศมีแต่ละเฟส (สถิติ หรือค่าจริงของแมพ 8x8) — เฟสสุดท้ายที่หดเป็นจุดไม่นับ
        phase = cur[3] if len(cur) > 3 else None
        if phase is None and table:
            i = min(range(len(table)), key=lambda j: abs(math.log(table[j][1] / R)))
            if abs(math.log(table[i][1] / R)) < math.log(1.3): phase = table[i][0]
        if phase and table:
            last = phase >= table[-1][0]
            radii = [r for p_, r in table if phase < p_ <= phase + ahead and r < R]
            if radii: src = "stats" if ms and ms.get("phases") else "table"
        if last:  # ตามสถิติ วงนี้คือวงสุดท้าย ต่อไปหดเป็นจุด -> ไม่ทำนายวงถัดไป
            return {"cur": cur, "prev": prev if measured else None, "ratio": 0.0, "measured": measured, "rn": 0.0,
                    "a": R, "radii": [], "src": "final", "phase": phase, "last": True, "shift": None, "toward": None,
                    "matches": ms.get("matches") if ms else 0, "analytic": False, "pred": [], "samples": None,
                    "water_gamma": 0.0}
        if not radii:  # ไม่มีตารางขนาดเฟส -> ใช้อัตราย่อ (วัดจาก 2 วง หรือค่าตั้งต้น)
            ratio = R / prev[2] if measured else float(self.cfg.get("zone_ratio", 0.6))
            ratio = min(max(ratio, 0.1), 0.95)
            radii = [R * ratio ** (j + 1) for j in range(ahead)]
            src = "measured" if measured else "default"
        rn = radii[0]
        shift, shift_src = None, None
        bp = ((ms or {}).get("shift_by_phase") or {}).get(str(phase)) if phase else None
        if bp and bp.get("n", 0) >= 40:  # การขยับของวงเฟสนี้โดยเฉพาะ (เฟสต้นกับเฟสท้ายขยับต่างกัน)
            shift, shift_src = bp, ("phase", phase, bp["n"])
        elif ms and ms.get("shift", {}).get("n", 0) >= 30:
            shift, shift_src = ms["shift"], ("all", None, ms["shift"]["n"])
        zc = {"cur": cur, "prev": prev if measured else None, "ratio": rn / R, "measured": measured,
              "rn": rn, "a": R - rn, "radii": radii, "src": src, "phase": phase, "last": last,
              "shift": shift, "toward": self.map_center_px(), "matches": ms.get("matches") if ms else 0,
              "analytic": shift is None and len(radii) == 1, "shift_src": shift_src}
        zc["pred"], zc["samples"] = self.zone_pred(zc)
        zc["dirs"], zc["move"] = self.zone_dirs(zc)
        zc["cands"] = self.zone_cands(zc)
        return zc

    def zone_dirs(self, zc):
        """แบ่งตำแหน่งจุดกลางวงถัดไปที่สุ่มได้ (ตามสถิติ + เลี่ยงน้ำ) เป็น 8 ทิศ
        -> [(ทิศ, โอกาส, x, y)] เรียงจากมากไปน้อย (x, y = ตำแหน่งเฉลี่ยในทิศนั้น ไม่ใช่กลางวง), ระยะขยับปกติ"""
        smp = zc.get("samples")
        if smp is None or np is None: return [], 0.0
        cx, cy = zc["cur"][0], zc["cur"][1]
        dx, dy = smp[0] - cx, smp[1] - cy
        b = (np.degrees(np.arctan2(dx, -dy)) + 360) % 360  # 0 = เหนือ (ขึ้นบน), ตามเข็ม
        sec = np.round(b / 45).astype(int) % 8
        out = []
        for i in range(8):
            m = sec == i
            if m.any(): out.append((DIRS[i], float(m.mean()), float(smp[0][m].mean()), float(smp[1][m].mean())))
        out.sort(key=lambda d: -d[1])
        return out, float(np.median(np.hypot(dx, dy)))

    RINGS = (0.3, 0.6, 0.85)  # กลาง / วงใน / วงนอก / ชิดขอบ (rho = ระยะจากกลาง ÷ (R − r), 1 = วงใหม่แตะขอบวงเดิม)

    def zone_cands(self, zc):
        """ทุกตำแหน่งที่วงถัดไปไปได้: กลาง 1 ช่อง + 3 วงแหวน × 8 ทิศ (วงแหวนนอกสุด = ชิดขอบวงเดิม)
        -> [(ความหนาแน่น, โอกาส, x, y)] เรียงตามความหนาแน่น (โอกาส ÷ พื้นที่ช่อง = ตำแหน่งที่น่าจะเป็นจริงๆ)"""
        smp = zc.get("samples")
        if smp is None or np is None or zc["a"] <= 0: return []
        cx, cy = zc["cur"][0], zc["cur"][1]
        dx, dy = smp[0] - cx, smp[1] - cy
        rho = np.hypot(dx, dy) / zc["a"]
        ring = np.digitize(rho, self.RINGS)
        sec = np.round(((np.degrees(np.arctan2(dx, -dy)) + 360) % 360) / 45).astype(int) % 8
        cell = np.where(ring == 0, 0, 1 + (ring - 1) * 8 + sec)
        edges = (0.0,) + self.RINGS + (1.0,)
        out = []
        for i in range(25):
            m = cell == i
            if not m.any(): continue
            rg = 0 if i == 0 else 1 + (i - 1) // 8
            area = edges[1] ** 2 if rg == 0 else (edges[rg + 1] ** 2 - edges[rg] ** 2) / 8
            out.append((float(m.mean()) / area, float(m.mean()), float(smp[0][m].mean()), float(smp[1][m].mean())))
        return sorted(out, key=lambda c: -c[0])

    def zone_picks(self, zc):
        """2–3 ตำแหน่งที่วงถัดไปน่าจะไปมากที่สุด: คนละทิศกัน (ไม่ซ้อนกันเกือบทับ) และไม่ใช่ตรงกลางวงเดิม"""
        if not zc.get("cands") or zc["a"] <= 0: return []
        cx, cy, a = zc["cur"][0], zc["cur"][1], zc["a"]
        picks = []
        for dens, _, qx, qy in zc["cands"]:
            if math.hypot(qx - cx, qy - cy) < 0.28 * a: continue  # ช่องกลาง
            if any(math.hypot(qx - px, qy - py) < 0.5 * a for _, px, py in picks): continue
            picks.append((dens, qx, qy))
            if len(picks) == 3: break
        if len(picks) == 3 and picks[2][0] < 0.45 * picks[0][0]: picks = picks[:2]  # วงที่ 3 โอกาสน้อยกว่ามาก
        return picks

    def ensure_zheat(self, zc):
        """คำนวณ heatmap ใหม่เมื่อวง/ค่าตั้งเปลี่ยน (เก็บไว้ใช้ตอนวาดทุกเฟรม)"""
        if np is None or not self.cfg.get("zone_heatmap", False):
            self._zheat = None; return None
        al = float(self.cfg.get("zone_alpha", 0.5))
        if zc and not zc["radii"]:
            self._zheat = None; return None
        if zc:
            tw = tuple(round(v, 1) for v in zc["toward"]) if zc["toward"] else None
            key = ("zone", tuple(round(v, 2) for v in zc["cur"]), tuple(round(r, 2) for r in zc["radii"]),
                   json.dumps(zc["shift"], sort_keys=True) if zc["shift"] else None, tw, al)
            if not self._zheat or self._zheat[0] != key:
                P, bbox = zone_heat(zc["cur"], zc["radii"], zc["shift"], zc["toward"])
                self._zheat = (key, P, bbox, heat_image(P / max(float(P.max()), 0.05), (110, 230, 150), al), "zone")  # สีเทียบค่าสูงสุด ตัวเลขยังเป็นโอกาสจริง
            return self._zheat
        ms = self.zone_stats_map()
        fh = ms.get("final_zone_heatmap") if ms else None
        if fh and self.cfg.get("zone_final_heat") and self.source == "full" and self.img is not None:
            key = ("final", self.map_name, self.W, al, self.zstats.get("generated"))
            if not self._zheat or self._zheat[0] != key:
                import base64
                g = int(fh["size"])
                a = np.frombuffer(base64.b64decode(fh["data_b64"]), np.uint8).reshape(g, g).astype(np.float32)
                P = a / 255.0 * float(fh.get("max", 1.0))
                self._zheat = (key, P, (0, 0, self.W, self.H), heat_image(P / max(P.max(), 1e-6), (255, 190, 90), al), "final")
            return self._zheat
        self._zheat = None
        return None

    def zheat_at(self, x, y):
        """โอกาสจาก heatmap ที่พิกัดภาพ (x, y) หรือ None"""
        z = self._zheat
        if not z: return None
        P, (x0, y0, x1, y1) = z[1], z[2]
        if not (x0 <= x < x1 and y0 <= y < y1): return 0.0 if z[4] == "zone" else None
        h, w = P.shape
        return float(P[min(h - 1, int((y - y0) / (y1 - y0) * h)), min(w - 1, int((x - x0) / (x1 - x0) * w))])

    def _draw_bluezone(self, region, mx0, my0):
        """วงเก่า (วงใหญ่เมื่อมี 2 วง) = บลูโซนแบบในเกม: ย้อมสีฟ้าโปร่งนอกวง"""
        if len(self.zones) < 2: return
        big, small = max(self.zones, key=lambda z: z[2]), min(self.zones, key=lambda z: z[2])
        if big[2] <= small[2] * 1.05: return
        s = self.s; x, y, r = (big[0] - mx0) * s, (big[1] - my0) * s, big[2] * s
        mask = Image.new("L", region.size, 78)
        ImageDraw.Draw(mask).ellipse([x - r, y - r, x + r, y + r], fill=0)
        region.paste((28, 78, 255), (0, 0, region.width, region.height), mask)

    def _draw_zheat(self, region, mx0, my0, fast):
        z = self._zheat; s = self.s
        im, (x0, y0, x1, y1) = z[3], z[2]
        dw, dh = region.size
        ix0, iy0 = max(x0, mx0), max(y0, my0)
        ix1, iy1 = min(x1, mx0 + dw / s), min(y1, my0 + dh / s)
        px0, py0 = round((ix0 - mx0) * s), round((iy0 - my0) * s)
        pw, ph = min(dw - px0, round((ix1 - ix0) * s)), min(dh - py0, round((iy1 - iy0) * s))
        if pw < 2 or ph < 2: return
        fx, fy = im.width / (x1 - x0), im.height / (y1 - y0)
        box = ((ix0 - x0) * fx, (iy0 - y0) * fy, (ix1 - x0) * fx, (iy1 - y0) * fy)
        part = im.resize((pw, ph), Image.NEAREST if fast else Image.BILINEAR, box=box)
        region.paste(part, (px0, py0), part)

    def set_zone_ahead(self, n):
        self.cfg["zone_ahead"] = n; self.save()
        for kk, b in getattr(self, "ahead_btns", {}).items(): self.style_btn(b, kk == n)
        self.update()

    def set_zone_edge(self, v, final=False):
        self.cfg["zone_edge"] = round(v, 2)
        if self.panel: self.lbl_z_edge.config(text=f"{round(v * 100)}%")
        if final: self.save(); self.update()

    def set_zone_alpha(self, v, final=False):
        self.cfg["zone_alpha"] = round(v, 2)
        if self.panel: self.lbl_z_alpha.config(text=f"{round(v * 100)}%")
        if final: self.render(); self.save()
        else: self.request_render(fast=True)

    # ---------- สถิติวง (zone_stats.json จาก GitHub Releases tag "zone-stats") ----------
    @staticmethod
    def load_zone_stats():
        try:
            with open(os.path.join(BASE, "zone_stats.json"), encoding="utf-8") as f:
                d = json.load(f)
            return d if d.get("version") == 1 and isinstance(d.get("maps"), dict) else None
        except Exception:
            return None

    def fetch_zone_stats(self):
        """โหลดไฟล์สถิติวงล่าสุด (ถ้าไฟล์ในเครื่องเก่ากว่า 2 วัน) — ยังไม่มีไฟล์บน GitHub ก็เงียบไว้"""
        path = os.path.join(BASE, "zone_stats.json")
        if not self.cfg.get("zone_use_stats", True): return
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < 2 * 86400: return

        def work():
            try:
                with urllib.request.urlopen(urllib.request.Request(ZSTATS_URL, headers=UA), timeout=20) as r:
                    raw = r.read()
                d = json.loads(raw.decode("utf-8"))
                if d.get("version") != 1 or not isinstance(d.get("maps"), dict): return
                with open(path + ".part", "wb") as f: f.write(raw)
                os.replace(path + ".part", path)
                self.q.put(("zstats", d))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def zstats_text(self):
        st = self.zstats
        if not st: return T("สถิติวง: ยังไม่มี (ยังไม่ได้เปิดระบบเก็บข้อมูล)")
        maps = st.get("maps", {})
        if self.map_name not in maps: return T("สถิติวง: ยังไม่มีข้อมูลแมพ {0}").format(self.map_name)
        n = sum(int(m.get("matches", 0)) for m in maps.values())
        return T("สถิติวง: {0} แมพ · {1} แมตช์ · ข้อมูลถึง {2}").format(len(maps), n, (st.get("date_range") or ["", "?"])[-1])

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
        self.phone_schedule()

    # ---------- จอที่สอง (iPhone) ----------
    def set_focus(self, kind):
        self.focus_kind = kind; self.focus_seq += 1

    def phone_schedule(self):
        """ส่งสถานะไป iPhone (รวบการเปลี่ยนแปลงที่ติดกันเป็นครั้งเดียว ภายใน ~16 ms)"""
        if self.phone and self.phone.clients and self._phone_job is None:
            self._phone_job = self.root.after(16, self.phone_push)

    def phone_push(self):
        self._phone_job = None
        if not self.phone: return
        v = f"{id(self.img)}-{self.W}" if self.img is not None else None
        if v != self._phone_img_v:  # ภาพแมพ/ภาพจับเปลี่ยน -> เตรียม JPEG ใหม่เบื้องหลัง
            self._phone_img_v = v
            if v: self.phone.prepare_image(v, self._pyr or [self.img])
        try:
            self.phone.publish(json.dumps(self.phone_state(v), ensure_ascii=False, separators=(",", ":")))
        except Exception:
            log_error(*sys.exc_info())

    def _focus_box(self, kind):
        """กรอบที่ iPhone ควรซูมไป (พิกเซลของภาพที่แสดง) หรือ None ถ้าไม่มีของให้ซูม"""
        m = self.mpp or 1.0
        pad = lambda b, f, mn: (lambda w, h, cx, cy: (cx - max(w, mn) / 2 * (1 + f), cy - max(h, mn) / 2 * (1 + f),
                                                      cx + max(w, mn) / 2 * (1 + f), cy + max(h, mn) / 2 * (1 + f)))(
            b[2] - b[0], b[3] - b[1], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        if kind == "jump" and self.target:
            jc = self.jump_calc()
            ps = [self.target] + ([jc["jump"]] if jc else [])
            r = (self.jparams()["dive"] / m) if self.mpp else 50
            xs = [q[0] for q in ps]; ys = [q[1] for q in ps]
            return pad((min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r), 0.25, 600 / m)
        if kind == "zone" and self.zones:
            cx, cy, R = min(self.zones, key=lambda z: z[2])[:3]
            return pad((cx - R, cy - R, cx + R, cy + R), 0.12, 0)
        if kind == "pts" and self.pts:
            ps = self.pts[-2:] if self.mode == "two" else self.pts
            xs = [q[0] for q in ps]; ys = [q[1] for q in ps]
            return pad((min(xs), min(ys), max(xs), max(ys)), 0.3, 400 / m)
        return None

    def phone_state(self, v):
        """ข้อมูลที่ iPhone ใช้วาด (พิกัด = พิกเซลของภาพที่แสดงบนคอม)"""
        kind = self.focus_kind
        box = self._focus_box(kind)
        if box is None:  # ของที่โฟกัสหายไป (เช่นย้อน) -> เลือกสิ่งที่ยังมีอยู่
            for kd in ("jump", "zone", "pts"):
                box = self._focus_box(kd)
                if box: kind = kd; break
        if box is None: kind, box = "map", (0, 0, self.W, self.H)
        zbox = self._focus_box("zone")
        if zbox: kind, box = "zone", zbox  # มีวงโซน -> iPhone ซูมแค่วงโซน (วงเล็กสุด = วงล่าสุด ซูมเข้าเรื่อยๆ ตามเฟส)
        info = [self.map_name]
        jc = self.jump_calc() if self.target else None
        if kind == "jump" and jc:
            info = [T("กระโดดตรงนี้ · ไป {0}").format(fmt(jc["glide"])),
                    (T("ดิ่ง {0:g} กม./ชม. (ก้มกล้องลง + W)").format(jc["speed"]) if jc["back"] > 0
                     else T("ร่อน {0:g} กม./ชม. (เงยกล้อง + W)").format(jc["gspeed"])) + " · " +
                    T("ดิ่งตรงลงเมื่อเหลือ {0}").format(fmt(jc["dive"]))]
        elif kind == "pts" and len(self.pts) > 1:
            ps = self.pts
            info = [fmt(sum(self.dist(ps[i - 1], ps[i]) for i in range(1, len(ps)))),
                    T("ช่วงล่าสุด  {0}   ·   {1}° {2}").format(fmt(self.dist(ps[-2], ps[-1])), round(self.bearing(ps[-2], ps[-1])),
                                                          DIRS[round(self.bearing(ps[-2], ps[-1]) / 45) % 8])]
        zc = self.zone_calc()
        picks, zinfo = [], []
        if zc:
            zinfo = [T("วงถัดไป ~{0}").format(fmt(zc["rn"] * self.mpp)) if zc["radii"] and self.mpp
                     else T("วงสุดท้าย — หดเป็นจุด")]
            if zc.get("move") and self.mpp:
                zinfo.append(T("ขยับจากกลางวงเดิมราว {0} (ไกลสุด {1})").format(fmt(zc["move"] * self.mpp), fmt(zc["a"] * self.mpp)))
            if kind == "zone": info = zinfo
            pk = self.zone_picks(zc)
            picks = [[q[1], q[2], zc["rn"], q[0] / pk[0][0]] for q in pk]
        seg = [fmt(self.dist(self.pts[i - 1], self.pts[i])) for i in range(1, len(self.pts))] if self.mpp else []
        return {"v": v, "W": self.W, "H": self.H, "mpp": self.mpp, "src": self.source,
                "pts": self.pts, "seg": seg, "plane": self.plane, "target": self.target,
                "jump": ({"x": jc["jump"][0], "y": jc["jump"][1], "fx": jc["foot"][0], "fy": jc["foot"][1],
                          "dive": jc["dive"] / self.mpp, "D": jc["D"] / self.mpp, "back": jc["back"] > 0} if jc else None),
                "zones": [list(z[:3]) for z in self.zones], "picks": picks,
                "marks": [[mk[0], mk[1], MARK_RGB.get(mk[2], ACCENT)] for mk in self.marks],
                "focus": {"kind": kind, "box": box, "seq": self.focus_seq}, "zonebox": zbox, "info": info, "zinfo": zinfo,
                "lbl": {"jump": T("กระโดด"), "target": T("จุดโดด"), "hint": T("แตะจอ = ซูมวงโซน")}}

    def phone_text(self):
        if not self.phone: return ""
        return f"{self.phone.url()}\n" + T("iPhone ที่ต่ออยู่: {0}").format(len(self.phone.clients))

    def set_phone(self, on):
        self.cfg["phone_on"] = bool(on); self.save()
        if on and not self.phone:
            try:
                tok = self.cfg.setdefault("phone_token", secrets.token_urlsafe(9)); self.save()
                self.phone = PhoneServer(tok, on_change=lambda: self.root.after(0, self.phone_connected))
                self.phone.start()
            except Exception as ex:
                self.phone = None; self.cfg["phone_on"] = False
                self.flash(T("เปิดไม่ได้: {0}").format(ex))
        elif not on and self.phone:
            self.phone.stop(); self.phone = None; self._phone_img_v = None
        self.refresh_phone_ui()

    def phone_connected(self):
        self._phone_img_v = None; self.phone_push(); self.refresh_phone_ui()

    def refresh_phone_ui(self):
        if not self.panel: return
        if self.phone:
            self.lbl_phone.config(text=self.phone_text())
            try:
                import qrcode
                q = qrcode.QRCode(border=2, box_size=4); q.add_data(self.phone.url()); q.make(fit=True)
                im = q.make_image(fill_color="black", back_color="white").get_image().convert("RGB")
                im = im.resize((int(150 * self.k), int(150 * self.k)), Image.NEAREST)
                self._qr_img = ImageTk.PhotoImage(im); self.lbl_qr.config(image=self._qr_img); self.lbl_qr.pack(anchor="w", pady=(int(6 * self.k), 0))
            except Exception:
                self.lbl_qr.pack_forget()
        else:
            self.lbl_phone.config(text=T("ครั้งแรก Windows อาจถามเรื่อง Firewall — กดอนุญาต (Private networks)")); self.lbl_qr.pack_forget()

    def flash(self, msg, warn=True):
        self._flash = (msg, time.time() + 5, warn)
        self.draw_hud(); self.root.after(5100, self.draw_hud)

    def notes(self):
        warn = []
        if self.hk_bad:
            warn.append(T("ตั้งปุ่มลัดไม่ได้ (มีโปรแกรมอื่นใช้อยู่): ") + ", ".join(self.hk_bad))
        if IS_WIN and not ADMIN:
            warn.append(T("ไม่ได้รันแบบ admin — ปุ่มลัดจะไม่ทำงานตอนอยู่ใน PUBG · ปิดแล้วเปิดใหม่ กด Yes ที่ UAC"))
        flash = None
        if self._flash and time.time() < self._flash[1]:
            flash = self._flash
        if self._dl:
            warn.append(self._dl)
        cap = self.cfg["hotkeys"].get("capture") or "-"
        if self._load_token:
            hint = T("กำลังโหลดภาพแมพ {0}…").format(self.map_name)
        elif self.source == "capture":
            hint = T("ภาพจับจอ {0}×{1} · {2}").format(self.W, self.H, self.map_name)
            if self._analyzing: hint += T(" · กำลังหาแมพและสเกล…")
            elif self.scale_src == "match": hint += T(" · รู้แมพและสเกลอัตโนมัติ")
            elif self.scale_src == "grid": hint += T(" · สเกลจากเส้นกริด ถ้าไม่ตรงกด {0}").format(self.kname('cal'))
            elif not self.mpp: hint += T(" · ยังไม่ได้ปรับสเกล ({0})").format(self.kname('cal'))
            elif self.cal_guess: hint += T(" · สเกลคำนวณจากแมพอื่น ถ้าไม่ตรงกด {0}").format(self.kname('cal'))
            hint += T(" · กด {0} กลับแมพเต็ม").format(self.kname('full_map'))
        elif self.source == "full":
            hint = T("{0} · {1}×{2} กม. · กด {3} ในเกมเพื่อจับแมพ").format(self.map_name, self.km(), self.km(), cap)
            if self.overlay_here() and self.overlay_on: hint = T("{0} · ซ้อนภาพจับจอไว้แล้ว · กด {1} จับใหม่").format(self.map_name, cap)
        else:
            hint = T("{0} · กริดเปล่า · กด {1} ในเกมเพื่อจับแมพ").format(self.map_name, cap)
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
        if self._fill_id: self.root.after_cancel(self._fill_id); self._fill_id = None
        self.cv.delete("all"); self._tiles = {}; self._map_cov = None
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
            self._map_lim = limit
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
        self._zh_on = bool(self.ensure_zheat(self.zone_calc()))
        self._compose(region, mx0, my0, fast)
        if self._photo is not None and (self._photo.width(), self._photo.height()) == (dw, dh):
            self._photo.paste(region)
        else:
            self._photo = ImageTk.PhotoImage(region)
        c.create_image(mx0 * s + tx, my0 * s + ty, image=self._photo, anchor="nw", tags="map")
        if self.img is not None: self._map_cov = (mx0 * s, my0 * s, mx0 * s + dw, my0 * s + dh)  # ส่วนที่วาดแล้ว (เทียบมุมแมพ)

    def _compose(self, region, mx0, my0, fast):
        """ของที่ผสมลงในภาพแมพ: ภาพจับ, heatmap, บลูโซน, กริด (ใช้ทั้งตอนวาดทั้งจอและแผ่นเล็กตอนลาก)"""
        if self.overlay_on and self.overlay_here():
            self._draw_overlay(region, mx0, my0, fast)
        if self._zh_on:
            self._draw_zheat(region, mx0, my0, fast)
        self._draw_bluezone(region, mx0, my0)
        if self.grid and self.mpp:
            self._draw_grid(region, mx0, my0)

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
        # วงโซน + คาดการณ์วงถัดไป
        zc = self.zone_calc()
        if zc:
            cx, cy, R = zc["cur"][:3]; gx, gy = X(cx), Y(cy); a, rn = zc["a"], zc["rn"]
            oval = lambda r, **kw: c.create_oval(gx - r * s, gy - r * s, gx + r * s, gy + r * s, tags=tg, **kw)
            if zc["prev"]:
                px_, py_, pr = zc["prev"][:3]
                c.create_oval(X(px_) - pr * s, Y(py_) - pr * s, X(px_) + pr * s, Y(py_) + pr * s,
                              outline="#1d5bff", width=3 * k, tags=tg)
            heat = bool(self._zheat and self._zheat[4] == "zone")
            sure = rn - a if zc["analytic"] and heat else 0  # พื้นที่ที่อยู่ในวงถัดไปแน่นอน (โหมด heatmap)
            if sure > 0:
                oval(sure, outline="#7fe0a0", fill="#7fe0a0", stipple="gray25", width=2 * k)
            ang = math.radians(40)
            for q, col in ((0.2, "#5f9c74"), (0.5, "#8fd3a4"), (0.9, "#c8f7d5")) if zc["analytic"] and heat else ():
                d = zone_contour(q, a, rn)
                if d <= max(sure, 0) + 1e-6 or d * s < 6 * k: continue
                oval(d, outline=col, width=1.5 * k, dash=(5, 4))
                self._pill(gx + d * s * math.cos(ang), gy - d * s * math.sin(ang), f"{q * 100:.0f}%", "#0d2414", col,
                           F(8, True), tg, padx=5, pady=1)
            picks = self.zone_picks(zc) if not heat else []
            if picks:  # วงที่คาดว่าจะไป 2–3 วง (คนละทิศ ไม่เอาตรงกลาง) — เส้นเข้มหนากว่า = โอกาสสูงกว่า
                rr = rn * s
                for j, (pr, qx, qy) in reversed(list(enumerate(picks))):
                    X1, Y1 = X(qx), Y(qy)
                    if j == 0:  # อันดับ 1: สว่าง หนา เส้นทึบ
                        c.create_oval(X1 - rr, Y1 - rr, X1 + rr, Y1 + rr, outline="#0d1014", width=5 * k, tags=tg)
                        c.create_oval(X1 - rr, Y1 - rr, X1 + rr, Y1 + rr, outline="#e6ffee", width=3 * k, tags=tg)
                    else:  # อันดับ 2–3: จาง บาง เส้นประ (อันดับ 3 จางกว่า)
                        t = min(1.0, pr / picks[0][0]) * (1.0 if j == 1 else 0.6)
                        c.create_oval(X1 - rr, Y1 - rr, X1 + rr, Y1 + rr, outline=mix_hex("#3a5646", "#9cc4aa", t),
                                      width=1.6 * k, dash=(8, 6), tags=tg)
            c.create_line(gx - 6 * k, gy, gx + 6 * k, gy, fill="#ffd166", width=1.5 * k, tags=tg)
            c.create_line(gx, gy - 6 * k, gx, gy + 6 * k, fill="#ffd166", width=1.5 * k, tags=tg)
            oval(R, outline="#0d1014", width=5 * k); oval(R, outline="white", width=2.5 * k)
            nr = fmt(rn * self.mpp) if self.mpp else f"{rn:.0f} px"
            self._pill(gx, gy + R * s, T("วงถัดไป ~{0}").format(nr) if zc["radii"] else T("วงสุดท้าย — หดเป็นจุด"),
                       "#0d2414", "#c8f7d5", F(9, True), tg)
            if len(zc["radii"]) > 1 and heat:  # วงสุดท้ายที่คาด (ขนาดตัวอย่าง วางไว้ที่จุดกลางวงขาว)
                oval(zc["radii"][-1], outline="#c8f7d5", width=1 * k, dash=(2, 4))
            if sure > 0 and sure * s > 30 * k:
                self._pill(gx, gy - sure * s, T("ปลอดภัยแน่นอน"), "#0d2414", "#7fe0a0", F(8, True), tg, padx=6, pady=1)
        for x, y in self.zone_pts:
            c.create_oval(X(x) - 5 * k, Y(y) - 5 * k, X(x) + 5 * k, Y(y) + 5 * k, outline="white", width=2.5 * k, tags=tg)

        # หมุดมาร์กที่เจอในภาพจับ
        for mx_, my_, col in self.marks:
            if self.target and math.hypot(mx_ - self.target[0], my_ - self.target[1]) * s < 4: continue
            gx, gy = X(mx_), Y(my_); r = 6 * k
            c.create_line(gx, gy, gx, gy - 10 * k, fill="#0d1014", width=3 * k, tags=tg)
            c.create_oval(gx - r, gy - 10 * k - r, gx + r, gy - 10 * k + r, fill=MARK_RGB.get(col, ACCENT),
                          outline="#0d1014", width=2 * k, tags=tg)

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
                    self._pill(gx, gy - rd, T("ดิ่งตรงลง {0}").format(fmt(self.jparams()['dive'])), "#3a0d10", "#ffb3b5", F(8, True), tg,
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
                self._pill(X(jx) - nx * 28 * k, Y(jy) - ny * 28 * k, T("กระโดดตรงนี้ · ไป {0}").format(fmt(jc['glide'])),
                           "#06212e", SKY, F(10, True), tg)
                if math.hypot(X(jx) - gx, Y(jy) - gy) > 170 * k:
                    self._pill((X(jx) + gx) / 2, (Y(jy) + gy) / 2, fmt(jc["glide"]), "white", DANGER, F(10, True), tg)
            for rr, w in ((13, 3), (6, 2.5)):
                c.create_oval(gx - rr * k, gy - rr * k, gx + rr * k, gy + rr * k, outline="#0d1014", width=(w + 2) * k, tags=tg)
                c.create_oval(gx - rr * k, gy - rr * k, gx + rr * k, gy + rr * k, outline=DANGER, width=w * k, tags=tg)
            c.create_oval(gx - 2 * k, gy - 2 * k, gx + 2 * k, gy + 2 * k, fill="white", outline="", tags=tg)
            self._pill(gx + nx * 30 * k, gy + ny * 30 * k, T("จุดโดด"), "white", DANGER, F(9, True), tg)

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
        TX = lambda *a, **kw: c.create_text(*a, tags=tg, **kw)

        # 1) การ์ดระยะ (มุมซ้ายบน)
        p = self.pts
        total = sum(self.dist(p[i - 1], p[i]) for i in range(1, len(p)))
        x, y = P, P
        items = [TX(x + 16 * k, y + 12 * k, text=T("ระยะรวม"), anchor="nw", fill=MUTED, font=F(9))]
        yy = c.bbox(items[-1])[3]
        items.append(TX(x + 14 * k, yy - 2 * k, text=fmt(total) if self.mpp else "–", anchor="nw", fill=TEXT, font=F(24, True)))
        yy = c.bbox(items[-1])[3]
        if len(p) > 1:
            b = self.bearing(p[-2], p[-1])
            items.append(TX(x + 16 * k, yy, anchor="nw", fill=TEXT, font=F(10, True),
                           text=T("ช่วงล่าสุด  {0}   ·   {1}° {2}").format(fmt(self.dist(p[-2], p[-1])), round(b), DIRS[round(b / 45) % 8])))
        elif self.mpp:
            items.append(TX(x + 16 * k, yy, anchor="nw", fill=MUTED, font=F(9), text=T("คลิกบนแมพเพื่อเริ่มวัด")))
        else:
            items.append(TX(x + 16 * k, yy, anchor="nw", fill=ACCENT, font=F(9, True), text=T("ต้องปรับสเกลก่อน ({0})").format(self.kname('cal'))))
        if len(self.plane) == 2 and self.mpp:
            yy = c.bbox(items[-1])[3] + 2 * k
            b = self.bearing(*self.plane)
            t = T("เส้นบิน มุ่ง {0}° {1}").format(round(b), DIRS[round(b / 45) % 8])
            items.append(TX(x + 16 * k, yy, anchor="nw", fill=SKY, font=F(10, True), text=t))
            if self.plane_auto and not self.zones:
                items.append(TX(x + 16 * k, c.bbox(items[-1])[3], anchor="nw", fill=MUTED, font=F(9),
                                text=T("{0} = สลับทิศเส้นบิน").format(self.kname("plane_flip"))))
            if not self.target:
                items.append(TX(x + 16 * k, c.bbox(items[-1])[3], anchor="nw", fill=MUTED, font=F(9),
                               text=T("{0} ที่จุดที่จะลง = คำนวณจุดกระโดด").format(self.kname('target_click', 'mouse'))))
        if self.target:
            jc = self.jump_calc()
            yy = c.bbox(items[-1])[3] + 6 * k
            c_ = c.create_line(x + 16 * k, yy, x + 200 * k - 16 * k, yy, fill=LINE, tags=tg); items.append(c_)
            items.append(TX(x + 16 * k, yy + 6 * k, anchor="nw", fill="#ff8a8d", font=F(10, True), text=T("จุดโดด")))
            yy = c.bbox(items[-1])[3]
            if not jc:
                lines = [(T("วาดเส้นบินก่อน (กด {0}) เพื่อคำนวณจุดกระโดด").format(self.kname('mode_plane')), MUTED)] if self.mpp else [(T("ต้องปรับสเกลก่อน ({0})").format(self.kname('cal')), ACCENT)]
            elif jc["back"] > 0:
                lines = [(T("ห่างเส้นบิน {0}").format(fmt(jc['perp'])), TEXT),
                         (T("กระโดดก่อนถึงจุดใกล้สุด {0}").format(fmt(jc['back'])), SKY),
                         (T("= ตอนจุดโดดห่าง {0} ({1})").format(fmt(jc['D']), self.map_name), MUTED),
                         (T("ดิ่ง {0:g} กม./ชม. (ก้มกล้องลง + W)").format(jc['speed']), ACCENT),
                         (T("ดิ่งตรงลงเมื่อเหลือ {0}").format(fmt(jc['dive'])), "#ffb3b5")]
            else:
                lines = [(T("ห่างเส้นบิน {0} (เกินระยะโดด {1})").format(fmt(jc['perp']), fmt(jc['D'])), TEXT),
                         (T("กระโดดที่จุดใกล้เส้นบินที่สุด แล้วร่อนไป"), SKY),
                         (T("ร่อน {0:g} กม./ชม. (เงยกล้อง + W)").format(jc['gspeed']), ACCENT),
                         (T("จนเหลือ {0} แล้วดิ่งตรงลง").format(fmt(jc['dive'])), "#ffb3b5")]
                if jc["perp"] > jc["gmax"]:
                    lines.append((T("ไกลเกิน {0} — อาจร่อนไปไม่ถึง").format(fmt(jc['gmax'])), WARN))
            for text, col in lines:
                items.append(TX(x + 16 * k, yy, anchor="nw", fill=col, font=F(9 if col == MUTED else 10, col != MUTED), text=text))
                yy = c.bbox(items[-1])[3]
        zc = self.zone_calc()
        if zc:
            yy = c.bbox(items[-1])[3] + 6 * k
            items.append(c.create_line(x + 16 * k, yy, x + 200 * k - 16 * k, yy, fill=LINE, tags=tg))
            items.append(TX(x + 16 * k, yy + 6 * k, anchor="nw", fill="#c8f7d5", font=F(10, True), text=T("วงโซน")))
            yy = c.bbox(items[-1])[3]
            cx, cy, R = zc["cur"][:3]; mp = self.mpp
            L = lambda v: fmt(v * mp) if mp else f"{v:.0f} px"
            heat = bool(self._zheat and self._zheat[4] == "zone")
            lines = [(T("วงขาว เฟส {0} · รัศมี {1}").format(zc["phase"], L(R)) if zc["phase"] else T("วงขาว รัศมี {0}").format(L(R)), TEXT)]
            if zc["src"] == "final":
                lines.append((T("วงสุดท้ายแล้ว — จะหดเป็นจุดในวงนี้ (ตามสถิติ)"), "#c8f7d5"))
            if zc["src"] != "final" and zc.get("cands"):
                ph_txt = T(" (เฟส {0})").format(zc["phase"] + 1) if zc["phase"] else ""
                lines.append((T("วงถัดไป{0} ~{1}").format(ph_txt, L(zc["rn"])), "#c8f7d5"))
                lines.append((T("ขยับจากกลางวงเดิมราว {0} (ไกลสุด {1})").format(L(zc["move"]), L(zc["a"])), TEXT))
                if zc.get("dirs") and zc["dirs"][0][1] < 1.3 / 8:  # ทิศที่มากสุดยังไม่ต่างจากสุ่มเท่าๆ กันชัดเจน
                    lines.append((T("ทุกทิศโอกาสพอๆ กัน"), MUTED))
            ss = zc.get("shift_src")
            if zc["src"] == "stats" and ss and ss[0] == "phase":
                lines.append((T("ระยะ/ทิศที่วงขยับ: สถิติเฟส {0} ({1} ครั้ง) · ขนาดวงจาก {2} แมตช์").format(ss[1], ss[2], zc["matches"]), MUTED))
            elif zc["src"] == "stats" and zc["shift"]:
                lines.append((T("ขนาดวงและทิศที่วงชอบขยับ จากสถิติ {0} แมตช์").format(zc["matches"]), MUTED))
            elif zc["src"] in ("stats", "table"):
                lines.append((T("ขนาดวงจากข้อมูลจริง · ตำแหน่งสุ่ม (ยังไม่มีสถิติแมพนี้)"), MUTED))
            if zc.get("water_gamma") and zc["radii"]:
                g_, from_stats = self.water_gamma()
                lines.append(((T("คิดเรื่องวงเลี่ยงน้ำแล้ว (ความแรง {0:g} จากสถิติ)") if from_stats
                               else T("คิดเรื่องวงเลี่ยงน้ำแล้ว (ความแรง {0:g} ค่าตั้งต้น)")).format(round(g_, 1)), MUTED))
            elif zc["measured"]:
                lines.append((T("วงถัดไป ~{0} (ย่อ ×{1:.2f} วัดจาก 2 วง)").format(L(zc["rn"]), zc["ratio"]), MUTED))
            elif zc["src"] == "default":
                lines.append((T("วงถัดไป ~{0} (ย่อ ×{1:.2f} ค่าตั้งต้น)").format(L(zc["rn"]), zc["ratio"]), MUTED))
            if heat: lines.append((T("สีเขียว = โอกาสอยู่ในวง · ชี้เมาส์ดู %"), MUTED))
            elif zc["radii"]: lines.append((T("วงประ = ตำแหน่งที่วงถัดไปน่าจะไปมากที่สุด · เส้นเข้มหนากว่า = โอกาสสูงกว่า"), MUTED))
            who = (T("จุดล่าสุด"), self.pts[-1]) if self.pts else ((T("จุดโดด"), self.target) if self.target else None)
            if who:
                d = math.hypot(who[1][0] - cx, who[1][1] - cy)
            if who and zc["radii"]:
                pr = self.zheat_at(*who[1]) if heat else None
                if pr is None and zc["samples"] is not None:  # จากจุดกลางที่สุ่มตามสถิติ
                    xs_, ys_ = zc["samples"]
                    pr = float(np.mean(np.hypot(xs_ - who[1][0], ys_ - who[1][1]) <= zc["rn"]))
                if pr is None: pr = zone_prob(d, zc["a"], zc["rn"])
                lines.append((T("{0}: โอกาสอยู่ในวงถัดไป {1:.0f}%").format(who[0], pr * 100), ACCENT))
            if who:
                lines.append(((T("ห่างขอบวงขาว {0} (อยู่ในวง)") if d <= R else T("อยู่นอกวงขาว {0}")).format(L(abs(R - d))),
                              TEXT if d <= R else WARN))
            if self.plane_auto and len(self.plane) == 2:
                lines.append((T("{0} = สลับทิศเส้นบิน").format(self.kname("plane_flip")), MUTED))
            if not zc["measured"] and zc["src"] == "default":
                lines.append((T("วาดวงฟ้า (วงเดิม) เพิ่ม = วัดอัตราย่อจริง"), MUTED))
            lines.append((T("Esc = ล้างวงโซน"), MUTED))
            for text, col in lines:
                items.append(TX(x + 16 * k, yy, anchor="nw", fill=col, font=F(9 if col == MUTED else 10, col != MUTED), text=text))
                yy = c.bbox(items[-1])[3]
        bb = c.bbox(*items)
        x1, y1 = max(bb[2] + 16 * k, x + 200 * k), bb[3] + 12 * k
        r = rrect(c, x, y, x1, y1, 12 * k, fill=HUD, outline=LINE, tags=tg); c.tag_lower(r, items[0])
        self._hits.append((x, y, x1, y1, "card"))

        # 1b) เครื่องมือวัด (ซ้าย) — ปุ่มใหญ่ มีไอคอน + ปุ่มลัด กดง่าย
        tools = [("path", T("หลายจุด"), "mode_path"), ("two", T("2 จุด"), "mode_two"),
                 ("plane", T("เส้นบิน"), "mode_plane"), ("zone", T("โซน"), "mode_zone")]
        bw_, bh_, gp, pd = 70 * k, 60 * k, 6 * k, 6 * k
        tot = len(tools) * bh_ + (len(tools) - 1) * gp + 2 * pd
        px0, py0 = P, max(y1 + 12 * k, ch / 2 - tot / 2)
        rrect(c, px0, py0, px0 + bw_ + 2 * pd, py0 + tot, 12 * k, fill=HUD, outline=LINE, tags=tg)
        self._hits.append((px0, py0, px0 + bw_ + 2 * pd, py0 + tot, "card"))
        for i, (md, label, act) in enumerate(tools):
            bx, by = px0 + pd, py0 + pd + i * (bh_ + gp)
            on, hv = self.mode == md, self._hover == "m:" + md
            if on or hv:
                rrect(c, bx, by, bx + bw_, by + bh_, 9 * k, fill=ACCENT if on else HOVER, outline="", tags=tg)
            fg = ON_ACCENT if on else TEXT
            self._tool_icon(md, bx + bw_ / 2, by + 22 * k, fg)
            TX(bx + bw_ / 2, by + bh_ - 12 * k, text=label, fill=fg, font=F(9, True))
            kt = self.kname(act)
            if kt: TX(bx + bw_ - 5 * k, by + 4 * k, text=kt, anchor="ne", fill=ON_ACCENT if on else MUTED, font=F(8, True))
            self._hits.append((bx, by, bx + bw_, by + bh_, "m:" + md))

        # 2) แถบเครื่องมือ (มุมขวาบน)
        hk = self.cfg["hotkeys"]
        btns = [("camera", glyph("camera"), "icon"), ("fit", glyph("fit"), "icon"), ("undo", glyph("undo"), "icon"),
                ("clear", glyph("clear"), "icon"), ("settings", glyph("settings"), "icon")]
        if self.source == "capture":  # หลังกดจับแมพ: ปุ่มกลับไปหน้าปกติ / วางบนแมพเต็ม
            btns = [("fullmap", T("วางบนแมพเต็ม") if self.overlay_ready() else T("← แมพเต็ม"), "text"), None] + btns
        elif self.overlay_here():
            btns = [("rawcap", T("← ภาพจับจอ"), "text"), ("ov", T("ภาพจับ"), "text"), None] + btns
        elif self._last_cap is not None and not self.overlay:  # สแกนไม่เจอตำแหน่ง: ยังเปิดดูภาพที่จับได้
            btns = [("rawcap", T("← ภาพจับจอ"), "text"), None] + btns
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
            active = name == "m:" + self.mode or (name == "settings" and self.panel_open) or (name == "ov" and self.overlay_on)
            hov = self._hover == name
            fg = TEXT if kind == "text" else "#c9d1da"
            if active:
                rrect(c, xx, by0 + ip, xx + w, by0 + ip + bh, 8 * k, fill=ACCENT, outline="", tags=tg); fg = ON_ACCENT
            elif hov:
                rrect(c, xx, by0 + ip, xx + w, by0 + ip + bh, 8 * k, fill=DANGER if name == "close" else HOVER,
                      outline="", tags=tg)
                fg = "white"
            TX(xx + w / 2, by0 + ip + bh / 2, text=label, fill=fg,
              font=(ICON, 11) if kind == "icon" and ICON else (F(12) if kind == "icon" else F(10, True)))
            self._hits.append((xx, by0 + ip, xx + w, by0 + ip + bh, name))
            if hov: tipx = xx + w / 2
            xx += w
        kn = self.kname
        tips = {"m:path": T("วัดหลายจุด ({0})").format(kn('mode_path')), "m:two": T("วัด 2 จุด ({0})").format(kn('mode_two')),
                "m:plane": T("วาดเส้นเครื่องบิน ({0})").format(kn('mode_plane')),
                "m:zone": (T("วางวงตามเฟส ({0}) · กด 1–8 เลือกเฟส").format(kn('mode_zone')) if self.phase_table()
                           else T("วาดวงโซน 3 จุดบนขอบวง ({0})").format(kn('mode_zone'))),
                "camera": T("จับภาพแมพจากจอ ({0})").format(hk.get('capture') or T("ไม่มีปุ่มลัด")), "fit": T("พอดีจอ ({0})").format(kn('fit')),
                "undo": T("ย้อน ({0} / {1})").format(kn('undo'), kn('undo_click', 'mouse')), "clear": T("ล้างจุด ({0})").format(kn('escape')),
                "settings": T("ตั้งค่า ({0})").format(kn('settings')),
                "fullmap": (T("วางภาพจับลงบนภาพแมพเต็ม {0} ({1})").format(self.map_name, kn('full_map')) if self.overlay_ready()
                            else T("กลับไปภาพแมพเต็ม {0} ({1})").format(self.map_name, kn('full_map'))),
                "rawcap": T("ดูภาพจับจอเต็มๆ"), "ov": T("แสดง/ซ่อนภาพจับจอที่ซ้อนบนแมพ"),
                "move": T("ลากเพื่อย้ายหน้าต่าง · ดับเบิลคลิก = เต็มจอ"), "min": T("ย่อหน้าต่าง"), "close": T("ปิดโปรแกรม")}
        if tipx is not None and self._hover in tips and not self.panel_open:
            t = TX(tipx, by1 + 10 * k, text=tips[self._hover], anchor="n", fill=TEXT, font=F(9))
            tb = c.bbox(t); shift = min(0, cw - P - (tb[2] + 8 * k))
            c.move(t, shift, 0); tb = c.bbox(t)
            r = rrect(c, tb[0] - 8 * k, tb[1] - 4 * k, tb[2] + 8 * k, tb[3] + 4 * k, 6 * k, fill="#000000", outline="", tags=tg)
            c.tag_lower(r, t)

        # 3) แถบแนะนำกลางจอ (ปรับสเกล / เส้นบิน)
        msg = None
        if self.cal_mode:
            msg = (T("ปรับสเกล: คลิกจุดที่ {0}/2  ·  2 จุดที่ห่างกัน {1} ม. (เช่นเส้นกริดใหญ่ 2 เส้นที่ติดกัน)  ·  {2} ยกเลิก").format(len(self.cal_pts) + 1, self.cal_m.get(), self.kname('escape')), ACCENT, ON_ACCENT)
        elif self.mode == "plane":
            msg = (T("เส้นบิน: คลิกจุดที่ {0}/2 บนเส้นเครื่องบิน  ·  จุดแรก = ด้านที่เครื่องบินมา").format(len(self.plane) + 1),
                   SKY, "#06212e")
        elif self.mode == "zone" and self.phase_table():
            ph = self.zone_phase_sel(); n = len(self.phase_table())
            msg = (T("วางวงเฟส {0} (รัศมี {1}) — เลื่อนให้ทับวงในเกมแล้วคลิก  ·  กด 1–{2} เปลี่ยนเฟส  ·  {3} ยกเลิก").format(
                ph, fmt(self.phase_radii_m()[ph - 1]), n, self.kname('escape')), "#c8f7d5", "#0d2414")
        elif self.mode == "zone":
            msg = (T("วงโซน: คลิกจุดที่ {0}/3 บนขอบวงขาว  ·  วาดอีกวง (วงฟ้า) เพื่อวัดอัตราย่อจริง").format(len(self.zone_pts) + 1),
                   "#c8f7d5", "#0d2414")
        if msg:
            bb = self._pill(cw / 2, by1 + (40 if self._hover in tips else 18) * k, msg[0], msg[2], msg[1], F(10, True), tg,
                            anchor="n", padx=14, pady=6)
            if self.mode == "zone" and self.phase_table():  # ปุ่มเลือกเฟส
                n = len(self.phase_table()); bw_, gap = 30 * k, 6 * k
                x0_ = cw / 2 - (n * bw_ + (n - 1) * gap) / 2; y0_ = bb[3] + 8 * k
                for i in range(1, n + 1):
                    xa = x0_ + (i - 1) * (bw_ + gap); sel = i == self.zone_phase_sel(); hv = self._hover == f"zph:{i}"
                    rrect(c, xa, y0_, xa + bw_, y0_ + 26 * k, 7 * k, fill=ACCENT if sel else ("#323a44" if hv else HUD),
                          outline=LINE, tags=tg)
                    TX(xa + bw_ / 2, y0_ + 13 * k, text=str(i), fill=ON_ACCENT if sel else TEXT, font=F(10, True))
                    self._hits.append((xa, y0_, xa + bw_, y0_ + 26 * k, f"zph:{i}"))

        # 4) ข้อความสถานะ (มุมซ้ายล่าง)
        warn, flash, hint = self.notes()
        lines = [(w, WARN) for w in warn]
        if flash: lines.append((flash[0], WARN if flash[2] else ACCENT))
        lines.append((f"{hint}  ·  v{VERSION}", MUTED))
        wrap = min(480 * k, cw * 0.55); yb = ch - P - 9 * k; its = []
        for text, col in reversed(lines):
            t = TX(P + 12 * k, yb, text=text, anchor="sw", fill=col, font=F(9, col != MUTED), width=wrap)
            its.append(t); yb = c.bbox(t)[1] - 3 * k
        nb = c.bbox(*its)
        r = rrect(c, P, nb[1] - 8 * k, nb[2] + 12 * k, ch - P, 10 * k, fill=HUD, outline=LINE, tags=tg)
        c.tag_lower(r, its[0])
        self._hits.append((P, nb[1] - 8 * k, nb[2] + 12 * k, ch - P, "card"))
        # ปุ่มด่วน (อัปเดตพร้อม / โหลดภาพแมพ) เหนือกล่องสถานะ
        pills = []
        if self._upd and self._upd[0] == "ready":
            pills.append(("restart", T("⟳  รีสตาร์ทเพื่อใช้เวอร์ชันใหม่ {0}").format(self._upd[1]), ACCENT, ON_ACCENT))
        if self._dl:
            pills.append(("dlstop", T("■  หยุดโหลดภาพแมพ"), HOVER, TEXT))
        else:
            miss = self.missing_maps()
            if miss and Image:
                pills.append(("dlmaps", T("⬇  โหลดภาพแมพทางการ ({0} แมพ ≈ {1} MB)").format(len(miss), len(miss) * 100), HOVER, TEXT))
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
            t = TX((xl + xr) / 2, yl - 6 * k, text=fmt(nice), anchor="s", fill=TEXT, font=F(9, True))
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
    def _tool_icon(self, kind, x, y, col):
        """ไอคอนเครื่องมือวาดด้วยเส้นบน canvas (ไม่ต้องพึ่งฟอนต์ไอคอน)"""
        c, k, tg = self.cv, self.k, "hud"
        if kind == "path":
            pts = [(x - 15 * k, y + 7 * k), (x - 5 * k, y - 6 * k), (x + 5 * k, y + 4 * k), (x + 15 * k, y - 7 * k)]
            c.create_line(*[v for p_ in pts for v in p_], fill=col, width=2.2 * k, tags=tg)
            for px_, py_ in pts: c.create_oval(px_ - 2.8 * k, py_ - 2.8 * k, px_ + 2.8 * k, py_ + 2.8 * k, fill=col, outline="", tags=tg)
        elif kind == "two":
            c.create_line(x - 14 * k, y + 7 * k, x + 14 * k, y - 7 * k, fill=col, width=2.2 * k, tags=tg)
            for px_, py_ in ((x - 14 * k, y + 7 * k), (x + 14 * k, y - 7 * k)):
                c.create_oval(px_ - 4 * k, py_ - 4 * k, px_ + 4 * k, py_ + 4 * k, fill=col, outline="", tags=tg)
        elif kind == "plane":
            c.create_line(x - 16 * k, y + 9 * k, x + 15 * k, y - 8 * k, fill=col, width=2.4 * k, dash=(5, 3), arrow="last",
                          arrowshape=(8 * k, 10 * k, 4 * k), tags=tg)
        else:
            c.create_oval(x - 12 * k, y - 12 * k, x + 12 * k, y + 12 * k, outline=col, width=2.2 * k, tags=tg)
            c.create_oval(x - 3 * k, y - 8 * k, x + 7 * k, y + 2 * k, outline=col, width=1.6 * k, dash=(3, 2), tags=tg)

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
        tk.Label(head, text=T("ตั้งค่า"), bg=PANEL, fg=TEXT, font=F(14, True)).pack(side="left")
        tk.Label(head, text=f"v{VERSION}", bg=HOVER, fg=MUTED, font=F(9, True), padx=int(6 * self.k)).pack(
            side="left", padx=int(8 * self.k), pady=(int(4 * self.k), 0))
        self.mkbtn(head, glyph("close"), lambda: self.toggle_settings(False), icon=True, bg=PANEL).pack(side="right")
        tabs = tk.Frame(p, bg=CARD); tabs.pack(fill="x", padx=int(16 * k), pady=(0, int(4 * k)))
        self.tab_lbls = {}
        for key, txt in (("map", T("แมพ")), ("jump", T("การโดด")), ("keys", T("ปุ่มลัด")), ("gen", T("ทั่วไป"))):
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
        self.section(f, T("เลือกแมพ"))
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
        for i, (t, cmd) in enumerate(((T("จับภาพจากจอ"), self.capture), (T("ภาพแมพเต็ม"), self.load_map),
                                       (T("เปิดไฟล์…"), self.open_file))):
            self.mkbtn(row, t, cmd).pack(side="left", fill="x", expand=True, padx=(0 if i == 0 else int(3 * k), 0))
        row2 = tk.Frame(f, bg=PANEL); row2.pack(fill="x", pady=(int(4 * k), 0))
        self.btn_dl = self.mkbtn(row2, "", lambda: self.stop_download() if self._dl else self.download_maps())
        self.btn_dl.pack(side="left", fill="x", expand=True)
        self.btn_dl1 = self.mkbtn(row2, "", lambda: self.download_maps([self.map_name]))
        self.lbl_dl = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=F(9), justify="left", wraplength=int(320 * k))
        self.lbl_dl.pack(anchor="w")

        self.section(f, T("สเกล"))
        box = tk.Frame(f, bg=CARD); box.pack(fill="x")
        self.lbl_scale = tk.Label(box, text="", bg=CARD, fg=TEXT, font=F(10), justify="left", anchor="w",
                                  wraplength=int(310 * k))
        self.lbl_scale.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(8 * k)))
        r = tk.Frame(box, bg=CARD); r.pack(fill="x", padx=int(12 * k), pady=(0, int(12 * k)))
        self.btn_cal = self.mkbtn(r, T("ปรับสเกล"), self.toggle_cal, bg=HOVER); self.btn_cal.pack(side="left")
        tk.Label(r, text=T("ม."), bg=CARD, fg=MUTED, font=F(10)).pack(side="right")
        tk.Entry(r, textvariable=self.cal_m, width=6, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                 font=F(11, True), justify="center", highlightthickness=1, highlightbackground=LINE,
                 highlightcolor=ACCENT).pack(side="right", padx=(0, int(6 * k)), ipady=int(4 * k))
        tk.Label(r, text=T("ระยะจริง"), bg=CARD, fg=MUTED, font=F(10)).pack(side="right", padx=(0, int(6 * k)))

        self.section(f, T("ภาพจับจอ (F8)"))
        boxc = tk.Frame(f, bg=CARD); boxc.pack(fill="x")
        self._swrow(boxc, T("รู้แมพและสเกลอัตโนมัติ"),
                    T("หาเส้นกริดในภาพเพื่อคำนวณสเกล และเทียบกับภาพแมพเพื่อรู้ว่าเป็นแมพไหน (ต้องมีภาพแมพ)"),
                    lambda: self.cfg["auto_detect"], lambda v: (self.cfg.__setitem__("auto_detect", bool(v)), self.save()))
        self._swrow(boxc, T("วาดลงบนแมพของโปรแกรม"),
                    T("เมื่อรู้ตำแหน่งแล้ว จะไปที่แมพเต็มของโปรแกรม (คมกว่า) แล้ววาดเส้นบิน วงโซน และมาร์กที่หาเจอให้ใหม่ ไม่ใช้ภาพจากเกม"),
                    lambda: self.cfg["auto_overlay"], lambda v: (self.cfg.__setitem__("auto_overlay", bool(v)), self.save()))
        self._swrow(boxc, T("ซ้อนภาพจากเกมไว้ด้วย"),
                    T("ปกติปิดไว้ · เปิดเมื่ออยากเทียบกับภาพจริงในเกม (ปุ่ม \"ภาพจับ\" บนแถบบนก็เปิด/ปิดได้)"),
                    lambda: self.cfg["show_capture"], lambda v: (self.cfg.__setitem__("show_capture", bool(v)), self.save(),
                                                                setattr(self, "overlay_on", bool(v)), self.update()))
        self._swrow(boxc, T("วาดเส้นบิน มาร์ก และวงให้อัตโนมัติ"),
                    T("หาเส้นบิน หมุดมาร์กสีทีม และวงขาว/วงฟ้าในภาพที่จับ แล้ววาดเครื่องมือให้ตรงตำแหน่งบนแมพจริง (ถ้าทิศเส้นบินผิด กด R)"),
                    lambda: self.cfg["auto_tools"], lambda v: (self.cfg.__setitem__("auto_tools", bool(v)), self.save()))
        ro = tk.Frame(boxc, bg=CARD); ro.pack(fill="x", padx=int(12 * k), pady=(int(2 * k), int(12 * k)))
        tk.Label(ro, text=T("ความทึบภาพจับ"), bg=CARD, fg=MUTED, font=F(10)).pack(side="left")
        self.lbl_ov_alpha = tk.Label(ro, text="", bg=CARD, fg=TEXT, font=F(10, True), width=4, anchor="e")
        self.lbl_ov_alpha.pack(side="right")
        self.slider_ov = Slider(ro, lambda: self.cfg["overlay_alpha"], self.set_overlay_alpha, k, CARD, int(160 * k))
        self.slider_ov.pack(side="right", padx=(int(8 * k), int(6 * k)))

        self.section(f, T("วงโซน"))
        boxz = tk.Frame(f, bg=CARD); boxz.pack(fill="x")
        rz = tk.Frame(boxz, bg=CARD); rz.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(4 * k)))
        tk.Label(rz, text=T("อัตราย่อวงถัดไป"), bg=CARD, fg=TEXT, font=F(10, True)).pack(side="left")
        tk.Entry(rz, textvariable=self.zone_ratio_var, width=6, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                 font=F(11, True), justify="center", highlightthickness=1, highlightbackground=LINE,
                 highlightcolor=ACCENT).pack(side="right", ipady=int(3 * k))
        tk.Label(boxz, text=T("ขนาดวงถัดไป = วงขาว × ค่านี้ (ใช้เมื่อวาดวงเดียว) · ถ้าวาดวงฟ้าเดิมด้วย จะใช้อัตราที่วัดได้แทน\n"
                              "สมมติว่าศูนย์กลางวงถัดไปสุ่มได้ทุกที่ที่วงยังอยู่ในวงขาวทั้งวง (ยังไม่คิดเรื่องน้ำ)"),
                 bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(310 * k)).pack(
            anchor="w", padx=int(12 * k), pady=(0, int(6 * k)))
        self._swrow(boxz, T("แผนที่โอกาส (heatmap)"), T("แสดงโอกาสเป็นสีบนแมพแทนการวาดวงที่คาด ชี้เมาส์ดูเปอร์เซ็นต์"),
                    lambda: self.cfg["zone_heatmap"], lambda v: (self.cfg.__setitem__("zone_heatmap", bool(v)), self.save(), self.update()))
        rh = tk.Frame(boxz, bg=CARD); rh.pack(fill="x", padx=int(12 * k), pady=(0, int(6 * k)))
        tk.Label(rh, text=T("ความเข้ม heatmap"), bg=CARD, fg=MUTED, font=F(10)).pack(side="left")
        self.lbl_z_alpha = tk.Label(rh, text="", bg=CARD, fg=TEXT, font=F(10, True), width=4, anchor="e")
        self.lbl_z_alpha.pack(side="right")
        self.slider_z = Slider(rh, lambda: self.cfg["zone_alpha"], self.set_zone_alpha, k, CARD, int(160 * k))
        self.slider_z.pack(side="right", padx=(int(8 * k), int(6 * k)))
        re_ = tk.Frame(boxz, bg=CARD); re_.pack(fill="x", padx=int(12 * k), pady=(int(4 * k), 0))
        tk.Label(re_, text=T("ชิดขอบวงเดิม"), bg=CARD, fg=TEXT, font=F(10, True)).pack(side="left")
        self.lbl_z_edge = tk.Label(re_, text="", bg=CARD, fg=TEXT, font=F(10, True), width=4, anchor="e")
        self.lbl_z_edge.pack(side="right")
        self.slider_edge = Slider(re_, lambda: self.cfg["zone_edge"], self.set_zone_edge, k, CARD, int(150 * k))
        self.slider_edge.pack(side="right", padx=(int(8 * k), int(6 * k)))
        tk.Label(boxz, text=T("เพิ่มโอกาสที่วงถัดไปอยู่ใกล้/ชิดขอบวงเดิม (0% = ตามสถิติจริง ซึ่งวงมักค่อนมาทางกลาง)"),
                 bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(310 * k)).pack(
            anchor="w", padx=int(12 * k), pady=(0, int(4 * k)))
        self._swrow(boxz, T("วงเลี่ยงน้ำ"),
                    T("ตำแหน่งที่วงจะทับน้ำเยอะมีโอกาสน้อยลง (ดูน้ำจากสีภาพแมพ) ความแรงปรับตามสถิติจริงเมื่อมีข้อมูลพอ"),
                    lambda: self.cfg["zone_water"], lambda v: (self.cfg.__setitem__("zone_water", bool(v)), self.save(), self.update()))
        self._swrow(boxz, T("ใช้สถิติวงจากแมตช์จริง"),
                    T("ขนาดวงแต่ละเฟสและทิศที่วงชอบขยับ จากแมตช์จริงย้อนหลัง (PUBG API) โหลดอัตโนมัติเมื่อมีไฟล์ใหม่"),
                    lambda: self.cfg["zone_use_stats"], lambda v: (self.cfg.__setitem__("zone_use_stats", bool(v)), self.save(),
                                                                  self.fetch_zone_stats(), self.update()))
        self._swrow(boxz, T("จุดที่วงสุดท้ายชอบไป (ก่อนโดด)"), T("แสดงบนแมพเต็มเมื่อยังไม่ได้วาดวง ใช้วางแผนจุดลง"),
                    lambda: self.cfg["zone_final_heat"], lambda v: (self.cfg.__setitem__("zone_final_heat", bool(v)), self.save(), self.update()))
        self.lbl_zstats = tk.Label(boxz, text="", bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(310 * k))
        self.lbl_zstats.pack(anchor="w", padx=int(12 * k), pady=(0, int(10 * k)))

        self.lbl_jump_sec = self.section(f, T("จุดโดด"))
        box3 = tk.Frame(f, bg=CARD); box3.pack(fill="x")
        self.lbl_jump_sum = tk.Label(box3, text="", bg=CARD, fg=TEXT, font=F(10), justify="left", anchor="w",
                                     wraplength=int(310 * k))
        self.lbl_jump_sum.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(6 * k)))
        r3 = tk.Frame(box3, bg=CARD); r3.pack(fill="x", padx=int(12 * k), pady=(0, int(12 * k)))
        self.mkbtn(r3, T("ปรับค่าการโดด…"), lambda: self.show_tab("jump"), bg=HOVER).pack(side="left")

        self.section(f, T("กริด"))
        box2 = tk.Frame(f, bg=CARD); box2.pack(fill="x")
        r1 = tk.Frame(box2, bg=CARD); r1.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), int(6 * k)))
        self.lbl_grid = tk.Label(r1, text="", bg=CARD, fg=TEXT, font=F(10, True)); self.lbl_grid.pack(side="left")
        sw = Switch(r1, lambda: self.grid, self.set_grid, k, CARD); sw.pack(side="right"); self.switches.append(sw)
        r2 = tk.Frame(box2, bg=CARD); r2.pack(fill="x", padx=int(12 * k), pady=(0, int(12 * k)))
        tk.Label(r2, text=T("ความเข้ม"), bg=CARD, fg=MUTED, font=F(10)).pack(side="left")
        self.lbl_alpha = tk.Label(r2, text="", bg=CARD, fg=TEXT, font=F(10, True), width=4, anchor="e")
        self.lbl_alpha.pack(side="right")
        self.slider = Slider(r2, lambda: self.cfg["grid_alpha"], self.set_grid_alpha, k, CARD, int(190 * k))
        self.slider.pack(side="right", padx=(int(8 * k), int(6 * k)))
        return f

    def _swrow(self, box, title, desc, get, set_):
        k = self.k
        r = tk.Frame(box, bg=CARD); r.pack(fill="x", padx=int(12 * k), pady=int(9 * k))
        sw = Switch(r, get, set_, k, CARD); sw.pack(side="right", anchor="n"); self.switches.append(sw)
        t = tk.Frame(r, bg=CARD); t.pack(side="left", fill="x", expand=True)
        tk.Label(t, text=title, bg=CARD, fg=TEXT, font=F(10, True), anchor="w").pack(anchor="w")
        tk.Label(t, text=desc, bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w",
                 wraplength=int(250 * k)).pack(anchor="w")

    def build_jump_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.section(f, T("เลือกแมพที่จะปรับ"))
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
            tk.Label(top, text=T(label), bg=CARD, fg=TEXT, font=F(10, True)).pack(side="left")
            tk.Label(top, text=T(unit), bg=CARD, fg=MUTED, font=F(9), width=6, anchor="w").pack(side="right")
            tk.Entry(top, textvariable=self.jump_vars[f_], width=7, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                     relief="flat", font=F(11, True), justify="center", highlightthickness=1, highlightbackground=LINE,
                     highlightcolor=ACCENT).pack(side="right", padx=(0, int(6 * k)), ipady=int(3 * k))
            tk.Label(r, text=T(desc), bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w",
                     wraplength=int(300 * k)).pack(anchor="w")
        r = tk.Frame(f, bg=PANEL); r.pack(fill="x", pady=(int(10 * k), 0))
        self.mkbtn(r, T("คืนค่าเริ่มต้นแมพนี้"), lambda: self.reset_jump(False)).pack(side="left", fill="x", expand=True)
        self.mkbtn(r, T("คืนค่าทุกแมพ"), lambda: self.reset_jump(True)).pack(side="left", fill="x", expand=True, padx=(int(4 * k), 0))
        tk.Label(f, text=T("ค่าเริ่มต้นมาจากไกด์ชุมชน (2022) ไม่ใช่ค่าทางการ — ควรลองในโหมดฝึกแล้วปรับให้ตรงกับที่ใช้จริง\nDeston / Rondo ยังไม่มีข้อมูล ใช้ค่าเดียวกับ Erangel\nวิธีคำนวณ: ถ้าจุดลงห่างเส้นบินน้อยกว่าระยะเริ่มโดด จะกระโดดก่อนถึงจุดใกล้สุด ให้ห่างจุดลงเท่าระยะเริ่มโดดพอดี ถ้าไกลกว่า จะกระโดดที่จุดใกล้สุดแล้วร่อน"),
                 bg=PANEL, fg=MUTED, font=F(9), justify="left", wraplength=int(320 * k)).pack(anchor="w", pady=(int(10 * k), 0))
        return f

    def set_jump_edit(self, name):
        self.jump_edit = name; self.load_jump_vars(); self.refresh_panel()

    def refresh_jump_summary(self):
        if not self.panel: return
        p = self.jparams()
        self.lbl_jump_sum.config(text=T("{0}: โดดเมื่อห่างจุดลง {1} · ดิ่ง {2:g} กม./ชม.\nร่อน {3:g} กม./ชม. · ดิ่งตรงลงเมื่อเหลือ {4} · ร่อนไกลสุด {5}").format(self.map_name, fmt(p['jump']), p['speed'], p['glide_speed'], fmt(p['dive']), fmt(p['glide'])))

    def build_keys_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.chips = {}  # (กลุ่ม, action) -> ช่องแสดงปุ่ม
        tk.Label(f, text=T("คลิกช่อง แล้วกดปุ่มที่ต้องการ (กด Ctrl / Alt / Shift ค้างไว้ได้)\nBackspace = ไม่ใช้  ·  Esc = ยกเลิก"),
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
                tk.Label(r, text=T(label), bg=CARD, fg=TEXT, font=F(10, True)).pack(side="left")
                chip = tk.Label(r, text="", bg=PANEL, fg=TEXT, font=F(10, True), width=13, pady=int(4 * k),
                                cursor="hand2", highlightthickness=1, highlightbackground=LINE)
                chip.pack(side="right")
                chip.bind("<ButtonPress>", lambda e, g=group, a=a: self.chip_press(e, g, a))
                self.chips[(group, a)] = chip
            if note:
                tk.Label(f, text=note, bg=PANEL, fg=MUTED, font=F(9), justify="left",
                         wraplength=int(320 * k)).pack(anchor="w", pady=(int(4 * k), 0))
        group_box(T("ปุ่มลัดทั่วระบบ (ใช้ได้ขณะอยู่ในเกม)"), "hotkeys", ACTIONS,
                  T("ปุ่มที่ตั้งตรงนี้จะใช้ในเกมไม่ได้ ควรเลือกปุ่มที่เกมไม่ใช้"))
        group_box(T("ปุ่มในโปรแกรม (เมื่อหน้าต่างโปรแกรมโฟกัสอยู่)"), "keys", KEY_ACTIONS)
        group_box(T("เมาส์"), "mouse", MOUSE_ACTIONS,
                  T("คลิกซ้ายที่ช่อง แล้วคลิกที่ช่องเดิมอีกครั้งด้วยปุ่มที่ต้องการ (คลิกขวา / คลิกกลาง / Ctrl·Shift·Alt + คลิก)\nคลิกซ้าย = ปักจุด · ลาก = เลื่อน · ล้อเมาส์ = ซูม (ไม่เปลี่ยน)"))
        r = tk.Frame(f, bg=PANEL); r.pack(fill="x", pady=(int(12 * k), 0))
        self.mkbtn(r, T("คืนค่าเริ่มต้นทั้งหมด"), self.reset_keys).pack(side="left")
        return f

    def build_gen_tab(self, parent):
        k = self.k; f = tk.Frame(parent, bg=PANEL)
        self.section(f, "ภาษา / Language")
        lr = tk.Frame(f, bg=CARD); lr.pack(fill="x")
        for code, txt in (("th", "ไทย"), ("en", "English")):
            b = self.mkbtn(lr, txt, lambda c=code: self.set_lang(c), primary=(LANG == code), bg=CARD)
            b.pack(side="left", fill="x", expand=True, padx=int(4 * k), pady=int(4 * k))
        self.section(f, T("หน้าต่าง"))
        box = tk.Frame(f, bg=CARD); box.pack(fill="x")

        def swrow(title, desc, get, set_):
            r = tk.Frame(box, bg=CARD); r.pack(fill="x", padx=int(12 * k), pady=int(9 * k))
            sw = Switch(r, get, set_, k, CARD); sw.pack(side="right", anchor="n"); self.switches.append(sw)
            t = tk.Frame(r, bg=CARD); t.pack(side="left", fill="x", expand=True)
            tk.Label(t, text=title, bg=CARD, fg=TEXT, font=F(10, True), anchor="w").pack(anchor="w")
            d = tk.Label(t, text=desc, bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(250 * k))
            d.pack(anchor="w")
            return d
        swrow(T("อยู่บนสุดเสมอ"), T("หน้าต่างลอยอยู่เหนือเกม (ใช้กับโหมดจอ Borderless)"),
              lambda: self.cfg["topmost"], self.set_topmost)
        swrow(T("ซ่อนแถบหัวหน้าต่าง"), T("แสดงแต่แมพ · ย้ายหน้าต่างด้วยไอคอนลูกศร 4 ทางมุมขวาบน (ดับเบิลคลิก = เต็มจอ) · ปรับขนาดที่มุมขวาล่าง"),
              lambda: self.cfg["frameless"], self.set_frameless)
        self.lbl_admin = swrow(T("เปิดแบบ admin อัตโนมัติ"), "", lambda: self.cfg["run_as_admin"], self.set_admin)
        self.section(f, T("จอที่สอง (iPhone)"))
        boxp = tk.Frame(f, bg=CARD); boxp.pack(fill="x")
        self._swrow(boxp, T("เปิดให้ iPhone ดูแมพ"),
                    T("iPhone ต่อ Wi-Fi เดียวกับคอม แล้วสแกน QR · ซูมตามที่ทำอยู่ (จุดโดด / วงโซน / 2 จุด) · แตะจอ = ซูมวงโซน"),
                    lambda: self.cfg["phone_on"], self.set_phone)
        pp = tk.Frame(boxp, bg=CARD); pp.pack(fill="x", padx=int(12 * k), pady=(0, int(10 * k)))
        self.lbl_phone = tk.Label(pp, text="", bg=CARD, fg=TEXT, font=F(9, True), justify="left", anchor="w", wraplength=int(310 * k))
        self.lbl_phone.pack(anchor="w")
        self.lbl_qr = tk.Label(pp, bg=CARD, bd=0)
        self.root.after(0, self.refresh_phone_ui)
        self.section(f, T("อัปเดต"))
        box2 = tk.Frame(f, bg=CARD); box2.pack(fill="x")
        ru = tk.Frame(box2, bg=CARD); ru.pack(fill="x", padx=int(12 * k), pady=(int(9 * k), int(4 * k)))
        sw = Switch(ru, lambda: self.cfg["auto_update"], self.set_auto_update, k, CARD)
        sw.pack(side="right", anchor="n"); self.switches.append(sw)
        tu = tk.Frame(ru, bg=CARD); tu.pack(side="left", fill="x", expand=True)
        tk.Label(tu, text=T("อัปเดตอัตโนมัติ"), bg=CARD, fg=TEXT, font=F(10, True), anchor="w").pack(anchor="w")
        tk.Label(tu, text=T("ตรวจตอนเปิดโปรแกรม ถ้ามีเวอร์ชันใหม่จะโหลดและตรวจไฟล์ให้ เปิดครั้งหน้าก็เป็นตัวใหม่"),
                 bg=CARD, fg=MUTED, font=F(9), justify="left", anchor="w", wraplength=int(250 * k)).pack(anchor="w")
        ru2 = tk.Frame(box2, bg=CARD); ru2.pack(fill="x", padx=int(12 * k), pady=(int(4 * k), int(10 * k)))
        self.mkbtn(ru2, T("ตรวจหาอัปเดตตอนนี้"), lambda: self.check_update(manual=True), bg=HOVER).pack(side="left")
        self.lbl_upd = tk.Label(ru2, text="", bg=CARD, fg=MUTED, font=F(9), justify="left", wraplength=int(150 * k))
        self.lbl_upd.pack(side="left", padx=int(8 * k))
        self.section(f, T("ไฟล์"))
        r = tk.Frame(f, bg=PANEL); r.pack(fill="x")
        self.mkbtn(r, T("เปิดโฟลเดอร์ maps"), self.open_maps_dir).pack(side="left")
        tk.Label(f, text=T("PUBG Map Ruler v{0}  ·  ไม่แตะตัวเกม ใช้แค่ภาพหน้าจอ").format(VERSION), bg=PANEL, fg=MUTED,
                 font=F(9)).pack(anchor="w", pady=(int(14 * k), 0))
        tk.Label(f, text="PUBG, PLAYERUNKNOWN'S BATTLEGROUNDS and all related logos are trademarks of "
                         "PUBG Corporation or its affiliates.", bg=PANEL, fg=MUTED, font=F(8), justify="left",
                 wraplength=int(320 * k)).pack(anchor="w", pady=(int(6 * k), 0))
        return f

    def refresh_panel(self):
        if not self.panel or not self.panel_open: return
        self.refresh_cards()
        km = self.km()
        if self.source == "full":
            t = T("ภาพแมพเต็ม {0} {1}×{2} กม.\nสเกลอัตโนมัติ · 1 ช่องใหญ่ = 1 กม.").format(self.map_name, km, km)
        elif self.source == "blank":
            t = T("กริดเปล่า {0} {1}×{2} กม. · สเกลอัตโนมัติ").format(self.map_name, km, km)
        else:
            t = T("ภาพจับจอ {0}×{1} · {2}\n").format(self.W, self.H, self.map_name)
            if not self.mpp: t += T("ยังไม่ได้ปรับสเกล — กดปรับสเกลแล้วคลิก 2 จุด")
            else: t += T("1 พิกเซล = {0:.2f} ม.").format(self.mpp) + {"guess": T("  (คำนวณจากแมพอื่น)"), "match": T("  (อัตโนมัติ: ตรวจพบแมพ)"),
                                                         "grid": T("  (อัตโนมัติ: จากเส้นกริด)")}.get(self.scale_src, "")
        self.lbl_scale.config(text=t)
        self.style_btn(self.btn_cal, self.cal_mode)
        self.btn_cal.config(text=T("ปรับสเกล ({0})").format(self.kname('cal')))
        self.lbl_grid.config(text=T("แสดงกริด 1 กม. / 100 ม.  ({0})").format(self.kname('grid')))
        self.lbl_jump_sec.config(text=T("จุดโดด  ({0})").format(self.kname('target_click', 'mouse')))
        self.refresh_jump_summary(); self.refresh_dl_label()
        for name, l in self.jump_chips.items():
            l.config(bg=ACCENT if name == self.jump_edit else CARD, fg=ON_ACCENT if name == self.jump_edit else TEXT)
        self.lbl_jump_title.config(text=T("ค่าการโดด — {0} ({1}×{2} กม.)").format(self.jump_edit, KM[self.jump_edit], KM[self.jump_edit]))
        for sw in self.switches: sw.draw()
        self.slider.draw(); self.lbl_alpha.config(text=f"{round(self.cfg['grid_alpha'] * 100)}%")
        self.slider_ov.draw(); self.lbl_ov_alpha.config(text=f"{round(self.cfg['overlay_alpha'] * 100)}%")
        self.slider_z.draw(); self.lbl_z_alpha.config(text=f"{round(self.cfg['zone_alpha'] * 100)}%")
        self.slider_edge.draw(); self.lbl_z_edge.config(text=f"{round(self.cfg['zone_edge'] * 100)}%")
        if self.phone: self.lbl_phone.config(text=self.phone_text())
        self.lbl_zstats.config(text=self.zstats_text())
        for (g, a), chip in self.chips.items():
            spec = self.cfg[g].get(a, "")
            if self._listening == (g, a):
                chip.config(text=T("คลิกที่นี่…") if g == "mouse" else T("กดปุ่ม…"), bg=ACCENT, fg=ON_ACCENT)
            else:
                bad = g == "hotkeys" and spec in self.hk_bad
                chip.config(text=spec_text(spec), bg=PANEL, fg=WARN if bad else (TEXT if spec else MUTED))
        self.lbl_admin.config(text=T("จำเป็นเพื่อให้ปุ่มลัดทำงานใน PUBG (เกมรันแบบ admin)\nตอนนี้: ")
                                   + ("admin ✓" if ADMIN else T("ไม่ใช่ admin — มีผลเมื่อเปิดโปรแกรมครั้งหน้า")))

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
            d.text((cs // 2, cs // 2 - int(6 * k)), T("ยังไม่มีภาพ"), font=pil_font(int(10 * k), False), fill=(160, 170, 180, 255), anchor="mm")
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
            tp, gp, wp = os.path.join(THUMB_DIR, name + ".jpg"), match_cache_path(name), water_cache_path(name)
            old = lambda f: not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(src)
            nt, ng, nw = old(tp), np is not None and old(gp), np is not None and old(wp)
            if nt or ng or nw: todo.append((name, src, tp, gp, wp, nt, ng, nw))
        if not todo: return

        def work():
            os.makedirs(THUMB_DIR, exist_ok=True)
            for name, src, tp, gp, wp, nt, ng, nw in todo:
                try:
                    im = Image.open(src).convert("RGB")
                    if ng: make_match_image(im, KM[name]).save(gp)  # สำหรับเทียบหาแมพจากภาพจับจอ
                    if nw:  # mask น้ำ สำหรับวงเลี่ยงน้ำ
                        make_water_mask(im).save(wp); self.q.put(("water", name))
                    if nt:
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
        if not self._dl and self.map_name in miss and len(miss) > 1:
            self.btn_dl1.config(text=T("เฉพาะ {0}").format(self.map_name)); self.btn_dl1.pack(side="left", padx=(int(4 * self.k), 0))
        else:
            self.btn_dl1.pack_forget()
        if self._dl:
            self.btn_dl.config(text=T("หยุดโหลดภาพแมพ")); self.lbl_dl.config(text=self._dl, fg=ACCENT)
        elif miss:
            self.btn_dl.config(text=T("⬇  โหลดภาพแมพที่ยังไม่มี ({0} แมพ ≈ {1} MB)").format(len(miss), len(miss) * 100))
            self.lbl_dl.config(text=T("ภาพแมพทางการจาก github.com/pubg/api-assets (8192×8192)"), fg=MUTED)
        else:
            self.btn_dl.config(text=T("✓  มีภาพแมพครบทุกแมพแล้ว")); self.lbl_dl.config(text="", fg=MUTED)

    def stop_download(self):
        self._dl_cancel = True

    def download_maps(self, names=None):
        miss = self.missing_maps()
        names = [n for n in (names or miss) if n in miss]
        names.sort(key=lambda n: n != self.map_name)  # แมพที่เลือกอยู่โหลดก่อน
        if self._dl or not names: return
        if self.dl_card: self.dl_card.destroy(); self.dl_card = None
        self.cfg["maps_prompted"] = True
        self._dl_cancel = False
        self._dl = T("กำลังเริ่มโหลดภาพแมพ {0} แมพ…").format(len(names)); self.draw_hud(); self.refresh_dl_label()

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
                                    self.q.put(("dl", T("กำลังโหลดภาพแมพ {0} ({1}/{2}) · {3}").format(name, i, len(names), pct)))
                    with open(part, "rb") as f:
                        if f.read(8) != b"\x89PNG\r\n\x1a\n": raise ValueError(T("ไฟล์ที่ได้ไม่ใช่ภาพ PNG"))
                    os.replace(part, os.path.join(MAP_DIR, name + ".png"))
                    self.q.put(("dlmap", name))
                except InterruptedError:
                    err = T("หยุดโหลดภาพแมพแล้ว"); break
                except Exception as ex:
                    err = T("โหลดภาพแมพ {0} ไม่สำเร็จ: {1}").format(name, ex); break
                finally:
                    if os.path.exists(part):
                        try: os.remove(part)
                        except OSError: pass
            self.q.put(("dlend", err))
        threading.Thread(target=work, daemon=True).start()

    # ---------- อัปเดตอัตโนมัติ (GitHub Releases) ----------
    def set_lang(self, code):
        """เปลี่ยนภาษา: สร้างหน้าตั้งค่าใหม่ วาดข้อความบนแมพใหม่"""
        global LANG
        if code == LANG: return
        LANG = code; self.cfg["lang"] = code; self.save()
        tab = next((kk for kk, f in self.tabs.items() if f.winfo_ismapped()), "gen") if self.panel else "gen"
        if self.panel: self.panel.destroy(); self.panel = None
        self._card_imgs.clear()
        if self.dl_card: self.dl_card.destroy(); self.dl_card = None; self.maybe_prompt_maps()
        self.refresh_titles()
        if self.panel_open:
            self.panel_open = False; self.toggle_settings(True); self.show_tab(tab)
        self.update()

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
            if manual: self.on_update_event(("error", T("อัปเดตอัตโนมัติใช้ได้กับไฟล์ .exe เท่านั้น")))
            return
        if self._upd and self._upd[0] == "ready":
            if manual: self.on_update_event(self._upd)
            return
        self._upd_busy = True
        if manual and self.panel: self.lbl_upd.config(text=T("กำลังตรวจ…"), fg=MUTED)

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
                    raise ValueError(T("ไม่พบไฟล์ในรุ่นใหม่"))
                with get(assets[UPDATE_ASSET + ".sha256"]) as r:
                    want = r.read().decode("utf-8", "ignore").split()[0].lower()
                cur = sys.executable; dl = cur + ".download"; h = hashlib.sha256()
                with get(assets[UPDATE_ASSET], 60) as r, open(dl, "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        f.write(b); h.update(b)
                if h.hexdigest() != want:
                    os.remove(dl); raise ValueError(T("ไฟล์ที่โหลดมาไม่ตรงกับ sha256 — ยกเลิกการอัปเดต"))
                # Windows ให้เปลี่ยนชื่อไฟล์ exe ที่กำลังรันได้ -> สลับไฟล์ แล้วตัวใหม่มีผลเมื่อเปิดครั้งหน้า
                old = cur + ".old"
                if os.path.exists(old): os.remove(old)
                os.replace(cur, old); os.replace(dl, cur)
                self.q.put(("upd", ("ready", tag)))
            except Exception as ex:
                if manual: self.q.put(("upd", ("error", T("ตรวจอัปเดตไม่ได้: {0}").format(ex))))
            finally:
                self._upd_busy = False
        threading.Thread(target=work, daemon=True).start()

    def on_update_event(self, ev):
        if ev[0] == "ready":
            self._upd = ev
            self.flash(T("อัปเดตเป็นเวอร์ชัน {0} แล้ว — มีผลเมื่อเปิดโปรแกรมใหม่").format(ev[1]), warn=False)
            msg, col = T("โหลดเวอร์ชัน {0} แล้ว — รีสตาร์ทเพื่อใช้").format(ev[1]), ACCENT
        elif ev[0] == "latest":
            msg, col = T("เป็นเวอร์ชันล่าสุดแล้ว (v{0})").format(ev[1]), "#7bd88f"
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
            return self.flash(T("เปิดตัวใหม่ไม่ได้ ({0}) — ปิดแล้วเปิดโปรแกรมเองได้เลย ตัวใหม่ติดตั้งไว้แล้ว").format(err))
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
                self.lbl_hk_err.config(text=T("คลิกซ้ายเปล่าใช้ปักจุดอยู่แล้ว — ใช้คลิกขวา / คลิกกลาง หรือกด Ctrl / Shift / Alt ค้างไว้แล้วคลิก"))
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
            self.lbl_hk_err.config(text=T("ใช้ปุ่ม {0} ไม่ได้ — ใช้ F1–F12, A–Z, 0–9, Numpad, ลูกศร, Insert, Home ฯลฯ").format(e.keysym))
            return "break"
        self.assign(group, a, "+".join(mods_now(e) + [name]))
        return "break"

    def assign(self, group, a, spec):
        err = None
        if spec:
            for g in ([group] + (["keys"] if group == "hotkeys" else ["hotkeys"] if group == "keys" else [])):
                for b, s in self.cfg[g].items():
                    if s == spec and not (g == group and b == a):
                        where = "" if g == group else (T(" (ปุ่มในโปรแกรม)") if g == "keys" else T(" (ปุ่มลัดทั่วระบบ)"))
                        err = T("ปุ่ม {0} ซ้ำกับ \"{1}\"{2}").format(spec_text(spec), T(self.GROUPS[g][b][0]), where)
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
        self.root.title(T("PUBG Map Ruler v{0}  ({1} จับแมพ · {2} ซ่อน/แสดง){3}").format(VERSION, cap, tog, '  [admin]' if ADMIN else ''))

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
                    self._full = (val[3], val[1], val[2])
                    self.set_image(val[1], "full", val[2]); self.apply_carry()
                elif kind == "an":
                    self.on_analysis(val)
                elif kind == "zstats":
                    self.zstats = val; self._zheat = None; self.update()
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
                elif kind == "water":
                    self._water.pop(val, None); self._zpred = None; self.render()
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
        if self.phone:
            try: self.phone.stop()
            except Exception: pass
        if self._max_geom: self.cfg["geom"] = self._max_geom
        elif self.root.state() == "normal": self.cfg["geom"] = self.root.geometry()
        if IS_WIN and self.hk_tid:
            ctypes.windll.user32.PostThreadMessageW(self.hk_tid, 0x0012, 0, 0)  # WM_QUIT -> ปล่อยปุ่มลัด
        self.save(); self.root.destroy()


def analyze_file(path, out):
    """ตรวจปัญหาการหาแมพ: PUBG_Map_Ruler.exe --analyze ภาพ.png -> analyze_result.json ข้างโปรแกรม"""
    import types
    d = types.SimpleNamespace(map_file=lambda n=None: App.map_file(None, n))
    maps = [(n, km) for n, km in MAPS if d.map_file(n)]
    t = time.time()
    try:
        r = analyze_capture(Image.open(path).convert("RGB"), maps, lambda n: App.load_match(d, n))
        r = {"grid": r.get("grid"), "match": r.get("match"), "scores": r.get("scores"), "view": r.get("view"),
             "numpy": np is not None, "seconds": round(time.time() - t, 2)}
    except Exception as ex:
        r = {"error": repr(ex), "numpy": np is not None}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1, default=float)


if __name__ == "__main__":
    sys.excepthook = log_error
    if len(sys.argv) > 2 and sys.argv[1] == "--analyze":
        analyze_file(sys.argv[2], os.path.join(BASE, "analyze_result.json")); sys.exit(0)
    ensure_admin()
    root = tk.Tk()
    root.report_callback_exception = log_error  # .exe ไม่มีหน้าต่าง console -> เขียน error ลงไฟล์ log
    pick_fonts(root)
    App(root)
    root.mainloop()
