param(
  [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

. "$PSScriptRoot\windows-common.ps1"

function Show-Banner {
  Write-Host ""
  Write-Host "  SHINOBI LEGACY · local server" -ForegroundColor Yellow
  Write-Host "  -----------------------------" -ForegroundColor DarkYellow
}

function Assert-Ready {
  $php = Get-PhpExe
  if (-not $php) { throw "PHP not found. Run setup.bat first." }
  $node = Get-NodeExe
  if (-not $node) { throw "Node.js not found. Run setup.bat first." }
  $db = Get-MariaDbTools
  if (-not $db) { throw "MariaDB not found. Run setup.bat first." }
  if (-not (Test-Path -LiteralPath (Join-Path $script:LaravelDir ".env"))) {
    throw "Missing ns-server\Database\Laragon\ninjasage\.env. Run setup.bat first."
  }
  if (-not (Test-Path -LiteralPath (Join-Path $script:RuntimeDir "mysql\mysql"))) {
    throw "The database is not initialized. Run setup.bat first."
  }
  if (-not (Test-Path -LiteralPath (Join-Path $script:PublicDir "game_data"))) {
    throw "Game data is missing (public\game_data). Download the project again."
  }
}

# Laravel's scheduler (game-events:sync-active every minute) does not run in
# this local setup, so apply the events' starts_at / ends_at once per launch.
function Sync-GameEvents {
  $php = Get-PhpExe
  $artisan = Join-Path $script:LaravelDir "artisan"
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    Push-Location -LiteralPath $script:LaravelDir
    $out = & $php $artisan "game-events:sync-active" 2>&1
    if ($LASTEXITCODE -eq 0) {
      $lines = @($out | Where-Object { "$_" -match '^(Activate|Deactivate)' })
      Write-Ok ("Event schedule applied" + $(if ($lines.Count) { " ($($lines.Count) change(s))" } else { "" }))
    } else {
      Write-Warn "Could not apply the event schedule (game-events:sync-active)."
    }
  } finally {
    Pop-Location
    $ErrorActionPreference = $old
  }
}

function Open-GameBrowser {
  $browser = Get-ChromeExe
  if (-not $browser) {
    Write-Warn "Chrome or Edge not found. Open https://$script:GameHost/play manually."
    return
  }
  $profile = Join-Path $script:RuntimeDir "chrome-profile"
  if (-not (Test-Path -LiteralPath $profile)) { New-Item -ItemType Directory -Force -Path $profile | Out-Null }
  $stamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
  $url = "https://$script:GameHost/play?l=$stamp"
  $rules = "MAP $script:GameHost 127.0.0.1:$script:EdgePort,MAP ninjasage.id 127.0.0.1:$script:EdgePort,MAP ns-assets.ninjasage.id 127.0.0.1:$script:EdgePort,MAP www.ninjasage.id 127.0.0.1:$script:EdgePort"
  $argLine = @(
    "--user-data-dir=`"$profile`"",
    "--ignore-certificate-errors",
    "--host-resolver-rules=`"$rules`"",
    "--autoplay-policy=no-user-gesture-required",
    "--ignore-gpu-blocklist",
    "--test-type",
    "--no-first-run",
    "--no-default-browser-check",
    "--window-size=1440,900",
    "--app=`"$url`""
  ) -join " "
  try {
    Start-Process -FilePath $browser -ArgumentList $argLine -WorkingDirectory $script:Root | Out-Null
    Write-Ok "Opening Shinobi Legacy in the browser..."
  } catch {
    Write-Warn "Could not open the browser: $($_.Exception.Message)"
    Write-Host "  Open manually: $url" -ForegroundColor Yellow
  }
}

Ensure-Directories
try {
  Show-Banner
  Assert-Ready

  Deploy-GameFiles
  Start-LocalMariaDb | Out-Null
  Start-LocalLaravel | Out-Null
  Sync-GameEvents
  Start-LocalEdge | Out-Null

  Write-Host ""
  Write-Host "  Ready: https://$script:GameHost/play" -ForegroundColor Green
  Write-Host "  Admin panel:       https://$script:GameHost/admin  (admin@admin.test / admin)" -ForegroundColor DarkGray
  Write-Host "  Stop services:     stop.bat" -ForegroundColor DarkGray
  Write-Host ""

  if (-not $NoBrowser) { Open-GameBrowser }
  Write-Host "  You can close this window; the services keep running in the background." -ForegroundColor DarkGray
  Write-Host ""
} catch {
  Write-Host ""
  Write-Err $_.Exception.Message
  Write-Host ""
  Write-Host "  Logs: runtime\logs\" -ForegroundColor Yellow
  exit 1
}
