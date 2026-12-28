"""2D-Avatar von events.frankfurt: der Logo-Adler als Figur (weiß, Gold-Krone, Sektglas) als reines Vektorbild.
Aufruf: python3 avatar_2d.py  → avatar_2d_profil.svg/.png (1080x1080, rund zuschneidbar), avatar_2d_figur.svg/.png (transparent)."""
import math, os, pathlib
OUT = pathlib.Path(__file__).resolve().parent
RED, WHITE, CREAM, INK = "#E1251B", "#FFFFFF", "#F4F1EA", "#1C1C1E"
SHADE, GOLD, GOLD_D, GOLD_L, SEKT = "#DCD5C6", "#F2B632", "#CF8A17", "#FFDC7A", "#F6CF6B"
CX, SW = 600, 15
RUHE = dict(jaw=.43, wing=0, wingvor=0, fan=0, arm=0, hand=0, yaw=0, pitch=0, roll=0, hub=0, neig=0, brauL=0, brauR=0, blickx=0, blicky=0, lidL=0, lidR=0, krone_p=0, krone_r=0, atem=0, t=None,
            # Mimik (0 = Logo-Blick): offL linkes Auge offen, weit Kulleraugen, zorn, sorge Brauen, lidU Unterlid (Lächeln), lach zugekniffene Lachaugen, herz/stern in den Augen, pup Pupille größer/kleiner
            offL=0, weit=0, zorn=0, sorge=0, brauhoch=0, lidU=0, lach=0, herz=0, stern=0, pup=0, rot=0, kalt=0, krone_h=0,
            # Körper: nah Kopf kommt zur Kamera, dehn strecken/stauchen, zit Zittern (px), fuss linker Fuß hoch, dreh Pirouette (Grad)
            nah=0, dehn=0, zit=0, fuss=0, dreh=0)      # Pose in Ruhe


_n = [0]
def uid(): _n[0] += 1; return f"k{_n[0]}"


def blade(x, y, ang, L, w, bend=0.0, tip=.34, fill=WHITE):
    """Feder: schmal an der Basis, runde Spitze, vorderes Stück schwarz (wie im Logo)."""
    a = math.radians(ang); ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux
    P = lambda t, s: (x + ux * L * t + nx * (s * w + bend * L * t * t), y + uy * L * t + ny * (s * w + bend * L * t * t))
    f = lambda p: f"{p[0]:.1f} {p[1]:.1f}"
    out = f"M{f(P(0,-.28))} C{f(P(.35,-.62))} {f(P(.78,-.62))} {f(P(1,.12))} C{f(P(.86,.60))} {f(P(.4,.60))} {f(P(0,.28))} Z"
    k = 1 - tip; i = uid()
    dark = f"M{f(P(k-.02,-1))} L{f(P(1.2,-1))} L{f(P(1.2,1))} L{f(P(k-.04,1))} L{f(P(k+.09,.27))} L{f(P(k-.03,.0))} L{f(P(k+.09,-.27))} Z"
    return (f"<clipPath id='{i}'><path d='{out}'/></clipPath><path d='{out}' fill='{fill}'/><path d='{dark}' fill='{INK}' clip-path='url(#{i})'/>"
            f"<path d='{out}' fill='none' stroke='{INK}' stroke-width='{SW}' stroke-linejoin='round'/>")


def mirror(s): return f"<g transform='translate({2*CX} 0) scale(-1 1)'>{s}</g>"
def st(w=SW): return f"stroke='{INK}' stroke-width='{w}' stroke-linejoin='round' stroke-linecap='round'"


def tail():
    return "".join(blade(CX + dx, 1170, a, L, 88, 0, .5) for dx, a, L in [(66, 44, 262), (40, 78, 250), (56, 60, 285)])


def P2(p, ang, d): a = math.radians(ang); return (p[0] + d * math.cos(a), p[1] + d * math.sin(a))


def finger(x, y, ang, L, w, bend=0., offen=False):
    """Federfinger: kräftige Basis, weiche Spitze. offen=True: nur die Linie ab dem ersten Fünftel, ohne Basis"""
    a = math.radians(ang); ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux
    K = [[(0, -.44), (.36, -.60), (.80, -.50), (1, .06)], [(1, .06), (.84, .50), (.38, .60), (0, .44)]]
    if offen:
        def teil(k, t):      # Bézier ab t (de Casteljau)
            k = list(k); r = [k[-1]]
            while len(k) > 1: k = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(k, k[1:])]; r.append(k[-1])
            return r[::-1]
        K = [teil(K[0], .24), teil(K[1][::-1], .24)[::-1]]
    f = lambda q: f"{x + ux * L * q[0] + nx * (q[1] * w + bend * L * q[0] ** 2):.1f} {y + uy * L * q[0] + ny * (q[1] * w + bend * L * q[0] ** 2):.1f}"
    return f"M{f(K[0][0])} C{' '.join(map(f, K[0][1:]))} C{' '.join(map(f, K[1][1:]))}" + ("" if offen else " Z")


