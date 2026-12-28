"""2D-Avatar von events.frankfurt: der Logo-Adler als Figur (weiß, Gold-Krone, Sektglas) als reines Vektorbild.
Aufruf: python3 avatar_2d.py  → avatar_2d_profil.svg/.png (1080x1080, rund zuschneidbar), avatar_2d_figur.svg/.png (transparent)."""
import math, os, pathlib
OUT = pathlib.Path(__file__).resolve().parent
RED, WHITE, CREAM, INK = "#E1251B", "#FFFFFF", "#F4F1EA", "#1C1C1E"
SHADE, GOLD, GOLD_D, GOLD_L, SEKT = "#DCD5C6", "#F2B632", "#CF8A17", "#FFDC7A", "#F6CF6B"
CX, SW = 600, 15
RUHE = dict(jaw=.43, wing=0, wingvor=0, fan=0, arm=0, hand=0, yaw=0, pitch=0, roll=0, hub=0, neig=0, brauL=0, brauR=0, blickx=0, blicky=0, lidL=0, lidR=0, krone_p=0, krone_r=0, atem=0, t=None)      # Pose in Ruhe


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


def schlauch(S, E, H, r):
    """Arm als ein Umriss: Schulter → Ellbogen (gerundet) → Handgelenk, r = halbe Dicken an fünf Stellen"""
    L = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); a, b = L(S, E, .70), L(E, H, .30); Q = [L(S, a, t / 8) for t in range(8)]
    Q += [L(L(a, E, t / 12), L(E, b, t / 12), t / 12) for t in range(13)] + [L(b, H, t / 8) for t in range(1, 9)]; n = len(Q); li, re_ = [], []
    for i, q in enumerate(Q):
        u, v = Q[max(0, i - 1)], Q[min(n - 1, i + 1)]; d = math.hypot(v[0] - u[0], v[1] - u[1]) or 1; nx, ny = -(v[1] - u[1]) / d, (v[0] - u[0]) / d
        t = i / (n - 1) * (len(r) - 1); k = min(int(t), len(r) - 2); w = t - k; w = w * w * (3 - 2 * w); h = r[k] * (1 - w) + r[k + 1] * w
        li.append((q[0] + nx * h, q[1] + ny * h)); re_.append((q[0] - nx * h, q[1] - ny * h))
    g = lambda P: " ".join(f"{x:.1f} {y:.1f}" for x, y in P)
    zu = f"M{g(li[:1])} L{g(li[1:])} A{r[-1]} {r[-1]} 0 0 0 {g(re_[-1:])} L{g(re_[-2::-1])} A{r[0]} {r[0]} 0 0 0 {g(li[:1])} Z"
    ob = li if li[1][1] < re_[1][1] else re_; d = math.hypot(E[0] - S[0], E[1] - S[1])
    v = 34 + 40 * abs(E[1] - S[1]) / d; ob[0] = (ob[0][0] - (E[0] - S[0]) / d * v, ob[0][1] - (E[1] - S[1]) / d * v); a0, b0 = (0, 1) if ob is li else (1, 0)      # obere Schulterlinie läuft unter den Kragen
    offen = f"M{g(li[a0:a0 + 1])} L{g(li[a0 + 1:])} A{r[-1]} {r[-1]} 0 0 0 {g(re_[-1:])} L{g(re_[-2:(None if b0 == 0 else 0):-1])}"      # ohne Linie an der Schulter
    return zu, offen


def maske(paths, inhalt, rand=0):
    """Inhalt nur auf den Formen zeigen. Maske statt clipPath: Chromium verrechnet sich beim Vereinen vieler Clip-Formen gelegentlich"""
    i = uid(); q = "".join(f"<path d='{d}'/>" for d in paths)
    return f"<mask id='{i}' maskUnits='userSpaceOnUse' x='-300' y='0' width='1800' height='1700'><g fill='#fff' stroke='#fff' stroke-width='{rand}'>{q}</g></mask><g mask='url(#{i})'>{inhalt}</g>"


