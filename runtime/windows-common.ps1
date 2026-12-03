# Shared helpers for the Windows launcher / installer.
# Windows PowerShell 5.1 compatible (no ternary, no ??, no -SkipCertificateCheck).

$script:RuntimeDir = $PSScriptRoot
$script:Root = Split-Path -Parent $PSScriptRoot
$script:LaravelDir = Join-Path $script:Root "ns-server\Database\Laragon\ninjasage"
$script:PublicDir = Join-Path $script:LaravelDir "public"
$script:ClientDir = Join-Path $script:Root "ns-server\Custom Client\NS Custom Client V1"
$script:LogsDir = Join-Path $script:RuntimeDir "logs"
$script:PidsDir = Join-Path $script:RuntimeDir "pids"
$script:BinDir = Join-Path $script:RuntimeDir "bin"
$script:DownloadDir = Join-Path $script:RuntimeDir "downloads"

$script:MariaDbPort = 3307
$script:LaravelPort = 8000
$script:EdgePort = 8443
$script:GameHost = "shinobi.legacy"

$script:AssetDirs = @(
  "items", "pets", "materials", "npcs", "enemy", "swfpanels",
  "mission", "essentials", "consumables", "sounds"
)

function Write-Head {
  param([string]$Text)
  Write-Host ""
  Write-Host "  $Text" -ForegroundColor Yellow
  Write-Host ("  " + ("-" * $Text.Length)) -ForegroundColor DarkYellow
}

function Write-Step { param([string]$Text) Write-Host "  -> $Text" -ForegroundColor Cyan }
function Write-Ok   { param([string]$Text) Write-Host "  OK  $Text" -ForegroundColor Green }
function Write-Warn { param([string]$Text) Write-Host "  !!  $Text" -ForegroundColor Yellow }
function Write-Err  { param([string]$Text) Write-Host "  XX  $Text" -ForegroundColor Red }

function Ensure-Directories {
  foreach ($d in @($script:LogsDir, $script:PidsDir, $script:DownloadDir, $script:BinDir, (Join-Path $script:RuntimeDir "chrome-profile"))) {
    if (-not (Test-Path -LiteralPath $d)) {
      New-Item -ItemType Directory -Force -Path $d | Out-Null
    }
  }
}

# Runs a native tool while ignoring its stderr.  Windows PowerShell 5.1 turns
# native stderr into error records, and with $ErrorActionPreference = "Stop"
# that aborts the script.  MariaDB's client prints a harmless passwordless
# login warning on shutdown, so we must not let it kill stop.bat.
function Invoke-NativeQuiet {
  param([string]$FilePath, [string[]]$Arguments)
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    & $FilePath @Arguments 2>&1 | Out-Null
    return $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $old
  }
}

function Test-Port {
  param([int]$Port, [string]$HostName = "127.0.0.1", [int]$TimeoutMs = 350)
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $iar = $client.BeginConnect($HostName, $Port, $null, $null)
    if (-not $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) { return $false }
    $client.EndConnect($iar)
    return $true
  } catch {
    return $false
  } finally {
    $client.Close()
  }
}

function Wait-Port {
  param([int]$Port, [int]$Seconds = 25, [System.Diagnostics.Process]$Process = $null)
  $deadline = (Get-Date).AddSeconds($Seconds)
  while ((Get-Date) -lt $deadline) {
    if (Test-Port -Port $Port) { return $true }
    if ($null -ne $Process -and $Process.HasExited) { return $false }
    Start-Sleep -Milliseconds 250
  }
  return (Test-Port -Port $Port)
}

function Wait-Http {
  param([string]$Url, [int]$Seconds = 15)
  $oldCallback = [System.Net.ServicePointManager]::ServerCertificateValidationCallback
  try {
    [System.Net.ServicePointManager]::ServerCertificateValidationCallback = { $true }
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
      try {
        $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        if ($r.StatusCode -lt 500) { return $true }
      } catch {
        if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -lt 500) { return $true }
      }
      Start-Sleep -Milliseconds 300
    }
    return $false
  } finally {
    [System.Net.ServicePointManager]::ServerCertificateValidationCallback = $oldCallback
  }
}