def maske(paths, inhalt, rand=0):
    """Inhalt nur auf den Formen zeigen. Maske statt clipPath: Chromium verrechnet sich beim Vereinen vieler Clip-Formen gelegentlich"""
    i = uid(); q = "".join(f"<path d='{d}'/>" for d in paths)
    return f"<mask id='{i}' maskUnits='userSpaceOnUse' x='-500' y='-500' width='2200' height='2300'><g fill='#fff' stroke='#fff' stroke-width='{rand}'>{q}</g></mask><g mask='url(#{i})'>{inhalt}</g>"


KANTE = 1.9 * SW      # Kontur liegt unter der Füllung, sichtbar ist die äußere Hälfte


def form(paths, offen=None, licht="", lx=13):
    """mehrere Formen als eine Silhouette: gemeinsame Kontur, Schatten unten links. offen = Kontur der ersten Form, licht = immer helle Stellen"""
    alle = lambda f, P=paths: "".join(f"<path d='{q}' {f}/>" for q in P)
    return (alle(f"fill='{INK}' {st(KANTE)}", ([offen] if offen else paths[:1]) + paths[1:])
            + maske(paths, alle(f"fill='{SHADE}'") + f"<g transform='translate({lx} -11)'>" + alle(f"fill='{WHITE}'") + f"</g>{licht}"))


S_LINKS = (446, 918)      # Schultergelenk; der rechte Flügel ist gespiegelt
N_HAND = 4      # so viele Schwingen sitzen an der Flügelspitze und machen die Gesten


# Haltungen des freien Flügels (Winkel im Bild: 0° rechts, 90° unten, 180° links, 270° oben):
# ober, unter = Vorderkante Schulter → Bug → Spitze; th = Richtung der äußersten Schwinge; fan = Fächer bis zur innersten (negativ: Flügel vor dem Körper, von außen gesehen)
# sp = Spitze gespreizt; zg = äußerste Schwinge zeigt, die nächsten sind kürzer
HALTUNG = dict(
    ruhe=dict(ober=190, unter=152, th=154, fan=66, sp=1.1, zg=0),
    winken=dict(ober=190, unter=243, th=254, fan=124, sp=1.35, zg=0),
    brust=dict(ober=138, unter=18, th=4, fan=-62, sp=1, zg=0),
    zeigen=dict(ober=184, unter=216, th=214, fan=108, sp=1.2, zg=0),
    runter=dict(ober=152, unter=108, th=101, fan=26, sp=1, zg=1),
    prost=dict(ober=184, unter=226, th=230, fan=112, sp=1.3, zg=0),
    hoch=dict(ober=214, unter=256, th=268, fan=122, sp=1.35, zg=0),
    praes=dict(ober=190, unter=234, th=242, fan=92, sp=1.2, zg=.5),      # zeigt nach oben auf die Event-Karte
    herz=dict(ober=132, unter=4, th=-14, fan=-58, sp=1, zg=0),
    zuck=dict(ober=170, unter=206, th=192, fan=92, sp=1.3, zg=0),
    schwan=dict(ober=198, unter=250, th=274, fan=112, sp=1.1, zg=0))
# Flügel mit dem Glas (gespiegelt gerechnet): ober, unter, th, fan
HALTUNG_R = dict(ruhe=(145, 236, 206, 112), hoch=(204, 240, 220, 118), breit=(172, 226, 196, 118), nah=(132, 246, 212, 98), schwan=(196, 250, 236, 108))


def schwinge(x, y, ang, L, w, vz):
    """lange Schwungfeder wie im Logo: weiß mit schwarzem Schwung an der Hinterkante, Spitze schwarz. vz = Seite der Hinterkante (−1…1)"""
    a = math.radians(ang); ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux; z = 1 if vz >= 0 else -1
    P = lambda t, q: f"{x + ux * L * t + nx * (q * w * z - .10 * vz * L * t * t):.1f} {y + uy * L * t + ny * (q * w * z - .10 * vz * L * t * t):.1f}"
    rand = f"M{P(0, -.26)} C{P(.30, -.56)} {P(.80, -.54)} {P(1, -.10)} C{P(.96, .30)} {P(.62, .60)} {P(0, .26)} Z"
    schwarz = f"M{P(.22, .75)} C{P(.32, .10)} {P(.62, -.04)} {P(1.02, -.24)} L{P(1.2, -.3)} L{P(1.2, .9)} Z"; i = uid()
    return rand, (f"<clipPath id='{i}'><path d='{rand}'/></clipPath><path d='{rand}' fill='{WHITE}'/>"
                  f"<path d='{schwarz}' fill='{INK}' clip-path='url(#{i})'/><path d='{rand}' fill='none' {st(8)}/>")


MARKEN = [(.54, .55, -2), (.40, .70, 16), (.24, .84, 24), (.30, .75, -24)]      # Ort auf der Vorderkante, Fächer, Abstand


