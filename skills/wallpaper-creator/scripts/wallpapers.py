"""Desktop wallpapers and Windows themes matching the icon styles.

The icons folder (the one holding _source/series.json) is --root, else the one icon-creator's
paths.py finds (ICON_CREATOR_ROOT, the current folder or its Icons/ sub-folder, <Pictures>/Icons):
  python wallpapers.py screens                  → the screens' sizes, saved in series.json
  python wallpapers.py build [--style obsidian,retro] [--size 2560x1440]
                                                → <style>/wallpapers/<W>x<H>.png, one per screen size
  python wallpapers.py board [--style …]       → _source/wallpapers/board.png (every style)
  python wallpapers.py desktop obsidian         → _source/wallpapers/obsidian-desktop.png (icons and
                                                  labels on the wallpaper, to judge the icon column)
  python wallpapers.py theme [--style …] [--cursors modern]
                                                → <style>/<style>.theme (wallpaper, cursors, desktop
                                                  icons, accent color, dark mode)
Each wallpaper is drawn at the screen's exact size (twice as large, then reduced), dithered with
triangular noise before the 8-bit rounding (no banding), saved as PNG (Windows does not recompress
it). Pixel-art styles are drawn on a 640 x 360 grid and enlarged by a whole factor, without noise.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for needed, repo in (("icon-creator", "devohmycode/windows-icon-creator"), ("cursor-creator", "devohmycode/windows-cursor-creator")):
    if not (HERE.parents[1] / needed / "scripts").is_dir():
        sys.exit(f"wallpaper-creator needs the {needed} skill installed beside it "
                 f"(npx skills add {repo}).")
sys.path.insert(0, str(HERE.parents[1] / "icon-creator" / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "cursor-creator" / "scripts"))
from statistics import fmean  # noqa: E402

import paths  # noqa: E402
from engine import browser, oklab, read_ico  # noqa: E402
from motifs import MOTIFS, PIXEL, draw  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageMath  # noqa: E402

DEFAULT_SIZES = [[2560, 1440], [1920, 1080]]
LABEL_ZONE = 0.18          # share of the width where desktop icons and their labels sit
LABEL_LIMIT = 0.62         # mean OKLab lightness above which white labels lose contrast
DESKTOP_ICONS = {          # .theme sections for the desktop objects, and the series' icon for each
    "{20D04FE0-3AEA-1069-A2D8-08002B30309D}": {"DefaultValue": "ThisPC"},
    "{59031A47-3F72-44A7-89C5-5595FE6B30EE}": {"DefaultValue": "User"},
    "{F02C1A0D-BE21-4350-88B0-7367FC96EF3C}": {"DefaultValue": "Network"},
    "{645FF040-5081-101B-9F08-00AA002F954E}": {"Full": "RecycleBinFull", "Empty": "RecycleBinEmpty"},
}
CURSOR_ROLES = ("Arrow", "Help", "AppStarting", "Wait", "Crosshair", "IBeam", "NWPen", "No", "SizeNS",
                "SizeWE", "SizeNWSE", "SizeNESW", "SizeAll", "UpArrow", "Hand", "Pin", "Person")


# ── series ─────────────────────────────────────────────────────────────────

def load_series(root: Path) -> dict:
    f = root / "_source" / "series.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_series(root: Path, series: dict) -> None:
    (root / "_source" / "series.json").write_text(json.dumps(series, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")


def styles_of(series: dict, option: str | None) -> list:
    names = (list(MOTIFS) if option == "all" else option.split(",")) if option else (series.get("styles") or [])
    unknown = [s for s in names if s not in MOTIFS]
    if unknown:
        sys.exit(f"No wallpaper motif for: {', '.join(unknown)}. Motifs: {', '.join(MOTIFS)}")
    return names


def sizes_of(series: dict, option: str | None) -> list:
    if option:
        return [[int(v) for v in s.lower().split("x")] for s in option.split(",")]
    return series.get("wallpapers", {}).get("sizes", DEFAULT_SIZES)


def palette_of(series: dict) -> list:
    """The series' category colors, most used first."""
    counts = {}
    for e in series.get("icons", {}).values():
        counts[e["color"].upper()] = counts.get(e["color"].upper(), 0) + 1
    greys = {c for c in counts if max(int(c[i:i + 2], 16) for i in (1, 3, 5)) - min(int(c[i:i + 2], 16) for i in (1, 3, 5)) < 24}
    return [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1]) if c not in greys]


