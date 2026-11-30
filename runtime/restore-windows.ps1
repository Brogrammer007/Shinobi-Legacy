$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

. "$PSScriptRoot\windows-common.ps1"

# Restores the database from a dump in backups\db. A fresh backup of the
# current state is made first, so a restore can always be undone.
$backupDir = Join-Path $script:Root "backups\db"

Write-Head "Shinobi Legacy - Restore database"
try {
  $dumps = @(Get-ChildItem -LiteralPath $backupDir -Filter "ninjasage-*.sql" -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 15)
  if (-not $dumps) { throw "No backups found in backups\db. Run backup.bat first." }
  for ($i = 0; $i -lt $dumps.Count; $i++) {
    Write-Host ("  [{0,2}] {1}  ({2:N1} MB)" -f ($i + 1), $dumps[$i].Name, ($dumps[$i].Length / 1MB))
  }
  $choice = Read-Host "`n  Number of the backup to restore (Enter = cancel)"
  if (-not $choice) { Write-Warn "Cancelled"; exit 0 }
  $n = 0
  if (-not [int]::TryParse($choice, [ref]$n) -or $n -lt 1 -or $n -gt $dumps.Count) { throw "Invalid choice." }
  $pick = $dumps[$n - 1]
  $confirm = Read-Host "  The current database will be replaced by $($pick.Name). Type YES to continue"
  if ($confirm -ne "YES") { Write-Warn "Cancelled"; exit 0 }

  Write-Step "Backing up the current state first"
  & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "$PSScriptRoot\backup-windows.ps1" | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "Safety backup failed; nothing was restored." }

  $db = Start-LocalMariaDb -Quiet
  Write-Step "Restoring $($pick.Name)"
  $src = $pick.FullName -replace '\\', '/'
  & $db.Client --host=127.0.0.1 "--port=$($script:MariaDbPort)" -uroot --default-character-set=utf8mb4 ninjasage -e "source $src"
  if ($LASTEXITCODE -ne 0) { throw "Restore failed. The safety backup is the newest file in backups\db." }
  Write-Ok "Database restored. Log in to the game again."
} catch {
  Write-Err $_.Exception.Message
  exit 1
}
