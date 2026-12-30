"""Kamerafahrt: Venue → Gebäude im Stadtmodell → freie Kameraposition → Flug von Venue zu Venue (je Bild Position + Ziel)."""
import collections, json, lzma, math, os, pathlib, re, time, unicodedata
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
DATA = pathlib.Path(os.environ.get("CITY_DATA") or HERE / "data")
ORIGIN = (476900.0, 5551200.0)
FOV, SHIFT, FPS = 50.0, 0.42, 30       # SHIFT: die Venue liegt im Bild bei y ≈ 1363 (Platz für die Karte darüber)
SKYLINE = (-620.0, -230.0)             # Mitte Bankenviertel
WEST = np.array([-.88, -.47]) / math.hypot(.88, .47)   # Abendrot


def unpack():
    """*.xz im Datenordner einmalig entpacken."""
    for n in ("city.bin", "ground.bin", "trees.bin", "buildings.npy"):
        p, x = DATA / n, DATA / (n + ".xz")
        if not p.exists() and x.exists():
            tmp = p.with_suffix(".tmp"); tmp.write_bytes(lzma.decompress(x.read_bytes())); os.replace(tmp, p)
    if not (DATA / "city.bin").exists():
        raise SystemExit(f"Stadtmodell fehlt in {DATA} (siehe efa/map3d/README.md)")


def local(lat, lon):
    """WGS84 → UTM32 → Meter relativ zur Innenstadt (Krüger-Reihe, < 1 cm)."""
    a, f, k0 = 6378137.0, 1 / 298.257222101, .9996
    n = f / (2 - f); A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    al = [n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16, 13 * n ** 2 / 48 - 3 * n ** 3 / 5, 61 * n ** 3 / 240]
    p, l = math.radians(lat), math.radians(lon - 9); e = 2 * math.sqrt(n) / (1 + n)
    t = math.sinh(math.atanh(math.sin(p)) - e * math.atanh(e * math.sin(p)))
    xi, eta = math.atan2(t, math.cos(l)), math.atanh(math.sin(l) / math.hypot(1, t))
    E = 500000 + k0 * A * (eta + sum(c * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta) for j, c in enumerate(al)))
    N = k0 * A * (xi + sum(c * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta) for j, c in enumerate(al)))
    return E - ORIGIN[0], N - ORIGIN[1]


def norm(s):
    s = unicodedata.normalize("NFKD", re.sub(r"\s*\(.*?\)", "", str(s or "")).replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def street(address):
    """Straße + Hausnummer in einheitlicher Schreibweise („Kurt-Schumacher-Straße 45, 60313 …“ → „kurt schumacher str 45“)."""
    s = re.sub(r"(\d+)\s*[-–/]\s*\d+\w*", r"\1", str(address or "").split(",")[0])
    return re.sub(r"str(asse)?\b", "str", norm(s)) if re.search(r"\d", s) else ""


def _osm(q, tries=3):
    """OpenStreetMap-Suche (nur Frankfurt, höchstens 1 Anfrage je Sekunde) → (lat, lon, genau) oder None."""
    import urllib.parse, urllib.request
    try:
        time.sleep(1.1)
        u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(dict(q=q, format="json", limit=1, viewbox="8.47,50.23,8.81,50.01", bounded=1))
        r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "event-map-render/1.0"}), timeout=20))
        return (float(r[0]["lat"]), float(r[0]["lon"]), int(r[0].get("class") not in ("place", "boundary", "highway", "landuse", "natural", "railway") or r[0].get("type") == "house")) if r else None
    except Exception as e:
        if tries > 1:                                   # kurz überlastet (zwei Läufe gleichzeitig) → später noch einmal
            time.sleep(4); return _osm(q, tries - 1)
        print(f"3D: Ortssuche nicht möglich ({type(e).__name__})"); return None