def fluegel(h, S=S_LINKS, lo=118, lu=98, lx=13, laenge=.92, marken=MARKEN):
    """Flügel als eine Fläche: Vorderkante, zwei Reihen Deckfedern, darunter lange Schwingen. Gibt Bild und Formen (für den Schlagschatten) zurück"""
    E = P2(S, h["ober"], lo); H = P2(E, h["unter"], lu); th, fan = h["th"], h["fan"]; vz = -max(-1, min(1, fan / 24)); T = P2(H, th, 58)
    misch = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    def ader(t):      # 0 = Schulter, 1 = Spitze der Vorderkante; Ecken gerundet
        K = [S, misch(S, E, .55), E, misch(E, H, .5), H, T]
        if t < .25: return misch(K[0], K[1], t / .25)
        if t < .60: u = (t - .25) / .35; return misch(misch(K[1], K[2], u), misch(K[2], K[3], u), u)
        u = (t - .60) / .40; return misch(misch(K[3], K[4], u), misch(K[4], K[5], u), u)
    # Schwingen von außen nach innen: jede verdeckt die Hinterkante der vorigen, so wechseln sich weißer Rücken und schwarzer Schwung ab
    G = [0, .085, .175, .275, .39, .51, .63, .75, .87, 1]; T_ = [.98, .92, .86, .80, .70, .60, .50, .40, .30, .17]; Ls = [236, 282, 304, 306, 300, 292, 282, 270, 256, 238]
    zu = max(0, 1 - abs(fan) / 40); T_ = [t + (.80 - t) * .75 * zu if t < .80 else t for t in T_]      # zusammengeklappt rücken die inneren Schwingen zur Spitze
    alle, bild = [], ""
    for i in range(len(G)):
        g = G[i] * (h["sp"] if i < N_HAND else 1) + (.275 * (h["sp"] - 1) * (1 - (i - 3) / 6) if i >= N_HAND else 0)
        L = Ls[i] * laenge * (1 + h["zg"] * (.22 if i == 0 else -.20 if i < N_HAND else 0)); d, b = schwinge(*ader(T_[i]), th - fan * g, L, 88, vz); alle.append(d); bild += b
    # Vorderkante: breit an der Schulter, läuft spitz auf dem Rücken der äußersten Schwinge aus
    n = 60; spitze = P2(P2(H, th, 150 * laenge), th + 90 * vz, -30); ab = P2(H, th + 90 * vz, -14)
    def kante(t): u = max(0, (t - .55) / .45); m = ader(min(t, .55) / .55 * .80); return m if not u else misch(misch(m, ab, u), misch(ab, spitze, u), u)
    M = [kante(k / n) for k in range(n + 1)]; R = [78 * (1 - k / n) ** 1.05 + 1 for k in range(n + 1)]; li, re_ = [], []
    for k, m in enumerate(M):
        u, v = M[max(0, k - 1)], M[min(n, k + 1)]; q = math.hypot(v[0] - u[0], v[1] - u[1]) or 1; nx, ny = -(v[1] - u[1]) / q, (v[0] - u[0]) / q; r = R[k]
        for Z, z in ((li, 1), (re_, -1)):
            a = (m[0] + z * nx * r, m[1] + z * ny * r)
            if all(math.dist(a, b) > .975 * r_ for b, r_ in zip(M, R)): Z.append(a)      # an der Innenseite der Beuge keine Schlaufe
    g_ = lambda P: " ".join(f"{x:.1f} {y:.1f}" for x, y in P)
    kern = f"M{g_(li[:1])} L{g_(li[1:])} L{g_(re_[::-1])} A79 79 0 0 0 {g_(li[:1])} Z"
    k = P2(li[0], h["ober"] + 180, 40 + 40 * abs(math.sin(math.radians(h["ober"])))); vorn = f"M{g_([k] + li + re_[:14:-1])}"      # beginnt unter dem Kragen, an der Achsel offen
    # Deckfedern, jede mit eigener feiner Linie; die Vorderkante deckt ihre Ansätze zu
    reihe = lambda P, w: [[finger(*P2(ader(t), th + 90 * vz, max(0, 26 * (t - .72) / .23)), th - fan * g, L * laenge, w, -.06 * vz, o) for o in (False, True)] for t, g, L in P]
    gross = reihe([(.95, .05, 150), (.86, .17, 160), (.75, .30, 164), (.63, .44, 160), (.50, .59, 154), (.36, .75, 146), (.21, .92, 134)], 86)
    lage = lambda F, w: "".join(f"<path d='{d}' fill='{WHITE}'/><path d='{o}' fill='none' {st(w)}/>" for d, o in F)
    decke = [q[0] for q in gross] + [kern]
    unten = "".join(f"<path d='{q}' fill='{INK}' {st(KANTE)}/>" for q in alle + decke[:-1]) + f"<path d='{vorn}' fill='none' {st(KANTE)}/>"      # kräftige Kontur nur außen herum
    schatten = "<g style='mix-blend-mode:multiply'>" + "".join(f"<path d='{q}' fill='{SHADE}' transform='translate({-lx} 20)'/>" for q in decke) + "</g>"
    bild = unten + bild + maske(alle, schatten).replace("<g mask=", "<g style='mix-blend-mode:multiply' mask=") + lage(gross, 9) + f"<path d='{kern}' fill='{WHITE}'/>"
    da = []
    for t, g, q in marken:      # Federbögen wie auf der Brust; in der Beuge rücken sie zusammen, dann entfallen welche
        m = P2(ader(t), th - fan * g, q)
        if all(math.dist(m, o) > 40 for o in da): da.append(m); bild += f"<path d='M-19 -9 Q0 21 19 -9' fill='none' {st(10)} transform='translate({m[0]:.1f} {m[1]:.1f}) rotate({th - fan * g - 90:.1f})'/>"
    return bild, alle + decke, H


