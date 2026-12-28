"""Der Avatar bewegt sich und spricht. Baut für avatar_3d.py ein Skelett, legt die Kurven aus avatar_stimme.py darauf und rendert.
python3 avatar_reden.py --wav stimme.wav --out DIR [--teil 0/2] | --glb | --proben   (stimme.json mit den Wortzeiten liegt neben der WAV)"""
import argparse, json, math, pathlib, sys
import bpy, numpy as np
from mathutils import Matrix, Quaternion, Vector
import avatar_3d as A, avatar_stimme as V

BW, BH = 1080, 1290          # gerenderter Ausschnitt; wird im Film auf 1080x1920 gesetzt
E = {-1: Vector((-1.17, -1.42, 8.62)), 1: Vector((1.17, -1.42, 8.72))}
GLX, GLY = 4.0, -1.75
PERLEN = [(-.2, -.48, 9.2), (.18, -.5, 9.0), (-.05, -.5, 8.7), (.12, -.42, 8.45), (.3, -.42, 9.38), (-.32, -.4, 8.85)]
BLASEN = [(-.30, 10.75), (.22, 10.95), (-.10, 11.42)]
KNOCHEN = [("wurzel", None, (0, 0, 0)), ("huefte", "wurzel", (0, 0, 1.6)), ("brust", "huefte", (0, 0, 4.2)), ("kopf", "brust", (0, .1, 6.3)),
           ("krone", "kopf", (0, -.1, 10.8)), ("kiefer", "kopf", (0, -1.7, 7.85)), ("mund", "kopf", (0, -1.7, 7.85)), ("braueL", "kopf", (-1.2, -1.9, 9.1)), ("braueR", "kopf", (1.2, -1.9, 9.6)),
           ("augeL", "kopf", E[-1]), ("augeR", "kopf", E[1]), ("lidL", "kopf", E[-1]), ("lidR", "kopf", E[1]),
           ("oberarm", "brust", (1.6, 0, 5.75)), ("unterarm", "oberarm", (3.45, -.4, 5.1)), ("hand", "unterarm", (4.08, -1.3, 6.3)),
           ("fluegel", "brust", (-1.65, .15, 5.65)), ("schwanz", "huefte", (0, 1.3, 3.5))]
KNOCHEN += [(f"feder{i}", "fluegel", (-2.15, .35 + .1 * i, 5.35)) for i in range(5)]
KNOCHEN += [(f"perle{i}", "hand", (GLX + x, GLY + y, z)) for i, (x, y, z) in enumerate(PERLEN)] + [(f"blase{i}", "hand", (GLX + x, GLY, z)) for i, (x, z) in enumerate(BLASEN)]


def lider(weiss, tinte):
    """Augenlider: Halbkugeln in geschlossener Stellung; offen stecken sie verkleinert in der Augenkugel"""
    pol = Vector((0, -math.cos(math.radians(50)), math.sin(math.radians(50)))); q = Vector((0, 0, 1)).rotation_difference(pol).to_matrix(); r = 1.012
    for s, n in ((-1, "L"), (1, "R")):
        A.lathe(f"Lid{n}", [(max(1e-4, r * math.sin(a)), r * math.cos(a)) for a in np.linspace(0, math.pi / 2, 30)][::-1], weiss, E[s], 96, rot=q)
        A.lathe(f"Lidrand{n}", [(r + .034 * math.cos(a), .034 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)], tinte, E[s], 96, rot=q)