def geocode(venue, address=None):
    """Ort eines Events → (lat, lon, genau). Erst venues.json, dann die Adresse, dann der Name bei OpenStreetMap, sonst None.
    genau = 0: nur Stadtteil oder Straße bekannt → Flächen-Ring, kein einzelnes Gebäude markieren."""
    tab = json.loads((HERE / "venues.json").read_text(encoding="utf8")) if (HERE / "venues.json").exists() else {}
    k = norm(venue); short = re.sub(r"\b(frankfurt|am main|club)\b", "", k).strip()
    for q in (k, re.sub(r"\s+", " ", short)):
        if q and tab.get(q): return (*tab[q][:2], tab[q][2] if len(tab[q]) > 2 else 1)
    adr = re.sub(r"(\d+)\s*[-–/]\s*\d+\w*", r"\1", str(address or "").split(",")[0]).strip()      # „Musterstr. 1–3“ → „Musterstr. 1“
    at = _osm(f"{adr}, Frankfurt am Main") if re.search(r"\d", adr) else None
    if at and at[2]: return at
    by_name = _osm(f"{venue}, Frankfurt am Main") if k else None
    return by_name if by_name and by_name[2] else at or by_name


def locate(events):
    """Fehlende Koordinaten je Event nachtragen (e["geo"]); Louco liefert sie meistens schon mit."""
    for e in events:
        if not e.get("geo"):
            geo = geocode(e.get("venue") or "", e.get("address"))
            if geo: e["geo"] = list(geo)
    return events


def place_ids(events):
    """Je Event die Nummer seiner Adresse: gleicher Name, gleiche Straße + Nummer oder höchstens 80 m auseinander = dieselbe."""
    ids, seen = [], []
    for i, e in enumerate(events):
        g = e.get("geo"); xy = local(*g[:2]) if g else None; near = 80 if g and (len(g) < 3 or g[2]) else 1
        me = ({norm(e.get("venue")), street(e.get("address"))} - {""}, xy, near)
        same = next((ids[j] for j, o in enumerate(seen) if me[0] & o[0] or (xy and o[1] and math.dist(xy, o[1]) <= min(near, o[2]))), i)
        ids.append(same); seen.append(me)
    return ids