RAND_ARM = 1.9 * SW      # Kontur liegt unter der Füllung, sichtbar ist die äußere Hälfte


def form(paths, offen=None, licht=""):
    """mehrere Formen als eine Silhouette: gemeinsame Kontur, Schatten unten links. offen = Kontur der ersten Form, licht = immer helle Stellen"""
    alle = lambda f, P=paths: "".join(f"<path d='{q}' {f}/>" for q in P)
    return (alle(f"fill='{INK}' {st(RAND_ARM)}", ([offen] if offen else paths[:1]) + paths[1:])
            + maske(paths, alle(f"fill='{SHADE}'") + "<g transform='translate(13 -11)'>" + alle(f"fill='{WHITE}'") + f"</g>{licht}"))


def lagen(F, hell):
    """überlappende Finger: jeder wirft seine Kontur auf die vorigen; außen steht sie schon in form(). F = [(Form, offene Linie)], hell = Handfläche ohne Schatten"""
    out = ""
    for k, (d, o) in enumerate(F):
        if k: out += maske([q[0] for q in F[:k]], f"<path d='{o}' fill='none' {st(RAND_ARM)}/>", 4)      # etwas größer, damit an der Kontur keine Naht bleibt
        out += maske([d], f"<path d='{d}' fill='{SHADE}'/><path d='{d}' fill='{WHITE}' transform='translate(10 -9)'/>{hell}")
    return out


def schwingen(E, H, richt, fan, n=5, L=(216, 236, 230, 206, 174)):
    """Armschwingen: schwarz mit weißen Trennlinien wie im Logo; dazu Deckfedern, die mit dem Arm zu einer Silhouette verschmelzen"""
    q = lambda t: (E[0] + (H[0] - E[0]) * t, E[1] + (H[1] - E[1]) * t); z = .05 if fan > 0 else -.05
    F = [[finger(*q(-.10 + .20 * i), richt + (i - 1.6) * fan, L[i], 80, z, o) for o in (False, True)] for i in range(n)][::-1]
    deck = [finger(*q(t), richt + (i - 1.4) * fan, l, 72) for i, (t, l) in enumerate([(-.14, 98), (.10, 108), (.36, 106), (.62, 94), (.86, 76)])]
    out = "".join(f"<path d='{d}' fill='{INK}' {st(10)}/>" for d, _ in F)
    for k in range(1, n):      # Linie der oberen Feder, sichtbar nur auf der darunter
        j = uid(); out += f"<clipPath id='{j}'><path d='{F[k - 1][0]}'/></clipPath><path d='{F[k][0]}' fill='{INK}'/><path d='{F[k][1]}' fill='none' {st(7).replace(INK, WHITE)} clip-path='url(#{j})'/>"
    return out, deck


# Haltungen des freien Arms (Winkel im Bild: 0° rechts, 90° unten, 180° links, 270° oben):
# ober, unter, hand = Richtung von Oberarm, Unterarm, Hand; fr = Richtung der Schwingen; ff = deren Fächer; sp = Finger gespreizt; dw/dl = Daumen Winkel/Länge; zg = Zeigefinger, lg = Fingerlänge
HALTUNG = dict(
    huefte=dict(ober=150, unter=41, hand=68, fr=176, ff=-13, sp=10, dw=-62, dl=0, zg=0, lg=.80),
    winken=dict(ober=176, unter=250, hand=255, fr=128, ff=13, sp=17, dw=64, dl=1, zg=0, lg=1),
    brust=dict(ober=137, unter=9, hand=2, fr=172, ff=-12, sp=9, dw=-58, dl=0, zg=0, lg=1),
    zeigen=dict(ober=138, unter=224, hand=214, fr=122, ff=11, sp=15, dw=58, dl=1, zg=0, lg=1),
    runter=dict(ober=150, unter=108, hand=100, fr=176, ff=-10, sp=9, dw=-52, dl=.9, zg=1, lg=1),
    prost=dict(ober=166, unter=236, hand=234, fr=124, ff=12, sp=17, dw=62, dl=1, zg=0, lg=1))


