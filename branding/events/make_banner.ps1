# Renders the "Shinobi Legacy Launch" event banner (EventMenu seasonal image).
# Output: branding/events/launch_banner.png (1178x790, the size EventMenu scales to).
# launch_content.py copies it to public/tmp/. Run: pwsh -File branding/events/make_banner.ps1
Add-Type -AssemblyName System.Drawing
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent (Split-Path -Parent $here)
$W = 1178; $H = 790
$bmp = New-Object System.Drawing.Bitmap $W, $H
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = 'AntiAlias'; $g.InterpolationMode = 'HighQualityBicubic'; $g.TextRenderingHint = 'AntiAliasGridFit'

# background: cover-crop branding/background.png
$bg = [System.Drawing.Image]::FromFile((Join-Path $root 'branding\background.png'))
$scale = [Math]::Max($W / $bg.Width, $H / $bg.Height)
$bw = [int]($bg.Width * $scale); $bh = [int]($bg.Height * $scale)
$g.DrawImage($bg, [int](($W - $bw) / 2), [int](($H - $bh) / 2), $bw, $bh)
$bg.Dispose()

# dusk tint + bottom fade so the text reads well
$tint = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(90, 40, 8, 60))
$g.FillRectangle($tint, 0, 0, $W, $H)
$rect = New-Object System.Drawing.Rectangle 0, 380, $W, 410
$fade = New-Object System.Drawing.Drawing2D.LinearGradientBrush $rect, ([System.Drawing.Color]::FromArgb(0, 10, 4, 20)), ([System.Drawing.Color]::FromArgb(220, 10, 4, 20)), 90
$g.FillRectangle($fade, $rect)

# eclipse: dark disc with a golden corona, top right
$corona = New-Object System.Drawing.Drawing2D.GraphicsPath
$corona.AddEllipse(860, 40, 250, 250)
$pg = New-Object System.Drawing.Drawing2D.PathGradientBrush $corona
$pg.CenterPoint = New-Object System.Drawing.PointF 985, 165
$pg.CenterColor =[System.Drawing.Color]::FromArgb(255, 255, 214, 120)
$pg.SurroundColors = @([System.Drawing.Color]::FromArgb(0, 255, 120, 40))
$g.FillPath($pg, $corona)
$disc = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 18, 8, 26))
$g.FillEllipse($disc, 905, 85, 160, 160)

# logo
$logo = [System.Drawing.Image]::FromFile((Join-Path $root 'branding\logo-wide.png'))
$lw = 640; $lh = [int]($logo.Height * $lw / $logo.Width)
$g.DrawImage($logo, [int](($W - $lw) / 2), 70, $lw, $lh)
$logo.Dispose()

function Draw-Centered($text, $font, $y, $fill) {
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = 'Center'
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddString($text, $font.FontFamily, [int]$font.Style, $font.Size, (New-Object System.Drawing.RectangleF 0, $y, $W, 200), $sf)
    $pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(255, 40, 12, 6)), 8
    $pen.LineJoin = 'Round'
    $g.DrawPath($pen, $path)
    $g.FillPath($fill, $path)
}
$gold = New-Object System.Drawing.Drawing2D.LinearGradientBrush (New-Object System.Drawing.Rectangle 0, 420, $W, 110), ([System.Drawing.Color]::FromArgb(255, 255, 236, 160)), ([System.Drawing.Color]::FromArgb(255, 228, 140, 40)), 90
$white = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 250, 244, 230))
Draw-Centered 'LAUNCH EVENT' (New-Object System.Drawing.Font 'Arial Black', 86, ([System.Drawing.FontStyle]::Bold)) 425 $gold
Draw-Centered 'Seal the Hollow Gate - defeat Eclipse Warlord Kagetsu' (New-Object System.Drawing.Font 'Arial', 34, ([System.Drawing.FontStyle]::Bold)) 560 $white
Draw-Centered '29 November 2026 - 28 January 2027' (New-Object System.Drawing.Font 'Arial', 28, ([System.Drawing.FontStyle]::Bold)) 625 $gold

$g.Dispose()
$out = Join-Path $here 'launch_banner.png'
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
Write-Output "wrote $out"