# Uses the bundled Windows curl.exe instead of a PowerShell certificate
# callback.  A scriptblock callback can run on a thread without a runspace in
# Windows PowerShell 5.1 and fail even when the HTTPS edge is healthy.
function Test-EdgeHttps {
  param([int]$Port = $script:EdgePort, [int]$TimeoutSeconds = 5)
  $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
  if (-not $curl) { return $true }  # no curl: the open port is our best signal
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $code = & $curl.Source --silent --show-error --insecure --output NUL --write-out "%{http_code}" --max-time $TimeoutSeconds "https://127.0.0.1:$Port/amf" 2>$null
    $exit = $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $old
  }
  if ($exit -ne 0) { return $false }
  return ("$code" -match '^[1-5][0-9][0-9]$')
}

function Find-FirstPath {
  param([string[]]$Paths)
  foreach ($p in $Paths) {
    if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) { return $p }
  }
  return $null
}

function Get-PhpExe {
  $candidates = @(
    (Join-Path $script:BinDir "php\php.exe"),
    (Join-Path $script:Root "runtime\bin\php\php.exe")
  )
  $cmd = Get-Command php.exe -ErrorAction SilentlyContinue
  if ($cmd) { $candidates += $cmd.Source }
  $laragon = "C:\laragon\bin\php"
  if (Test-Path -LiteralPath $laragon) {
    Get-ChildItem -LiteralPath $laragon -Directory -ErrorAction SilentlyContinue |
      Sort-Object Name -Descending |
      ForEach-Object { $candidates += (Join-Path $_.FullName "php.exe") }
  }
  $candidates += @(
    "C:\xampp\php\php.exe",
    "C:\php\php.exe"
  )
  return (Find-FirstPath -Paths $candidates)
}