def greifen(vorn):
    """Flügelspitze am Glas (Koordinaten des Glases, Stiel bei x = 988): drei Schwingen legen sich von vorn um den Stiel"""
    if not vorn: return ""
    out = ""
    for x, y, a, L, w, b in [(1094, 842, 192, 166, 60, -.07), (1104, 796, 187, 194, 62, -.05), (1096, 748, 181, 190, 62, -.02)]:
        d, i, q = finger(x, y, a, L, w, b), uid(), [P2(P2((x, y), a, L * t), a + 90, n) for t, n in [(.60, -60), (.70, -8), (.60, 60), (1.2, 60), (1.2, -60)]]
        out += (f"<path d='{d}' fill='{WHITE}'/><clipPath id='{i}'><path d='{d}'/></clipPath><path d='M{' L'.join(f'{u:.1f} {v:.1f}' for u, v in q)} Z' fill='{INK}' clip-path='url(#{i})'/>"
                f"<path d='{finger(x, y, a, L, w, b, offen=True)}' fill='none' {st(13)}/>")
    return out


def body(wurf=""):
    """breite Brust, schmale Taille, Federhosen mit Zackenrand; wurf = Schlagschatten der Flügel"""
    half = [(700, 800), (792, 838), (822, 908), (850, 972), (842, 1052), (812, 1112), (794, 1150), (790, 1172), (798, 1200), (820, 1246), (812, 1300), (774, 1346)]
    zick = [(757, 1330), (742, 1368), (722, 1336), (702, 1368), (688, 1330), (668, 1346)]; schritt = [(650, 1312), (640, 1284), (600, 1274)]
    g = lambda P: " ".join(f"{x} {y}" for x, y in P); m = lambda P: [(2 * CX - x, y) for x, y in P]
    d = (f"M600 800 C{g(half)} L{g(zick)} C{g(schritt)} C{g(m(schritt[:2][::-1]) + m(zick[-1:]))} L{g(m(zick[:-1][::-1]) + m(half[-1:]))} "
         f"C{g(m((half[:-1])[::-1]) + [(600, 800)])} Z")
    i = uid(); sc = "".join(f"<path d='M{x-22} {y} q22 31 44 0' fill='none' {st(10)}/>" for x, y in [(600, 948), (556, 996), (644, 996), (600, 1044), (556, 1092), (644, 1092)])
    if wurf: wurf += "".join(f"<circle cx='{x}' cy='926' r='108' fill='{WHITE}'/>" for x in (482, 718))      # an der Schulter kein Schatten: Flügel und Brust gehen ineinander über
    return (f"<clipPath id='{i}'><path d='{d}'/></clipPath><path d='{d}' fill='{WHITE}'/><g clip-path='url(#{i})'>"
            f"<path d='M340 780 H500 C420 900 412 1020 456 1110 C474 1160 436 1190 442 1250 C450 1300 474 1330 500 1390 H340 Z M600 1272 C646 1276 664 1312 690 1352 L640 1400 H590 Z' fill='{SHADE}'/>{wurf}</g>"
            f"<path d='{d}' fill='none' {st()}/>{sc}")


def foot():
    """rechter Fuß, wird gespiegelt: goldener Lauf mit Schuppen, drei Zehen, dunkle Krallen"""
    d = ("M690 1300 L688 1412 C652 1416 622 1438 612 1474 C632 1464 654 1466 668 1478 C674 1470 684 1466 694 1468 C698 1488 708 1502 722 1508 "
         "C736 1502 748 1488 752 1468 C764 1464 780 1468 794 1480 C808 1468 830 1466 854 1476 C846 1438 812 1416 758 1412 L756 1300 Z")
    i = uid()
    return (f"<clipPath id='{i}'><path d='{d}'/></clipPath><path d='{d}' fill='{GOLD}'/><g clip-path='url(#{i})'>"
            f"<path d='M680 1290 H712 C704 1370 704 1400 700 1420 C672 1430 650 1450 640 1490 H600 V1290 Z M680 1290 H770 V1392 C740 1380 710 1380 680 1392 Z' fill='{GOLD_D}' fill-opacity='.7'/>"
            f"<path d='M600 1456 L636 1452 L640 1500 H600 Z M706 1486 H740 V1520 H706 Z M828 1450 L870 1456 V1500 H820 Z' fill='{INK}'/></g>"
            f"<path d='{d}' fill='none' {st()}/><path d='M706 1396 q16 10 32 0 M694 1468 C696 1450 702 1442 710 1436 M752 1468 C750 1450 744 1442 736 1436' fill='none' {st(9)}/>")