def st(x, a, b): u = np.clip((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)


def gewichte(name, P):
    x, y, z = P.T; eins = np.ones(len(P))
    if name == "Koerper" or name.startswith("Brustfeder"):
        w = {"wurzel": eins * 1.}
        def ueber(b, m):
            for k in w: w[k] = w[k] * (1 - m)
            w[b] = m
        ueber("huefte", st(z, 1.2, 2.9)); ueber("brust", st(z, 3.0, 5.0))
        ueber("oberarm", st(x, 1.55, 2.75) * st(z, 3.8, 4.4)); u = ((x - 3.45) + (z - 5.1)) * .707
        ueber("unterarm", st(u, -.45, .6) * (x > 2.4)); ueber("hand", st(z, 5.85, 6.45) * (x > 3.0))
        ueber("fluegel", st(-x, 1.75, 2.45) * st(z - .7 * (x + 2), 3.9, 4.7)); return w
    if name == "Mund": return {"mund": eins}
    for pre, b in [("Kronenband", "krone"), ("Krone", "krone"), ("Stein", "krone"), ("Unterschnabel", "kiefer"), ("Zunge", "kiefer"), ("BraueL", "braueL"), ("BraueR", "braueR"),
                   ("Lidrand", "lid"), ("Lid", "lid"), ("Iris", "auge"), ("Pupille", "auge"), ("Glanz", "auge"), ("Schwanz", "schwanz"), ("Fuss", "wurzel"),
                   ("FederL", "feder"), ("FederR", "oberarm"), ("Glas", "hand"), ("Sekt", "hand"), ("Perle", "perle"), ("Blase", "blase")]:
        if name.startswith(pre):
            if b == "lid": b += name[-1]
            if b == "auge": b += "L" if name.endswith("-1") else "R"
            if b in ("feder", "perle", "blase"): b += name[-1]
            if name == "FederR3": return {"oberarm": eins * .4, "unterarm": eins * .6}
            return {b: eins}
    return {"kopf": eins}          # Kopf, Schnabel, Augapfel, Augenrand


def skelett():
    """Netze festbacken, Knochen anlegen, Gewichte verteilen"""
    sc = bpy.context.scene; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); objs = [o for o in sc.objects if o.type == "MESH"]
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); o.modifiers.clear(); o.data = me; o.matrix_world = Matrix()
    ar = bpy.data.armatures.new("Skelett"); rig = bpy.data.objects.new("Adler", ar); sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for n, p, h in KNOCHEN:
        b = ar.edit_bones.new(n); b.head = h; b.tail = Vector(h) + Vector((0, 0, .5)); b.roll = 0
        if p: b.parent = ar.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objs:
        n = len(o.data.vertices); P = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", P)
        for b, w in gewichte(o.name, P.reshape(-1, 3)).items():
            w = np.round(w, 3); g = o.vertex_groups.new(name=b)
            for val in np.unique(w[w > 0]): g.add(np.nonzero(w == val)[0].tolist(), float(val), "REPLACE")
        m = o.modifiers.new("Skelett", "ARMATURE"); m.object = rig; o.parent = rig
    return rig


X, Y, Z = Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))       # Y zeigt zur Kamera: + dreht im Bild gegen den Uhrzeiger
R = lambda ax, g: Quaternion(ax, math.radians(g))


