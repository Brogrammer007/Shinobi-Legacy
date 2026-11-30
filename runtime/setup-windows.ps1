param(
  [switch]$NoLaunch,
  [switch]$ResetDatabase,
  [switch]$ForceTools
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

. "$PSScriptRoot\windows-common.ps1"

$script:PhpExe = $null
$script:SetupMarker = Join-Path $script:RuntimeDir ".setup-complete"
$script:PhpVersion = "8.4"
$script:MariaDbVersion = "11.4.8"
$script:NodeVersion = "22.23.4"

function Assert-Adminless {
  if (-not [Environment]::Is64BitOperatingSystem) {
    throw "This project requires 64-bit Windows."
  }
  if ([Environment]::OSVersion.Version.Major -lt 10) {
    Write-Warn "Windows versions older than 10 are untested. It may work, but it is not supported."
  }
}

function Get-Download {
  param([string]$Url, [string]$Destination, [long]$MinBytes = 1024)
  if (Test-Path -LiteralPath $Destination) {
    if ((Get-Item -LiteralPath $Destination).Length -ge $MinBytes) { return }
    Remove-Item -LiteralPath $Destination -Force
  }
  Write-Step "Downloading $(Split-Path -Leaf $Destination) ..."
  $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
  if ($curl) {
    & $curl.Source --fail --location --retry 3 --retry-delay 2 --output $Destination $Url
    if ($LASTEXITCODE -ne 0) { throw "Could not download $Url (curl $LASTEXITCODE)." }
  } else {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
  }
  if (-not (Test-Path -LiteralPath $Destination)) { throw "The download did not create $Destination." }
  if ((Get-Item -LiteralPath $Destination).Length -lt $MinBytes) { throw "Incomplete download: $Url" }
}

function Expand-ZipTo {
  param([string]$Zip, [string]$Destination)
  if (-not (Test-Path -LiteralPath $Destination)) {
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
  }
  $tar = Get-Command tar.exe -ErrorAction SilentlyContinue
  if ($tar) {
    & $tar.Source -xf $Zip -C $Destination
    if ($LASTEXITCODE -eq 0) { return }
  }
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [System.IO.Compression.ZipFile]::ExtractToDirectory($Zip, $Destination)
}

function Get-FileHashSafe {
  param([string]$Path)
  return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLower()
}

function Install-Php {
  $phpDir = Join-Path $script:BinDir "php"
  $phpExe = Join-Path $phpDir "php.exe"
  if ((-not (Test-Path -LiteralPath $phpExe)) -or $ForceTools) {
    $url = "https://windows.php.net/downloads/releases/latest/php-$script:PhpVersion-nts-Win32-vs17-x64-latest.zip"
    $zip = Join-Path $script:DownloadDir "php-$script:PhpVersion.zip"
    Get-Download -Url $url -Destination $zip -MinBytes 10000000
    Write-Step "Extracting PHP ..."
    if (Test-Path -LiteralPath $phpDir) { Remove-Item -LiteralPath $phpDir -Recurse -Force }
    Expand-ZipTo -Zip $zip -Destination $phpDir
    Get-ChildItem -LiteralPath $phpDir -Filter "*.exe" | ForEach-Object {
      Unblock-File -LiteralPath $_.FullName -ErrorAction SilentlyContinue
    }
  }
  if (-not (Test-Path -LiteralPath $phpExe)) { throw "php.exe not found after installing PHP." }

  $ini = Join-Path $phpDir "php.ini"
  $extDir = (Join-Path $phpDir "ext").Replace("\", "/")
  $iniText = @"
[PHP]
extension_dir = "$extDir"
extension=curl
extension=exif
extension=fileinfo
extension=gd
extension=intl
extension=mbstring
extension=openssl
extension=pdo_mysql
extension=mysqli
extension=sodium
extension=zip

memory_limit = 512M
upload_max_filesize = 64M
post_max_size = 64M
max_execution_time = 120
date.timezone = UTC
log_errors = On
error_reporting = E_ALL

; speed: cache compiled PHP (the built-in server is the CLI SAPI)
zend_extension=opcache
opcache.enable=1
opcache.enable_cli=1
opcache.memory_consumption=256
opcache.interned_strings_buffer=32
opcache.max_accelerated_files=40000
opcache.validate_timestamps=1
opcache.revalidate_freq=2
opcache.jit=tracing
opcache.jit_buffer_size=64M
realpath_cache_size=16M
realpath_cache_ttl=600
"@
  $utf8 = New-Object System.Text.UTF8Encoding($false)
  [System.IO.File]::WriteAllText($ini, $iniText, $utf8)

  $version = & $phpExe -r "echo PHP_VERSION;"
  if ($LASTEXITCODE -ne 0) { throw "php.exe could not be run." }
  if ([version]$version -lt [version]"8.2.0") { throw "PHP $version is too old (8.2+ is required)." }
  $modules = @(& $phpExe -m)
  # bcmath is optional for Laravel/ramsey/uuid and is not shipped in the
  # official Windows NTS build, so it is intentionally not checked here.
  foreach ($required in @("pdo_mysql", "mbstring", "openssl", "fileinfo", "curl", "zip", "intl", "gd")) {
    if ($modules -notcontains $required) {
      Write-Warn "PHP extension '$required' is not enabled. Check $ini"
    }
  }
  Write-Ok "PHP $version ready (runtime\bin\php)."
  return $phpExe
}

function Install-MariaDb {
  $dbDir = Join-Path $script:BinDir "mariadb"
  $serverExe = Join-Path $dbDir "bin\mariadbd.exe"
  if ((-not (Test-Path -LiteralPath $serverExe)) -or $ForceTools) {
    $url = "https://archive.mariadb.org/mariadb-$script:MariaDbVersion/winx64-packages/mariadb-$script:MariaDbVersion-winx64.zip"
    $zip = Join-Path $script:DownloadDir "mariadb-$script:MariaDbVersion.zip"
    Get-Download -Url $url -Destination $zip -MinBytes 50000000

    Write-Step "Verifying MariaDB checksum ..."
    $sumsUrl = "https://archive.mariadb.org/mariadb-$script:MariaDbVersion/winx64-packages/sha256sums.txt"
    $sumsFile = Join-Path $script:DownloadDir "mariadb-sha256sums.txt"
    Get-Download -Url $sumsUrl -Destination $sumsFile -MinBytes 20
    $line = Select-String -LiteralPath $sumsFile -Pattern "mariadb-$script:MariaDbVersion-winx64\.zip" | Select-Object -First 1
    if ($line) {
      $expected = ($line.Line -split "\s+")[0]
      $actual = Get-FileHashSafe -Path $zip
      if ($actual -ne $expected) { throw "MariaDB checksum mismatch. The download is corrupted or has been tampered with." }
      Write-Ok "MariaDB checksum OK."
    }

    Write-Step "Extracting MariaDB ..."
    $tmp = Join-Path $script:DownloadDir "mariadb-extract"
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    Expand-ZipTo -Zip $zip -Destination $tmp
    $top = Get-ChildItem -LiteralPath $tmp -Directory | Select-Object -First 1
    if (-not $top) { throw "The MariaDB ZIP does not have the expected structure." }
    if (Test-Path -LiteralPath $dbDir) { Remove-Item -LiteralPath $dbDir -Recurse -Force }
    Move-Item -LiteralPath $top.FullName -Destination $dbDir
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath (Join-Path $dbDir "bin") -Filter "*.exe" | ForEach-Object {
      Unblock-File -LiteralPath $_.FullName -ErrorAction SilentlyContinue
    }
  }
  if (-not (Test-Path -LiteralPath $serverExe)) { throw "mariadbd.exe not found after installing MariaDB." }
  Write-Ok "MariaDB $script:MariaDbVersion ready (runtime\bin\mariadb)."
}

function Install-Node {
  $nodeExe = Join-Path $script:BinDir "node.exe"
  if ((-not (Test-Path -LiteralPath $nodeExe)) -or $ForceTools) {
    $url = "https://nodejs.org/dist/v$script:NodeVersion/node-v$script:NodeVersion-win-x64.zip"
    $zip = Join-Path $script:DownloadDir "node-$script:NodeVersion-win-x64.zip"
    Get-Download -Url $url -Destination $zip -MinBytes 20000000

    Write-Step "Verifying Node.js checksum ..."
    $sumsUrl = "https://nodejs.org/dist/v$script:NodeVersion/SHASUMS256.txt"
    $sumsFile = Join-Path $script:DownloadDir "node-sha256sums.txt"
    Get-Download -Url $sumsUrl -Destination $sumsFile -MinBytes 100
    $line = Select-String -LiteralPath $sumsFile -Pattern "node-v$script:NodeVersion-win-x64\.zip" | Select-Object -First 1
    if ($line) {
      $expected = ($line.Line -split "\s+")[0]
      $actual = Get-FileHashSafe -Path $zip
      if ($actual -ne $expected) { throw "Node.js checksum mismatch. The download is corrupted or has been tampered with." }
      Write-Ok "Node.js checksum OK."
    }

    Write-Step "Extracting node.exe ..."
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [System.IO.Compression.ZipFile]::OpenRead($zip)
    try {
      $entry = $archive.Entries | Where-Object { $_.FullName -match "/node\.exe$" } | Select-Object -First 1
      if (-not $entry) { throw "node.exe not found inside the ZIP." }
      [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $nodeExe, $true)
    } finally {
      $archive.Dispose()
    }
    Unblock-File -LiteralPath $nodeExe -ErrorAction SilentlyContinue
  }
  if (-not (Test-Path -LiteralPath $nodeExe)) { throw "node.exe not found after installing Node.js." }
  $nv = & $nodeExe --version
  Write-Ok "Node.js $nv ready (runtime\bin\node.exe)."
}

function Ensure-Vendor {
  $autoload = Join-Path $script:LaravelDir "vendor\autoload.php"
  if (Test-Path -LiteralPath $autoload) {
    Write-Ok "PHP dependencies already included (vendor/)."
    return
  }
  Write-Step "PHP dependencies are missing; trying composer install ..."
  $composer = Get-Command composer.bat -ErrorAction SilentlyContinue
  $composerPhar = Join-Path $script:BinDir "composer.phar"
  if (-not $composer) {
    Get-Download -Url "https://getcomposer.org/download/latest-stable/composer.phar" -Destination $composerPhar -MinBytes 1000000
  }
  Push-Location $script:LaravelDir
  try {
    if ($composer) {
      & $composer.Source install --no-interaction --prefer-dist --no-dev --optimize-autoloader --no-progress
    } else {
      & $script:PhpExe $composerPhar install --no-interaction --prefer-dist --no-dev --optimize-autoloader --no-progress
    }
    if ($LASTEXITCODE -ne 0) { throw "composer install failed. Check your internet connection." }
  } finally {
    Pop-Location
  }
  if (-not (Test-Path -LiteralPath $autoload)) { throw "composer install did not create vendor/autoload.php." }
  Write-Ok "PHP dependencies installed."
}

function Invoke-Php {
  param([string[]]$PhpArgs, [switch]$AllowFailure)
  Push-Location $script:LaravelDir
  try {
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
      $output = & $script:PhpExe @PhpArgs 2>&1
      $code = $LASTEXITCODE
    } finally {
      $ErrorActionPreference = $old
    }
    foreach ($line in @($output)) { Write-Host "    $line" }
  } finally {
    Pop-Location
  }
  if ($code -ne 0 -and -not $AllowFailure) {
    throw "PHP failed (exit code $code): php $($PhpArgs -join ' ')"
  }
  return $code
}

function Configure-Env {
  $envFile = Join-Path $script:LaravelDir ".env"
  $example = Join-Path $script:LaravelDir ".env.example"
  if (-not (Test-Path -LiteralPath $envFile)) {
    Copy-Item -LiteralPath $example -Destination $envFile
    Write-Step "Created .env from .env.example."
  }
  Set-EnvValue -Path $envFile -Key "APP_NAME" -Value '"Shinobi Legacy"'
  Set-EnvValue -Path $envFile -Key "APP_ENV" -Value "local"
  Set-EnvValue -Path $envFile -Key "APP_DEBUG" -Value "true"
  Set-EnvValue -Path $envFile -Key "APP_URL" -Value "https://shinobi.legacy"
  Set-EnvValue -Path $envFile -Key "DB_CONNECTION" -Value "mysql"
  Set-EnvValue -Path $envFile -Key "DB_HOST" -Value "127.0.0.1"
  Set-EnvValue -Path $envFile -Key "DB_PORT" -Value "$script:MariaDbPort"
  Set-EnvValue -Path $envFile -Key "DB_DATABASE" -Value "ninjasage"
  Set-EnvValue -Path $envFile -Key "DB_USERNAME" -Value "root"
  Set-EnvValue -Path $envFile -Key "DB_PASSWORD" -Value ""
  Set-EnvValue -Path $envFile -Key "SESSION_VALIDATE_BYPASS" -Value "true"
  Set-EnvValue -Path $envFile -Key "SKILL_SWF_PATH" -Value (Format-EnvPath (Join-Path $script:ClientDir "skills"))
  Set-EnvValue -Path $envFile -Key "ENEMY_SWF_PATH" -Value (Format-EnvPath (Join-Path $script:ClientDir "enemy"))
  Set-EnvValue -Path $envFile -Key "SKILL_DEFAULT_SWF" -Value "skill_01.swf"

  $keyLine = Select-String -LiteralPath $envFile -Pattern '^APP_KEY=(.*)$' | Select-Object -First 1
  if (-not $keyLine -or $keyLine.Matches[0].Groups[1].Value.Trim() -eq "") {
    Write-Step "Generating APP_KEY ..."
    [void](Invoke-Php -PhpArgs @("artisan", "key:generate", "--force", "--no-interaction"))
  }
  [void](Invoke-Php -PhpArgs @("artisan", "config:clear"))
}

function Initialize-Database {
  $datadir = Join-Path $script:RuntimeDir "mysql"
  $marker = Join-Path $datadir ".windows-initialized"
  $db = Get-MariaDbTools

  if ($ResetDatabase) {
    Write-Warn "ResetDatabase: a new database will be created."
    Stop-LocalServices
    if (Test-Path -LiteralPath $datadir) {
      $backup = Join-Path $script:RuntimeDir ("mysql.legacy-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
      Move-Item -LiteralPath $datadir -Destination $backup
      Write-Warn "The previous database was kept in $backup"
    }
  }

  if ((Test-Path -LiteralPath (Join-Path $datadir "mysql")) -and (-not (Test-Path -LiteralPath $marker))) {
    if (Test-Port -Port $script:MariaDbPort) {
      throw "There is a database in runtime\mysql without the Windows marker and port $script:MariaDbPort is in use. Stop that service and run setup.bat again."
    }
    $backup = Join-Path $script:RuntimeDir ("mysql.legacy-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
    Move-Item -LiteralPath $datadir -Destination $backup
    Write-Warn "A previous database was preserved in $backup"
  }

  if (-not (Test-Path -LiteralPath (Join-Path $datadir "mysql"))) {
    if (-not (Test-Path -LiteralPath $datadir)) { New-Item -ItemType Directory -Force -Path $datadir | Out-Null }
    $db = Get-MariaDbTools
    if (-not $db -or -not $db.Install) { throw "mariadb-install-db.exe not found." }
    Write-Step "Initializing MariaDB (first run only) ..."
    # The Windows mariadb-install-db.exe does NOT accept the Unix installer flags
    # (--auth-root-authentication-method / --skip-test-db).  Its supported flags are
    # datadir, port, password, service, etc.  With no --password the root account is
    # created without a password, which is what the local .env expects.
    $argLine = "--datadir=`"$datadir`" --port=$script:MariaDbPort"
    $p = Start-Process -FilePath $db.Install -ArgumentList $argLine -Wait -NoNewWindow -PassThru
    if ($p.ExitCode -ne 0) { throw "mariadb-install-db failed with exit code $($p.ExitCode)." }
    Set-Content -LiteralPath $marker -Value (Get-Date -Format "yyyy-MM-dd HH:mm:ss") -Encoding ASCII
    Write-Ok "Database initialized in runtime\mysql."
  }

  $db = Start-LocalMariaDb
  if (-not $db -or -not $db.Client) { throw "MariaDB client not found." }

  & $db.Client --host=127.0.0.1 --port=$script:MariaDbPort --user=root --execute="CREATE DATABASE IF NOT EXISTS ninjasage CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
  if ($LASTEXITCODE -ne 0) { throw "Could not create the ninjasage database." }

  [void](Invoke-Php -PhpArgs @("artisan", "migrate", "--force", "--no-interaction"))

  $items = (& $db.Client --host=127.0.0.1 --port=$script:MariaDbPort --user=root --database=ninjasage --skip-column-names --batch --execute="SELECT COUNT(*) FROM items;").Trim()
  if ([int]$items -eq 0) {
    Write-Step "Loading game data (items, skills, missions, NPCs...) ..."
    [void](Invoke-Php -PhpArgs @("artisan", "db:seed", "--force", "--no-interaction"))
  } else {
    Write-Ok "Game data was already loaded ($items items)."
    [void](Invoke-Php -PhpArgs @("artisan", "db:seed", "--class=DemoUserSeeder", "--force", "--no-interaction") -AllowFailure)
    [void](Invoke-Php -PhpArgs @("artisan", "db:seed", "--class=AdminUserSeeder", "--force", "--no-interaction") -AllowFailure)
  }

  [void](Invoke-Php -PhpArgs @("artisan", "package:discover", "--no-interaction") -AllowFailure)
  [void](Invoke-Php -PhpArgs @("artisan", "view:clear") -AllowFailure)
  [void](Invoke-Php -PhpArgs @("artisan", "config:clear") -AllowFailure)

  $counts = & $db.Client --host=127.0.0.1 --port=$script:MariaDbPort --user=root --database=ninjasage --skip-column-names --batch --execute="SELECT (SELECT COUNT(*) FROM items), (SELECT COUNT(*) FROM skills), (SELECT COUNT(*) FROM enemies), (SELECT COUNT(*) FROM missions), (SELECT COUNT(*) FROM users);"
  Write-Ok "Database ready. items/skills/enemies/missions/users = $counts"
}

function Show-Summary {
  Write-Head "Setup complete"
  Write-Host "  To play, run:      launch.bat" -ForegroundColor White
  Write-Host "  Admin panel:       https://shinobi.legacy/admin  (admin@admin.test / admin)" -ForegroundColor White
  Write-Host "  Stop:              stop.bat" -ForegroundColor White
  Write-Host ""
  Write-Host "  Logs: runtime\logs\" -ForegroundColor DarkGray
  Write-Host "  If Windows Defender asks, allow access on the local network." -ForegroundColor DarkGray
}

Ensure-Directories
Start-Transcript -Path (Join-Path $script:LogsDir "setup.log") -Append | Out-Null
try {
  Write-Head "SHINOBI LEGACY · Windows setup"
  Write-Host "  Folder: $script:Root" -ForegroundColor DarkGray
  Assert-Adminless
  if ($script:Root.Length -gt 120) {
    Write-Warn "The path is long. If something fails, move the project to C:\NinjaSaga."
  }
  $drive = (Get-Item -LiteralPath $script:Root).PSDrive.Name
  $free = (Get-PSDrive -Name $drive).Free
  if ($free -lt 1GB) { throw "You need at least 1 GB free on $drive`:." }

  Write-Head "1/5 · Portable tools"
  $script:PhpExe = Install-Php
  Install-MariaDb
  Install-Node

  Write-Head "2/5 · Server and dependencies"
  Ensure-Vendor

  Write-Head "3/5 · Game files"
  Deploy-GameFiles
  Configure-Env
  Write-Ok "Files and .env ready."

  Write-Head "4/5 · Database"
  Initialize-Database

  Write-Head "5/5 · Verification"
  $index = Join-Path $script:PublicDir "index.php"
  if (-not (Test-Path -LiteralPath $index)) { throw "public/index.php not found." }
  $client = Join-Path $script:PublicDir "client\ShinobiLegacy.swf"
  if (-not (Test-Path -LiteralPath $client)) { throw "The patched client was not deployed." }
  Ensure-Tls
  Set-Content -LiteralPath $script:SetupMarker -Value (Get-Date -Format "yyyy-MM-dd HH:mm:ss") -Encoding ASCII
  Write-Ok "Setup verified."

  Show-Summary

  if (-not $NoLaunch) {
    Write-Host ""
    Write-Step "Opening the game ..."
    & (Join-Path $script:RuntimeDir "launch-windows.ps1")
  }
} catch {
  Write-Host ""
  Write-Err $_.Exception.Message
  Write-Host ""
  Write-Host "  See the full log in: runtime\logs\setup.log" -ForegroundColor Yellow
  exit 1
} finally {
  Stop-Transcript | Out-Null
}
