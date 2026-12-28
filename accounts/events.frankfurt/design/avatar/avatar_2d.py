"""2D-Avatar von events.frankfurt: der Logo-Adler als Figur (weiß, Gold-Krone, Sektglas) als reines Vektorbild.
Aufruf: python3 avatar_2d.py  → avatar_2d_profil.svg/.png (1080x1080, rund zuschneidbar), avatar_2d_figur.svg/.png (transparent)."""
import math, os, pathlib
OUT = pathlib.Path(__file__).resolve().parent
RED, WHITE, CREAM, INK = "#E1251B", "#FFFFFF", "#F4F1EA", "#1C1C1E"
SHADE, GOLD, GOLD_D, GOLD_L, SEKT = "#DCD5C6", "#F2B632", "#CF8A17", "#FFDC7A", "#F6CF6B"
CX, SW = 600, 15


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
    return "".join(blade(CX + dx, 1130, a, L, 92, 0, .5) for dx, a, L in [(-60, 112, 255), (60, 68, 255), (0, 90, 285)])


def wing_left():
    s = "".join(blade(392, 905, a, L, 104, b) for a, L, b in
                [(98, 330, .10), (116, 372, .08), (134, 392, .06), (152, 392, .03), (170, 372, 0)])
    s += (f"<path d='M470 830 C400 800 300 835 262 905 C250 935 268 962 300 958 C296 990 322 1010 352 998 "
          f"C356 1030 392 1042 418 1020 C440 1040 470 1030 480 1005 Z' fill='{WHITE}' {st()}/>"
          f"<path d='M330 905 q18 26 46 14 M392 950 q16 24 42 12' fill='none' {st(10)}/>")
    return s


def body():
    b = "M600 760 C740 760 832 880 832 1030 C832 1180 730 1262 600 1262 C470 1262 368 1180 368 1030 C368 880 460 760 600 760 Z"
    sc = "".join(f"<path d='M{x-24} {y} q24 34 48 0' fill='none' {st(10)}/>" for x, y in
                 [(540, 960), (600, 975), (660, 960), (510, 1030), (570, 1048), (630, 1048), (690, 1030), (545, 1120), (600, 1130), (655, 1120)])
    return (f"<clipPath id='cb'><path d='{b}'/></clipPath><path d='{b}' fill='{WHITE}'/>"
            f"<g clip-path='url(#cb)'><path d='M330 760 L520 760 C430 900 430 1120 560 1270 L330 1290 Z' fill='{SHADE}'/>"
            f"</g>"
            f"<path d='M832 1022 V1030 C832 1180 730 1262 600 1262 C470 1262 368 1180 368 1030 C368 880 460 760 600 760' fill='none' {st()}/>{sc}")


def foot():
    """rechter Fuß, wird gespiegelt"""
    return (f"<path d='M650 1200 C640 1270 654 1296 664 1330 L748 1330 C754 1290 768 1260 768 1190 Z' fill='{WHITE}' {st()}/>"
            f"<path d='M672 1322 L670 1356 C634 1362 616 1386 614 1420 C634 1406 650 1408 662 1420 C666 1412 674 1408 684 1410 "
            f"C686 1430 698 1446 712 1452 C726 1444 736 1428 738 1410 C750 1406 766 1410 780 1424 C794 1410 812 1412 836 1424 "
            f"C830 1386 798 1362 740 1356 L740 1322 Z' fill='{GOLD}' {st()}/>"
            f"<path d='M684 1410 C686 1394 692 1386 700 1380 M738 1410 C736 1394 730 1386 722 1380' fill='none' {st(9)}/>")


def arm_right():
    """erhobener Flügel mit Sektglas"""
    f = "".join(blade(x, y, a, L, 82, b, .42) for x, y, a, L, b in
                [(800, 985, 70, 215, -.05), (858, 985, 58, 235, -.06), (915, 965, 44, 235, -.07), (962, 925, 28, 205, -.08)])
    arm = ("M768 836 C800 876 850 882 892 858 C920 842 930 812 934 776 L1040 776 C1050 860 1030 945 970 990 "
           "C905 1036 812 1030 758 985 Z")
    return (f + f"<path d='{arm}' fill='{WHITE}' {st()}/>"
            f"<path d='M868 950 q24 20 46 -4' fill='none' {st(10)}/>")


