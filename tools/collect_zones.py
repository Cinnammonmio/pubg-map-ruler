"""เก็บสถิติวง (Blue Zone) จากแมตช์จริงผ่าน PUBG Developer API -> zone_stats.json

ใช้แค่ข้อมูลแมตช์ที่จบไปแล้ว (samples / matches / telemetry) ไม่แตะเกมที่กำลังเล่น
ไม่ได้ build เข้า exe — รันบน GitHub Actions (.github/workflows/zone-stats.yml) หรือรันเองบนเครื่อง:

    set PUBG_API_KEY=...            (PowerShell: $env:PUBG_API_KEY = "...")  ห้าม commit key
    python tools/collect_zones.py --max-matches 20

ทดสอบโดยไม่ใช้ API:  python tools/collect_zones.py --telemetry a.json.gz --telemetry b.json --map-name Baltic_Main
สร้างสถิติใหม่จากข้อมูลที่เก็บไว้: python tools/collect_zones.py --stats-only

เงื่อนไข PUBG API: ข้อมูลใช้แสดงผ่านโปรแกรมนี้เท่านั้น ไม่แจกข้อมูลดิบ (ข้อมูลที่เก็บสะสมอยู่ใน Actions cache ไม่เผยแพร่)
PUBG, PLAYERUNKNOWN'S BATTLEGROUNDS and all related logos are trademarks of PUBG Corporation or its affiliates.
"""
import argparse, base64, datetime as dt, gzip, json, math, os, sys, time, urllib.error, urllib.parse, urllib.request

API = "https://api.pubg.com"
UA = "PUBG-Map-Ruler-ZoneStats"
# mapName ใน telemetry -> (ชื่อในโปรแกรม, ขอบเขตพิกัด ซม.) — ที่มา: documentation.pubg.com (telemetry-objects) +
# pubg/api-assets dictionaries/telemetry/mapName.json; Rondo ไม่อยู่ในเอกสาร ใช้ 816,000 (แมพ 8x8) ไปก่อน
MAPNAME = {"Baltic_Main": ("Erangel", 816000), "Erangel_Main": ("Erangel", 816000), "Desert_Main": ("Miramar", 816000),
           "Tiger_Main": ("Taego", 816000), "Kiki_Main": ("Deston", 816000), "Neon_Main": ("Rondo", 816000),
           "DihorOtok_Main": ("Vikendi", 816000), "Savage_Main": ("Sanhok", 408000),
           "Chimera_Main": ("Paramo", 306000), "Summerland_Main": ("Karakin", 204000)}
OK_MATCH_TYPES = {"official", "competitive"}  # ตัด custom / event / arcade / training ออก
RADIAL_BINS, ANGLE_BINS, HEAT = 10, 12, 128
# mask น้ำ 512×512 (255 = น้ำ) สร้างจากสีภาพแมพทางการด้วย make_water_mask() ในโปรแกรม — ใช้วัดว่าวงเลี่ยงน้ำแรงแค่ไหน
WATER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "water")
GAMMAS = [0, 0.5, 1, 1.5, 2, 3, 4, 6, 8, 12]


def log(*a):
    print(*a, flush=True)


