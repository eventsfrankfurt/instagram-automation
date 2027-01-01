"""Gemeinsamer Unterbau der Reel-Generatoren: Zeitplan aus der Stimme, Bilder per window.seek(t), Ton-Mix.

Eine Seite (1080x1920) enthält je Szene ein <div class="scene" id="..."> und CSS-Animationen mit absoluten
Startzeiten. window.seek(t) zeigt die aktive Szene und setzt alle Animationen auf t (deterministisch, bildgenau).
"""
import asyncio, json, os, pathlib, subprocess

FPS = 30
MIX_TIMEOUT = 120                # Sekunden je Versuch der Ton-Mischung
VOFF = 0.25                      # Stimme setzt 0,25 s nach Szenenbeginn ein
EFA = pathlib.Path(__file__).resolve().parent.parent
FONTS = EFA / "assets" / "fonts"
SFX = EFA / "assets_sfx"


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).decode())


def timeline(voice_files, hook_min=3.2, card_min=3.0, outro_min=3.4, tail=0.35, outro_tail=1.4):
    """Szenen [name, start, dauer]: hook, e0..eN-1, outro – jede so lang wie ihr Sprachschnipsel plus Luft."""
    vd = [dur(v) for v in voice_files]
    names = ["hook"] + [f"e{i}" for i in range(len(vd) - 2)] + ["outro"]
    mins = [hook_min] + [card_min] * (len(vd) - 2) + [outro_min]
    tails = [tail] * (len(vd) - 1) + [outro_tail]
    scenes, t = [], 0.0
    for n, d, m, tl in zip(names, vd, mins, tails):
        L = round(max(m, d + VOFF + tl), 3)
        scenes.append([n, round(t, 3), L]); t += L
    return scenes, round(t, 3)


def seek_script(scenes):
    return f"""<script>
const SC={json.dumps(scenes)};
window.seek=function(t){{
  for(const [n,s,d] of SC){{const el=document.getElementById(n); if(el) el.style.display=(t>=s&&t<s+d)?'block':'none';}}
  for(const a of document.getAnimations()){{a.pause();a.currentTime=t*1000;}}
}};
window.seek(0);
</script>"""


def anim(name, d, delay, ease="cubic-bezier(.2,.9,.25,1)", static=False):
    return "" if static else f"animation:{name} {d}s {ease} {delay:.3f}s both"


async def _shoot(html, total, out_mp4, thumb_at=None, thumb_png=None):
    from playwright.async_api import async_playwright
    chrome = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--allow-file-access-from-files"])
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.goto(pathlib.Path(html).resolve().as_uri())
        await pg.evaluate("document.fonts.ready"); await pg.wait_for_timeout(700)
        if thumb_png:
            await pg.evaluate(f"seek({thumb_at})"); await pg.screenshot(path=str(thumb_png))
        if out_mp4:
            tmp = pathlib.Path(str(out_mp4) + ".tmp.mp4")
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), str(tmp)],
                                  stdin=subprocess.PIPE)
            for k in range(int(round(total * FPS))):
                await pg.evaluate(f"seek({k / FPS + 1e-4})")
                ff.stdin.write(await pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                raise SystemExit("ffmpeg (Bilder) fehlgeschlagen")
            os.replace(tmp, out_mp4)
        await b.close()


def shoot(html, total, out_mp4=None, thumb_at=None, thumb_png=None):
    asyncio.run(_shoot(html, total, out_mp4, thumb_at, thumb_png))


def mix(voice_files, scenes, sfx, total, out_wav):
    """Stimme je Szene (ab Szenenbeginn + VOFF) + Effekte; Effekte werden unter der Stimme leiser; −14 LUFS.
    apad immer mit whole_dur: endlose Stille (apad ohne Ende) + atrim blieb mit ffmpeg 8 (GitHub, Ubuntu 26.04) zufällig für
    immer stehen – das waren die Hänger von 069millenials im Dezember 2026."""
    ins, f = [], []
    for i, (v, (n, s, d)) in enumerate(zip(voice_files, scenes)):
        ms = int((s + VOFF) * 1000); ins += ["-i", str(v)]
        f.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[v{i}]")
    nv = len(voice_files)
    for j, (t, name, vol) in enumerate(sfx):
        ms = int(max(t, 0) * 1000); ins += ["-i", str(SFX / f"{name}.wav")]
        f.append(f"[{nv + j}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={vol * 0.7:.2f},adelay={ms}|{ms}[s{j}]")
    f.append("".join(f"[v{i}]" for i in range(nv)) + f"amix=inputs={nv}:normalize=0,apad=whole_dur={total},atrim=0:{total},asplit=2[voice][vkey]")
    if sfx:
        f.append("".join(f"[s{j}]" for j in range(len(sfx))) + f"amix=inputs={len(sfx)}:normalize=0,apad=whole_dur={total},atrim=0:{total}[fx]")
        f.append("[fx][vkey]sidechaincompress=threshold=0.03:ratio=4:attack=5:release=250[duck]")
        f.append(f"[voice][duck]amix=inputs=2:normalize=0,afade=t=out:st={total - 0.5}:d=0.5,loudnorm=I=-14:TP=-1.5[out]")
    else:
        f.append(f"[voice]afade=t=out:st={total - 0.5}:d=0.5,loudnorm=I=-14:TP=-1.5[out]"); f.append("[vkey]anullsink")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(f), "-map", "[out]", "-ar", "48000", str(out_wav)]
    for attempt in range(2):      # dauert sonst wenige Sekunden; hängt ffmpeg doch, abbrechen und einmal neu versuchen
        try:
            subprocess.run(cmd, check=True, timeout=MIX_TIMEOUT); return
        except subprocess.TimeoutExpired:
            print(f"WARNUNG: Ton-Mischung nach {MIX_TIMEOUT} s abgebrochen (Versuch {attempt + 1}/2)", flush=True)
    raise SystemExit("Ton-Mischung hängt (ffmpeg), auch im zweiten Versuch")


