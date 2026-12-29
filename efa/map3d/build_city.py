"""Baut das 3D-Stadtmodell aus den amtlichen LoD2-Gebäuden des Landes Hessen (einmalig, nicht je Reel).

  python3 -m efa.map3d.build_city --lod2 ORDNER_MIT_ZIPS --osm ORDNER --out efa/map3d/data

--lod2: die Stadtteil-ZIPs „…-LoD2.zip“ aus dem Downloadcenter gds.hessen.de (3D-Daten → 3D-Gebäudemodelle LoD2 → Frankfurt).
--osm:  water.json, green.json, roads.json, rail.json (Overpass, „out geom“), siehe README.md.

Koordinaten: Meter relativ zu ORIGIN (ETRS89/UTM32), x = Ost, y = Nord, z = Höhe über dem Fuß des Gebäudes
(Gelände wird flach gelegt – Frankfurt ist im Zentrum eben, Straßen und Main liegen dadurch immer passend).

Ausgabe je Kachel (1 km): Vertices int16 (x, y in dm relativ zur Kachelmitte), uint16 z in dm, uint8 seed, uint8 Nutzungsart;
Indizes uint32. Gebäude in der Kachel nach Größe sortiert → die ersten n % der Indizes sind die Fern-Stufe (LOD).
"""
import argparse, concurrent.futures as cf, gzip, hashlib, io, json, math, pathlib, struct, zipfile
import numpy as np

ORIGIN = (476900.0, 5551200.0)      # Innenstadt
TILE = 1000.0
G = "{http://www.opengis.net/gml}"; B = "{http://www.opengis.net/citygml/building/1.0}"; GEN = "{http://www.opengis.net/citygml/generics/1.0}"


def _rings(poly):
    out = []
    for side in ("exterior", "interior"):
        for s in poly.iter(G + side):
            pl = s.find(".//" + G + "posList")
            if pl is None or not pl.text:
                continue
            a = np.array(pl.text.split(), dtype=np.float64).reshape(-1, 3)
            if len(a) > 1 and np.allclose(a[0], a[-1]):
                a = a[:-1]
            if len(a) >= 3:
                out.append(a)
            elif side == "exterior":
                return []
    return out


def _tri(rings):
    """Ebenes Polygon (mit Löchern) → Dreiecke, Umlaufsinn wie das Original (Normale nach außen)."""
    import mapbox_earcut as ec
    a = rings[0]; n = np.zeros(3)
    q = np.roll(a, -1, axis=0)
    n[0] = ((a[:, 1] - q[:, 1]) * (a[:, 2] + q[:, 2])).sum(); n[1] = ((a[:, 2] - q[:, 2]) * (a[:, 0] + q[:, 0])).sum(); n[2] = ((a[:, 0] - q[:, 0]) * (a[:, 1] + q[:, 1])).sum()
    if np.linalg.norm(n) < 1e-3:
        return None
    pts = np.vstack(rings); k = int(np.argmax(np.abs(n)))
    ax = [i for i in range(3) if i != k]
    if len(pts) == 3:
        return pts, np.array([[0, 1, 2]])
    p2 = pts[:, ax] - pts[0, ax]
    idx = ec.triangulate_float64(p2, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3).astype(np.int64)
    if not len(idx):
        return None
    v = pts[idx]; tn = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    flip = tn @ n < 0
    idx[flip] = idx[flip][:, ::-1]
    return pts, idx


BW_KEEP = ("51001", "51002", "51006", "53001")      # Bauwerke: Türme, Schornsteine, Tribünen, Brücken


