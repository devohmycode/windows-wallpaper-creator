<#
.SYNOPSIS
    Shows the wallpaper of each screen, applies a style's wallpapers (one native image per
    screen), optionally the lock screen, or restores what was there before.

.DESCRIPTION
    status   Each screen (device path, size), its wallpaper, the fit mode; the lock screen image.
             Changes nothing.
    plan     Which image each screen would get. Changes nothing.
    apply    The first time (or after a restore), records each screen's wallpaper and the fit mode
             in _source\wallpaper_assignments.json; then gives each screen the image of
             <style>\wallpapers\ that has its size (else the nearest one), in Fill mode, through
             IDesktopWallpaper. -LockScreen also sets the lock screen (WinRT LockScreen API, after
             saving the current image in _source\lockscreen_backup.jpg).
    restore  Puts back the recorded wallpapers, fit mode and lock screen.
    Per user, no administrator rights. Run with Windows PowerShell 5.1 (powershell.exe): the
    lock screen API (WinRT) is not available in PowerShell 7.

.EXAMPLE
    powershell -File apply_wallpaper.ps1 plan -Style obsidian
    powershell -File apply_wallpaper.ps1 apply -Style obsidian -LockScreen
    powershell -File apply_wallpaper.ps1 restore
#>
param(
    [Parameter(Position = 0)] [ValidateSet('status', 'plan', 'apply', 'restore')] [string]$Action = 'status',
    [string]$Style,
    [switch]$LockScreen,
    [string]$Root    # the icons folder; without it, see Resolve-IconsRoot
)
$ErrorActionPreference = 'Stop'