def accent_of(series: dict) -> str:
    """The cursors' main accent (cursor-creator), so that wallpaper, cursors and theme agree."""
    from cursor_styles import ACCENTS
    value = series.get("cursors", {}).get("accent", "sky")
    return ACCENTS.get(value, value if value.startswith("#") else ACCENTS["sky"]).upper()


def detect_screens() -> list:
    ps = ("Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Screen]::AllScreens | "
          "Sort-Object { -[int]$_.Primary } | ForEach-Object { '{0} {1}' -f $_.Bounds.Width, $_.Bounds.Height }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=True).stdout
    sizes = []
    for line in out.split("\n"):
        if line.strip():
            w, h = map(int, line.split())
            if [w, h] not in sizes:
                sizes.append([w, h])
    return sizes


# ── rendering ──────────────────────────────────────────────────────────────

def screenshot(svg: str, w: int, h: int) -> Image.Image:
    """The SVG drawn by Edge at exactly w x h pixels."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        (tmp / "w.svg").write_text(svg, encoding="utf-8")
        page = tmp / "page.html"
        page.write_text('<!doctype html><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden;'
                        f'background:#000}}img{{display:block}}</style><img src="{(tmp / "w.svg").as_uri()}" '
                        f'width="{w}" height="{h}">', encoding="utf-8")
        shot = tmp / "shot.png"
        subprocess.run([str(browser()), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={tmp / 'profile'}",
                        "--force-device-scale-factor=1", "--force-color-profile=srgb", f"--window-size={w},{h}",
                        f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True, timeout=300)
        deadline = time.monotonic() + 120
        while True:
            try:
                with Image.open(shot) as im:
                    im.load()
                    return im.convert("RGB")
            except (OSError, SyntaxError):
                if time.monotonic() > deadline:
                    sys.exit(f"Edge did not write its screenshot ({w}x{h})")
                time.sleep(0.3)


def render(style: str, w: int, h: int, palette: list, accent: str) -> Image.Image:
    svg = draw(style, w, h, palette, accent)
    if style in PIXEL:                        # whole pixels: drawn at size, no noise
        return screenshot(svg, w, h)
    big = re.sub(r'width="\d+" height="\d+"', f'width="{2 * w}" height="{2 * h}"', svg, count=1)
    channels = []
    for ch in screenshot(big, 2 * w, 2 * h).split():
        mean = ch.convert("F").reduce(2)                     # four samples per pixel: finer steps
        noise = Image.effect_noise((w, h), 0.5).convert("F")  # about ±1 level around 128, per channel
        # + 0.5: converting F to L truncates; the noise breaks the 8-bit steps into a fine grain
        channels.append(ImageMath.lambda_eval(lambda e: e["m"] + e["n"] - 127.5, m=mean, n=noise).convert("L"))
    return Image.merge("RGB", channels)


def label_zone_lightness(im: Image.Image) -> float:
    """Mean OKLab lightness of the icon column (left LABEL_ZONE of the width)."""
    zone = im.crop((0, 0, max(1, int(im.width * LABEL_ZONE)), im.height)).resize((32, 64))
    return fmean(oklab("#%02X%02X%02X" % zone.getpixel((x, y)))[0] for y in range(zone.height) for x in range(zone.width))


def build(root: Path, styles: list, sizes: list, palette: list, accent: str) -> None:
    for style in styles:
        out = root / style / "wallpapers"
        out.mkdir(parents=True, exist_ok=True)
        for w, h in sizes:
            t0 = time.monotonic()
            im = render(style, w, h, palette, accent)
            path = out / f"{w}x{h}.png"
            im.save(path, optimize=True)
            light = label_zone_lightness(im)
            flag = "  <- white labels may be hard to read" if light > LABEL_LIMIT else ""
            print(f"{style} {w}x{h}: {path.stat().st_size / 1e6:.1f} MB, icon column lightness {light:.2f}, "
                  f"{time.monotonic() - t0:.0f} s{flag}", flush=True)


# ── sheets ─────────────────────────────────────────────────────────────────

def _font(size):
    try:
        return ImageFont.truetype("segoeui.ttf", size)
    except OSError:
        return ImageFont.load_default()


def board(root: Path, styles: list, size: list) -> None:
    w, h = size
    tw, th, gap = 384, round(384 * h / w), 12
    cols = 4
    rows = (len(styles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + gap) + gap, rows * (th + 30 + gap) + gap), "#FFFFFF")
    dr = ImageDraw.Draw(sheet)
    for k, style in enumerate(styles):
        path = root / style / "wallpapers" / f"{w}x{h}.png"
        x, y = gap + (k % cols) * (tw + gap), gap + (k // cols) * (th + 30 + gap)
        dr.text((x, y), style, fill="#333333", font=_font(14))
        if path.exists():
            with Image.open(path) as im:
                sheet.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + 22))
    out = root / "_source" / "wallpapers" / "board.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out)


def desktop(root: Path, style: str, size: list) -> None:
    """The wallpaper with a column of the style's desktop icons at 48 px and their labels, as on
    the user's desktop (white text with a dark shadow), to judge the icon column."""
    w, h = size
    with Image.open(root / style / "wallpapers" / f"{w}x{h}.png") as im:
        shot = im.convert("RGBA")
    names = [("ThisPC", "Ce PC"), ("RecycleBinEmpty", "Corbeille"), ("Documents", "Documents"),
             ("Games", "Jeux"), ("Music", "Musique"), ("Pictures", "Images"), ("Projects", "Projets")]
    font = _font(12)
    text = Image.new("RGBA", shot.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(text)
    y = 8
    for name, label in names:
        ico = root / style / f"{name}.ico"
        if not ico.exists():
            continue
        icon = read_ico(ico).get(48)
        if icon is None:
            continue
        shot.alpha_composite(icon, (16 + 13, y + 2))
        tx = 16 + 37 - td.textlength(label, font=font) / 2
        td.text((tx + 1, y + 54), label, font=font, fill=(0, 0, 0, 220))
        td.text((tx, y + 53), label, font=font, fill=(255, 255, 255, 255))
        y += 90
    shadow = text.filter(ImageFilter.GaussianBlur(1))
    shot.alpha_composite(shadow)
    shot.alpha_composite(text)
    out = root / "_source" / "wallpapers" / f"{style}-desktop.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    shot.crop((0, 0, min(w, 1280), min(h, 720))).convert("RGB").save(out)
    print(out)


# ── themes ─────────────────────────────────────────────────────────────────

def scheme_of(folder: Path) -> str | None:
    inf = folder / "install.inf"
    if not inf.exists():
        return None
    m = re.search(r'^SCHEME_NAME\s*=\s*"(.+)"', inf.read_text(encoding="ascii", errors="replace"), re.M)
    return m.group(1) if m else None


def theme_text(root: Path, style: str, sizes: list, accent: str, cursor_form: str) -> str:
    """A .theme in the layout of the ones Windows 11 ships (C:\\Windows\\Resources\\Themes):
    wallpaper (the first screen size, Fill), the style's desktop icons, its cursor set, the
    accent as ColorizationColor with AutoColorization off, dark system and apps."""
    w, h = sizes[0]
    folder = (root / style).resolve()
    lines = [f'; Theme "{style.capitalize()}": the icon series\' {style} style. Double-click to apply it.',
             "", "[Theme]", f"DisplayName={style.capitalize()}", "SetLogonBackground=0", ""]
    for clsid, values in DESKTOP_ICONS.items():
        present = {k: folder / f"{v}.ico" for k, v in values.items() if (folder / f"{v}.ico").exists()}
        if present:
            lines.append(f"[CLSID\\{clsid}\\DefaultIcon]")
            lines += [f"{k}={p},0" for k, p in present.items()]
            lines.append("")
    cursors = folder / "cursors" / cursor_form
    scheme = scheme_of(cursors)
    if scheme:
        lines.append("[Control Panel\\Cursors]")
        for role in CURSOR_ROLES:   # Pin and Person: Windows' own themes leave them out; harmless if ignored
            ext = ".ani" if role in ("AppStarting", "Wait") else ".cur"
            lines.append(f"{role}={cursors / (role.lower() + ext)}")
        lines += [f"DefaultValue={scheme}", ""]
    argb = "0XC4" + accent.lstrip("#").upper()
    lines += ["[Control Panel\\Desktop]", f"Wallpaper={folder / 'wallpapers' / f'{w}x{h}.png'}", "TileWallpaper=0",
              "WallpaperStyle=10", "Pattern=", "",
              "[VisualStyles]", "Path=%ResourceDir%\\Themes\\Aero\\Aero.msstyles", "ColorStyle=NormalColor",
              "Size=NormalSize", "AutoColorization=0", f"ColorizationColor={argb}", "SystemMode=Dark", "AppMode=Dark", "",
              "[boot]", "SCRNSAVE.EXE=", "", "[MasterThemeSelector]", "MTSM=RJSPBS", "",
              "[Sounds]", "SchemeName=@%SystemRoot%\\System32\\mmres.dll,-800", ""]
    return "\r\n".join(lines)


def themes(root: Path, styles: list, sizes: list, accent: str, cursor_form: str) -> None:
    for style in styles:
        if not (root / style / "wallpapers" / f"{sizes[0][0]}x{sizes[0][1]}.png").exists():
            print(f"{style}: no wallpaper yet (build first)")
            continue
        path = root / style / f"{style}.theme"
        path.write_bytes(theme_text(root, style, sizes, accent, cursor_form).encode("utf-16"))
        print(path)


# ── command line ───────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="icons folder (default: see icon-creator's paths.py)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("screens", help="detect the screens' sizes and save them in series.json")
    b = sub.add_parser("build", help="draw the wallpapers")
    b.add_argument("--style")
    b.add_argument("--size", help="WxH[,WxH] (default: the series' screen sizes)")
    bo = sub.add_parser("board", help="every style side by side")
    bo.add_argument("--style")
    de = sub.add_parser("desktop", help="a style's wallpaper with desktop icons and labels")
    de.add_argument("style")
    t = sub.add_parser("theme", help="write the .theme of each style")
    t.add_argument("--style")
    t.add_argument("--cursors", default=None, help="cursor form for the theme (default: wallpapers.cursor_form or modern)")
    a = ap.parse_args()

    root = paths.set_root(paths.resolve_root(a.root))
    series = load_series(root)
    if a.cmd == "screens":
        sizes = detect_screens()
        series.setdefault("wallpapers", {})["sizes"] = sizes
        save_series(root, series)
        print("screens:", ", ".join(f"{w}x{h}" for w, h in sizes), "(saved in series.json)")
        return
    sizes = sizes_of(series, getattr(a, "size", None))
    if a.cmd == "build":
        build(root, styles_of(series, a.style), sizes, palette_of(series), accent_of(series))
    elif a.cmd == "board":
        board(root, styles_of(series, a.style), sizes[0])
    elif a.cmd == "desktop":
        desktop(root, styles_of(series, a.style)[0], sizes[0])
    elif a.cmd == "theme":
        form = a.cursors or series.get("wallpapers", {}).get("cursor_form", "modern")
        themes(root, styles_of(series, a.style), sizes, accent_of(series), form)


if __name__ == "__main__":
    main()
