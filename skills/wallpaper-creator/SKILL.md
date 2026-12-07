---
name: wallpaper-creator
description: >-
  Creates desktop wallpapers matching the icon series' styles, one native image per screen, and a
  Windows .theme per style (wallpaper, cursors, desktop icons, accent); applies or restores them
  per screen and on the lock screen. Use when the user asks for a wallpaper (fond d'écran) or a theme.
---

# Windows wallpaper creator

A wallpaper sits behind the desktop icons and tints the windows (Mica samples it): it must leave
the icon column calm, put its focal point on the right, avoid banding, and be drawn at each
screen's exact size. This skill draws one motif per style of the icon series (`icon-creator`),
renders it natively for every screen, writes a `.theme` that bundles the style's wallpaper,
cursors (`cursor-creator`), desktop icons and accent, and applies or restores wallpapers per
screen and on the lock screen.

## What lives where

```
<icons root>/                             ← icons folder (icon-creator's root): run the commands from here
├── <style>/wallpapers/<W>x<H>.png        ← one image per screen size (e.g. 2560x1440)
├── <style>/<style>.theme                 ← double-click: wallpaper, cursors, desktop icons, accent, dark mode
├── _source/
│   ├── series.json                       ← "wallpapers": {"sizes": [[2560, 1440], [1920, 1080]],
│   │                                       "cursor_form": "modern"} (sizes from `screens`)
│   ├── wallpaper_assignments.json        ← written by apply: the wallpapers to restore
│   ├── lockscreen_backup.jpg             ← written by apply -LockScreen: the lock screen to restore
│   └── wallpapers/                       ← board.png, <style>-desktop.png (control sheets)
└── <skills folder>/wallpaper-creator/
    ├── scripts/   wallpapers.py (commands, rendering, themes), motifs.py (one motif per style),
    │              apply_wallpaper.ps1 (per screen, lock screen, restore)
    └── references/ wallpapers.md (Windows facts, design rules, theme format)
```

It imports `icon-creator/scripts/engine.py` (Edge, OKLCH colors, .ico reading) and
`cursor-creator/scripts/cursor_styles.py` (the accent): the three skills stay side by side in
the same skills folder. Each comes from its own repository:
`npx skills add devohmycode/windows-icon-creator` and `npx skills add devohmycode/windows-cursor-creator`.

## Commands

With `W=<skills folder>/wallpaper-creator/scripts`, from the icons root (or with `--root <folder>`):

| Goal | Command |
|---|---|
| Read the screens' sizes (saved in series.json) | `python $W/wallpapers.py screens` |
| Draw every style's wallpapers | `python $W/wallpapers.py build` (~25 s per image; 26 styles × 2 screens ≈ 20 min) |
| Some styles or sizes | `python $W/wallpapers.py build --style obsidian,retro --size 3440x1440` |
| Every style side by side | `python $W/wallpapers.py board` → `_source/wallpapers/board.png` |
| A style with desktop icons and labels | `python $W/wallpapers.py desktop obsidian` → `_source/wallpapers/obsidian-desktop.png` |
| Write the themes | `python $W/wallpapers.py theme` (`--cursors classic` for another cursor form) |
| Current wallpapers, fit mode, lock screen | `powershell -File $W/apply_wallpaper.ps1 status` |
| What applying would change | `powershell -File $W/apply_wallpaper.ps1 plan -Style obsidian -LockScreen` |
| Apply (on request only) | `powershell -File $W/apply_wallpaper.ps1 apply -Style obsidian [-LockScreen]` |
| Restore | `powershell -File $W/apply_wallpaper.ps1 restore` |

Use `powershell` (Windows PowerShell 5.1) for the apply script: the lock screen API (WinRT) is
missing from PowerShell 7.

## Workflow

1. Read `_source/series.json` (styles, wallpapers, cursors' accent); `references/wallpapers.md`
   before a new motif or a change of format.
2. Build, then look at the board and at the desktop sheet of each style touched: the icon
   column must stay readable (the build prints its lightness and warns above 0.62).
3. Apply only when the user asks and names the style; run `plan` first. A `.theme` is applied by
   opening it (it changes wallpaper, cursors, desktop icons, accent and mode at once): ask first,
   and say that Settings > Personalization > Themes brings the previous theme back.
4. Report what was built and what to look at.

## Rules that matter

- **Native sizes**: one image per screen size, drawn in fractions of the width and height; never
  a scaled image (`screens` reads them first).
- **No banding**: drawn twice as large, reduced in floating point, ±1 level of noise added before
  the 8-bit rounding, saved as PNG. Pixel-art motifs (`retro`) skip that: a 640 × 360 grid
  enlarged by 4 or 3, crisp.
- **Icon column**: the left fifth stays calm and mid-dark (white labels with a shadow sit there);
  focal point on the right third; a dark veil is added on the left for light motifs.
- **Colors**: each motif uses its style's own palette, the series' category colors and the
  cursors' main accent, so that wallpaper, cursors and theme accent agree.
- **Theme**: Windows 11's own layout (`MTSM=RJSPBS`, `AutoColorization=0` with an explicit
  `ColorizationColor`, `SystemMode`/`AppMode` Dark); one wallpaper for all screens (Fill: the
  second 16:9 screen scales the main image); for native images per screen use the apply script.

## Pitfalls

- PowerShell does not see an `IDesktopWallpaper`'s methods on the COM object: the script calls
  them through a small C# class (`[Wall]::…`).
- The lock screen API saves nothing by itself: the script copies the current image first.
- Print ASCII only: a build run in the background writes its log in the console's code page
  (often cp1252), and a character such as an arrow stops the build.