def add_music(reel, events_start, music=None):
    """Musik aus account.json → music unter das Reel legen (Carl, 07.12.2026, Lizenz liegt vor).
    music = {"file": "assets_music/….mp3", "volume": 0.5, "drop": 64.0}: der Drop (Sekunde im Song) fällt genau auf das
    erste Event; volume = Lautstärke relativ zur Stimme (0,5 = 6 dB leiser). Ohne music-Eintrag passiert nichts."""
    import math, json as _json, subprocess as sp
    from .. import config as C
    m = music or (C.ACCOUNT_CFG or {}).get("music")   # music: eigener Song je Format (z. B. music_top5)
    if not m:
        return False
    src = C.ROOT / m["file"]
    if not src.exists():
        raise SystemExit(f"Musikdatei fehlt: {src}")
    reel = pathlib.Path(reel)
    dur = float(sp.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(reel)],
                       capture_output=True, text=True).stdout)
    drop, ev = float(m.get("drop", 0)), float(events_start)
    start = max(0.0, drop - ev)          # Song-Position bei Sekunde 0 des Reels
    delay = max(0.0, ev - drop)          # Intro/Hook länger als der Drop: Song später einsetzen, Drop bleibt auf dem ersten Event (Carl, 09.12.2026)
    lufs = -14 + 20 * math.log10(max(0.05, float(m.get("volume", 0.5))))
    tmp = reel.with_name("music_tmp.mp4")
    ms = int(round(delay * 1000))
    fil = (f"[1:a]atrim=start={start:.3f}:duration={max(0.1, dur - delay):.3f},asetpts=PTS-STARTPTS,aresample=48000,"
           f"adelay={ms}|{ms},apad=whole_dur={dur:.3f},atrim=duration={dur:.3f},"
           f"loudnorm=I={lufs:.1f}:TP=-3:LRA=11,afade=t=in:d=0.4,afade=t=out:st={max(0, dur - 1.5):.3f}:d=1.5[m];"
           f"[0:a]aresample=48000[v];[v][m]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(reel), "-i", str(src), "-filter_complex", fil,
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(tmp)], check=True)
    os.replace(tmp, reel)
    print(f"Musik: {src.name} ab {start:.1f} s, Einsatz bei {delay:.1f} s (Drop {m.get('drop')} s auf erstem Event bei {events_start:.1f} s), {lufs:.0f} LUFS")
    return True


def ig_export(src, dst):
    """Endkodierung nach Instagram-Empfehlung (Test 04.12.2026: sonst brach der Upload längerer Reels mit
    „ProcessingFailedError“ ab). H.264 Main 4.0, 3,5 Mbit/s konstant, GOP 2 s, yuv420p TV-Bereich, AAC 128k/44,1 kHz.
    Die Bilder laufen roh durch ein zweites ffmpeg, damit kein ICC-Farbprofil (aus den Chrome-Screenshots) mitkommt."""
    src, dst = str(src), str(dst)
    tmp = dst + ".ig.tmp.mp4"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", "scale=1080:1920:out_range=tv,format=yuv420p",
                            "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    enc = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1080x1920", "-r", str(FPS),
                          "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-profile:v", "main", "-level", "4.0",
                          "-preset", "medium", "-b:v", "3500k", "-maxrate", "3500k", "-bufsize", "7000k", "-g", "60", "-keyint_min", "60",
                          "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-color_range", "tv", "-r", str(FPS),
                          "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-shortest", "-movflags", "+faststart", tmp],
                         stdin=dec.stdout)
    dec.stdout.close(); dec.wait()
    if enc.returncode != 0 or dec.returncode != 0:
        raise SystemExit("Instagram-Export fehlgeschlagen")
    os.replace(tmp, dst)


def finish(html_path, scenes, total, sfx, voice_files, out, thumb_at):
    """Bilder + Ton → out/reel.mp4, Titelbild → out/thumb_reel.png."""
    out = pathlib.Path(out); work = out / "work"; work.mkdir(parents=True, exist_ok=True)
    nos = work / "nosound.mp4"
    shoot(html_path, total, nos, thumb_at, out / "thumb_reel.png")
    mix(voice_files, scenes, sfx, total, work / "mix.wav")
    tmp = out / "reel.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(nos), "-i", str(work / "mix.wav"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(total), "-movflags", "+faststart", str(tmp)], check=True)
    ig_export(tmp, out / "reel.mp4"); os.remove(tmp)
    (work / "timeline.json").write_text(json.dumps({"scenes": scenes, "total": total, "sfx": sfx}, indent=1))
    return {"total": total, "scenes": scenes}


def silent_voice(n, work, secs=(3.2,)):
    """Nur für Tests ohne GEMINI_API_KEY: stumme Schnipsel."""
    work = pathlib.Path(work); work.mkdir(parents=True, exist_ok=True); files = []
    for i in range(n):
        d = secs[i % len(secs)]; p = work / f"silent{i + 1}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(d), str(p)], check=True)
        files.append(p)
    return files