def parse(zpath):
    """ein Stadtteil → Liste (id, func, verts Nx3 (dm, lokal), idx Mx3, base, area)"""
    from lxml import etree
    out = []
    with zipfile.ZipFile(zpath) as z:
        name = [n for n in z.namelist() if n.endswith(".gml")][0]
        ctx = etree.iterparse(io.BufferedReader(z.open(name), 1 << 20), events=("end",), tag=B + "Building", huge_tree=True)
        for _, el in ctx:
            vs, ix, off, zmin, area = [], [], 0, 1e9, 0.0
            for kind in ("WallSurface", "RoofSurface", "OuterCeilingSurface", "ClosureSurface"):
                for s in el.iter(B + kind):
                    for poly in s.iter(G + "Polygon"):
                        r = _rings(poly)
                        if not r:
                            continue
                        zmin = min(zmin, r[0][:, 2].min())
                        t = _tri(r)
                        if t is None:
                            continue
                        p, i = t; vs.append(p); ix.append(i + off); off += len(p)
                        if kind == "RoofSurface":
                            d = p[i]; e1, e2 = d[:, 1] - d[:, 0], d[:, 2] - d[:, 0]; area += abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2
            if vs:
                v = np.vstack(vs); i = np.vstack(ix)
                h = v[:, 2].max() - zmin
                fn = el.findtext(B + "function") or ""
                bw = fn.split("_")[0] in BW_KEEP
                if (h >= 2.6 and area >= 18) or (bw and h < 200):
                    v = v - [ORIGIN[0], ORIGIN[1], zmin]
                    q = np.round(v * 10).astype(np.int32)
                    u, inv = np.unique(q, axis=0, return_inverse=True)
                    i = inv.reshape(-1)[i]
                    i = i[(i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])]
                    try: fc = int(fn.split("_")[-1])
                    except ValueError: fc = 0
                    if bw:
                        fc = -int(fn.split("_")[0])
                    if len(i):
                        out.append((el.get(G + "id"), fc, u, i.astype(np.uint32), float(zmin), float(area)))
            el.clear()
            while el.getprevious() is not None:
                del el.getparent()[0]
    return out


def usage(fc):
    """ALKIS-Gebäudefunktion → 0 Wohnen, 1 Büro/Gewerbe, 2 Industrie/Halle, 3 öffentlich/Kultur"""
    if fc < 0: return 4 if fc == -53001 else 2      # Bauwerke: Brücke bzw. Turm/Tribüne
    if 1000 <= fc < 2000: return 0
    if 2100 <= fc < 2200 or fc in (2140, 2143): return 2
    if 2000 <= fc < 3000: return 1
    if 3000 <= fc < 4000: return 3
    return 0


def parse_cached(a):
    z, cache = a
    import pickle
    p = pathlib.Path(cache) / (pathlib.Path(z).stem + ".pkl")
    if not p.exists():
        d = parse(z); p.write_bytes(pickle.dumps(d))
        return str(p), len(d), sum(len(x[3]) for x in d)
    return str(p), -1, 0


HM = 5.0      # Höhenkarte: Meter je Pixel


def height_map(roofs, out):
    """Höhenkarte (max. Gebäudehöhe je 5-m-Feld, Wert × 1,5 m) für den Sichttest der Kamera."""
    from PIL import Image, ImageDraw
    lo = np.min([v[:, :2].min(0) for v, _ in roofs], axis=0) / 10 - 50; hi = np.max([v[:, :2].max(0) for v, _ in roofs], axis=0) / 10 + 50
    w, h = (np.ceil((hi - lo) / HM)).astype(int)
    im = Image.new("L", (int(w), int(h)), 0); d = ImageDraw.Draw(im); tr = []
    for v, i in roofs:
        t = v[i].astype(np.float32) / 10
        e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        k = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) > 4      # nur Dachflächen (im Grundriss sichtbar)
        if k.any():
            tr.append(np.concatenate([((t[k][:, :, :2] - lo) / HM).reshape(-1, 6), t[k][:, :, 2].max(1, keepdims=True)], axis=1))
    tr = np.concatenate(tr); tr = tr[np.argsort(tr[:, 6])]
    for row, z in zip(tr[:, :6].tolist(), np.clip(np.ceil(tr[:, 6] / 1.5), 1, 255).astype(int).tolist()):
        d.polygon(row, fill=z, outline=z)
    im.save(out / "heights.png", optimize=True)
    (out / "heights.json").write_text(json.dumps(dict(x0=float(lo[0]), y0=float(lo[1]), step=HM, scale=1.5, w=int(w), h=int(h))))


def europaturm():
    """Der Europaturm fehlt in LoD2 (dort nur der Sockel): Rotationskörper nach den bekannten Maßen (337,5 m, Kanzel ab 218 m)."""
    prof = [(10, 0), (8.2, 60), (6.6, 200), (7, 214), (24, 220), (29.5, 224), (29.5, 231), (22, 237), (12, 243), (5, 246), (3.6, 250), (2.6, 296), (.8, 337.5)]
    n, v, i = 28, [], []
    for r, z in prof:
        for k in range(n):
            v.append((475325.9 - ORIGIN[0] + r * math.cos(2 * math.pi * k / n), 5553738.0 - ORIGIN[1] + r * math.sin(2 * math.pi * k / n), z))
    for a in range(len(prof) - 1):
        for k in range(n):
            p, q = a * n + k, a * n + (k + 1) % n
            i += [(p, q, q + n), (p, q + n, p + n)]
    return "EUROPATURM", -1, np.round(np.array(v) * 10).astype(np.int32), np.array(i, dtype=np.uint32), 0.0, 400.0


