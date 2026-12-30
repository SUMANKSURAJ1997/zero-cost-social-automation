param(
    [switch]$CleanupOnly
)

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoDir

$LogDir = Join-Path $RepoDir "logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
$LogFile = Join-Path $LogDir "surajthoughts_pc.log"
$Stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

function Write-Log([string]$Msg) {
    Add-Content -Path $LogFile -Value "[$Stamp] $Msg" -Encoding UTF8
}

Write-Log "=== Starting PC Surajthoughts sync (CleanupOnly=$CleanupOnly) ==="

try {
    git pull --rebase --autostash origin main 2>&1 | Out-String | ForEach-Object { Write-Log $_ }
} catch {
    Write-Log "WARN: git pull failed: $_"
}

$PyExe = Join-Path $RepoDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    $PyExe = "python"
}

$JobName = if ($CleanupOnly) { "surajthoughts_cleanup_published" } else { "surajthoughts_drive_shorts" }
$JobOut = & $PyExe "runner.py" "--job" $JobName 2>&1 | Out-String
$ExitCode = $LASTEXITCODE
Write-Log "runner.py ($JobName) exit=$ExitCode`n$JobOut"

$StateFiles = @(
    "state/surajthoughts_drive_state.json",
    "state/surajthoughts_publish_duplicate_ledger.csv",
    "state/surajthoughts_drive_inventory.json"
)
git add @StateFiles 2>$null
$HasStaged = (git diff --cached --name-only | Out-String).Trim()
if ($HasStaged) {
    git commit -m "chore(surajthoughts): PC sync Drive Shorts state & ledger [skip ci]" 2>&1 | Out-String | ForEach-Object { Write-Log $_ }
    for ($i = 1; $i -le 3; $i++) {
        git pull --rebase --autostash origin main 2>&1 | Out-String | ForEach-Object { Write-Log $_ }
        git push origin main 2>&1 | Out-String | ForEach-Object { Write-Log $_ }
        if ($LASTEXITCODE -eq 0) { break }
        Start-Sleep -Seconds 4
    }
}

exit $ExitCode
