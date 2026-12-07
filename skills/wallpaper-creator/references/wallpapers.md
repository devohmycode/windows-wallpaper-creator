# Wallpapers and themes: Windows facts and design rules

Windows documentation, design practice and checks on a Windows 11 Pro PC (build 26300).
**Here** marks what was read on that PC.

## Screens and formats

- `wallpapers.py screens` reads every screen's size and position (System.Windows.Forms.Screen)
  and saves them in series.json; a second screen may sit at negative coordinates.
- Fit modes: registry `HKCU\Control Panel\Desktop\WallpaperStyle` 0 center, 2 stretch, 6 fit,
  10 fill (22 span, community only), with `TileWallpaper`; `IDesktopWallpaper::SetPosition` uses
  other numbers (CENTER 0, TILE 1, STRETCH 2, FIT 3, FILL 4, SPAN 5): never mix them.
- Windows recompresses JPEG wallpapers (quality 85 by default, `JPEGImportQuality`):
  this skill writes PNG. Recent builds also accept WebP wallpapers (announced in Insider build
  26220): a current wallpaper may be one.
- A `.theme` accepts .bmp, .gif, .jpg, .png and .tif for its wallpaper.

## Rendering and banding

Edge draws the SVG twice as large (`--window-size`, device scale 1, sRGB); the image is reduced
2×2 in floating point (Pillow mode F), then ±1 level of noise (`Image.effect_noise`, sigma 0.5)
is added before the rounding: the 8-bit steps of a smooth gradient become a fine grain instead
of bands. Saving as PNG keeps it (a later JPEG would bring the bands back). Pixel-art motifs are
drawn on a 640 × 360 grid with `shape-rendering="crispEdges"`, enlarged by a whole factor (4 for
2560 × 1440, 3 for 1920 × 1080), without noise.

## Composition

- Desktop icons (48 px by default) and their white labels (with a dark shadow) fill the left of the
  main screen from the top: the left fifth stays calm, low in contrast, mid-dark.
  `build` prints the mean OKLab lightness of that zone and warns above 0.62; `desktop` draws the
  icons and labels on the wallpaper to look at it.
- The focal point sits on the right third or center-right; nothing busy near the taskbar.
- Mica (title bars) samples the wallpaper once and blurs and tints it: the wallpaper's overall
  color tints the windows, so it stays in the style's palette.

## Motifs (`motifs.py`)

One function per style, drawing in fractions of the width and height on a `Canvas` (gradients,
radial glows, blur and shadow filters, grain, a left veil):

| Style | Motif |
|---|---|
| obsidian | graphite gradient, soft glows in the style's luminous colors, grain |
| tinted / engraved / duotone | tone-on-tone of the accent: rings, embossed frames, waves |
| flat / brutalist / sticker | flat circles and blocks (black outlines and hard shadows; white-rimmed stickers) |
| glass / clear | blurred color blobs behind frosted (or clear) panes |
| outline / neon | contour lines; glowing curves on near-black |
| fluent / vivid / clay | folded gradient ribbons; two-hue blurred blobs; soft clay balls |
| retro | pixel art: teal sky in steps, sun, hills sinking towards the icon column, clouds |
| aqua / skeuo | gel gradient with pinstripes and bubbles; textured desk with paper sheets |
| papercut / enamel / chrome / holo | layered paper waves; gold line sunburst on enamel; chrome bands and balls; pastel iridescent foil lit on the right, the icon column in a deep violet shade (the bare foil went over 0.62) |
| halftone / lowpoly / patch | dot screen on dark paper; low-poly mesh; twill with a stitched badge |
| captiva | round square tiles with a darker lip and a soft shadow, on a slate gradient, the largest in the accent |
| squircle | vivid superellipse slabs (light top band, darker lip, soft shadow) on a loose grid at the right of a charcoal ground, the largest in the accent |

A new style needs a motif: add a function and its entry in `MOTIFS`, build it, look at the board
and its desktop sheet.

## Applying

- `IDesktopWallpaper` (COM, Windows 8 and later): `GetMonitorDevicePathAt`/`Count`,
  `GetMonitorRECT`, `GetWallpaper`, `SetWallpaper(monitor, path)`, `SetPosition`. Each screen gets
  the image of its size (else the nearest ratio). PowerShell cannot call the interface on the COM
  object directly: `apply_wallpaper.ps1` goes through a C# helper (`[Wall]::Set(...)`).
- Lock screen: `Windows.System.UserProfile.LockScreen` (WinRT) — `OriginalImageFile` (read here:
  `C:\Windows\Web\Screen\img100.jpg`), `GetImageStream` (saved to `_source/lockscreen_backup.jpg`
  before a change), `SetImageFileAsync`. Only Windows PowerShell 5.1 loads WinRT types. Run it only
  on the user's request (it changes the system).
- The record (`_source/wallpaper_assignments.json`) keeps each screen's wallpaper and the fit
  mode; `restore` puts them back.

## Themes (`<style>/<style>.theme`)

The layout of the themes Windows 11 ships (**here**, `C:\Windows\Resources\Themes\*.theme`):
`[Theme]` DisplayName; `[CLSID\{…}\DefaultIcon]` sections for This PC, the user's folder, Network
and the Recycle Bin (`Full=`, `Empty=`) pointing to the series' icons; `[Control Panel\Cursors]`
with the 17 roles of the style's cursor set (Pin and Person added, which Windows' own themes leave
out) and `DefaultValue` = the set's name; `[Control Panel\Desktop]` Wallpaper (the main screen's
image), `WallpaperStyle=10`; `[VisualStyles]` Aero.msstyles, `AutoColorization=0`,
`ColorizationColor=0XC4RRGGBB` from the cursors' main accent, `SystemMode=Dark`, `AppMode=Dark`;
`[MasterThemeSelector] MTSM=RJSPBS`. Written in UTF-16 with a BOM. Opening the file applies
everything; the previous theme stays in Settings > Personalization > Themes. A `.theme` cannot
give each screen its own image: use the apply script for that.