function Resolve-IconsRoot {
    # the icons folder (it holds _source/series.json): -Root, ICON_CREATOR_ROOT, the current folder,
    # <current folder>/Icons, <Pictures>/Icons
    foreach ($given in @(@{ value = $Root; from = '-Root' }, @{ value = $env:ICON_CREATOR_ROOT; from = 'ICON_CREATOR_ROOT' })) {
        if (-not $given.value) { continue }
        $p = [Environment]::ExpandEnvironmentVariables($given.value)
        if (-not (Test-Path -LiteralPath $p -PathType Container)) { throw "Icons folder not found: $p (given by $($given.from))." }
        return (Resolve-Path -LiteralPath $p).ProviderPath
    }
    $here = $PWD.ProviderPath
    foreach ($c in @($here, (Join-Path $here 'Icons'))) {
        if (Test-Path -LiteralPath (Join-Path $c '_source/series.json') -PathType Leaf) { return (Resolve-Path -LiteralPath $c).ProviderPath }
    }
    $pictures = [Environment]::GetFolderPath('MyPictures')
    if (-not $pictures) { $pictures = Join-Path $env:USERPROFILE 'Pictures' }
    $global = Join-Path $pictures 'Icons'
    if (Test-Path -LiteralPath $global -PathType Container) { return (Resolve-Path -LiteralPath $global).ProviderPath }
    throw "Icons folder not found: give -Root <folder>, set `$env:ICON_CREATOR_ROOT, or run the script from the icons folder (the one holding _source/series.json)."
}
$Root = Resolve-IconsRoot
$Record = Join-Path $Root '_source\wallpaper_assignments.json'
$LockBackup = Join-Path $Root '_source\lockscreen_backup.jpg'

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
[StructLayout(LayoutKind.Sequential)] public struct WRect { public int Left, Top, Right, Bottom; }
[ComImport, Guid("B92B56A9-8B55-4E14-9A89-0199BBB6F93B"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IDesktopWallpaper {
    void SetWallpaper([MarshalAs(UnmanagedType.LPWStr)] string monitorID, [MarshalAs(UnmanagedType.LPWStr)] string wallpaper);
    [return: MarshalAs(UnmanagedType.LPWStr)] string GetWallpaper([MarshalAs(UnmanagedType.LPWStr)] string monitorID);
    [return: MarshalAs(UnmanagedType.LPWStr)] string GetMonitorDevicePathAt(uint monitorIndex);
    uint GetMonitorDevicePathCount();
    WRect GetMonitorRECT([MarshalAs(UnmanagedType.LPWStr)] string monitorID);
    void SetBackgroundColor(uint color);
    uint GetBackgroundColor();
    void SetPosition(int position);   // DESKTOP_WALLPAPER_POSITION: Center 0, Tile 1, Stretch 2, Fit 3, Fill 4, Span 5
    int GetPosition();
    void SetSlideshow(IntPtr items);
    IntPtr GetSlideshow();
    void SetSlideshowOptions(int options, uint slideshowTick);
    void GetSlideshowOptions(out int options, out uint slideshowTick);
    void AdvanceSlideshow([MarshalAs(UnmanagedType.LPWStr)] string monitorID, int direction);
    int GetStatus();
    void Enable([MarshalAs(UnmanagedType.Bool)] bool enable);
}
[ComImport, Guid("C2CF3110-460E-4fc1-B9D0-8A1C0C9CC4BD")] public class DesktopWallpaperClass { }
// PowerShell does not see the interface's methods on the COM object: calls go through here.
public static class Wall {
    static IDesktopWallpaper W() { return (IDesktopWallpaper)new DesktopWallpaperClass(); }
    public static uint Count() { return W().GetMonitorDevicePathCount(); }
    public static string PathAt(uint i) { return W().GetMonitorDevicePathAt(i); }
    public static int[] Rect(string id) { WRect r = W().GetMonitorRECT(id); return new int[] { r.Left, r.Top, r.Right, r.Bottom }; }
    public static string Get(string id) { return W().GetWallpaper(id); }
    public static void Set(string id, string path) { W().SetWallpaper(id, path); }
    public static int Position() { return W().GetPosition(); }
    public static void SetPosition(int p) { W().SetPosition(p); }
}
'@

$Positions = @{ 0 = 'Center'; 1 = 'Tile'; 2 = 'Stretch'; 3 = 'Fit'; 4 = 'Fill'; 5 = 'Span' }

function Get-Screens {
    $count = [Wall]::Count()
    for ($i = 0; $i -lt $count; $i++) {
        $id = [Wall]::PathAt($i)
        try { $r = [Wall]::Rect($id) } catch { continue }   # a path of a screen that is off
        $wallpaper = try { [Wall]::Get($id) } catch { '' }
        [pscustomobject]@{ id = $id; width = $r[2] - $r[0]; height = $r[3] - $r[1]; left = $r[0]; top = $r[1]; wallpaper = $wallpaper }
    }
}

function Get-PrimaryScreen($screens) {
    # the primary screen has its top-left corner at 0,0; else the largest
    $p = $screens | Where-Object { $_.left -eq 0 -and $_.top -eq 0 } | Select-Object -First 1
    if ($p) { $p } else { $screens | Sort-Object { $_.width * $_.height } -Descending | Select-Object -First 1 }
}

function Get-ImageFor($screen) {
    $dir = Join-Path $Root "$Style\wallpapers"
    if (-not (Test-Path $dir)) { throw "No wallpapers for '$Style' (run wallpapers.py build first)." }
    $exact = Join-Path $dir ("{0}x{1}.png" -f $screen.width, $screen.height)
    if (Test-Path $exact) { return $exact }
    $ratio = $screen.width / $screen.height
    Get-ChildItem $dir -Filter '*x*.png' | Sort-Object {
        $w, $h = $_.BaseName.Split('x') | ForEach-Object { [double]$_ }
        [math]::Abs($w / $h - $ratio) * 10 + [math]::Abs($w - $screen.width) / 10000
    } | Select-Object -First 1 -ExpandProperty FullName
}

# ── lock screen (WinRT, Windows PowerShell 5.1) ─────────────────────────────
function Initialize-WinRT {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
    $null = [Windows.System.UserProfile.LockScreen, Windows.System.UserProfile, ContentType = WindowsRuntime]
    $script:AsTaskOp = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
    $script:AsTaskAction = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1
}
function Wait-Op($op, [Type]$type) { $t = $script:AsTaskOp.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
function Wait-Action($op) { $t = $script:AsTaskAction.Invoke($null, @($op)); $t.Wait(-1) | Out-Null }

function Save-LockScreen {
    $stream = [Windows.System.UserProfile.LockScreen]::GetImageStream()
    $in = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
    $out = [System.IO.File]::Create($LockBackup)
    try { $in.CopyTo($out) } finally { $out.Dispose(); $in.Dispose() }
}

function Set-LockScreen([string]$path) {
    $file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    Wait-Action ([Windows.System.UserProfile.LockScreen]::SetImageFileAsync($file))
}

function Save-Record($rec) {
    [IO.File]::WriteAllText($Record, ($rec | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
}

switch ($Action) {
    'status' {
        foreach ($s in Get-Screens) { '{0}x{1} at {2},{3}: {4}' -f $s.width, $s.height, $s.left, $s.top, $s.wallpaper }
        'Fit mode: ' + $Positions[[Wall]::Position()]
        try {
            Initialize-WinRT
            'Lock screen: ' + [Windows.System.UserProfile.LockScreen]::OriginalImageFile
        } catch { 'Lock screen: unknown (WinRT needs Windows PowerShell 5.1)' }
        if (Test-Path $Record) {
            $rec = Get-Content $Record -Raw -Encoding UTF8 | ConvertFrom-Json
            if (-not $rec.restored) { "Applied by this skill ($($rec.applied[-1].style)); 'restore' brings the previous wallpapers back." }
        }
    }
    'plan' {
        if (-not $Style) { throw 'Give the style: -Style obsidian' }
        foreach ($s in Get-Screens) { '{0}x{1}: {2} -> {3}' -f $s.width, $s.height, $s.wallpaper, (Get-ImageFor $s) }
        if ($LockScreen) { 'Lock screen -> ' + (Get-ImageFor (Get-PrimaryScreen @(Get-Screens))) }
    }
    'apply' {
        if (-not $Style) { throw 'Give the style: -Style obsidian' }
        $screens = @(Get-Screens)
        $plan = foreach ($s in $screens) { @{ screen = $s; image = (Get-ImageFor $s) } }
        $rec = $null
        if (Test-Path $Record) { $rec = Get-Content $Record -Raw -Encoding UTF8 | ConvertFrom-Json }
        if (-not $rec -or $rec.restored) {
            $rec = [pscustomobject]@{
                saved = [pscustomobject]@{ position = [Wall]::Position(); screens = @($screens | ForEach-Object { [pscustomobject]@{ id = $_.id; wallpaper = $_.wallpaper } }); lockscreen = $false }
                savedAt = (Get-Date).ToString('s'); applied = @(); restored = $null }
        }
        if ($LockScreen) {
            Initialize-WinRT
            if (-not $rec.saved.lockscreen) { Save-LockScreen; $rec.saved.lockscreen = $true }
        }
        Save-Record $rec      # recorded before any change
        [Wall]::SetPosition(4)  # Fill
        foreach ($p in $plan) { [Wall]::Set($p.screen.id, $p.image) }
        $lockImage = Get-ImageFor (Get-PrimaryScreen $screens)
        if ($LockScreen) { Set-LockScreen $lockImage }
        $rec.applied = @($rec.applied) + [pscustomobject]@{ style = $Style; lockscreen = [bool]$LockScreen; at = (Get-Date).ToString('s') }
        Save-Record $rec
        foreach ($p in $plan) { '{0}x{1} <- {2}' -f $p.screen.width, $p.screen.height, $p.image }
        if ($LockScreen) { 'Lock screen <- ' + $lockImage }
    }
    'restore' {
        if (-not (Test-Path $Record)) { 'Nothing to restore: no wallpaper was applied by this skill.'; return }
        $rec = Get-Content $Record -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($rec.restored) { "Already restored on $($rec.restored)."; return }
        [Wall]::SetPosition([int]$rec.saved.position)
        foreach ($s in $rec.saved.screens) {
            if ($s.wallpaper) { try { [Wall]::Set($s.id, $s.wallpaper) } catch { "Screen $($s.id) not found: skipped" } }
        }
        if ($rec.saved.lockscreen -and (Test-Path $LockBackup)) { Initialize-WinRT; Set-LockScreen $LockBackup; 'Lock screen restored.' }
        $rec.restored = (Get-Date).ToString('s')
        Save-Record $rec
        'Restored the previous wallpapers.'
    }
}
