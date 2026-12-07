# windows-wallpaper-creator

An agent skill ([SKILL.md](https://agentskills.io) format, installable with
[`npx skills add`](https://github.com/anthropics/skills)) that creates Windows wallpapers and
themes.

[`wallpaper-creator`](skills/wallpaper-creator/SKILL.md) draws one wallpaper per style at each
screen's native size, writes a `.theme` per style (wallpaper, cursors, desktop icons, accent),
and applies or restores wallpapers per screen and on the lock screen.

## Install

wallpaper-creator reuses [`icon-creator`](https://github.com/devohmycode/windows-icon-creator)
(rendering engine, styles) and [`cursor-creator`](https://github.com/devohmycode/windows-cursor-creator)
(cursor accent and sets): install all three. `npx skills add` puts them in the same skills
folder, where wallpaper-creator finds the other two.

```
npx skills add devohmycode/windows-icon-creator
npx skills add devohmycode/windows-cursor-creator
npx skills add devohmycode/windows-wallpaper-creator
```

## Requirements

Those of icon-creator: Windows 10 or 11, Python 3.10+ with Pillow, Microsoft Edge or Chrome,
PowerShell. Its `doctor.ps1` checks them.

## Related projects

| Repository | Skill |
|---|---|
| [`windows-icon-creator`](https://github.com/devohmycode/windows-icon-creator) | the icons, and the engine this skill needs |
| [`windows-cursor-creator`](https://github.com/devohmycode/windows-cursor-creator) | the cursor sets a `.theme` points to |

## Layout

```
skills/wallpaper-creator/   SKILL.md, scripts/, references/
tools/                      release checks (check_release.py, check_skills.py)
```

`python tools/check_skills.py --with <skills folder>` also checks the scripts of the other two
skills that this one names, when they are installed in that folder.

## License

MIT (see [LICENSE](LICENSE)).