def spread(ids, last=None):
    """Reihenfolge (Indizes), in der dieselbe Adresse nie zweimal direkt hintereinander kommt (Carl, 30.12.2026). Verschiebt so
    wenig wie möglich; geht es nicht auf (eine Adresse bei mehr als der Hälfte der Events), so selten wie möglich."""
    left, out = list(range(len(ids))), []
    while left:
        cnt, r = collections.Counter(ids[i] for i in left), len(left) - 1
        fits = lambda i: ids[i] != last and all(c - (p == ids[i]) <= (r // 2 if p == ids[i] else (r + 1) // 2) for p, c in cnt.items())
        i = next((i for i in left if fits(i)), None)
        if i is None:                                      # geht nicht auf: die häufigste Adresse so oft wie möglich trennen
            top = max(cnt, key=cnt.get); i = next((i for i in left if ids[i] == top != last), next((i for i in left if ids[i] != last), left[0]))
        left.remove(i); out.append(i); last = ids[i]
    return out


def doubles(ids):
    """Stellen, an denen zweimal hintereinander dieselbe Adresse kommt, obwohl es anders ginge (leer = Reihenfolge ist in Ordnung)."""
    bad = lambda o: [k for k in range(1, len(o)) if o[k] == o[k - 1]]
    now = bad(ids); return now if len(now) > len(bad([ids[i] for i in spread(ids)])) else []


class City:
    def __init__(self):
        unpack()
        from PIL import Image
        self.b = np.load(DATA / "buildings.npy"); self.tiles = json.loads((DATA / "city.json").read_text())["tiles"]
        self.raw = np.memmap(DATA / "city.bin", dtype=np.uint8, mode="r")
        m = json.loads((DATA / "heights.json").read_text()); self.hm = np.asarray(Image.open(DATA / "heights.png")).astype(np.float32) * m["scale"]; self.m = m

    def height(self, x, y):
        i = ((np.asarray(x) - self.m["x0"]) / self.m["step"]).astype(int); j = ((np.asarray(y) - self.m["y0"]) / self.m["step"]).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < self.m["w"]) & (j < self.m["h"])
        return np.where(ok, self.hm[np.clip(j, 0, self.m["h"] - 1), np.clip(i, 0, self.m["w"] - 1)], 0.0)

    def tris(self, k):
        ti, i0, n = self.b[k, :3]; t = self.tiles[ti]
        I = np.frombuffer(self.raw, "<u4", t["i"], t["o"] + t["v"] * 8)[i0:i0 + n]
        V = np.frombuffer(self.raw, "<i2", t["v"] * 4, t["o"]).reshape(-1, 4)[I, :3].astype(np.float32) / 10 + [t["x"], t["y"], 0]
        return V.reshape(-1, 3, 3)

    def building(self, x, y, reach=45.0):
        """Index des Gebäudes an der Stelle (bzw. des nächsten im Umkreis), sonst None."""
        b = self.b; X, Y = x * 10, y * 10; r = reach * 10
        c = np.nonzero((b[:, 3] - r <= X) & (b[:, 5] + r >= X) & (b[:, 4] - r <= Y) & (b[:, 6] + r >= Y))[0]
        best = None; P = np.array([x, y])
        for k in c:
            t = self.tris(k)[:, :, :2]; a, u, v = t[:, 0], t[:, 1], t[:, 2]
            def cr(p, q): return (q[:, 0] - p[:, 0]) * (P[1] - p[:, 1]) - (q[:, 1] - p[:, 1]) * (P[0] - p[:, 0])
            s = np.stack([cr(a, u), cr(u, v), cr(v, a)]); inside = ((s > 0).all(0) | (s < 0).all(0)).any()
            if inside: d = 0.0
            else:
                p, q = np.concatenate([a, u, v]), np.concatenate([u, v, a]); e = q - p; w = np.clip(((P - p) * e).sum(1) / np.maximum((e * e).sum(1), 1e-6), 0, 1)
                d = float(np.sqrt(((p + e * w[:, None] - P) ** 2).sum(1)).min())
            area = float((b[k, 5] - b[k, 3]) * (b[k, 6] - b[k, 4])) / 100
            key = (round(d / 6), -area * float(b[k, 7]))          # fast gleich nah → das größere Gebäude
            if d <= reach and (best is None or key < best[0]): best = (key, int(k))
        return best[1] if best else None

    def venue(self, lat, lon, exact=1):
        x, y = local(lat, lon); k = self.building(x, y) if exact else None
        if not exact:
            return dict(x=x, y=y, h=2.0, r=130.0, parts=[], box=None)
        if k is None:
            return dict(x=x, y=y, h=2.0, r=18.0, parts=[], box=None)
        t = self.tris(k).reshape(-1, 3); lo, hi = t.min(0), t.max(0); c = (lo + hi) / 2
        top = t[t[:, 2] > hi[2] - max(1.0, .08 * hi[2])].mean(0)      # Strich setzt am höchsten Bauteil auf (Kuppel, First, Turm)
        return dict(x=float(c[0]), y=float(c[1]), h=float(hi[2]), ax=float(top[0]), ay=float(top[1]), r=float(math.hypot(*(hi[:2] - lo[:2])) / 2),
                    parts=[[int(v) for v in self.b[k, :3]]], box=[float(v) for v in (lo[0], lo[1], hi[0], hi[1])])

    def lamps(self, hmin=125.0):
        b = self.b[self.b[:, 7] > hmin * 10]
        out = [[float(q[3] + q[5]) / 20, float(q[4] + q[6]) / 20, float(q[7]) / 10 + 2.0] for q in b]
        return out

    def visible(self, v, cam):
        """Anteil der Venue, der von cam aus frei zu sehen ist (Strahlen gegen die Höhenkarte)."""
        bx = v["box"] or [v["x"] - 8, v["y"] - 8, v["x"] + 8, v["y"] + 8]; pts = []
        for fx in (.12, .5, .88):
            for fy in (.12, .5, .88): pts.append((bx[0] + (bx[2] - bx[0]) * fx, bx[1] + (bx[3] - bx[1]) * fy, v["h"] * .85 + 1))
        ok = 0
        for p in pts:
            s = np.linspace(0, 1, 160)[1:-1]; x, y, z = (p[k] + (cam[k] - p[k]) * s for k in range(3))
            out = (x < bx[0] - 6) | (x > bx[2] + 6) | (y < bx[1] - 6) | (y > bx[3] + 6)
            ok += not (out & (self.height(x, y) > z)).any()
        return ok / len(pts)


def cam_pos(s, th=None):
    th = s["th"] if th is None else th; p = s["pitch"]
    return np.array([s["x"] - s["d"] * math.cos(p) * math.cos(th), s["y"] - s["d"] * math.cos(p) * math.sin(th), s["z"] + s["d"] * math.sin(p)])


def shot(city, v, come=None):
    """Beste Kamera für eine Venue: freie Sicht zuerst, dann Skyline bzw. Abendrot im Hintergrund. come: Kamera kommt von dort → Blick in Flugrichtung."""
    d = float(np.clip(max(v["r"] * 7.0, v["h"] * 3.6), 300, 1050)); best = None
    to = np.array(SKYLINE) - [v["x"], v["y"]]; far = np.linalg.norm(to); to = to / max(far, 1)
    way = None if come is None else (np.array([v["x"], v["y"]]) - come[:2]) / max(np.linalg.norm(np.array([v["x"], v["y"]]) - come[:2]), 1)
    for deg in range(0, 360, 10):
        th = math.radians(deg); u = np.array([math.cos(th), math.sin(th)])
        for pit in (24, 30, 37, 46):
            s = dict(x=v["x"], y=v["y"], z=min(v["h"] * .5, 60.0), d=d, th=th, pitch=math.radians(pit))
            vis = min(city.visible(v, cam_pos(s, th + o)) for o in (-.12, .12)); c = cam_pos(s)
            free = c[2] > float(city.height(c[0], c[1])) + 25
            sc = 4 * vis + (1.5 * float(u @ to) if far > 700 else 0) + .8 * float(u @ WEST) - (pit - 24) * .035 - (0 if free else 5) + (0 if way is None else 2.6 * float(u @ way))
            if best is None or sc > best[0]: best = (sc, s, vis)
    best[1]["vis"] = best[2]
    return best[1]


def project(s, pts): return project_from(cam_pos(s), np.array([s["x"], s["y"], s["z"]]), pts)


def project_from(c, target, pts):
    """Bildpunkte (x, y in Pixeln) und Tiefe von Weltpunkten für Kamera c mit Blick auf target."""
    f = np.asarray(target, float) - c; f = f / np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f); q = np.asarray(pts, float) - c; z = np.maximum(q @ f, 1.0); k = 1 / math.tan(math.radians(FOV) / 2)
    return np.stack([540 + 960 * k * (q @ r) / z, 960 - 960 * (k * (q @ u) / z - SHIFT), z], 1)


