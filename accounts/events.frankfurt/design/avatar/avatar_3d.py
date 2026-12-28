"""3D-Avatar von events.frankfurt: dieselbe Figur wie avatar_2d.py als echtes 3D-Modell (Blender als Python-Modul).
Einmalig: pip install bpy scikit-image pillow. Aufruf: python3 avatar_3d.py [--preview] [--views]
→ avatar_3d_profil.png (1080x1080, rund zuschneidbar), avatar_3d_figur.png (transparent), avatar_3d.glb (drehbares Modell)."""
import math, pathlib, sys
import bpy, numpy as np
from mathutils import Matrix, Vector
from skimage.measure import marching_cubes

OUT = pathlib.Path(__file__).resolve().parent
PRE = "--preview" in sys.argv
VOX = .085 if PRE else .046
RED = "#E1251B"
# 1 Einheit = 100 px der 2D-Figur; x rechts, z oben, Blickrichtung der Figur = -y


# ---------- Material ----------
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


def mat(name, color, rough=.4, metal=0, coat=0, sss=0, trans=0, ior=1.45, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); i = b.inputs
    i["Base Color"].default_value = lin(color); i["Roughness"].default_value = rough; i["Metallic"].default_value = metal
    i["Coat Weight"].default_value = coat; i["Coat Roughness"].default_value = .12
    i["Transmission Weight"].default_value = trans; i["IOR"].default_value = ior
    if sss: i["Subsurface Weight"].default_value = sss; i["Subsurface Radius"].default_value = (.5, .35, .25); i["Subsurface Scale"].default_value = .25
    if emit: i["Emission Color"].default_value = lin(color); i["Emission Strength"].default_value = emit
    return m


# ---------- Mesh-Helfer ----------
def mesh(name, V, F, mats, idx=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    for m in (mats if isinstance(mats, list) else [mats]): me.materials.append(m)
    if idx is not None: me.polygons.foreach_set("material_index", np.asarray(idx, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth)); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def spline(P, n):
    """Catmull-Rom durch die Punkte, n Stützstellen"""
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for u in np.linspace(0, len(P) - 1 - 1e-9, n):
        k = int(u); t = u - k; a, b, c, d = Q[k:k + 4]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


class Field:
    """Weiche Vereinigung einfacher Körper in einem Gitter (SDF), danach Marching Cubes → glatte Vinyl-Figur"""
    def __init__(s, lo, hi, vox=None):
        s.v = vox or VOX; s.lo = np.array(lo, float); n = np.ceil((np.array(hi) - s.lo) / s.v).astype(int) + 1
        s.ax = [np.arange(k) * s.v + l for k, l in zip(n, s.lo)]; s.d = np.full(n, 9., np.float32)

    def _box(s, lo, hi, pad):
        sl = tuple(slice(max(0, int((l - pad - a[0]) / s.v)), max(0, int((h + pad - a[0]) / s.v) + 2)) for l, h, a in zip(lo, hi, s.ax))
        g = np.meshgrid(*[a[q].astype(np.float32) for a, q in zip(s.ax, sl)], indexing="ij"); return sl, g

    def _mix(s, sl, d, k, op):
        a = s.d[sl]
        if op == "sub":
            h = np.clip(.5 - .5 * (a + d) / k, 0, 1); s.d[sl] = a * (1 - h) - d * h + k * h * (1 - h)
        else:
            h = np.clip(.5 + .5 * (a - d) / k, 0, 1); s.d[sl] = a * (1 - h) + d * h - k * h * (1 - h)

    def ell(s, c, r, k=.15, op="add", rot=None):
        c = np.array(c, float); r = np.array(r, float); R = r.max()
        sl, g = s._box(c - R, c + R, 1.0)
        p = [q - o for q, o in zip(g, c)]
        if rot is not None:
            M = np.array(rot.transposed()); p = [M[i][0] * p[0] + M[i][1] * p[1] + M[i][2] * p[2] for i in range(3)]
        k0 = np.sqrt(sum((q / e) ** 2 for q, e in zip(p, r))); k1 = np.sqrt(sum((q / e ** 2) ** 2 for q, e in zip(p, r))) + 1e-6
        s._mix(sl, k0 * (k0 - 1) / k1, k, op); return s

    def tube(s, P, R, k=.15, n=None, op="add", scale=(1, 1, 1)):
        """Schlauch mit veränderlichem Radius; scale staucht ihn (Querschnitt als Ellipse)"""
        n = n or max(2, 8 * (len(P) - 1)); sc = np.array(scale, float)
        Q = spline(P, n) / sc if len(P) > 2 else np.linspace(P[0], P[1], n) / sc
        r = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(R)), R)
        W = Q * sc; pad = (r.max() * sc.max()) + .6; sl, g = s._box(W.min(0), W.max(0), pad)
        p = [q / e for q, e in zip(g, sc)]; d = None
        for a, b, ra, rb in zip(Q[:-1], Q[1:], r[:-1], r[1:]):
            ab = b - a; t = np.clip(sum((q - o) * e for q, o, e in zip(p, a, ab)) / (ab @ ab + 1e-9), 0, 1)
            e = np.sqrt(sum((q - o - t * w) ** 2 for q, o, w in zip(p, a, ab))) - (ra + (rb - ra) * t)
            d = e if d is None else np.minimum(d, e)
        s._mix(sl, d * sc.min(), k, op); return s

    def surf_y(s, x, z):
        """vorderste Oberfläche (kleinstes y) an der Stelle x, z"""
        i = int(round((x - s.ax[0][0]) / s.v)); k = int(round((z - s.ax[2][0]) / s.v)); c = s.d[i, :, k]
        j = int(np.argmax(c < 0)); a, b = c[j - 1], c[j]; return s.ax[1][j - 1] + s.v * a / (a - b)

    def obj(s, name, m):
        V, F, _, _ = marching_cubes(np.pad(s.d, 1, constant_values=9.), 0.); V = (V - 1) * s.v + s.lo
        o = mesh(name, V, F[:, ::-1], m)
        md = o.modifiers.new("glatt", "SMOOTH"); md.factor = .5; md.iterations = 3 if PRE else 5
        return o


