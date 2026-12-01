param(
  [switch]$NoBrowser,
  [switch]$Online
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
    $boss = & $php $artisan "events:weekly-boss" 2>&1
    if ($LASTEXITCODE -eq 0) { Write-Ok ("$boss" -replace '\e\[[0-9;]*m', '') } else { Write-Warn "Could not rotate the weekly boss." }
  } finally {
    Pop-Location
    $ErrorActionPreference = $old
  }
}

# Speed: PHP's built-in server boots Laravel for every request, one request at
# a time. Cached routes, events and Filament components cut that from ~300 ms
# to ~50 ms. Re-cached on every launch so route edits are picked up; after
# editing routes while the server runs: php artisan route:cache
function Optimize-Laravel {
  $php = Get-PhpExe
  $artisan = Join-Path $script:LaravelDir "artisan"
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    Push-Location -LiteralPath $script:LaravelDir
    $failed = @()
    foreach ($cmd in "route:cache", "event:cache", "filament:optimize") {
      & $php $artisan $cmd 2>&1 | Out-Null
      if ($LASTEXITCODE -ne 0) {
        $failed += $cmd
        if ($cmd -eq "route:cache") { & $php $artisan "route:clear" 2>&1 | Out-Null }
      }
    }
    if ($failed.Count) { Write-Warn ("Laravel cache step(s) failed: " + ($failed -join ", ")) } else { Write-Ok "Laravel routes/events cached" }
  } finally {
    Pop-Location
    $ErrorActionPreference = $old
  }
}

# Online mode: the HTTPS edge listens on every network interface so friends on
# the same LAN or Tailscale network can join; the admin panel stays local-only
# (enforced in proxy.js). The edge is restarted when the mode changes.
function Set-EdgeMode {
  $bind = if ($Online) { "0.0.0.0" } else { "127.0.0.1" }
  $modeFile = Join-Path $script:PidsDir "edge.mode"
  $current = if (Test-Path -LiteralPath $modeFile) { (Get-Content -LiteralPath $modeFile -Raw).Trim() } else { "127.0.0.1" }
  if ($current -ne $bind) {
    $pidValue = Read-PidFile -Name "edge"
    if ($pidValue -and (Test-ProcessAlive -ProcessId $pidValue)) {
      Stop-ProcessTree -ProcessId $pidValue
      Start-Sleep -Milliseconds 600
    }
  }
  $env:EDGE_BIND = $bind
  if (-not (Test-Path -LiteralPath $script:PidsDir)) { New-Item -ItemType Directory -Force -Path $script:PidsDir | Out-Null }
  Set-Content -LiteralPath $modeFile -Value $bind -Encoding ASCII
}

function Show-OnlineInfo {
  $rule = "Shinobi Legacy (HTTPS $($script:EdgePort))"
  $hasRule = $false
  try { $hasRule = [bool](Get-NetFirewallRule -DisplayName $rule -ErrorAction Stop) } catch { $hasRule = $false }
  if (-not $hasRule) {
    Write-Warn "Windows Firewall has no rule for port $($script:EdgePort) yet."
    Write-Host "  Windows will now ask for administrator permission to allow friends to connect." -ForegroundColor Yellow
    $cmd = "New-NetFirewallRule -DisplayName '$rule' -Direction Inbound -Protocol TCP -LocalPort $($script:EdgePort) -Action Allow -Profile Private,Domain | Out-Null"
    try {
      Start-Process powershell.exe -Verb RunAs -Wait -ArgumentList "-NoProfile -Command `"$cmd`"" | Out-Null
      Write-Ok "Firewall rule added (private networks only)"
    } catch {
      Write-Warn "Firewall rule not added. Friends will not be able to connect until it is allowed."
    }
  }
  $ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    Sort-Object { if ($_.IPAddress -like "100.*") { 0 } else { 1 } })
  Write-Host ""
  Write-Host "  ONLINE MODE - friends can join with 'Join Shinobi Legacy.bat' (tools\join)" -ForegroundColor Green
  foreach ($ip in $ips) {
    $kind = if ($ip.IPAddress -like "100.*") { "Tailscale" } else { $ip.InterfaceAlias }
    Write-Host ("    {0,-16} ({1})" -f $ip.IPAddress, $kind) -ForegroundColor Green
  }
  Write-Host "  Give your friend one of these addresses. Admin panel stays on this PC only." -ForegroundColor DarkGray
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
  Optimize-Laravel
  Start-LocalLaravel | Out-Null
  Start-LocalSocketServers
  Sync-GameEvents
  Set-EdgeMode
  Start-LocalEdge | Out-Null
  Remove-Item Env:\EDGE_BIND -ErrorAction SilentlyContinue
  if ($Online) { Show-OnlineInfo }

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