PIN_W, PIN_H = 70, 92                  # Platz, den ein Pin im Einstieg braucht (Pixel)
BOX = (125, 945, 700, 1540)            # hier müssen im Einstieg alle Pins liegen (unter dem Titel, über der Instagram-Leiste)


def inside(q, m=0): return (q[:, 0] > BOX[0] - m) & (q[:, 0] < BOX[1] + m) & (q[:, 1] > BOX[2] - m) & (q[:, 1] < BOX[3] + m) & (q[:, 2] > 300)


def overview(vs):
    """Einstieg: Stadt von oben, IMMER mit den Pins aller Venues im Bild (Carl, 30.12.2026) – notfalls von weiter weg.
    Danach zählt: nah dran, Skyline im Bild, Pins nicht übereinander, gern gegen das Abendrot."""
    I = [i for i, v in enumerate(vs) if not v.get("none")]; P = np.array([[vs[i]["x"], vs[i]["y"], vs[i]["h"]] for i in I] or [[*SKYLINE, 100.0]]); sky = np.array([[*SKYLINE, 0.0], [*SKYLINE, 230.0]]); best = None
    mid = (P[:, :2].min(0) + P[:, :2].max(0)) / 2; W0, H0 = (BOX[0] + BOX[1]) / 2, (BOX[2] + BOX[3]) / 2; kf = 960 / math.tan(math.radians(FOV) / 2)
    pairs = [(i, j) for i in range(len(P)) for j in range(i) if math.hypot(*(P[i, :2] - P[j, :2])) > 40]
    for deg in range(0, 360, 10):
        th = math.radians(deg); f = np.array([math.cos(th), math.sin(th)]); r = np.array([f[1], -f[0]]); west = float(f @ WEST)
        for pit in (11, 14, 18, 23, 28):
            for d in (1500, 1800, 2200, 2700, 3300, 4000, 5000, 6200, 7600, 9300, 11500):
                for with_sky in (True, False):                       # erst so ausrichten, dass auch die Skyline im Bild ist
                    Q = np.concatenate([P, sky[1:]]) if with_sky else P; c = mid.copy()
                    s = dict(x=float(c[0]), y=float(c[1]), z=60.0, d=float(d), th=th, pitch=math.radians(pit), ov=True)
                    for _ in range(4):                               # Ziel verschieben, bis die Orte mittig im erlaubten Feld liegen
                        q = project(s, Q); z = float(np.median(q[:, 2])); ex = (q[:, 0].min() + q[:, 0].max()) / 2 - W0; ey = min((q[:, 1].min() + q[:, 1].max()) / 2, 1500) - H0
                        step = r * ex * z / kf - f * ey * z / kf / math.sin(math.radians(pit)); L = np.linalg.norm(step); c = c + step * min(1, .6 * d / max(L, 1)); s["x"], s["y"] = float(c[0]), float(c[1])
                    q = project(s, P); k = project(s, sky); ok = inside(q); gap = min([1.0] + [math.hypot(*(q[i, :2] - q[j, :2])) / 110 for i, j in pairs])
                    town = 150 < k[0, 0] < 930 and 640 < k[1, 1] < 1400 and k[0, 2] > 1100
                    sc = 40 * ok.all() + 7 * ok.mean() + 3.0 * town + 2.0 * gap + .7 * west - 2.0 * math.log(max(k[0, 2], 1500) / 1500) - 1.5 * math.log(d / 1500) - (4 if k[0, 2] < 900 else 0) - max(0, pit - 14) * .05
                    if best is None or sc > best[0]: best = (sc, dict(s), ok)
    best[1]["seen"] = [i for i, o in zip(I, best[2]) if o]            # Nummern der Venues, die im Bild sind
    return best[1]