def blade(name, base, ang, L, w, mats, bend=0., tip=.4, th=.17, yaw=0., cup=.25):
    """Feder wie in 2D: Winkel in Bildebene (0° = rechts, 90° = oben), schwarze Zackenspitze folgt der Geometrie"""
    a = math.radians(ang); u = np.array([math.cos(a) * math.cos(yaw), math.sin(yaw), math.sin(a) * math.cos(yaw)])
    n = np.array([-math.sin(a), 0, math.cos(a)]); f = np.cross(u, n)
    NU, NS = 60, 48; kb = 36; V, F, I = [], [], []
    zig = lambda s: 1 - tip + .11 * (1 - abs(((s + 1) * 1.5) % 2 - 1) * 2)
    for iu in range(NU + 1):
        for js in range(NS):
            ph = 2 * math.pi * js / NS; s = math.cos(ph); q = math.sin(ph); tb = zig(s)
            t = tb * iu / kb if iu <= kb else tb + (1 - tb) * (iu - kb) / (NU - kb)
            t = min(t, 1); W = w * (.30 + .75 * math.sin(math.pi * min(1, .12 + t * .62)) ** 1.2) * (max(0, 1 - max(0, (t - .62) / .38) ** 2.4)) ** .5
            H = th * (.6 + .5 * math.sin(math.pi * (.2 + .6 * t))) * (max(0, 1 - max(0, (t - .7) / .3) ** 2.4)) ** .5
            V.append(np.array(base) + u * L * t + n * (s * W * .5 + bend * L * t * t) + f * (q * H * .5 - cup * w * (s * s) * .3 * t))
    for iu in range(NU):
        for js in range(NS):
            j2 = (js + 1) % NS; F.append((iu * NS + js, iu * NS + j2, (iu + 1) * NS + j2, (iu + 1) * NS + js)); I.append(0 if iu < kb else 1)
    F.append(tuple(range(NS))[::-1]); I.append(0); F.append(tuple(NU * NS + j for j in range(NS))); I.append(1)
    o = mesh(name, V, F, mats, I); return o