def glass(t=None):
    g = "M924 416 L1052 416 C1062 535 1046 630 1000 672 L1000 866 C1006 884 1048 888 1058 906 L918 906 C928 888 970 884 976 866 L976 672 C930 630 914 535 924 416 Z"
    liq = "M933 486 C960 474 1016 496 1044 484 C1045 560 1030 615 988 650 C946 615 931 560 933 486 Z"
    P = [(966, 536, 8), (1006, 552, 7), (982, 586, 7), (1002, 610, 6), (1018, 518, 6)]; Q = [(958, 366, 13), (1012, 346, 18), (978, 300, 11)]
    if t is not None:
        def lauf(x, r, j, v, y0, h, m):
            u = (t * v + j * .37) % 1; return x + m * math.sin(6 * u + 2 * j), y0 - h * u, r * min(1, 4 * u, 4 * (1 - u))
        P = [lauf(988 + d * .8, r, j, .55 + .07 * j, 632, 128, 4) for j, (d, r) in enumerate([(-16, 8), (14, 7), (-4, 7), (12, 6), (-20, 6)])]
        Q = [lauf(x, r, j, .45, 392, 110, 9) for j, (x, _, r) in enumerate(Q)]
    P = [q for q in P if q[2] > .5]; Q = [q for q in Q if q[2] > 1]
    bub = "".join(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r:.1f}' fill='{WHITE}'/>" for x, y, r in P)
    top = "".join(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r:.1f}' fill='{GOLD_L}' {st(9)}/>" for x, y, r in Q)
    return (f"<path d='{g}' fill='{CREAM}' {st()}/><path d='{liq}' fill='{SEKT}'/>{bub}"
            f"<path d='M947 446 C945 490 947 530 955 566' fill='none' stroke='{WHITE}' stroke-width='9' stroke-linecap='round'/>{top}")


def head(kalt=0):
    half = ("C745 318 852 408 860 560 C862 585 884 612 918 628 C905 652 885 664 862 666 C872 694 888 716 908 730 "
            "C884 748 856 752 830 746 C834 774 844 796 858 812 C828 824 796 820 770 806 C768 832 770 850 776 868 C744 868 716 854 698 836 "
            "C688 858 676 876 660 890 C636 880 614 864 600 842")
    import re
    nums = [float(n) for n in re.findall(r"-?\d+\.?\d*", half)]
    pts = [(CX, 318)] + list(zip(nums[::2], nums[1::2]))
    r = [(2 * CX - x, y) for x, y in pts][::-1]
    seg = lambda q: " ".join("C" + " ".join(f"{x:g} {y:g}" for x, y in q[i:i + 3]) for i in range(1, len(q), 3))
    d = f"M{CX} 318 {seg(pts)} {seg(r)} Z"
    return (f"<clipPath id='ch'><path d='{d}'/></clipPath><path d='{d}' fill='{WHITE}'/>"
            f"<g clip-path='url(#ch)'><path d='M250 300 L452 300 C352 420 352 640 470 780 L560 900 L250 900 Z' fill='{SHADE}'/></g>"
            + (f"<path d='{d}' fill='#8FD0F2' fill-opacity='{.5 * kalt:.2f}'/>" if kalt > .03 else "") + f"<path d='{d}' fill='none' {st()}/>"
            f"<path d='M392 690 q10 26 34 34 M448 760 q14 20 36 22 M808 690 q-10 26 -34 34 M752 760 q-14 20 -36 22' fill='none' {st(10)}/>")


_P = lambda q: [tuple(map(float, p.split(","))) for p in q.split()]
# Augen- und Brauenformen, je vier Bézierbögen mit gleicher Punktfolge: dadurch stufenlos mischbar
AUGE = dict(frech=_P("650,594 690,574 750,550 808,544 810,572 802,597 787,615 772,633 750,644 724,644 686,644 656,626 650,594"),
            offen=_P("650,594 672,548 734,512 786,516 822,520 818,566 806,594 792,626 762,644 726,644 688,644 658,626 650,594"),
            weit=_P("640,576 640,518 680,474 732,474 786,474 824,520 824,574 824,630 784,664 730,664 678,664 640,630 640,576"))
BRAUE = dict(frech=_P("630,606 642,572 666,546 702,528 742,510 794,500 848,500 836,536 812,558 776,564 724,572 676,582 630,606"),
             offen=_P("632,542 646,498 680,462 724,447 766,434 806,438 838,464 826,488 802,498 772,494 720,490 674,506 632,542"),
             hoch=_P("636,480 660,446 696,428 736,426 778,426 816,446 846,490 826,500 802,492 776,472 734,456 688,458 636,480"),
             sorge=_P("636,452 662,432 700,430 736,442 782,456 826,488 856,536 828,540 800,530 774,512 732,486 686,472 636,452"))