def glass():
    g = "M924 416 L1052 416 C1062 535 1046 630 1000 672 L1000 846 C1006 862 1048 866 1058 884 L918 884 C928 866 970 862 976 846 L976 672 C930 630 914 535 924 416 Z"
    liq = "M933 486 C960 474 1016 496 1044 484 C1045 560 1030 615 988 650 C946 615 931 560 933 486 Z"
    bub = "".join(f"<circle cx='{x}' cy='{y}' r='{r}' fill='{WHITE}'/>" for x, y, r in [(966, 536, 8), (1006, 552, 7), (982, 586, 7), (1002, 610, 6), (1018, 518, 6)])
    top = "".join(f"<circle cx='{x}' cy='{y}' r='{r}' fill='{GOLD_L}' {st(9)}/>" for x, y, r in [(958, 366, 13), (1012, 346, 18), (978, 300, 11)])
    return (f"<path d='{g}' fill='{CREAM}' {st()}/><path d='{liq}' fill='{SEKT}'/>{bub}"
            f"<path d='M947 446 C945 490 947 530 955 566' fill='none' stroke='{WHITE}' stroke-width='9' stroke-linecap='round'/>{top}")


def fingers():
    """Faust um den Stiel: links drei Fingerkuppen, rechts glatter Handrücken"""
    d = ("M962 690 C1000 682 1034 684 1052 698 C1076 716 1080 770 1066 812 C1060 832 1040 838 1012 836 L966 836 C940 836 932 812 946 796 "
         "C922 792 914 758 936 744 C914 734 920 694 962 690 Z")
    return (f"<path d='{d}' fill='{WHITE}' {st()}/>"
            f"<path d='M938 745 C958 750 984 750 1006 746 M947 795 C964 799 986 799 1004 796' fill='none' {st(11)}/>")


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


def eye(up=False):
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
    return (f"<clipPath id='{i}'><path d='{e}'/></clipPath><path d='{e}' fill='{WHITE}' {st(11)}/>"
            f"<g clip-path='url(#{i})'><circle cx='722' cy='{cy}' r='47' fill='{GOLD}'/><circle cx='720' cy='{cy}' r='33' fill='{INK}'/></g>"
            f"<path d='{brow}' fill='{INK}' {st(5)}/>")


def eyes():
    hi = f"<circle cx='735' cy='574' r='11' fill='{WHITE}'/><circle cx='495' cy='586' r='11' fill='{WHITE}'/>"
    return eye(True) + mirror(eye()) + hi


def beak():
    """Schnabel mit Grinsen: Unterschnabel und rote Zunge schauen links und rechts vom Haken hervor"""
    i, j = uid(), uid()
    low = "M488 672 C500 760 548 822 600 822 C652 822 700 760 712 672 Z"
    mouth = "M500 672 C516 742 556 792 600 792 C644 792 684 742 700 672 Z"
    up = ("M600 562 C654 562 694 606 712 660 C718 684 704 700 684 698 C658 696 644 708 636 728 C628 754 616 770 600 784 "
          "C584 770 572 754 564 728 C556 708 542 696 516 698 C496 700 482 684 488 660 C506 606 546 562 600 562 Z")
    return (f"<path d='{low}' fill='{GOLD_D}' {st()}/><clipPath id='{j}'><path d='{mouth}'/></clipPath><path d='{mouth}' fill='{INK}'/>"
            f"<ellipse cx='600' cy='800' rx='78' ry='52' fill='{RED}' clip-path='url(#{j})'/>"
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


def figure():
    return (tail() + mirror(foot()) + foot() + wing_left() + arm_right() + body() + shoulder() + glass() + fingers() + head() + beak() + eyes() + crown())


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
    cx, cy, r = 630, 580, 540
    x0, y0 = cx - r, cy - r
    bg = f"<rect x='{x0}' y='{y0}' width='{2*r}' height='{2*r}' fill='{RED}'/>"
    prof = svg(1080, 1080, f"{x0} {y0} {2*r} {2*r}", bg, (cx, cy, r * .945))
    full = svg(1200, 1500, "0 60 1200 1500")
    (OUT / "avatar_2d_profil.svg").write_text(prof); (OUT / "avatar_2d_figur.svg").write_text(full)
    shoot([(prof, OUT / "avatar_2d_profil.png", 1080, 1080), (full, OUT / "avatar_2d_figur.png", 1200, 1500)])