def hand(x, y, h):
    """offene Hand oder Zeigefinger aus Federfingern; gibt Formen für die Silhouette und die Linien darüber zurück"""
    a = h["hand"]; m = P2((x, y), a, 30); F = []; vz = 1 if h["dw"] > 0 else -1      # Seite des Daumens: der Zeigefinger liegt daneben
    fi = lambda *q: [finger(*q, offen=o) for o in (False, True)]
    for k, L in [(-1.05, 128), (0, 150), (1.05, 134)]:
        zeig = (k * vz > .5); q = h["lg"] * (1 - h["zg"] * (0 if zeig else .52)); b = P2(P2(m, a, 14), a + 90, k * 28)
        F.append((zeig, fi(*b, a + k * h["sp"] * (1 - .5 * h["zg"]), (L + 8 + 20 * h["zg"] * zeig) * q, 54, .05 * k)))
    F.sort(key=lambda q: q[0]); F = [q[1] for q in F]
    ball = lambda p, r: f"M{p[0] - r:.1f} {p[1]:.1f} a{r} {r} 0 1 0 {2 * r} 0 a{r} {r} 0 1 0 {-2 * r} 0 Z"
    if h["dl"] > .05: F.append(fi(*P2(m, a + h["dw"], 6), a + h["dw"] * .9, 58 + 58 * h["dl"], 50, -.14 * vz))
    return [q[0] for q in F], ball(m, 50), lagen(F, f"<path d='{ball(P2(m, a, -6), 52)}' fill='{WHITE}'/>")


LO, LU, DICK = 184, 166, (68, 64, 50, 50, 40)      # Längen Ober-/Unterarm, halbe Dicken
RAND = 10      # weiter links darf keine Fingerspitze liegen


def kerben(S, ober, vz):
    """zwei Federstriche auf dem Oberarm"""
    m = P2(S, ober, 96); return f"<g transform='rotate({ober - 90:.1f} {m[0]:.1f} {m[1]:.1f})'><path d='M{m[0] - 20 * vz - 12:.1f} {m[1] - 8:.1f} q12 19 24 0 M{m[0] + 6 * vz - 12:.1f} {m[1] + 26:.1f} q12 19 24 0' fill='none' {st(10)}/></g>"


def arm_links(h, fan=0):
    S = (440, 926); weit = lambda f: P2(P2(P2(S, h["ober"], LO * f), h["unter"], LU * f), h["hand"], 215 * h["lg"])[0]
    f = 1 if weit(1) >= RAND else max(.6, (RAND - weit(0)) / (weit(1) - weit(0)))      # gestreckter Arm: verkürzt, damit die Hand im Bild bleibt
    E_ = P2(S, h["ober"], LO * f); H = P2(E_, h["unter"], LU * f); T, o = schlauch(S, E_, H, DICK)
    federn, deck = schwingen(E_, H, h["fr"], h["ff"] + (.5 * fan if h["ff"] > 0 else -.5 * fan)); fi, flaeche, linien = hand(*H, h)
    return federn, form([T] + deck + [flaeche] + fi, o, schulter(S)) + kerben(S, h["ober"], 1) + linien, [T, flaeche] + fi


def schulter(S): return f"<circle cx='{S[0]}' cy='{S[1]}' r='{DICK[0] + 12}' fill='{WHITE}'/>"


def arm_rechts(ober, unter):
    """Arm mit dem Glas; gibt auch das Handgelenk zurück"""
    S = (760, 926); E_ = P2(S, ober, LO); H = P2(E_, unter, LU); T, o = schlauch(S, E_, H, DICK); federn, deck = schwingen(E_, H, 52, -12)
    return federn, form([T] + deck, o, schulter(S)) + kerben(S, ober, -1), H, [T]