HERZ = "M0 50 C-72 2 -62 -48 -29 -48 C-12 -48 0 -36 0 -24 C0 -36 12 -48 29 -48 C62 -48 72 2 0 50 Z"
STERN = "M" + " L".join(f"{(58 if k % 2 == 0 else 25) * math.sin(k * math.pi / 5):.1f} {-(58 if k % 2 == 0 else 25) * math.cos(k * math.pi / 5):.1f}" for k in range(10)) + " Z"
def morph(A, B, t): return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(A, B)]
def bogen(P): f = lambda q: f"{q[0]:.1f} {q[1]:.1f}"; return f"M{f(P[0])} " + " ".join("C" + " ".join(map(f, P[i:i + 3])) for i in range(1, len(P), 3)) + " Z"


def eye(up, lid, brau, bx, by, c):
    """rechtes Auge: Lid schneidet die Pupille an – der Logo-Blick. up=True: hochgezogene Braue (frech statt böse); c = Mimik"""
    i = uid(); k = lambda n: max(0., min(1., c[n])); weit, zorn = k("weit"), k("zorn"); u = (1 - zorn) if up else k("offL"); lid = max(0, min(1, lid + .16 * zorn))
    e = bogen(morph(morph(AUGE["frech"], AUGE["offen"], u), AUGE["weit"], weit)); brow = bogen(morph(morph(morph(BRAUE["frech"], BRAUE["offen"], max(u, weit)), BRAUE["hoch"], weit), BRAUE["sorge"], k("sorge")))
    br = (f"<g transform='translate(0 {-17 * brau - 30 * c['brauhoch'] - 26 * weit + 12 * zorn:.1f}) rotate({(4 - 7 * u) * brau - 9 * zorn:.1f} 740 500)'><path d='{brow}' fill='{INK}' {st(5)}/></g>")
    if c["lach"] > .5: return f"<path d='M650 {612 + 10 * c['lach']:.0f} C672 {560 - 14 * c['lach']:.0f} 786 {552 - 14 * c['lach']:.0f} 814 {604 + 10 * c['lach']:.0f}' fill='none' {st(21)}/>{br}"      # fröhlich zugekniffen
    cy = 594 - 10 * u + (572 - 594 + 10 * u) * weit
    y = 505 - 34 * weit + (98 + 26 * weit) * lid      # Lidkante
    deckel = f"<path d='M620 400 H850 V{y - 14:.1f} Q730 {y + 26 * lid:.1f} 620 {y + 2:.1f} Z' fill='#E9E3D6' {st(13)}/>" if lid > .03 else ""
    if lid > .85: deckel = "<path d='M600 400 H870 V700 H600 Z' fill='#E9E3D6'/>" + deckel      # ganz zu: keine Iris unter der Kante
    unten = max(k("lidU"), min(1, 2 * c["lach"]))
    if unten > .03: q = 654 + 16 * weit - 62 * unten; deckel += f"<path d='M610 720 H860 V{q + 10:.1f} Q730 {q - 44 * unten:.1f} 610 {q + 10:.1f} Z' fill='#E9E3D6' {st(11)}/>"
    pr = 33 * (1 + .9 * c["pup"]); ir = 47 * (1 + .35 * c["pup"]); zeichen = ""
    for n, d, f in (("herz", HERZ, RED), ("stern", STERN, GOLD)):
        if c[n] > .05: zeichen += f"<g transform='translate({728 + .5 * bx:.1f} {572 + .5 * by:.1f}) scale({1.42 * c[n]:.3f})'><path d='{d}' fill='{f}' {st(9)}/><path d='M-30 -26 q5 -10 14 -11' fill='none' stroke='{WHITE}' stroke-width='8' stroke-linecap='round'/></g>"
    iris = "" if zeichen and max(c["herz"], c["stern"]) > .6 else (f"<circle cx='{722 + bx:.1f}' cy='{cy + by:.1f}' r='{ir:.1f}' fill='{GOLD}'/><circle cx='{720 + bx:.1f}' cy='{cy + by:.1f}' r='{pr:.1f}' fill='{INK}'/>")
    return (f"<clipPath id='{i}'><path d='{e}'/></clipPath><path d='{e}' fill='{WHITE}' {st(11)}/>"
            f"<g clip-path='url(#{i})'>{iris}{deckel}</g>"
            f"<path d='{e}' fill='none' {st(11)}/>{zeichen}{br}"
            + (f"<circle cx='{705 + 30 * u + bx:.1f}' cy='{cy - 8 - 2 * u + by:.1f}' r='11' fill='{WHITE}'/>" if lid < .1 and iris else ""))


def eyes(c=RUHE):
    x, y = 14 * c["blickx"], -10 * c["blicky"]
    return eye(True, c["lidR"], c["brauR"], x, y, c) + mirror(eye(False, c["lidL"], c["brauL"], -x, y, c))


def wangen(rot): return "".join(f"<ellipse cx='{x}' cy='694' rx='48' ry='28' fill='#F39A90' fill-opacity='{.85 * min(1, rot):.2f}'/>" for x in (394, 806)) if rot > .03 else ""


def zapfen(k):
    """Eiszapfen unter Krone und Schnabel"""
    if k < .05: return ""
    f = lambda x, y, w, h: f"<path d='M{x - w} {y} L{x + w} {y} L{x + w * .15:.1f} {y + h * k:.1f} Z' fill='#D8F1FF' {st(8)}/>"
    return f(520, 716, 17, 92) + f(566, 776, 13, 60) + f(640, 772, 14, 74) + f(686, 712, 16, 58)