def posen(C, i):
    """Pose je Knochen in Weltachsen: (Drehung, Verschiebung, Größe)"""
    c = {k: float(v[i]) for k, v in C.items()}; N = Vector((0, 0, 0)); one = (1, 1, 1); a = 1 + .012 * c["atem"]; P = {}
    P["huefte"] = (R(Y, c["neig"]), Vector((0, 0, c["hub"])), one); P["brust"] = (R(Y, .6 * c["neig"]) @ R(Z, .25 * c["yaw"]), N, (a, a, a))
    P["kopf"] = (R(Z, c["yaw"]) @ R(Y, c["roll"]) @ R(X, c["pitch"]), N, one)
    P["krone"] = (R(X, c["krone_p"]) @ R(Y, c["krone_r"]), N, one)
    P["kiefer"] = (R(X, -12.5 + 29 * c["jaw"]), Vector((0, .10 * (1 - min(1, c["jaw"] * 2)), 0)), one)
    k = float(np.interp(c["jaw"], [0, .43, 1], [.60, 1, 1.1])); P["mund"] = (R(X, 0), N, (1, k, 1))      # Rachen schrumpft mit dem Schnabel
    P["braueL"] = (R(Y, 5 * c["brauL"]), Vector((0, -.03 * abs(c["brauL"]), .17 * c["brauL"])), one)
    P["braueR"] = (R(Y, -3 * c["brauR"]), Vector((0, .06 * max(0, c["brauR"]), .17 * c["brauR"])), one)
    for s in "LR":
        P["auge" + s] = (R(Z, 24 * c["blickx"]) @ R(X, -22 * c["blicky"]), N, one); b = c["lid" + s]; k = .9 + .1 * min(1, b / .15)
        P["lid" + s] = (R(X, -98 * (1 - b)), N, (k, k, k))
    P["oberarm"] = (R(Y, c["arm"]) @ R(X, .5 * c["arm"]), N, one); P["unterarm"] = (R(Y, .25 * c["arm"]), N, one)
    P["hand"] = (R(Y, -1.2 * c["arm"] + c["hand"]) @ R(X, -.5 * c["arm"]), N, one)
    P["fluegel"] = (R(Z, c["wingvor"]) @ R(Y, -c["wing"]), N, one)
    for j in range(5): P[f"feder{j}"] = (R(Y, -c["fan"] * (j - 1.5) * .8 - .06 * c["wing"]), N, one)
    P["schwanz"] = (R(Y, -1.5 * c["neig"]), N, one); t = c["t"]
    for j, (x, y, z) in enumerate(PERLEN):          # Perlen steigen im Sekt auf
        u = (t * (.55 + .07 * j) + j * .37) % 1; z1 = 8.25 + 1.25 * u; q = min(1, 5 * u, 5 * (1 - u)); P[f"perle{j}"] = (R(Z, 0), Vector((.03 * math.sin(9 * u + j), 0, z1 - z)), (max(.01, q),) * 3)
    for j, (x, z) in enumerate(BLASEN):             # Blasen über dem Glas
        u = (t * .45 + j * .37) % 1; q = min(1, 4 * u, 4 * (1 - u)); P[f"blase{j}"] = (R(Z, 0), Vector((.10 * math.sin(6 * u + 2 * j), 0, 10.5 + 1.25 * u - z)), (max(.01, q),) * 3)
    return P


def bewegen(rig, C):
    """alle Bilder als Keyframes auf die Knochen"""
    n = len(C["t"]); sc = bpy.context.scene; sc.render.fps = V.FPS; sc.frame_start, sc.frame_end = 1, n; D = {}
    for i in range(n):
        for b, (q, l, s) in posen(C, i).items(): D.setdefault(b, []).append((q, l, s))
    B = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
    act = bpy.data.actions.new("Reden"); rig.animation_data_create().action = act; fr = np.arange(1, n + 1, dtype=np.float32)
    for b, L in D.items():
        pb = rig.pose.bones[b]; pb.rotation_mode = "QUATERNION"; M = B[b]; Mi = M.transposed(); qs, last = [], None
        for q, _, _ in L:
            w = (Mi @ q.to_matrix() @ M).to_quaternion()
            if last is not None and w.dot(last) < 0: w.negate()
            last = w; qs.append(tuple(w))
        for path, W in (("rotation_quaternion", np.array(qs)), ("location", np.array([tuple(Mi @ l) for _, l, _ in L])), ("scale", np.array([s for _, _, s in L]))):
            for k in range(W.shape[1]):
                fc = act.fcurve_ensure_for_datablock(rig, f'pose.bones["{b}"].{path}', index=k); fc.keyframe_points.add(n)
                fc.keyframe_points.foreach_set("co", np.stack([fr, W[:, k].astype(np.float32)], 1).ravel()); fc.update()