def greifhand(vorn):
    """Hand am Glas (Koordinaten des Glases, Stiel bei x = 988): Handfläche und Daumen dahinter, drei Federfinger davor"""
    if not vorn:
        return form([finger(1036, 716, -80, 124, 50, -.12), "M962 768 C956 712 990 676 1034 678 C1080 680 1102 722 1096 774 C1090 826 1052 852 1010 846 C976 842 966 810 962 768 Z"])
    F = [(1070, 814, 187, 134, 46, -.05), (1078, 772, 184, 164, 49, -.04), (1072, 726, 180, 168, 50, -.03)]
    return "".join(f"<path d='{finger(*q)}' fill='{WHITE}'/><path d='{finger(*q, offen=True)}' fill='none' {st(13)}/>" for q in F)


def body(schatten=()):
    """breite Brust, schmale Taille, Federhosen mit Zackenrand; schatten = Formen der Arme, die einen Schlagschatten werfen"""
    half = [(700, 800), (792, 838), (822, 908), (850, 972), (842, 1052), (812, 1112), (794, 1150), (790, 1172), (798, 1200), (820, 1246), (812, 1300), (774, 1346)]
    zick = [(757, 1330), (742, 1368), (722, 1336), (702, 1368), (688, 1330), (668, 1346)]; schritt = [(650, 1312), (640, 1284), (600, 1274)]
    g = lambda P: " ".join(f"{x} {y}" for x, y in P); m = lambda P: [(2 * CX - x, y) for x, y in P]
    d = (f"M600 800 C{g(half)} L{g(zick)} C{g(schritt)} C{g(m(schritt[:2][::-1]) + m(zick[-1:]))} L{g(m(zick[:-1][::-1]) + m(half[-1:]))} "
         f"C{g(m((half[:-1])[::-1]) + [(600, 800)])} Z")
    i = uid(); sc = "".join(f"<path d='M{x-22} {y} q22 31 44 0' fill='none' {st(10)}/>" for x, y in [(600, 948), (556, 996), (644, 996), (600, 1044), (556, 1092), (644, 1092)])
    wurf = "".join(f"<path d='{q}' fill='{SHADE}' stroke='{SHADE}' stroke-width='16' transform='translate(4 30)'/>" for q in schatten)
    if wurf: wurf += "".join(f"<circle cx='{x}' cy='936' r='102' fill='{WHITE}'/>" for x in (482, 718))      # an der Schulter kein Schatten: Arm und Brust gehen ineinander über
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


def head():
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
            f"<path d='{d}' fill='none' {st()}/>"
            f"<path d='M392 690 q10 26 34 34 M448 760 q14 20 36 22 M808 690 q-10 26 -34 34 M752 760 q-14 20 -36 22' fill='none' {st(10)}/>")


def eye(up=False, lid=0, brau=0, bx=0, by=0):
    """rechtes Auge: Lid schneidet die Pupille an – der Logo-Blick. up=True: hochgezogene Braue (frech statt böse)"""
    i = uid()
    if up:
        e = "M650 594 C672 548 734 512 786 516 C822 520 818 566 806 594 C792 626 762 644 726 644 C688 644 658 626 650 594 Z"
        brow = "M632 542 C646 498 680 462 724 447 C766 434 806 438 838 464 C826 488 802 498 772 494 C720 490 674 506 632 542 Z"
        cy = 584
    else:
        e = "M650 594 C690 574 750 550 808 544 C812 600 776 644 724 644 C686 644 656 626 650 594 Z"
        brow = "M630 606 C642 572 666 546 702 528 C742 510 794 500 848 500 C836 536 812 558 776 564 C724 572 676 582 630 606 Z"
        cy = 594
    y = 505 + 98 * lid      # Lidkante
    deckel = f"<path d='M620 440 H850 V{y - 14:.1f} Q730 {y + 26 * lid:.1f} 620 {y + 2:.1f} Z' fill='#E9E3D6' {st(13)}/>" if lid > .03 else ""
    if lid > .85: deckel = "<path d='M600 420 H870 V680 H600 Z' fill='#E9E3D6'/>" + deckel      # ganz zu: keine Iris unter der Kante
    return (f"<clipPath id='{i}'><path d='{e}'/></clipPath><path d='{e}' fill='{WHITE}' {st(11)}/>"
            f"<g clip-path='url(#{i})'><circle cx='{722 + bx:.1f}' cy='{cy + by:.1f}' r='47' fill='{GOLD}'/><circle cx='{720 + bx:.1f}' cy='{cy + by:.1f}' r='33' fill='{INK}'/>"
            f"{deckel}</g>"
            f"<path d='{e}' fill='none' {st(11)}/><g transform='translate(0 {-17 * brau:.1f}) rotate({(-3 if up else 4) * brau:.1f} 740 500)'><path d='{brow}' fill='{INK}' {st(5)}/></g>"
            + (f"<circle cx='{(735 if up else 705) + bx:.1f}' cy='{cy - (10 if up else 8) + by:.1f}' r='11' fill='{WHITE}'/>" if lid < .1 else ""))


