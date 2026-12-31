param(
    [switch]$CleanupOnly,
    [switch]$ForceShorts,
    [switch]$ForceLong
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

function Invoke-GitWithOwner([string[]]$GitArgs) {
    $ghCmd = Get-Command gh -ErrorAction SilentlyContinue
    if ($ghCmd) {
        $tok = (& gh auth token --user SUMANKSURAJ1997 2>$null | Out-String).Trim()
        if ($tok) {
            $b64 = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("x-access-token:$tok"))
            return & git -c credential.helper= -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $b64" @GitArgs 2>&1
        }
    }
    return & git @GitArgs 2>&1
}

Write-Log "=== Starting Separate PC Surajthoughts sync (CleanupOnly=$CleanupOnly) ==="

try {
    (Invoke-GitWithOwner @("pull", "--rebase", "--autostash", "origin", "main")) | Out-String | ForEach-Object { Write-Log $_ }
} catch {
    Write-Log "WARN: git pull skipped: $_"
}

$PyExe = Join-Path $RepoDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    $PyExe = "python"
}

$ExitCode = 0
if ($CleanupOnly) {
    $JobOut = & $PyExe "runner.py" "--job" "surajthoughts_cleanup_published" 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { $ExitCode = $LASTEXITCODE }
    Write-Log "runner.py (surajthoughts_cleanup_published) exit=$LASTEXITCODE`n$JobOut"
} else {
    $ShortsArgs = @("runner.py", "--job", "surajthoughts_drive_shorts", "--approve-public")
    if ($ForceShorts) { $ShortsArgs += "--force" }
    $ShortsOut = & $PyExe @ShortsArgs 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { $ExitCode = $LASTEXITCODE }
    Write-Log "runner.py (surajthoughts_drive_shorts) exit=$LASTEXITCODE`n$ShortsOut"

    $LongArgs = @("runner.py", "--job", "surajthoughts_alternate_long", "--approve-public")
    if ($ForceLong) { $LongArgs += "--force" }
    $LongOut = & $PyExe @LongArgs 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { $ExitCode = $LASTEXITCODE }
    Write-Log "runner.py (surajthoughts_alternate_long) exit=$LASTEXITCODE`n$LongOut"
}

$StateFiles = @(
    "state/surajthoughts_drive_state.json",
    "state/surajthoughts_publish_duplicate_ledger.csv",
    "state/surajthoughts_drive_inventory.json"
)
git add @StateFiles 2>$null
$HasStaged = (git diff --cached --name-only | Out-String).Trim()
if ($HasStaged) {
    git commit -m "chore(surajthoughts): PC sync Shorts & 2-day Long state [skip ci]" 2>&1 | Out-String | ForEach-Object { Write-Log $_ }
    for ($i = 1; $i -le 3; $i++) {
        (Invoke-GitWithOwner @("pull", "--rebase", "--autostash", "origin", "main")) | Out-String | ForEach-Object { Write-Log $_ }
        (Invoke-GitWithOwner @("push", "origin", "main")) | Out-String | ForEach-Object { Write-Log $_ }
        if ($LASTEXITCODE -eq 0) { break }
        Start-Sleep -Seconds 4
    }
}

exit $ExitCode