def beak(jaw=.43):
    """Schnabel mit Grinsen: Unterschnabel und rote Zunge schauen links und rechts vom Haken hervor"""
    i, j = uid(), uid()
    k = .82 + .18 * min(1, jaw / .43) + .42 * max(0, jaw - .43) / .57; f = lambda y: round(672 + (y - 672) * k, 1); b = 1 - .05 * (k - 1) / .4
    X = lambda x: round(600 + (x - 600) * b, 1)      # weit offen: etwas schmaler
    low = f"M{X(488)} 672 C{X(500)} {f(760)} {X(548)} {f(822)} 600 {f(822)} C{X(652)} {f(822)} {X(700)} {f(760)} {X(712)} 672 Z"
    mouth = f"M{X(500)} 672 C{X(516)} {f(742)} {X(556)} {f(822) - 30} 600 {f(822) - 30} C{X(644)} {f(822) - 30} {X(684)} {f(742)} {X(700)} 672 Z"
    up = ("M600 562 C654 562 694 606 712 660 C718 684 704 700 684 698 C658 696 644 708 636 728 C628 754 616 770 600 784 "
          "C584 770 572 754 564 728 C556 708 542 696 516 698 C496 700 482 684 488 660 C506 606 546 562 600 562 Z")
    return (f"<path d='{low}' fill='{GOLD_D}' {st()}/><clipPath id='{j}'><path d='{mouth}'/></clipPath><path d='{mouth}' fill='{INK}'/>"
            f"<ellipse cx='600' cy='{f(822) - 20}' rx='78' ry='{44 + 14 * k:.0f}' fill='{RED}' clip-path='url(#{j})'/>"
            f"<clipPath id='{i}'><path d='{up}'/></clipPath><path d='{up}' fill='{GOLD}'/>"
            f"<g clip-path='url(#{i})'><path d='M470 550 L574 550 C530 630 540 710 600 800 L470 800 Z' fill='{GOLD_D}' fill-opacity='.75'/>"
            f"<path d='M624 590 C652 602 670 628 678 654' fill='none' stroke='{GOLD_L}' stroke-width='15' stroke-linecap='round'/></g>"
            f"<path d='{up}' fill='none' {st()}/>"
            f"<path d='M558 648 q8 -12 18 -6 M642 648 q-8 -12 -18 -6' fill='none' {st(9)}/>"
            f"<path d='M470 688 C470 672 474 660 484 650 M730 688 C730 672 726 660 716 650' fill='none' {st(10)}/>")


def crown():
    c = "M470 322 L438 168 L530 236 L600 112 L670 236 L762 168 L730 322 C690 366 510 366 470 322 Z"
    band = "M470 322 L462 280 C520 318 680 318 738 280 L730 322 C690 366 510 366 470 322 Z"
    i = uid()
    return (f"<g transform='rotate(6 600 340) translate(0 22)'><clipPath id='{i}'><path d='{c}'/></clipPath><path d='{c}' fill='{GOLD}'/>"
            f"<g clip-path='url(#{i})'><path d='M430 150 L556 150 L524 380 L430 380 Z' fill='{GOLD_D}' fill-opacity='.75'/></g>"
            f"<path d='{band}' fill='{GOLD_L}' {st(11)}/><path d='{c}' fill='none' {st()}/>"
            f"<circle cx='600' cy='330' r='13' fill='{RED}' {st(7)}/></g>")


def grp(inner, *tf): return f"<g transform='{' '.join(tf)}'>{inner}</g>"
def rot(g, x, y): return f"rotate({g:.2f} {x} {y})"
def tr(x, y): return f"translate({x:.2f} {y:.2f})"