def kelchbox(rig):
    """Umriss des Kelchs im Bild (0…1): dort glättet avatar_film.py das Rauschen im durchsichtigen Glas"""
    from bpy_extras.object_utils import world_to_camera_view as w2c
    sc = bpy.context.scene; b = rig.pose.bones["hand"]; M = b.matrix @ b.bone.matrix_local.inverted(); out = []
    for x, z in [(-.63, 10.2), (.63, 10.2), (.60, 9.2), (.25, 8.1), (-.25, 8.1), (-.60, 9.2)]:
        v = w2c(sc, sc.camera, M @ Vector((GLX + x, GLY, z))); out.append([round(v.x, 4), round(1 - v.y, 4)])
    return out


def laden(wav):
    wav = pathlib.Path(wav); return V.kurven(wav, json.loads(wav.with_suffix(".json").read_text())["woerter"])[0]


def szene(vox, samples, threads=0):
    A.VOX = vox; bpy.ops.wm.read_factory_settings(use_empty=True); A.build(); lider(bpy.data.materials["Weiss"], bpy.data.materials["Tinte"])
    A.licht(samples); s = bpy.context.scene; s.render.use_persistent_data = True
    # Tempo für viele Bilder (gemessen: 14 s → 3,6 s je Bild, kaum sichtbarer Unterschied)
    s.cycles.max_bounces = 6; s.cycles.diffuse_bounces = 1; s.cycles.glossy_bounces = 2; s.cycles.transmission_bounces = 6
    s.cycles.denoising_prefilter = "FAST"; s.cycles.denoising_quality = "FAST"
    for n, k, v in [("Weiss", "Subsurface Weight", 0), ("Schnabel", "Subsurface Weight", 0), ("Sekt", "Transmission Weight", 0), ("Sekt", "Emission Strength", .3)]:
        next(q for q in bpy.data.materials[n].node_tree.nodes if q.type == "BSDF_PRINCIPLED").inputs[k].default_value = v
    if threads: s.render.threads_mode = "FIXED"; s.render.threads = threads
    A.camera((.6, -30, 8.0), (.05, 0, 6.85), 74); s.render.resolution_x, s.render.resolution_y = BW, BH; return skelett()


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--wav", required=True); p.add_argument("--out", required=True); p.add_argument("--teil", default="0/1")
    p.add_argument("--proben", default=""); p.add_argument("--glb", action="store_true"); p.add_argument("--samples", type=int, default=8); p.add_argument("--groesse", type=int, default=75)
    a = p.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); k, m = map(int, a.teil.split("/")); C = laden(a.wav)
    rig = szene(.09 if a.proben else .06, a.samples, 0 if m == 1 else 2); bewegen(rig, C); s = bpy.context.scene; s.render.resolution_percentage = a.groesse
    if a.glb:
        for o in s.objects:
            if o.type == "MESH" and len(o.data.polygons) > 9000: d = o.modifiers.new("klein", "DECIMATE"); d.ratio = (40000 if o.name in ("Kopf", "Koerper") else 6000) / len(o.data.polygons); bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_move_to_index(modifier="klein", index=0); bpy.ops.object.modifier_apply(modifier="klein")
        for o in [o for o in s.objects if o.type in ("LIGHT", "CAMERA")]: bpy.data.objects.remove(o)
        bpy.ops.export_scene.gltf(filepath=str(out / "avatar_3d_reden.glb"), export_format="GLB", export_animations=True, export_force_sampling=False); sys.exit()
    kelch = {}
    for f in ([int(x) for x in a.proben.split(",")] if a.proben else range(1 + k, s.frame_end + 1, m)):
        ziel = out / f"{f:04d}.png"
        if ziel.exists() and not a.proben: continue
        s.frame_set(f); kelch[f] = kelchbox(rig); (out / f"kelch{k}.json").write_text(json.dumps(kelch)); s.render.filepath = str(ziel); bpy.ops.render.render(write_still=True)