def pins_shown(P, vs, seen, t0, t1, fps=FPS):
    """Kontrolle an der fertigen Kamerafahrt: Sekunden zwischen t0 und t1, in denen alle Pins gleichzeitig im Bild sind."""
    n = 0; X = np.array([[vs[i].get("ax", vs[i]["x"]), vs[i].get("ay", vs[i]["y"]), vs[i]["h"]] for i in seen] or [[*SKYLINE, 0.0]])
    for f in range(int(t0 * fps), int(t1 * fps)): n += bool(inside(project_from(P[f, :3], P[f, 3:], X), 60).all())
    return n / fps


def pin_lifts(P, vs, seen, t0, t1, fps=FPS):
    """Pins stehen immer senkrecht (Carl, 30.12.2026: „teilweise schräg, so nicht“). Wo sich zwei verdecken würden, rückt der hintere auf
    einem geraden Stiel nach oben. Liefert je Pin in seen, um wie viele Pixel; gilt für den ganzen Einstieg, damit nichts springt."""
    if not seen: return {}
    X = np.array([[vs[i].get("ax", vs[i]["x"]), vs[i].get("ay", vs[i]["y"]), vs[i]["h"]] for i in seen])
    Q = np.array([project_from(P[f, :3], P[f, 3:], X)[:, :2] for f in range(int(t0 * fps), max(int(t0 * fps) + 1, int(t1 * fps)))])      # Bild × Pin × (x, y)
    up = {}
    for k in sorted(range(len(seen)), key=lambda k: -Q[:, k, 1].mean()):                                        # vorne zuerst, die bleiben am Boden
        hit = lambda u: any(((abs(Q[:, k, 0] - Q[:, j, 0]) < PIN_W) & (abs(Q[:, k, 1] - u - Q[:, j, 1] + v) < PIN_H)).any() for j, v in up.items())
        up[k] = next(u for u in range(0, 4000, 4) if not hit(u))
    return {seen[k]: u for k, u in up.items()}


def flight(a, b):
    """Flugdauer zwischen zwei Einstellungen in Sekunden (nah ≈ 1,0 s, quer durch die Stadt 1,75 s)."""
    if a.get("ov"): return 1.7            # vom Überblick hinunter zur ersten Venue
    return float(np.clip(.95 + math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 9000, 1.0, 1.75))


