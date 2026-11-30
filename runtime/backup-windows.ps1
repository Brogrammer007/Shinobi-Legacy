$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

. "$PSScriptRoot\windows-common.ps1"

# One-click backup: database dump into backups\db (last $Keep kept) and, when
# the folder is a git repository, a commit of every changed project file.
$Keep = 30
$stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$backupDir = Join-Path $script:Root "backups\db"

Write-Head "Shinobi Legacy - Backup"
try {
  New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
  $db = Start-LocalMariaDb -Quiet
  $dump = Join-Path $db.BinDir "mariadb-dump.exe"
  if (-not (Test-Path -LiteralPath $dump)) { $dump = Join-Path $db.BinDir "mysqldump.exe" }
  $file = Join-Path $backupDir "ninjasage-$stamp.sql"
  Write-Step "Dumping the database"
  & $dump --host=127.0.0.1 "--port=$($script:MariaDbPort)" -uroot --single-transaction --routines --default-character-set=utf8mb4 "--result-file=$file" ninjasage
  if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $file)) { throw "Database dump failed." }
  Write-Ok ("Database saved: backups\db\" + (Split-Path -Leaf $file) + " ({0:N1} MB)" -f ((Get-Item -LiteralPath $file).Length / 1MB))

  $old = Get-ChildItem -LiteralPath $backupDir -Filter "ninjasage-*.sql" | Sort-Object Name -Descending | Select-Object -Skip $Keep
  foreach ($f in $old) { Remove-Item -LiteralPath $f.FullName }
  if ($old) { Write-Ok "Removed $(@($old).Count) old dump(s), keeping the last $Keep" }

  $git = Get-Command git.exe -ErrorAction SilentlyContinue
  if ($git -and (Test-Path -LiteralPath (Join-Path $script:Root ".git"))) {
    Write-Step "Saving project files to git history"
    Push-Location $script:Root
    try {
      & git add -A | Out-Null
      & git diff --cached --quiet
      if ($LASTEXITCODE -eq 0) {
        Write-Ok "No file changes since the last backup"
      } else {
        & git commit -q -m "Backup $stamp" | Out-Null
        Write-Ok ("Files committed: " + (& git log -1 --format="%h %s"))
      }
    } finally { Pop-Location }
  }
  Write-Ok "Backup finished"
} catch {
  Write-Err $_.Exception.Message
  exit 1
}