def eyes(c=RUHE):
    x, y = 14 * c["blickx"], -10 * c["blicky"]
    return eye(True, c["lidR"], c["brauR"], x, y) + mirror(eye(False, c["lidL"], c["brauL"], -x, y))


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
    # freier Arm: Haltungen nach Gewicht der Gesten mischen, dazu Winken und leichtes Atmen
    g = {k: c.get("g_" + k, 0) for k in HALTUNG if k != "huefte"}; su = sum(max(0, v) for v in g.values()); g["huefte"] = 1 - sum(g.values()) if su <= 1 else 0
    if su > 1: g = {k: v / su for k, v in g.items()}
    h = {k: sum(g[q] * HALTUNG[q][k] for q in HALTUNG) for k in HALTUNG["huefte"]}; h["dl"] = max(0, min(1, h["dl"])); h["zg"] = max(0, min(1, h["zg"]))
    w = c.get("winkt", 0); h["ober"] += .25 * w + c["atem"]; h["unter"] += w - c["atem"]; h["hand"] += 1.35 * w; h["fr"] -= .25 * w
    aus = max(0, min(50, 1.3 * y - 6.1 * c["roll"]))      # Kopf kommt nach rechts: Glas weicht aus
    fr, ar, H, sr = arm_rechts(40 - .7 * c["arm"] - .25 * aus, -70 - .25 * c["arm"] + .14 * aus); hg = [tr(H[0] - 994, H[1] - 872), rot(-.7 * c["hand"], 994, 872)]
    fl, al, sl = arm_links(h, c["fan"])
    gesicht = tr(1.7 * y, 1.6 * p)      # Gesicht wandert stärker als der Kopf: wirkt wie eine Drehung
    kopf = head() + grp(beak(c["jaw"]), tr(2.7 * y, 2.4 * p)) + grp(eyes(c), gesicht) + grp(crown(), tr(.5 * y, .5 * p + 2 * c["krone_p"]), rot(-c["krone_r"], 600, 340))
    rumpf = (fr + fl + body(sl + sr) + ar + al + shoulder() + grp(greifhand(False) + glass(c["t"]) + greifhand(True), *hg)
             + grp(kopf, tr(1.3 * y, 1.2 * p), rot(-c["roll"], 600, 840), "translate(48 69.4) scale(.92)"))
    return grp(tail(), rot(1.5 * c["neig"], 600, 1130)) + mirror(foot()) + foot() + grp(rumpf, tr(0, -100 * c["hub"]), rot(-c["neig"], 600, 1330))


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
    cx, cy, r = 640, 622, 488
    x0, y0 = cx - r, cy - r
    bg = f"<rect x='{x0}' y='{y0}' width='{2*r}' height='{2*r}' fill='{RED}'/>"
    prof = svg(1080, 1080, f"{x0} {y0} {2*r} {2*r}", bg, (cx, cy, r * .945))
    full = svg(1200, 1500, "0 60 1200 1500")
    (OUT / "avatar_2d_profil.svg").write_text(prof); (OUT / "avatar_2d_figur.svg").write_text(full)
    shoot([(prof, OUT / "avatar_2d_profil.png", 1080, 1080), (full, OUT / "avatar_2d_figur.png", 1200, 1500)])