def _ease(u): u = np.clip(u, 0, 1); return u * u * u * (u * (u * 6 - 15) + 10)


def path(city, shots, bounds, total, fps=FPS):
    """bounds: [(Start, Ende)] je Einstellung (Überblick, Venues); danach Schlussbild (Skyline). Liefert je Bild [x, y, z, zx, zy, zz]."""
    outro = dict(x=-520.0, y=-230.0, z=80.0, d=1900.0, th=math.radians(170), pitch=math.radians(6.5))     # vom Osthafen über den Main auf die Skyline
    sh = shots + [outro]; T0 = [b[0] for b in bounds] + [bounds[-1][1]]; T1 = [b[1] for b in bounds] + [total]
    # Blickrichtung ohne unnötige Drehung (kürzester Weg), leichtes Kreisen in Flugrichtung
    for i in range(1, len(sh)):
        a, b = sh[i - 1]["th"], sh[i]["th"]; sh[i]["th"] = a + (b - a + math.pi) % (2 * math.pi) - math.pi
    def state(i, t):
        s, m = sh[i], (T0[i] + T1[i]) / 2; sg = 1 if i % 2 == 0 else -1; k = t - m; last = i == len(sh) - 1 or bool(s.get("ov"))
        return np.array([s["x"], s["y"], s["z"], math.log(s["d"]) - (.012 if last else .030) * k, s["th"] + sg * math.radians(1.6 if last else 4.2) * k, s["pitch"]])
    cam = []
    for f in range(int(math.ceil(total * fps)) + 2):
        t = f / fps; i = max(j for j in range(len(sh)) if t >= T0[j] or j == 0); q = state(i, t); dive = None
        for j in range(1, len(sh)):                      # Übergang j−1 → j um den Szenenwechsel herum
            a, b = sh[j - 1], sh[j]; far = math.hypot(a["x"] - b["x"], a["y"] - b["y"]); L = flight(a, b)
            u = (t - (T0[j] - L * .50)) / L
            if 0 < u < 1:
                e = float(_ease(u)); qa, qb = state(j - 1, t), state(j, t); q = qa * (1 - e) + qb * e; hump = math.sin(math.pi * e) ** 2
                if a.get("ov"): dive = (qa, qb, 1 - (1 - e) ** 2, float(_ease(u * 1.5)))
                peak = float(np.clip(far * .30, 0, 1300)); q[3] = math.log(math.exp(q[3]) + peak * hump); q[5] += math.radians(min(7, far / 300)) * hump
        if t < 1.4: q[3] += .30 * (1 - float(_ease(t / 2.8 + .5))) * 2   # Einstieg: Schub auf die Stadt, sofort in Bewegung
        s = dict(x=q[0], y=q[1], z=q[2], d=math.exp(q[3]), th=q[4], pitch=q[5]); c = cam_pos(s)
        if dive:                                         # Sturzflug vom Überblick: geradeaus auf den Strahl zu, erst das Ziel in die Mitte holen
            ca, cb = (cam_pos(dict(x=k[0], y=k[1], z=k[2], d=math.exp(k[3]), th=k[4], pitch=k[5])) for k in dive[:2]); e, w = dive[2:]
            c = ca * (1 - e) + cb * e; q[:3] = dive[0][:3] * (1 - w) + dive[1][:3] * w
        cam.append([*c, q[0], q[1], q[2]])
    P = np.array(cam)
    # nicht durch Hochhäuser fliegen: Kamera anheben, geglättet
    need = np.zeros(len(P))
    for ox in range(-40, 41, 10):
        for oy in range(-40, 41, 10): need = np.maximum(need, city.height(P[:, 0] + ox, P[:, 1] + oy) + 18 - P[:, 2])
    need = np.maximum(need, 0)
    if need.max() > 0:
        k = 14; m = np.array([need[max(0, i - k):i + k + 1].max() for i in range(len(need))]); w = np.hanning(2 * k + 1); w /= w.sum()
        P[:, 2] += np.convolve(np.pad(m, k, mode="edge"), w, "valid")
    return P