def figure(c=None):
    """Figur in Ruhe oder in der Pose c (Kurven aus avatar_stimme.py, Winkel in Grad; + dreht im Bild gegen den Uhrzeiger)"""
    c = {**RUHE, **(c or {})}; _n[0] = 0; y, p = c["yaw"], c["pitch"]
    # freier Flügel: Haltungen nach Gewicht der Gesten mischen, dazu Winken und leichtes Atmen
    g = {k: c.get("g_" + k, 0) for k in HALTUNG if k != "ruhe"}; su = sum(max(0, v) for v in g.values()); g["ruhe"] = 1 - sum(g.values()) if su <= 1 else 0
    if su > 1: g = {k: v / su for k, v in g.items()}
    h = {k: sum(g[q] * HALTUNG[q][k] for q in HALTUNG) for k in HALTUNG["ruhe"]}; h["zg"] = max(0, min(1, h["zg"]))
    w = c.get("winkt", 0); h["ober"] += .3 * w + c["atem"]; h["unter"] += .8 * w - c["atem"]; h["th"] += 1.1 * w; h["fan"] += .5 * w + c["fan"]
    fl, sl, _ = fluegel(h)
    # Flügel mit dem Glas (gespiegelt gerechnet); kommt der Kopf nach rechts, weicht das Glas aus
    aus = max(0, min(50, 1.3 * y - 6.1 * c["roll"])); q = {k: c.get("r_" + k, 0) for k in HALTUNG_R if k != "ruhe"}; su = max(1, sum(max(0, v) for v in q.values()))
    q = {k: v / su for k, v in q.items()}; q["ruhe"] = 1 - sum(q.values()); ro, ru, rt, rf = (sum(q[k] * HALTUNG_R[k][j] for k in HALTUNG_R) for j in range(4))
    r = dict(ober=ro + .5 * c["arm"] + .2 * aus, unter=ru + .3 * c["arm"] - .15 * aus, th=rt + .3 * c["arm"] + c["atem"], fan=rf, sp=1, zg=0)
    fr, sr, H = fluegel(r, lo=150, lu=214, lx=-13, laenge=.76, marken=[(.36, .78, 46), (.25, .88, 4)]); H = (2 * CX - H[0], H[1]); hg = [tr(H[0] - 1040, H[1] - 780), rot(-.7 * c["hand"], 1040, 780)]
    schatten = lambda F: "".join(f"<path d='{q}' fill='{SHADE}' stroke='{SHADE}' stroke-width='16' transform='translate(4 30)'/>" for q in F)
    gesicht = tr(1.7 * y, 1.6 * p)      # Gesicht wandert stärker als der Kopf: wirkt wie eine Drehung
    kopf = (head(c["kalt"]) + grp(wangen(c["rot"]), gesicht) + grp(beak(c["jaw"]) + zapfen(c["kalt"]), tr(2.7 * y, 2.4 * p)) + grp(eyes(c), gesicht)
            + grp(crown(), tr(.5 * y, .5 * p + 2 * c["krone_p"] - c["krone_h"]), rot(-c["krone_r"] + .12 * c["krone_h"], 600, 340)))
    rumpf = (body(schatten(sl) + mirror(schatten(sr))) + mirror(fr) + fl + shoulder() + grp(greifen(False) + glass(c["t"]) + greifen(True), *hg)
             + grp(kopf, tr(1.3 * y, 1.2 * p), rot(-c["roll"], 600, 840), f"translate(600 {867.5 + 14 * c['nah']:.1f}) scale({.92 * (1 + .2 * c['nah']):.4f}) translate(-600 -867.5)"))
    f, d = c["fuss"], c["dehn"]
    alles = (grp(tail(), rot(1.5 * c["neig"], 600, 1130)) + grp(mirror(foot()), tr(-26 * f, -52 * f), rot(34 * f, 480, 1330)) + foot()
             + grp(rumpf, tr(c["zit"], -100 * c["hub"]), rot(-c["neig"], 600, 1330), f"translate(600 1330) scale({1 - .55 * d:.4f} {1 + d:.4f}) translate(-600 -1330)"))
    x = math.cos(math.radians(c["dreh"])); x = math.copysign(max(.06, abs(x)), x)
    return alles if x == 1 else grp(alles, f"translate(600 0) scale({x:.4f} 1) translate(-600 0)")


def shoulder():
    """Schatten unter dem Kopf"""
    return (f"<path d='M446 820 H754 L752 872 C722 868 692 884 664 930 C640 926 616 912 600 890 C584 912 560 926 536 930 C508 884 478 868 448 872 Z' "
            f"fill='{SHADE}'/>")


def svg(w, h, vb, bg="", clip=None):
    f = figure()
    if clip:   # Figur endet vor dem Kreisrand: im runden Profilbild bleibt rundum ein roter Ring (sonst läuft Weiß in den App-Hintergrund)
        x, y, r = clip
        f = f"<clipPath id='ring'><circle cx='{x}' cy='{y}' r='{r}'/></clipPath><g clip-path='url(#ring)'>{f}</g>"
    return f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='{vb}'>{bg}{f}</svg>"


def shoot(jobs):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        exe = next((x for x in (os.environ.get("CHROME"), "/opt/pw-browsers/chromium") if x and os.path.exists(x)), None)
        b = p.chromium.launch(executable_path=exe)
        for src, dst, w, h in jobs:
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.set_content(f"<style>*{{margin:0}}svg{{display:block}}</style>{src}")
            pg.screenshot(path=str(dst), omit_background=True)
        b.close()


if __name__ == "__main__":
    # Profil: Kreis-Ausschnitt um (cx,cy) mit Radius r
    cx, cy, r = 684, 640, 530
    x0, y0 = cx - r, cy - r
    bg = f"<rect x='{x0}' y='{y0}' width='{2*r}' height='{2*r}' fill='{RED}'/>"
    prof = svg(1080, 1080, f"{x0} {y0} {2*r} {2*r}", bg, (cx, cy, r * .945))
    full = svg(1500, 1500, "-141 70 1500 1500")
    (OUT / "avatar_2d_profil.svg").write_text(prof); (OUT / "avatar_2d_figur.svg").write_text(full)
    shoot([(prof, OUT / "avatar_2d_profil.png", 1080, 1080), (full, OUT / "avatar_2d_figur.png", 1500, 1500)])
