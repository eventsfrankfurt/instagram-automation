"""Boden des Stadtmodells: Main und Seen, Grünflächen, Straßen, Schienen (OpenStreetMap, © OpenStreetMap-Mitwirkende, ODbL)."""
import json, math, pathlib
import numpy as np
from .build_city import ORIGIN, TILE

WIDTH = {"motorway": 11, "trunk": 10, "primary": 10, "secondary": 9, "tertiary": 8, "motorway_link": 6, "trunk_link": 6, "primary_link": 6,
         "secondary_link": 6, "residential": 6, "unclassified": 6, "living_street": 5, "pedestrian": 6}
CLS = {"motorway": 3, "trunk": 3, "primary": 2, "secondary": 2, "tertiary": 1, "motorway_link": 2, "trunk_link": 2, "primary_link": 2, "secondary_link": 2}


def _load(d, n): return json.loads((pathlib.Path(d) / f"{n}.json").read_text(encoding="utf8"))["elements"]


def trees(green, W, roads, xy, out):
    """Bäume in Parks (zufällig, je ≈ 170 m²) und entlang der Straßen, nie auf Gebäuden oder im Wasser. Kacheln 500 m."""
    from PIL import Image
    from shapely import contains_xy, prepare
    out = pathlib.Path(out); m = json.loads((out / "heights.json").read_text()); hm = np.asarray(Image.open(out / "heights.png")); rng = np.random.default_rng(7); P = []
    x0, y0, x1, y1 = green.bounds
    for gx in np.arange(x0, x1, 500):                       # kachelweise, damit contains_xy schnell bleibt
        import shapely
        strip = shapely.clip_by_rect(green, gx, y0, gx + 500, y1)
        if strip.is_empty: continue
        n = int(500 * (y1 - y0) / 170); q = np.column_stack([rng.uniform(gx, gx + 500, n), rng.uniform(y0, y1, n)]); prepare(strip)
        P.append(q[contains_xy(strip, q[:, 0], q[:, 1])])
    for e in roads:
        hw = e["tags"]["highway"]
        if hw.startswith("motorway") or "link" in hw or e["tags"].get("tunnel") or e["tags"].get("bridge"): continue
        p = xy(e["geometry"]); d = np.diff(p, axis=0); L = np.hypot(d[:, 0], d[:, 1]); w = WIDTH[hw] / 2 + 2.6
        for a, v, l in zip(p, d, L):
            k = int(l / 11)
            if k and rng.random() < .62:
                s = (np.arange(k) + rng.random(k) * .5) / k; sd = np.where(np.arange(k) % 2, 1, -1)[:, None] * w
                P.append(a + v * s[:, None] + np.array([-v[1], v[0]]) / l * sd)
    P = np.concatenate(P); i = ((P[:, 0] - m["x0"]) / m["step"]).astype(int); j = ((P[:, 1] - m["y0"]) / m["step"]).astype(int)
    ok = (i > 0) & (j > 0) & (i < m["w"] - 1) & (j < m["h"] - 1); P, i, j = P[ok], i[ok], j[ok]; ok = (hm[j, i] == 0) & ((np.hypot(P[:, 0], P[:, 1]) < 5000) | (rng.random(len(P)) < .4)); P = P[ok]     # außen dünner
    s = rng.uniform(7, 15, len(P)); T = np.column_stack([P, s]).astype(np.float32); k = np.floor(T[:, :2] / 500).astype(int); key = (k[:, 0] + 200) * 1000 + k[:, 1] + 200
    o = np.lexsort((rng.random(len(T)), key)); T, key = T[o], key[o]; r = []
    for u in np.unique(key):
        a, b = np.searchsorted(key, u), np.searchsorted(key, u, "right"); r.append([int(a), int(b - a), float((u // 1000 - 200 + .5) * 500), float((u % 1000 - 200 + .5) * 500)])
    (out / "trees.bin").write_bytes(np.round(T * 2).astype("<i2").tobytes())      # Einheit 0,5 m; (out / "trees.json").write_text(json.dumps(r)); print(f"Bäume: {len(T)}")


def write(osm, out):
    from pyproj import Transformer
    from shapely.geometry import Polygon, LineString, box
    from shapely.ops import unary_union, polygonize, linemerge
    from shapely import make_valid, constrained_delaunay_triangles
    import shapely
    T = Transformer.from_crs(4326, 25832, always_xy=True)
    def xy(g):
        x, y = T.transform([p["lon"] for p in g], [p["lat"] for p in g])
        return np.column_stack([np.array(x) - ORIGIN[0], np.array(y) - ORIGIN[1]])
    AREA = box(-14000, -9000, 9500, 9000)

    def polys(name):
        ps = []
        for e in _load(osm, name):
            try:
                if e["type"] == "way" and len(e.get("geometry", [])) > 3:
                    ps.append(make_valid(Polygon(xy(e["geometry"]))))
                elif e["type"] == "relation":
                    o = [LineString(xy([p for p in m["geometry"] if p])) for m in e["members"] if m.get("geometry") and m.get("role") != "inner" and len(m["geometry"]) > 1]
                    n = [LineString(xy([p for p in m["geometry"] if p])) for m in e["members"] if m.get("geometry") and m.get("role") == "inner" and len(m["geometry"]) > 1]
                    outer = unary_union(list(polygonize(unary_union(o)))) if o else None
                    inner = unary_union(list(polygonize(unary_union(n)))) if n else None
                    if outer is not None and not outer.is_empty:
                        ps.append(outer.difference(inner) if inner is not None else outer)
            except Exception as ex:
                print(name, e["id"], repr(ex)[:80])
        g = shapely.set_precision(unary_union([p for p in ps if not p.is_empty]).intersection(AREA).simplify(1.2), .1)
        return g

    def mesh(g, minarea):
        tri = []
        for p in getattr(g, "geoms", [g]):
            if p.geom_type != "Polygon" or p.area < minarea:
                continue
            for t in constrained_delaunay_triangles(p).geoms:
                tri.append(np.array(t.exterior.coords)[:3])
        return np.array(tri, dtype=np.float32).reshape(-1, 2)

    water = polys("water"); W = mesh(water, 400)
    green = polys("green").difference(water); Gm = mesh(green, 900)
    # Straßen: Bänder mit (x, y, Länge s, quer −1..1, Klasse + Einbahn, Zufall)
    rows = []
    def ribbon(p, w, cls, seed):
        d = np.diff(p, axis=0); L = np.hypot(d[:, 0], d[:, 1]); keep = np.r_[True, L > .3]; p = p[keep]
        if len(p) < 2: return
        d = np.diff(p, axis=0); L = np.hypot(d[:, 0], d[:, 1]); n = np.column_stack([-d[:, 1], d[:, 0]]) / L[:, None]
        m = np.vstack([n[:1], (n[1:] + n[:-1]), n[-1:]]); m /= np.maximum(np.hypot(m[:, 0], m[:, 1]), .35)[:, None]
        s = np.r_[0, np.cumsum(L)]; a, b = p + m * w / 2, p - m * w / 2
        for k in range(len(p) - 1):
            A, B_, C, D = (*a[k], s[k], 1), (*b[k], s[k], -1), (*a[k + 1], s[k + 1], 1), (*b[k + 1], s[k + 1], -1)
            for q in (A, B_, C, C, B_, D): rows.append((*q, cls, seed))
    n = 0
    for e in _load(osm, "roads"):
        t = e["tags"]; hw = t["highway"]
        if t.get("tunnel") in ("yes", "building_passage") or t.get("area") == "yes": continue
        p = np.array(LineString(xy(e["geometry"])).simplify(.8).coords)
        ow = t.get("oneway") == "yes" or hw.startswith("motorway")
        ribbon(p, WIDTH[hw], CLS.get(hw, 0) + (8 if ow else 0), (e["id"] % 997) / 997); n += 1
    for e in _load(osm, "rail"):
        t = e["tags"]
        if t.get("tunnel") == "yes" or t.get("service") in ("yard", "siding", "spur") and False: continue
        p = np.array(LineString(xy(e["geometry"])).simplify(.6).coords)
        ribbon(p, 2.4, 4, (e["id"] % 997) / 997)
    R = np.array(rows, dtype=np.float32)
    # nach Kacheln sortieren (Dreiecksmittelpunkt), damit außerhalb des Bildes nichts gezeichnet wird
    def tiled(a, st=3):
        t = a.reshape(-1, st, a.shape[1]); c = t[:, :, :2].mean(1); k = np.floor(c / 2000).astype(int); key = (k[:, 0] + 100) * 1000 + k[:, 1] + 100
        o = np.argsort(key, kind="stable"); key = key[o]; t = t[o]; r = []
        for u in np.unique(key):
            i0, i1 = np.searchsorted(key, u), np.searchsorted(key, u, "right"); q = t[i0:i1].reshape(-1, a.shape[1])
            r.append([int(i0 * st), int((i1 - i0) * st), *[float(v) for v in (*q[:, :2].min(0), *q[:, :2].max(0))]])
        return t.reshape(-1, a.shape[1]), r
    trees(green, W, _load(osm, "roads"), xy, out)
    out = pathlib.Path(out); meta, blob = {}, b""
    for name, a in (("water", W), ("green", Gm), ("roads", R)):
        a, r = tiled(a)
        meta[name] = dict(o=len(blob), n=len(a), c=int(a.shape[1]), tiles=r); blob += a.astype("<f4").tobytes()
    (out / "ground.bin").write_bytes(blob); (out / "ground.json").write_text(json.dumps(meta))
    print(f"Boden: Wasser {len(W) // 3}, Grün {len(Gm) // 3}, Straßen/Schienen {len(R) // 3} Dreiecke ({n} Straßen), {len(blob) / 1e6:.0f} MB")


if __name__ == "__main__":
    import sys
    write(sys.argv[1], sys.argv[2])