# ---------- API ----------
class Api:
    def __init__(self, key, shard):
        self.key, self.shard, self._last = key, shard, 0.0

    def get(self, path, limited=True, params=None):
        """GET แบบ JSON:API — endpoint ที่นับโควต้า (10 ครั้ง/นาที) เว้นช่วง 6.5 วิ, เจอ 429 รอแล้วลองใหม่"""
        url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in range(6):
            if limited:
                wait = self._last + 6.5 - time.time()
                if wait > 0: time.sleep(wait)
                self._last = time.time()
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.key}", "User-Agent": UA,
                                                       "Accept": "application/vnd.api+json", "Accept-Encoding": "gzip"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(read_body(r))
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    reset = e.headers.get("X-RateLimit-Reset")
                    delay = max(5.0, float(reset) - time.time() + 1) if reset and reset.isdigit() else 60.0
                    log(f"  429 rate limited, waiting {delay:.0f}s"); time.sleep(min(delay, 120)); continue
                if e.code in (500, 502, 503, 504):
                    time.sleep(5 * (attempt + 1)); continue
                raise
            except urllib.error.URLError:
                time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"giving up on {path}")

    def sample_ids(self, days):
        """รายชื่อแมตช์สุ่มรายวัน (ลองย้อนหลังหลายวันด้วย filter[createdAt-start] ถ้า API รองรับ)"""
        ids = []
        starts = [None] + [(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ")
                           for d in range(2, days + 1)]
        for st in starts:
            try:
                d = self.get(f"/shards/{self.shard}/samples", True, {"filter[createdAt-start]": st} if st else None)
            except urllib.error.HTTPError as e:
                log(f"  samples ({st or 'latest'}) -> HTTP {e.code}"); continue
            got = find_match_ids(d)
            log(f"  samples ({st or 'latest'}): {len(got)} matches")
            ids += got
        return list(dict.fromkeys(ids))

    def match(self, mid):
        return self.get(f"/shards/{self.shard}/matches/{mid}", limited=False)


def read_body(r):
    raw = r.read()
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw


def find_match_ids(doc):
    """ดึง match id จาก response ของ /samples (data.relationships.matches.data[].id)"""
    data = doc.get("data")
    items = data if isinstance(data, list) else [data] if data else []
    out = []
    for it in items:
        rel = (it or {}).get("relationships", {}).get("matches", {}).get("data", [])
        out += [m["id"] for m in rel if isinstance(m, dict) and m.get("type", "match") == "match" and m.get("id")]
    return out


def match_info(doc):
    """ข้อมูลแมตช์ -> (attributes, telemetry URL)"""
    attr = (doc.get("data") or {}).get("attributes", {}) or {}
    url = None
    assets = {a.get("id") for a in (doc.get("data") or {}).get("relationships", {}).get("assets", {}).get("data", []) or []}
    for inc in doc.get("included", []) or []:
        if inc.get("type") == "asset" and (not assets or inc.get("id") in assets):
            url = (inc.get("attributes") or {}).get("URL") or url
    return attr, url


def keep_match(attr):
    if attr.get("isCustomMatch"): return False
    mt = attr.get("matchType")
    if mt is not None and mt not in OK_MATCH_TYPES: return False
    gm = (attr.get("gameMode") or "").lower()
    if gm and not any(x in gm for x in ("solo", "duo", "squad")): return False
    if any(x in gm for x in ("tdm", "zombie", "war", "conquest")): return False
    return attr.get("mapName") in MAPNAME


def download_telemetry(url):
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(read_body(r))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("telemetry download failed")


# ---------- telemetry -> ลำดับวงขาว ----------
def extract_zones(events, map_hint=None):
    """events (list ของ telemetry) -> {"map", "extent", "whites": [[x, y, r] (ซม.)...]} หรือ None
    วงขาว = poisonGasWarningPosition/Radius ใน LogGameStatePeriodic; เก็บเฉพาะตอนวงเปลี่ยน"""
    map_name = map_hint
    if not isinstance(events, list): return None
    for e in events:
        if e.get("_T") == "LogMatchStart":
            map_name = e.get("mapName") or map_name
            if e.get("isCustomGame"): return None
            break
    if map_name not in MAPNAME: return None
    name, extent = MAPNAME[map_name]
    whites = []
    for e in events:
        if e.get("_T") != "LogGameStatePeriodic": continue
        gs = e.get("gameState") or {}
        pos, r = gs.get("poisonGasWarningPosition") or {}, gs.get("poisonGasWarningRadius") or 0
        x, y = pos.get("x"), pos.get("y")
        if x is None or y is None or not r or r <= 0 or r >= extent * 0.95: continue
        if whites:
            px, py, pr = whites[-1]
            if abs(pr - r) < 100 and math.hypot(px - x, py - y) < 100: continue  # วงเดิม
            if r > pr * 1.02: continue  # วงใหญ่ขึ้น = ข้อมูลแปลก ข้าม
        whites.append([round(x, 1), round(y, 1), round(r, 1)])
    # ต้องเป็นลำดับวงซ้อนกัน (วงใหม่อยู่ในวงเดิมทั้งวง) — ตัดตั้งแต่จุดที่ผิดกฎ
    good = whites[:1]
    for w in whites[1:]:
        p = good[-1]
        if math.hypot(w[0] - p[0], w[1] - p[1]) + w[2] > p[2] * 1.02 + 200: break
        good.append(w)
    if len(good) < 2: return None
    return {"map": name, "extent": extent, "whites": good}


# ---------- วงเลี่ยงน้ำ (ต้องมี numpy + Pillow; ไม่มีก็ข้าม) ----------
def load_water(name):
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return None, None
    p = os.path.join(WATER_DIR, name + ".png")
    if not os.path.exists(p): return np, None
    return np, np.asarray(Image.open(p).convert("L")) > 127


def land_frac(np, wm, xs, ys, r):
    """สัดส่วนพื้นดินในวง (พิกัด/รัศมีเป็นสัดส่วนของแมพ 0..1) — นอกแมพนับเป็นน้ำ"""
    i = np.arange(32) + 0.5; ang = i * math.pi * (3 - math.sqrt(5))
    dx, dy = np.sqrt(i / 32) * np.cos(ang), np.sqrt(i / 32) * np.sin(ang)
    n = wm.shape[0]
    wx = np.asarray(xs, float)[..., None] + np.asarray(r, float)[..., None] * dx
    wy = np.asarray(ys, float)[..., None] + np.asarray(r, float)[..., None] * dy
    ix, iy = np.floor(wx * n).astype(int), np.floor(wy * n).astype(int)
    ok = (ix >= 0) & (ix < n) & (iy >= 0) & (iy < n)
    water = np.ones(ix.shape)
    water[ok] = wm[iy[ok], ix[ok]]
    return 1.0 - water.mean(axis=-1)


def fit_water(np, wm, trans):
    """วงใหม่เลือกตำแหน่งตาม (สัดส่วนพื้นดิน)^gamma? หา gamma ที่อธิบายวงจริงได้ดีที่สุด (maximum likelihood)
    trans = [(x0, y0, R, x1, y1, r)] เป็นสัดส่วนของแมพ; เทียบวงจริงกับตำแหน่งสุ่ม 200 จุดที่เป็นไปได้"""
    rng = np.random.default_rng(1)
    la, lc = [], []
    for x0, y0, R, x1, y1, r in trans:
        a = R - r
        if a <= 0: continue
        rho, th = np.sqrt(rng.random(200)), rng.random(200) * 2 * math.pi
        la.append(float(land_frac(np, wm, x1, y1, r)))
        lc.append(land_frac(np, wm, x0 + a * rho * np.cos(th), y0 + a * rho * np.sin(th), np.full(200, r)))
    if len(la) < 10: return None
    la, lc = np.array(la), np.stack(lc); eps = 1e-3
    ll = [float(np.sum(g * np.log(la + eps) - np.log(np.mean((lc + eps) ** g, axis=1)))) for g in GAMMAS]
    best = int(np.argmax(ll))
    if ll[best] - ll[0] < 3: best = 0  # หลักฐานไม่พอ (ต่างจากสุ่มไม่ชัด) -> ไม่ถ่วงน้ำ
    return {"gamma": GAMMAS[best], "n": len(la), "land_actual": round(float(la.mean()), 3),
            "land_random": round(float(lc.mean()), 3), "loglik": {str(g): round(v, 1) for g, v in zip(GAMMAS, ll)}}


# ---------- สถิติ ----------
def pct(vals, q):
    v = sorted(vals)
    if not v: return 0.0
    i = (len(v) - 1) * q; lo = int(math.floor(i)); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def build_stats(records):
    maps = {}
    by = {}
    for rec in records: by.setdefault(rec["map"], []).append(rec)
    dates = sorted(r.get("date", "") for r in records if r.get("date"))
    for name, recs in sorted(by.items()):
        extent = recs[0]["extent"]
        phases = {}
        radial = [0] * RADIAL_BINS; angle = [0] * ANGLE_BINS; rho2 = []; by_phase = {}
        heat = [[0.0] * HEAT for _ in range(HEAT)]
        for rec in recs:
            w = rec["whites"]
            for k, (x, y, r) in enumerate(w, 1):
                phases.setdefault(k, []).append(r)
            for k, ((x0, y0, R), (x1, y1, r)) in enumerate(zip(w, w[1:]), 1):  # k = เฟสของวงเดิม
                a = R - r
                if a <= 0: continue
                d = math.hypot(x1 - x0, y1 - y0); rho = min(d / a, 0.9999)
                bp = by_phase.setdefault(k, {"radial": [0] * RADIAL_BINS, "angle": [0] * ANGLE_BINS, "n": 0})
                radial[int(rho * RADIAL_BINS)] += 1; rho2.append(rho * rho)
                bp["radial"][int(rho * RADIAL_BINS)] += 1; bp["n"] += 1
                if d > 1e-6:
                    cx = cy = extent / 2
                    base = math.atan2(cy - y0, cx - x0) if math.hypot(cx - x0, cy - y0) > 1 else -math.pi / 2
                    rel = (math.atan2(y1 - y0, x1 - x0) - base + math.pi) % (2 * math.pi) - math.pi
                    ai = min(ANGLE_BINS - 1, int((rel + math.pi) / (2 * math.pi) * ANGLE_BINS))
                    angle[ai] += 1; bp["angle"][ai] += 1
            # พื้นที่ที่วงสุดท้ายครอบ (สะสมเป็นสัดส่วนของแมตช์)
            fx, fy, fr = (v / extent * HEAT for v in w[-1])
            for j in range(max(0, int(fy - fr)), min(HEAT, int(fy + fr) + 1)):
                for i in range(max(0, int(fx - fr)), min(HEAT, int(fx + fr) + 1)):
                    if (i + 0.5 - fx) ** 2 + (j + 0.5 - fy) ** 2 <= fr * fr: heat[j][i] += 1
        n = len(recs)
        np_, wm = load_water(name)
        water = None
        if wm is not None:
            trans = [(x0 / extent, y0 / extent, R / extent, x1 / extent, y1 / extent, r / extent)
                     for rec in recs for (x0, y0, R), (x1, y1, r) in zip(rec["whites"], rec["whites"][1:])]
            water = fit_water(np_, wm, trans)
        mx = max(max(row) for row in heat) / n if n else 0
        raw = bytes(int(round(v / n / mx * 255)) if mx else 0 for row in heat for v in row)
        ph_out = []
        for k in sorted(phases):
            v = phases[k]
            if len(v) < 5: continue
            ph_out.append({"phase": k, "count": len(v),
                           "radius_m": {q: round(pct(v, f) / 100, 1) for q, f in (("p10", .1), ("median", .5), ("p90", .9))},
                           "radius_norm": {q: round(pct(v, f) / extent, 5) for q, f in (("p10", .1), ("median", .5), ("p90", .9))}})
        maps[name] = {"matches": n, "extent_cm": extent, "phases": ph_out,
                      "shift": {"note": "ระยะเลื่อนจุดกลาง / (R - r) และมุมเทียบทิศเข้ากลางแมพ (ช่องกลาง = เข้ากลางแมพ)",
                                "radial": radial, "angle": angle, "n": len(rho2),
                                "rho2_mean": round(sum(rho2) / len(rho2), 3) if rho2 else None},
                      "final_zone_heatmap": {"size": HEAT, "max": round(mx, 4), "data_b64": base64.b64encode(raw).decode()},
                      "water": water,
                      # การขยับแยกตามเฟสของวงเดิม (เฟสต้นกับท้ายอาจขยับต่างกัน) — โปรแกรมใช้เมื่อเฟสนั้นมี >= 40 ครั้ง
                      "shift_by_phase": {str(k): v for k, v in sorted(by_phase.items()) if v["n"] >= 10},
                      "white_center_heatmap_by_phase": {}}
    return {"version": 1, "generated": dt.date.today().isoformat(),
            "date_range": [dates[0][:10], dates[-1][:10]] if dates else [], "maps": maps,
            "attribution": "PUBG, PLAYERUNKNOWN'S BATTLEGROUNDS and all related logos are trademarks of PUBG Corporation or its affiliates."}


# ---------- ไฟล์ข้อมูลสะสม ----------
def load_records(path):
    if not os.path.exists(path): return []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def save_records(path, recs):
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        for r in recs: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--shard", default="steam")
    ap.add_argument("--max-matches", type=int, default=200, help="แมตช์ใหม่สูงสุดต่อรอบ (ที่ผ่านตัวกรอง)")
    ap.add_argument("--sample-days", type=int, default=3, help="ขอรายชื่อแมตช์ย้อนหลังกี่วัน")
    ap.add_argument("--data-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "zone_data"))
    ap.add_argument("--out", default="zone_stats.json")
    ap.add_argument("--keep-days", type=int, default=120, help="ใช้แมตช์ย้อนหลังไม่เกินกี่วันในสถิติ")
    ap.add_argument("--telemetry", action="append", default=[], help="ไฟล์ telemetry (.json / .gz) สำหรับทดสอบโดยไม่ใช้ API")
    ap.add_argument("--map-name", help="mapName สำหรับไฟล์ --telemetry ที่ไม่มี LogMatchStart")
    ap.add_argument("--stats-only", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.data_dir, exist_ok=True)
    rec_path = os.path.join(a.data_dir, "zones.jsonl.gz"); done_path = os.path.join(a.data_dir, "processed.txt")
    recs = load_records(rec_path)
    done = set(open(done_path, encoding="utf-8").read().split()) if os.path.exists(done_path) else set()
    have = {r["id"] for r in recs}
    log(f"stored: {len(recs)} matches, {len(done)} ids processed")
    new = 0

    if a.telemetry:
        for i, path in enumerate(a.telemetry):
            with open(path, "rb") as f: raw = f.read()
            ev = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
            z = extract_zones(ev, a.map_name)
            mid = f"file:{os.path.basename(path)}"
            if z and mid not in have:
                recs.append({"id": mid, "date": dt.date.today().isoformat(), **z}); have.add(mid); new += 1
            log(f"  {path}: {'%d circles (%s)' % (len(z['whites']), z['map']) if z else 'skipped'}")
    elif not a.stats_only:
        key = os.environ.get("PUBG_API_KEY", "").strip()
        if not key: sys.exit("PUBG_API_KEY is not set (never put the key in code or commit it)")
        api = Api(key, a.shard)
        ids = [m for m in api.sample_ids(a.sample_days) if m not in done]
        log(f"new candidate matches: {len(ids)}")
        for mid in ids:
            if new >= a.max_matches: break
            try:
                attr, url = match_info(api.match(mid))
                done.add(mid)
                if not keep_match(attr) or not url: continue
                z = extract_zones(download_telemetry(url), attr.get("mapName"))
                if not z: continue
                recs.append({"id": mid, "date": (attr.get("createdAt") or "")[:10] or dt.date.today().isoformat(), **z})
                new += 1
                log(f"  [{new}] {z['map']:8s} {attr.get('gameMode')}: {len(z['whites'])} circles")
            except Exception as ex:  # แมตช์เดียวพังไม่ต้องหยุดทั้งรอบ
                log(f"  {mid}: {ex}")
            finally:
                if new and new % 10 == 0:  # เซฟระหว่างทาง เผื่อ Actions หมดเวลา
                    save_records(rec_path, recs)
                    with open(done_path, "w", encoding="utf-8") as f: f.write("\n".join(sorted(done)))

    cutoff = (dt.date.today() - dt.timedelta(days=a.keep_days)).isoformat()
    recs = [r for r in recs if r.get("date", "9999") >= cutoff]
    save_records(rec_path, recs)
    with open(done_path, "w", encoding="utf-8") as f: f.write("\n".join(sorted(done)))
    stats = build_stats(recs)
    with open(a.out, "w", encoding="utf-8") as f: json.dump(stats, f, ensure_ascii=False, separators=(",", ":"))
    log(f"new: {new} · total: {len(recs)} · maps: " + ", ".join(f"{k} {v['matches']}" for k, v in stats["maps"].items()))
    log(f"wrote {a.out} ({os.path.getsize(a.out) // 1024} KB)")


if __name__ == "__main__":
    main()