def lathe(name, prof, m, c=(0, 0, 0), n=72, rot=None):
    V, F = [], []
    for r, z in prof:
        for j in range(n): a = 2 * math.pi * j / n; V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(len(prof) - 1):
        for j in range(n): F.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    o = mesh(name, V, F, m); o.matrix_world = Matrix.Translation(c) @ (rot.to_4x4() if rot else Matrix()); return o


def stroke(name, P, r, m, n=24, k=12):
    """dünner Strich mit runden Enden auf der Oberfläche"""
    Q = spline(P, n); T = np.gradient(Q, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; V, F = [], []
    for i in range(n):
        a = np.cross(T[i], (0, 1, 0)); a /= np.linalg.norm(a); b = np.cross(T[i], a); q = r * max(.02, 1 - abs(2 * i / (n - 1) - 1) ** 8) ** .5
        V += [Q[i] + q * (math.cos(2 * math.pi * j / k) * a + math.sin(2 * math.pi * j / k) * b) for j in range(k)]
    for i in range(n - 1): F += [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for j in range(k)]
    return mesh(name, V, F, m)


def ball(name, c, r, m, seg=48):
    prof = [(max(1e-4, r * math.sin(math.pi * i / (seg // 2))), -r * math.cos(math.pi * i / (seg // 2))) for i in range(seg // 2 + 1)]
    return lathe(name, prof, m, c, seg)


# ---------- Figur ----------
def build():
    W = mat("Weiss", "#F6F3EC", .5, sss=.12); K = mat("Tinte", "#1C1C1E", .38, coat=.25); G = mat("Schnabel", "#F2A922", .34, coat=.4, sss=.05)
    GD = mat("Unterschnabel", "#D0820F", .38, coat=.3); CR = mat("Krone", "#FFC438", .28, metal=.6); CB = mat("Kronenband", "#FFD873", .25, metal=.7); R = mat("Rot", RED, .25, coat=.6)
    EW = mat("Augapfel", "#FFFFFF", .15, coat=1); IR = mat("Iris", "#F2A922", .2, coat=1); HL = mat("Glanzpunkt", "#FFFFFF", .2, emit=1.2)
    GL = mat("Glas", "#FFFFFF", .02, trans=1, ior=1.3); SE = mat("Sekt", "#FFD766", .1, trans=.25, ior=1.2, emit=.22)

    # Kopf: Schädel + Federkragen
    H = Field((-3.7, -3.2, 5.2), (3.7, 3.4, 12))
    H.ell((0, 0, 8.6), (2.52, 2.3, 2.62), .3).ell((0, -.1, 7.6), (2.35, 2.05, 1.7), .6)
    def tufts(z, n, r0, out, drop, rad, skip, off=0.):
        for i in range(n):
            a = 2 * math.pi * (i + off) / n; f = abs((a + math.pi / 2 + math.pi) % (2 * math.pi) - math.pi)   # Abstand zur Vorderseite
            if f < skip: continue
            dx, dy = math.cos(a), math.sin(a) * .9
            H.tube([(dx * (r0 - .7), dy * (r0 - .7), z + .5), (dx * r0, dy * r0, z + .08), (dx * (r0 + out), dy * (r0 + out), z - drop)], [rad, rad * .8, .05], .12, 9)
    tufts(8.35, 13, 2.42, .72, .12, .52, 1.15); tufts(7.45, 13, 2.40, .62, .34, .52, 1.0, .5); tufts(6.75, 14, 2.02, .52, .50, .50, .0, .5)
    head = H.obj("Kopf", W)

    # Körper mit erhobenem Flügel-Arm, Faust, linkem Flügelansatz, Beinen
    B = Field((-4.1, -3, .9), (5.4, 3, 8.4))
    B.ell((0, .1, 4.45), (2.32, 2.05, 2.62), .3).ell((0, 0, 6.2), (1.7, 1.5, 1.2), .6)
    marks = []
    for z, xs in [(4.9, (-.62, 0, .62)), (4.2, (-.93, -.31, .31, .93)), (3.5, (-.62, 0, .62))]:   # Brustfedern als Striche wie in 2D
        for x in xs:
            Q = [(x + .21 * math.cos(q), z + .16 * math.sin(q)) for q in np.radians([180, 215, 270, 325, 360])]
            marks.append([(a, B.surf_y(a, b) - .01, b) for a, b in Q])
    for i, Q in enumerate(marks): stroke(f"Brustfeder{i}", Q, .042, K)
    B.tube([(1.5, .1, 5.7), (2.5, -.15, 5.05), (3.45, -.4, 5.12), (4.0, -.62, 5.85), (4.08, -.95, 6.7)], [.85, .82, .72, .6, .52], .35, 30)
    gx, gy = 4.0, -1.75
    B.ell((gx + .10, gy + .45, 6.92), (.66, .72, .80), .25).ell((gx + .10, gy + .02, 6.92), (.66, .60, .78), .15)      # Faust
    for z, dx in [(7.36, 0), (6.92, -.07), (6.48, .02)]: B.tube([(gx + .1, gy - .30, z), (gx - .34 + dx, gy - .22, z), (gx - .46 + dx, gy + .15, z)], [.30, .27, .24], .07, 12)
    for z in (7.14, 6.70):      # Fingerkerben: von links bis kurz vor den Handrücken
        B.tube([(gx + .74 * math.cos(q), gy + .72 * math.sin(q), z) for q in np.radians([-175, -145, -115, -88, -62])], [.06, .10, .10, .08, .02], .06, 20, op="sub")
    B.ell((-2.35, .15, 5.45), (1.05, .62, .80), .35, rot=Matrix.Rotation(-.5, 3, "Y"))
    for x, z, q in [(-3.05, 5.0, .52), (-2.72, 4.55, .5), (-2.25, 4.3, .46)]: B.ell((x, .1, z), (q, .42, q), .1)
    for s in (-1, 1): B.tube([(s * 1.0, .1, 2.6), (s * 1.08, .05, 1.75), (s * 1.08, 0, 1.38)], [.85, .66, .52], .25, 10)
    body = B.obj("Koerper", W)

    # Schwungfedern links, rechts, Schwanz
    for i, (a, L, b) in enumerate([(-98, 3.0, -.10), (-116, 3.4, -.08), (-134, 3.6, -.06), (-152, 3.6, -.03), (-170, 3.4, 0)]):
        blade(f"FederL{i}", (-2.15, .35 + .10 * i, 5.35), a, L, 1.12, [W, K], b, .36, yaw=.10)
    for i, (x, z, a, L, b) in enumerate([(2.05, 4.8, -72, 2.2, .05), (2.62, 4.75, -58, 2.4, .06), (3.2, 4.9, -43, 2.4, .07), (3.7, 5.3, -27, 2.1, .08)]):
        blade(f"FederR{i}", (x, .05 - .12 * i, z), a, L, .95, [W, K], b, .42, yaw=.08)
    for i, (x, a, L) in enumerate([(-.6, -112, 2.7), (.6, -68, 2.7), (0, -90, 2.9)]):
        blade(f"Schwanz{i}", (x, 1.35 + .12 * i, 3.4), a, L, 1.1, [W, K], 0, .5, yaw=.35)

    # Füße
    for s in (-1, 1):
        T = Field((s * 1.08 - 1.5, -2.2, -.15), (s * 1.08 + 1.5, 1.5, 2.0))
        T.tube([(s * 1.08, 0, 1.7), (s * 1.08, -.05, .5)], [.33, .36], .1)
        for dx, dy in [(-s * .72, -1.25), (0, -1.6), (s * .95, -1.15), (0, .95)]:
            T.tube([(s * 1.08, -.05, .5), (s * 1.08 + dx * .55, dy * .55, .46), (s * 1.08 + dx * .92, dy * .92, .28), (s * 1.08 + dx * 1.08, dy * 1.12, .04)], [.36, .30, .25, .05], .16, 18)
        T.obj(f"Fuss{s}", G)

    # Schnabel
    U = Field((-1.6, -4.4, 6.0), (1.6, -1, 9.3), VOX * .8)
    U.tube([(0, -1.7, 8.35), (0, -2.55, 8.25), (0, -3.25, 7.85), (0, -3.62, 7.2), (0, -3.5, 6.56)], [.60, .66, .55, .31, .05], .1, 30, scale=(1.46, 1, 1))
    for s in (-1, 1): U.tube([(s * .55, -2.35, 8.0), (s * .98, -2.2, 7.72)], [.42, .22], .25)
    for s in (-1, 1):
        y = U.surf_y(s * .36, 8.12); U.ell((s * .36, y, 8.12), (.15, .22, .07), .05, "sub", rot=Matrix.Rotation(s * .35, 3, 'Y'))
    U.obj("Schnabel", G)
    L = Field((-1.8, -3.8, 5.6), (1.8, -1, 8.4), VOX * .8)
    L.tube([(-1.12, -1.95, 7.72), (-.98, -2.35, 7.15), (-.55, -2.85, 6.62), (0, -3.08, 6.42), (.55, -2.85, 6.62), (.98, -2.35, 7.15), (1.12, -1.95, 7.72)], [.13, .19, .21, .22, .21, .19, .13], .05, 48)
    L.obj("Unterschnabel", GD)
    M = Field((-1.7, -3.6, 5.6), (1.7, -.8, 8.6), VOX * .8); M.ell((0, -1.75, 7.2), (1.08, 1.12, .92), .1); M.obj("Mund", K)
    Z = Field((-1, -3.6, 6), (1, -1.2, 7.6), VOX * .8); Z.ell((0, -2.62, 6.68), (.58, .42, .22), .1); Z.obj("Zunge", R)

    # Augen: Kugeln im Kopf, dunkler Rand dahinter, Blick zur Kamera
    for s, cz in ((-1, 8.62), (1, 8.72)):
        c = Vector((s * 1.17, -1.42, cz)); g = Vector((s * .16 + .03, -1, .02)).normalized(); rot = Vector((0, 0, 1)).rotation_difference(g).to_matrix()
        ball(f"Augenrand{s}", c, .955, K, 96)      # schwarze Kugel, darauf Kappen: Augapfel, Iris, Pupille → sauber runder Rand
        cap = lambda q, r, k: [(max(1e-4, r * math.sin(math.radians(q) * i / k)), r * math.cos(math.radians(q) * i / k)) for i in range(k + 1)][::-1]
        lathe(f"Auge{s}", cap(54, .966, 30), EW, c, 96, rot=rot)
        lathe(f"Iris{s}", cap(29, .974, 14), IR, c, rot=rot); lathe(f"Pupille{s}", cap(20.5, .985, 12), K, c, rot=rot)
        g2 = (g + Vector((.17, 0, .17))).normalized(); lathe(f"Glanz{s}", cap(6.5, .996, 6), HL, c, rot=Vector((0, 0, 1)).rotation_difference(g2).to_matrix())
    # Brauen: links tief (Logo-Blick), rechts hochgezogen
    for nm, pts, rr in [("BraueL", [(-.42, 8.62), (-.98, 9.12), (-1.6, 9.36), (-2.1, 9.36)], [.07, .30, .30, .06]),
                        ("BraueR", [(.36, 9.22), (.88, 9.78), (1.5, 9.92), (2.12, 9.60)], [.06, .27, .29, .06])]:
        E_ = Field((-3, -3.4, 8), (3, 0, 10.6), VOX * .8); P = []
        for x, z in pts:
            y = H.surf_y(x, z); e = Vector((x - (1.17 if x > 0 else -1.17), z - (8.72 if x > 0 else 8.62)))
            if e.length < .96: y = min(y, -1.42 - math.sqrt(.96 ** 2 - e.length_squared))
            P.append((x, y - .04, z))
        E_.tube(P, rr, .05, 36, scale=(1, .8, 1)); E_.obj(nm, K)

    # Krone: Zackenring, helles Band, roter Stein
    N, S = 6, 16; V, F = [], []
    rows = [0, .25, .5, .75, 1]
    for r_ in rows:
        for j in range(N * S):
            a = -math.pi / 2 + 2 * math.pi * j / (N * S); q = abs((j / S) % 1 - .5) * 2; h = .78 + 1.12 * q * (1.0)
            z = h * r_; rad = 1.30 + .30 * z; V.append((rad * math.cos(a), rad * math.sin(a), z))
    n = N * S
    for i in range(len(rows) - 1):
        for j in range(n): F.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    tilt = Matrix.Translation((.05, -.12, 10.80)) @ Matrix.Rotation(math.radians(7), 4, "Y") @ Matrix.Rotation(math.radians(4), 4, "X")
    c = mesh("Krone", V, F, CR, smooth=False); c.matrix_world = tilt
    sd = c.modifiers.new("dick", "SOLIDIFY"); sd.thickness = .17; sd.offset = 0
    bv = c.modifiers.new("fase", "BEVEL"); bv.width = .045; bv.segments = 3; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(40)
    t = [(1.33 + .15 * math.cos(q), .22 + .24 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 25)]
    lathe("Kronenband", t, CB, n=96).matrix_world = tilt
    for j in range(N):
        a = -math.pi / 2 + 2 * math.pi * j / N; ball(f"Stein{j}", (0, 0, 0), .15, R, 32).matrix_world = tilt @ Matrix.Translation((1.45 * math.cos(a), 1.45 * math.sin(a), .22))

    # Sektglas: Außen- und Innenwand, Sekt innen, Perlen
    z0 = 5.62
    out = [(1e-4, z0), (.55, z0), (.59, z0 + .05), (.45, z0 + .12), (.2, z0 + .22), (.085, z0 + .42), (.08, 7.5), (.10, 7.72), (.26, 7.95), (.47, 8.35), (.60, 8.9), (.645, 9.5), (.63, 10.25)]
    inn = [(.585, 10.27), (.60, 9.5), (.555, 8.9), (.425, 8.38), (.22, 8.02), (1e-4, 7.9)]
    sm = lambda P, k: [tuple(p) for p in spline(P, k)]
    lathe("Glas", [(max(1e-4, r), z) for r, z in out[:3] + sm(out[2:], 60)[1:] + sm(inn, 40)], GL, (gx, gy, 0), 96)
    li = [(1e-4, 7.93), (.20, 8.05), (.40, 8.40), (.53, 8.9), (.577, 9.45), (.577, 9.62)]
    lathe("Sekt", [(max(1e-4, r), z) for r, z in sm(li, 40)] + [(.3, 9.62), (1e-4, 9.62)], SE, (gx, gy, 0), 96)
    for i, (x, y, z, r) in enumerate([(-.2, -.48, 9.2, .055), (.18, -.5, 9.0, .05), (-.05, -.5, 8.7, .05), (.12, -.42, 8.45, .04), (.3, -.42, 9.38, .04), (-.32, -.4, 8.85, .04)]):
        ball(f"Perle{i}", (gx + x, gy + y, z), r, HL, 20)
    for i, (x, z, r) in enumerate([(-.30, 10.75, .13), (.22, 10.95, .19), (-.10, 11.42, .11)]): ball(f"Blase{i}", (gx + x, gy, z), r, IR, 32)
    return head, body


# ---------- Szene ----------
def area(loc, target, size, power, color="#FFFFFF"):
    l = bpy.data.lights.new("Licht", "AREA"); l.shape = "DISK"; l.size = size; l.energy = power; l.color = lin(color)[:3]
    o = bpy.data.objects.new("Licht", l); bpy.context.scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens):
    c = bpy.data.cameras.new("Kamera"); c.lens = lens; o = bpy.data.objects.new("Kamera", c); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.camera = o


def render(path, w, h):
    s = bpy.context.scene; s.render.resolution_x, s.render.resolution_y = w, h; s.render.resolution_percentage = 50 if PRE else 100
    s.render.filepath = str(path); bpy.ops.render.render(write_still=True)


def licht(samples):
    """Render-Einstellungen, Welt und Lampen"""
    s = bpy.context.scene
    s.render.engine = "CYCLES"; s.cycles.device = "CPU"; s.cycles.samples = samples; s.cycles.use_denoising = True
    s.cycles.max_bounces = 12; s.cycles.transmission_bounces = 10; s.render.film_transparent = True; s.cycles.film_transparent_glass = True
    s.view_settings.view_transform = "Khronos PBR Neutral"; s.render.image_settings.file_format = "PNG"; s.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("Welt"); s.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.75, .78, .85, 1)
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = .5
    area((-9, -13, 17), (0, 0, 7), 6, 2700, "#FFF3E2"); area((13, -9, 7), (0, 0, 6), 8, 420, "#E8EEFF")
    area((2, -24, 13), (0, 0, 9), 9, 900, "#FFFFFF")      # Spiegelung für die Krone
    area((-9, 10, 12), (0, 0, 7), 5, 1100, "#FFF1EC"); area((10, 9, 11), (0, 0, 7), 5, 1300, "#FFF1EC")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene
    build()
    licht(32 if PRE else 64)
    tmp = OUT if not PRE else pathlib.Path(sys.argv[-1])
    if "--views" in sys.argv:
        for nm, loc in [("seite", (26, -9, 8)), ("hinten", (6, 28, 9))]: camera(loc, (0, 0, 6.3), 58); render(tmp / f"view_{nm}.png", 1200, 1500)
    camera((1.0, -30, 7.6), (.25, 0, 6.45), 70); render(tmp / "avatar_3d_figur.png", 1200, 1500)
    camera((1.6, -30, 9.0), (.42, 0, 8.55), 94); render(tmp / "_bust.png", 1080, 1080)
    compose(tmp)
    if not PRE:
        for o in list(s.objects):
            if o.type != "MESH": bpy.data.objects.remove(o); continue
            if len(o.data.polygons) > 6000: d = o.modifiers.new("klein", "DECIMATE"); d.ratio = 6000 / len(o.data.polygons) if o.name not in ("Kopf", "Koerper") else 45000 / len(o.data.polygons)
        bpy.ops.export_scene.gltf(filepath=str(OUT / "avatar_3d.glb"), export_format="GLB", export_apply=True)


def compose(d):
    """Profilbild: Logo-Rot, Figur endet vor dem Kreisrand (roter Ring wie bei 2D)"""
    from PIL import Image, ImageDraw
    f = Image.open(d / "_bust.png").convert("RGBA"); n = f.width; k = 4
    m = Image.new("L", (n * k, n * k), 0); q = n * k * .0275; ImageDraw.Draw(m).ellipse((q, q, n * k - q, n * k - q), fill=255); m = m.resize((n, n), 3)
    yy, xx = np.mgrid[0:n, 0:n] / n; g = np.clip(1 - np.hypot(xx - .5, yy - .42) / .62, 0, 1)[..., None] ** 1.3
    c = np.array([225, 37, 27]) + g * (np.array([246, 74, 58]) - np.array([225, 37, 27]))
    bg = Image.fromarray(c.round().astype(np.uint8)); a = Image.fromarray((np.asarray(f.split()[3], float) * np.asarray(m, float) / 255).round().astype(np.uint8))
    bg.paste(f.convert("RGB"), (0, 0), a); bg.save(d / "avatar_3d_profil.png"); (d / "_bust.png").unlink()


if __name__ == "__main__":
    main()