def write_city(pkls, out):
    import pickle
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    tiles, seen = {}, set()
    items = [b for p in pkls for b in pickle.loads(pathlib.Path(p).read_bytes())]
    # Brücken: Höhe der Fahrbahn über dem Boden = absolute Höhe minus Fußhöhe der nächsten Gebäude
    foot = np.array([[(b[2][:, 0].min() + b[2][:, 0].max()) / 20, (b[2][:, 1].min() + b[2][:, 1].max()) / 20, b[4]] for b in items if b[1] >= 0])
    for b in [europaturm()] + items:
            id_, fc, v, i, base, area = b
            if id_ in seen:
                continue
            seen.add(id_)
            if fc == -53001:
                c = (v.min(0) + v.max(0)) / 20.0
                near = np.argsort(((foot[:, :2] - c[:2]) ** 2).sum(1))[:12]
                up = min(16.0, max(0.6, base - float(np.median(foot[near, 2]))))
                v = v + np.array([0, 0, round(up * 10)], dtype=np.int32)
            c = (v.min(0) + v.max(0)) / 20.0
            tiles.setdefault((math.floor(c[0] / TILE), math.floor(c[1] / TILE)), []).append((id_, fc, v, i, area, c))
    meta, blob, table, roofs = [], io.BytesIO(), [], []
    for (tx, ty), bs in sorted(tiles.items()):
        bs.sort(key=lambda b: -(b[4] ** 0.5) * (b[2][:, 2].max() / 10.0))     # groß zuerst
        cx, cy = (tx + .5) * TILE, (ty + .5) * TILE
        V, I, off, ni = [], [], 0, 0; cuts = []
        for id_, fc, v, i, area, c in bs:
            a = np.zeros(len(v), dtype=[("x", "<i2"), ("y", "<i2"), ("z", "<i2"), ("s", "u1"), ("u", "u1")])
            a["x"] = np.clip(v[:, 0] - round(cx * 10), -32767, 32767); a["y"] = np.clip(v[:, 1] - round(cy * 10), -32767, 32767); a["z"] = v[:, 2]
            a["s"] = int(hashlib.md5(id_.encode()).hexdigest()[:2], 16); a["u"] = usage(fc)
            if id_ == "EUROPATURM": a["u"] = 5
            V.append(a); I.append(i + off)
            roofs.append((v, i))
            table.append((len(meta), ni, i.size, v[:, 0].min(), v[:, 1].min(), v[:, 0].max(), v[:, 1].max(), v[:, 2].max()))
            off += len(v); ni += i.size
            cuts.append((ni, (area ** .5) * v[:, 2].max() / 10))
        vb, ib = np.concatenate(V).tobytes(), np.concatenate(I).astype("<u4").tobytes()
        lod = [next((n for n, s in reversed(cuts) if s >= lim), 0) for lim in (90, 260)]   # nur mittlere / nur große Gebäude
        o = blob.tell(); blob.write(vb); blob.write(ib)
        hmax = max(b[2][:, 2].max() for b in bs) / 10
        meta.append(dict(x=cx, y=cy, h=float(hmax), v=off, i=ni, o=o, lod=[int(ni), int(lod[0]), int(lod[1])]))
    (out / "city.bin").write_bytes(blob.getvalue())
    height_map(roofs, out)
    np.save(out / "buildings.npy", np.array(table, dtype=np.int32))
    (out / "city.json").write_text(json.dumps(dict(origin=ORIGIN, tile=TILE, tiles=meta)))
    print(f"{len(seen)} Gebäude, {len(meta)} Kacheln, {sum(m['i'] for m in meta) / 3e6:.2f} Mio. Dreiecke, {sum(m['v'] for m in meta) / 1e6:.2f} Mio. Punkte, "
          f"{blob.tell() / 1e6:.0f} MB, Fernstufen {[round(sum(m['lod'][k] for m in meta) / 3e6, 2) for k in range(3)]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--lod2", required=True); ap.add_argument("--osm"); ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default="/tmp/lod2_cache"); ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args(); pathlib.Path(a.cache).mkdir(parents=True, exist_ok=True)
    zs = sorted(pathlib.Path(a.lod2).glob("*.zip"), key=lambda p: -p.stat().st_size)
    with cf.ProcessPoolExecutor(a.jobs) as ex:
        res = []
        for r in ex.map(parse_cached, [(str(z), a.cache) for z in zs]):
            res.append(r[0]); print(*r, flush=True)
    write_city(res, a.out)
    if a.osm:
        from . import build_ground
        build_ground.write(a.osm, a.out)