function Get-NodeExe {
  $candidates = @(
    (Join-Path $script:BinDir "node.exe"),
    (Join-Path $script:Root "runtime\bin\node.exe")
  )
  $cmd = Get-Command node.exe -ErrorAction SilentlyContinue
  if ($cmd) { $candidates += $cmd.Source }
  $candidates += @(
    (Join-Path $env:ProgramFiles "nodejs\node.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "nodejs\node.exe")
  )
  return (Find-FirstPath -Paths $candidates)
}

function Get-MariaDbTools {
  $serverCandidates = @(
    (Join-Path $script:BinDir "mariadb\bin\mariadbd.exe"),
    (Join-Path $script:Root "runtime\bin\mariadb\bin\mariadbd.exe")
  )
  $cmd = Get-Command mariadbd.exe -ErrorAction SilentlyContinue
  if ($cmd) { $serverCandidates += $cmd.Source }
  $cmd = Get-Command mysqld.exe -ErrorAction SilentlyContinue
  if ($cmd) { $serverCandidates += $cmd.Source }
  foreach ($base in @("C:\laragon\bin\mariadb", "C:\laragon\bin\mysql")) {
    if (Test-Path -LiteralPath $base) {
      Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending |
        ForEach-Object {
          $serverCandidates += (Join-Path $_.FullName "bin\mariadbd.exe")
          $serverCandidates += (Join-Path $_.FullName "bin\mysqld.exe")
        }
    }
  }
  $serverCandidates += @(
    "C:\xampp\mysql\bin\mysqld.exe",
    "C:\Program Files\MariaDB 11.4\bin\mariadbd.exe",
    "C:\Program Files\MariaDB 11.8\bin\mariadbd.exe",
    "C:\Program Files\MariaDB 12.0\bin\mariadbd.exe"
  )
  $server = Find-FirstPath -Paths $serverCandidates
  if (-not $server) { return $null }

  $bin = Split-Path -Parent $server
  $admin = Find-FirstPath -Paths @(
    (Join-Path $bin "mariadb-admin.exe"),
    (Join-Path $bin "mysqladmin.exe")
  )
  $client = Find-FirstPath -Paths @(
    (Join-Path $bin "mariadb.exe"),
    (Join-Path $bin "mysql.exe")
  )
  $install = Find-FirstPath -Paths @(
    (Join-Path $bin "mariadb-install-db.exe"),
    (Join-Path $bin "mysql_install_db.exe")
  )
  return [pscustomobject]@{
    Server  = $server
    Admin   = $admin
    Client  = $client
    Install = $install
    BinDir  = $bin
  }
}

function Get-ChromeExe {
  $candidates = @(
    (Join-Path $env:ProgramFiles "Google\Chrome\Application\chrome.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Google\Chrome\Application\chrome.exe"),
    (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe"),
    (Join-Path $env:ProgramFiles "Microsoft\Edge\Application\msedge.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Microsoft\Edge\Application\msedge.exe")
  )
  return (Find-FirstPath -Paths $candidates)
}

function Ensure-Junction {
  param([string]$Link, [string]$Target)
  if (Test-Path -LiteralPath $Link -PathType Container) {
    $item = Get-Item -LiteralPath $Link -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { return $true }
    return $true  # already a real directory (copied fallback)
  }
  if (Test-Path -LiteralPath $Link) {
    Remove-Item -LiteralPath $Link -Force -Recurse -ErrorAction SilentlyContinue
  }
  $parent = Split-Path -Parent $Link
  if (-not (Test-Path -LiteralPath $parent)) {
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
  }
  & cmd.exe /c "mklink /J `"$Link`" `"$Target`"" 2>&1 | Out-Null
  if ($LASTEXITCODE -eq 0) { return $true }

  Write-Warn "Could not create a link at $Link; copying the folder instead (uses more disk space)."
  try {
    Copy-Item -LiteralPath $Target -Destination $Link -Recurse -Force -ErrorAction Stop
    return $true
  } catch {
    Write-Warn "Could not copy $Target -> $Link : $($_.Exception.Message)"
    return $false
  }
}

function Copy-IfChanged {
  param([string]$Source, [string]$Destination)
  if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) { return }
  $copy = $true
  if (Test-Path -LiteralPath $Destination -PathType Leaf) {
    $a = Get-Item -LiteralPath $Source
    $b = Get-Item -LiteralPath $Destination
    if ($a.Length -eq $b.Length) { $copy = $false }
  }
  if ($copy) {
    $parent = Split-Path -Parent $Destination
    if (-not (Test-Path -LiteralPath $parent)) {
      New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
  }
}

function Copy-TreeIfMissing {
  param([string]$Source, [string]$Destination, [string]$Probe)
  if (-not (Test-Path -LiteralPath $Source -PathType Container)) { return }
  if ($Probe -and (Test-Path -LiteralPath $Probe -PathType Leaf)) { return }
  if (-not (Test-Path -LiteralPath $Destination)) {
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
  }
  Copy-Item -Path (Join-Path $Source "*") -Destination $Destination -Recurse -Force
}

function Deploy-GameFiles {
  $patched = Join-Path $script:RuntimeDir "ShinobiLegacy.swf"
  $client = Join-Path $script:PublicDir "client\ShinobiLegacy.swf"
  if (-not (Test-Path -LiteralPath $patched)) {
    throw "Missing runtime\ShinobiLegacy.swf (patched client)."
  }
  Copy-IfChanged -Source $patched -Destination $client

  Copy-IfChanged -Source (Join-Path $script:Root "arcade\play.html") -Destination (Join-Path $script:PublicDir "play.html")
  Copy-IfChanged -Source (Join-Path $script:Root "arcade\bg.png") -Destination (Join-Path $script:PublicDir "arcade\bg.png")
  Copy-IfChanged -Source (Join-Path $script:Root "arcade\bg_village.jpg") -Destination (Join-Path $script:PublicDir "arcade\bg_village.jpg")
  Copy-IfChanged -Source (Join-Path $script:Root "arcade\logo.png") -Destination (Join-Path $script:PublicDir "arcade\logo.png")

  $fontsSrc = Join-Path $script:RuntimeDir "assets\fonts"
  $fontsDst = Join-Path $script:PublicDir "fonts"
  if (Test-Path -LiteralPath $fontsSrc) {
    if (-not (Test-Path -LiteralPath $fontsDst)) { New-Item -ItemType Directory -Force -Path $fontsDst | Out-Null }
    Get-ChildItem -LiteralPath $fontsSrc -File | ForEach-Object {
      Copy-IfChanged -Source $_.FullName -Destination (Join-Path $fontsDst $_.Name)
    }
  }

  $tmpSrc = Join-Path $script:RuntimeDir "assets\tmp"
  if (Test-Path -LiteralPath $tmpSrc) {
    $tmpDst = Join-Path $script:PublicDir "tmp"
    if (-not (Test-Path -LiteralPath $tmpDst)) { New-Item -ItemType Directory -Force -Path $tmpDst | Out-Null }
    Get-ChildItem -LiteralPath $tmpSrc -File | ForEach-Object {
      Copy-IfChanged -Source $_.FullName -Destination (Join-Path $tmpDst $_.Name)
    }
  }

  Copy-TreeIfMissing `
    -Source (Join-Path $script:Root "tools\ruffle-web") `
    -Destination (Join-Path $script:PublicDir "tools\ruffle-web") `
    -Probe (Join-Path $script:PublicDir "tools\ruffle-web\ruffle.js")

  if (Test-Path -LiteralPath $script:ClientDir -PathType Container) {
    foreach ($name in $script:AssetDirs) {
      $src = Join-Path $script:ClientDir $name
      $dst = Join-Path $script:PublicDir $name
      if (Test-Path -LiteralPath $src -PathType Container) {
        if (-not (Test-Path -LiteralPath $dst)) {
          [void](Ensure-Junction -Link $dst -Target $src)
        }
      }
    }
  }

  # Compatibility with artisan commands that still read storage/app/private/game_data.
  $storageGameData = Join-Path $script:LaravelDir "storage\app\private\game_data"
  $publicGameData = Join-Path $script:PublicDir "game_data"
  if ((Test-Path -LiteralPath $publicGameData -PathType Container) -and (-not (Test-Path -LiteralPath $storageGameData))) {
    [void](Ensure-Junction -Link $storageGameData -Target $publicGameData)
  }
}

function Set-EnvValue {
  param([string]$Path, [string]$Key, [string]$Value)
  if (-not (Test-Path -LiteralPath $Path)) { return }
  $escaped = [regex]::Escape($Key)
  $lines = @(Get-Content -LiteralPath $Path)
  $found = $false
  $out = New-Object System.Collections.Generic.List[string]
  foreach ($line in $lines) {
    if ($line -match "^\s*$escaped\s*=") {
      $out.Add("$Key=$Value")
      $found = $true
    } else {
      $out.Add($line)
    }
  }
  if (-not $found) { $out.Add("$Key=$Value") }
  $utf8 = New-Object System.Text.UTF8Encoding($false)
  [System.IO.File]::WriteAllLines($Path, $out, $utf8)
}

function Format-EnvPath {
  param([string]$Path)
  $p = $Path.Replace("\", "/")
  return '"' + $p + '"'
}

function Write-PidFile {
  param([string]$Name, [int]$ProcessId)
  if (-not (Test-Path -LiteralPath $script:PidsDir)) {
    New-Item -ItemType Directory -Force -Path $script:PidsDir | Out-Null
  }
  Set-Content -LiteralPath (Join-Path $script:PidsDir "$Name.pid") -Value $ProcessId -Encoding ASCII
}

function Read-PidFile {
  param([string]$Name)
  $p = Join-Path $script:PidsDir "$Name.pid"
  if (-not (Test-Path -LiteralPath $p)) { return $null }
  try { return [int](Get-Content -LiteralPath $p -Raw).Trim() } catch { return $null }
}

function Test-ProcessAlive {
  param([int]$ProcessId)
  if (-not $ProcessId) { return $false }
  return [bool](Get-Process -Id $ProcessId -ErrorAction SilentlyContinue)
}

function Stop-ProcessTree {
  param([int]$ProcessId)
  if (-not $ProcessId) { return }
  [void](Invoke-NativeQuiet -FilePath "taskkill.exe" -Arguments @("/PID", "$ProcessId", "/T", "/F"))
}

function Start-BackgroundProcess {
  param(
    [string]$FilePath,
    [string]$Arguments,
    [string]$WorkingDirectory,
    [string]$StdOut,
    [string]$StdErr
  )
  $parent = Split-Path -Parent $StdOut
  if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
  $p = Start-Process -FilePath $FilePath -ArgumentList $Arguments `
    -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $StdOut -RedirectStandardError $StdErr
  return $p
}

function Start-LocalMariaDb {
  param([switch]$Quiet)
  $db = Get-MariaDbTools
  if (-not $db) {
    throw "MariaDB not found. Run setup.bat or install MariaDB."
  }
  if (Test-Port -Port $script:MariaDbPort) {
    if ($db.Admin) {
      $ping = Invoke-NativeQuiet -FilePath $db.Admin -Arguments @(
        "--host=127.0.0.1", "--port=$script:MariaDbPort", "-uroot", "ping"
      )
      if ($ping -ne 0) {
        throw "Port $script:MariaDbPort is in use by another program. Close it and try again."
      }
    }
    if (-not $Quiet) { Write-Ok "MariaDB is already listening on :$($script:MariaDbPort)" }
    return $db
  }
  $datadir = Join-Path $script:RuntimeDir "mysql"
  if (-not (Test-Path -LiteralPath (Join-Path $datadir "mysql"))) {
    throw "The database is not initialized. Run setup.bat first."
  }
  if (-not (Test-Path -LiteralPath $script:LogsDir)) {
    New-Item -ItemType Directory -Force -Path $script:LogsDir | Out-Null
  }
  $argLine = @(
    "--datadir=`"$datadir`"",
    "--port=$script:MariaDbPort",
    "--bind-address=127.0.0.1",
    "--pid-file=`"$(Join-Path $script:RuntimeDir 'mysql.pid')`"",
    "--log-error=`"$(Join-Path $script:LogsDir 'mariadb.err')`""
  ) -join " "
  $stdout = Join-Path $script:LogsDir "mariadb-console.log"
  $stderr = Join-Path $script:LogsDir "mariadb-console.err.log"
  $p = Start-BackgroundProcess -FilePath $db.Server -Arguments $argLine -WorkingDirectory $script:Root -StdOut $stdout -StdErr $stderr
  Write-PidFile -Name "mariadb" -ProcessId $p.Id
  if (-not (Wait-Port -Port $script:MariaDbPort -Seconds 30 -Process $p)) {
    $tail = ""
    $errFile = Join-Path $script:LogsDir "mariadb.err"
    if (Test-Path -LiteralPath $errFile) { $tail = (Get-Content -LiteralPath $errFile -Tail 25) -join "`n" }
    throw "MariaDB failed to start.`n$tail"
  }
  if (-not $Quiet) { Write-Ok "MariaDB started on :$($script:MariaDbPort)" }
  return $db
}

function Start-LocalLaravel {
  param([switch]$Quiet)
  if (Test-Port -Port $script:LaravelPort) {
    if (-not $Quiet) { Write-Ok "Laravel is already listening on :$($script:LaravelPort)" }
    return
  }
  $php = Get-PhpExe
  if (-not $php) { throw "PHP not found. Run setup.bat." }
  $autoload = Join-Path $script:LaravelDir "vendor\autoload.php"
  if (-not (Test-Path -LiteralPath $autoload)) { throw "Laravel dependencies are missing (vendor/). Run setup.bat." }
  if (-not (Test-Path -LiteralPath $script:LogsDir)) {
    New-Item -ItemType Directory -Force -Path $script:LogsDir | Out-Null
  }
  # Start PHP's built-in server directly instead of `artisan serve`.  Laravel's
  # ServeCommand sets PHP_CLI_SERVER_WORKERS, which the Windows PHP build does
  # not support; on some Windows machines it then fails with
  # "Failed to listen on 127.0.0.1:8000 (reason: ?)" even though the port is
  # free.  The direct command is the same server without that environment
  # variable and works on Windows 10/11.
  $router = Join-Path $script:LaravelDir "vendor\laravel\framework\src\Illuminate\Foundation\resources\server.php"
  $argLine = "-S 127.0.0.1:$script:LaravelPort `"$router`""
  $stdout = Join-Path $script:LogsDir "laravel-console.log"
  $stderr = Join-Path $script:LogsDir "laravel-console.err.log"
  $p = Start-BackgroundProcess -FilePath $php -Arguments $argLine -WorkingDirectory $script:PublicDir -StdOut $stdout -StdErr $stderr
  Write-PidFile -Name "laravel" -ProcessId $p.Id
  if (-not (Wait-Port -Port $script:LaravelPort -Seconds 30 -Process $p)) {
    throw "Laravel failed to start. Check runtime\logs\laravel-console.log"
  }
  if (-not $Quiet) { Write-Ok "Laravel started on :$($script:LaravelPort)" }
}

function Ensure-Tls {
  $cert = Join-Path $script:RuntimeDir "tls\cert.pem"
  $key = Join-Path $script:RuntimeDir "tls\key.pem"
  if ((Test-Path -LiteralPath $cert) -and (Test-Path -LiteralPath $key)) { return }

  $php = Get-PhpExe
  $generator = Join-Path $script:RuntimeDir "tls\generate.php"
  if (-not $php -or -not (Test-Path -LiteralPath $generator)) {
    throw "The local TLS certificate is missing and could not be generated. Run setup.bat."
  }
  $tlsDir = Split-Path -Parent $cert
  if (-not (Test-Path -LiteralPath $tlsDir)) {
    New-Item -ItemType Directory -Force -Path $tlsDir | Out-Null
  }
  Write-Step "Generating local TLS certificate ..."
  $cnf = Join-Path (Split-Path -Parent $php) "extras\ssl\openssl.cnf"
  $oldConf = $env:OPENSSL_CONF
  if (Test-Path -LiteralPath $cnf) { $env:OPENSSL_CONF = $cnf }
  try {
    & $php $generator $script:GameHost
    if ($LASTEXITCODE -ne 0) {
      throw "Could not generate the TLS certificate (exit code $LASTEXITCODE)."
    }
  } finally {
    if ($null -eq $oldConf) {
      Remove-Item Env:\OPENSSL_CONF -ErrorAction SilentlyContinue
    } else {
      $env:OPENSSL_CONF = $oldConf
    }
  }
  if (-not (Test-Path -LiteralPath $cert) -or -not (Test-Path -LiteralPath $key)) {
    throw "The certificate generator did not create cert.pem and key.pem."
  }
  Write-Ok "Local TLS certificate generated."
}

# Live PvP (:3000) and world chat (:3002) Socket.IO servers. The Flash client
# reaches them through the edge's /sockproxy/<port> WebSocket tunnel (Ruffle
# socketProxy in play.html). Missing node_modules are installed once (npm ci).
function Start-LocalSocketServers {
  param([switch]$Quiet)
  $node = Get-NodeExe
  if (-not $node) { Write-Warn "Node.js not found: PvP and chat are off."; return }
  $servers = @(
    @{ Name = "pvp";  Dir = "pvp-server";  Port = 3000; Label = "PvP server" },
    @{ Name = "chat"; Dir = "chat-server"; Port = 3002; Label = "Chat server" }
  )
  foreach ($s in $servers) {
    if (Test-Port -Port $s.Port) {
      if (-not $Quiet) { Write-Ok "$($s.Label) is already listening on :$($s.Port)" }
      continue
    }
    $dir = Join-Path $script:LaravelDir $s.Dir
    if (-not (Test-Path -LiteralPath (Join-Path $dir "node_modules"))) {
      $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
      if (-not $npm) { Write-Warn "$($s.Label): node_modules missing and npm not found (install Node.js)."; continue }
      Write-Step "Installing $($s.Label) packages (npm ci) ..."
      Push-Location -LiteralPath $dir
      try { & $npm.Source ci --omit=dev --no-audit --no-fund 2>&1 | Out-Null } finally { Pop-Location }
      if (-not (Test-Path -LiteralPath (Join-Path $dir "node_modules"))) { Write-Warn "$($s.Label): npm ci failed."; continue }
    }
    $env:PORT = "$($s.Port)"
    $env:DB_HOST = "127.0.0.1"
    $env:DB_PORT = "$script:MariaDbPort"
    try {
      $stdout = Join-Path $script:LogsDir "$($s.Name)-console.log"
      $stderr = Join-Path $script:LogsDir "$($s.Name)-console.err.log"
      $p = Start-BackgroundProcess -FilePath $node -Arguments "index.js" -WorkingDirectory $dir -StdOut $stdout -StdErr $stderr
    } finally {
      Remove-Item Env:\PORT, Env:\DB_HOST, Env:\DB_PORT -ErrorAction SilentlyContinue
    }
    Write-PidFile -Name $s.Name -ProcessId $p.Id
    if (Wait-Port -Port $s.Port -Seconds 20 -Process $p) {
      if (-not $Quiet) { Write-Ok "$($s.Label) started on :$($s.Port)" }
    } else {
      Write-Warn "$($s.Label) failed to start. Check runtime\logs\$($s.Name)-console.err.log"
    }
  }
}

function Start-LocalEdge {
  param([switch]$Quiet)
  if (Test-Port -Port $script:EdgePort) {
    if (-not (Test-EdgeHttps)) {
      throw "Port $script:EdgePort is in use by another program. Close it and try again."
    }
    if (-not $Quiet) { Write-Ok "HTTPS edge is already listening on :$($script:EdgePort)" }
    return
  }
  $node = Get-NodeExe
  if (-not $node) { throw "Node.js not found. Run setup.bat." }
  Ensure-Tls
  $cert = Join-Path $script:RuntimeDir "tls\cert.pem"
  $key = Join-Path $script:RuntimeDir "tls\key.pem"
  if (-not (Test-Path -LiteralPath $cert) -or -not (Test-Path -LiteralPath $key)) {
    throw "Missing runtime\tls\cert.pem and key.pem. Download the project again."
  }
  if (-not (Test-Path -LiteralPath $script:LogsDir)) {
    New-Item -ItemType Directory -Force -Path $script:LogsDir | Out-Null
  }
  $env:EDGE_PORT = "$script:EdgePort"
  $env:UPSTREAM_PORT = "$script:LaravelPort"
  try {
    $stdout = Join-Path $script:LogsDir "edge-console.log"
    $stderr = Join-Path $script:LogsDir "edge-console.err.log"
    $p = Start-BackgroundProcess -FilePath $node -Arguments "`"$(Join-Path $script:RuntimeDir 'proxy.js')`"" -WorkingDirectory $script:Root -StdOut $stdout -StdErr $stderr
  } finally {
    Remove-Item Env:\EDGE_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:\UPSTREAM_PORT -ErrorAction SilentlyContinue
  }
  Write-PidFile -Name "edge" -ProcessId $p.Id
  if (-not (Wait-Port -Port $script:EdgePort -Seconds 20 -Process $p)) {
    throw "The HTTPS proxy failed to start. Check runtime\logs\edge-console.log"
  }
  if (-not (Test-EdgeHttps)) {
    throw "The HTTPS proxy is not responding. Check runtime\logs\edge-console.log"
  }
  if (-not $Quiet) { Write-Ok "HTTPS edge started on https://$script:GameHost`:$script:EdgePort" }
}

function Stop-LocalServices {
  Write-Step "Stopping local services..."
  $db = Get-MariaDbTools
  if ($db -and $db.Admin -and (Test-Port -Port $script:MariaDbPort)) {
    [void](Invoke-NativeQuiet -FilePath $db.Admin -Arguments @(
      "--host=127.0.0.1", "--port=$script:MariaDbPort", "-uroot", "shutdown"
    ))
  }
  foreach ($name in @("pvp", "chat", "edge", "laravel", "mariadb")) {
    $pidValue = Read-PidFile -Name $name
    if ($pidValue -and (Test-ProcessAlive -ProcessId $pidValue)) {
      Stop-ProcessTree -ProcessId $pidValue
    }
    $pidFile = Join-Path $script:PidsDir "$name.pid"
    if (Test-Path -LiteralPath $pidFile) { Remove-Item -LiteralPath $pidFile -Force }
  }
  Start-Sleep -Milliseconds 800
  Write-Ok "Services stopped. (The browser may still be open; close it or reload.)"
}
