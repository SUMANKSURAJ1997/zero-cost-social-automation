param(
    [switch]$CleanupOnly,
    [switch]$ForceShorts,
    [switch]$ForceLong
)

$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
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
            $out = & git -c credential.helper= -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $b64" @GitArgs 2>&1 | Out-String
            return @{ Code = $LASTEXITCODE; Output = $out }
        }
    }
    $out = & git @GitArgs 2>&1 | Out-String
    return @{ Code = $LASTEXITCODE; Output = $out }
}

Write-Log "=== Starting Separate PC Surajthoughts sync (CleanupOnly=$CleanupOnly) ==="

$PullRes = Invoke-GitWithOwner @("pull", "--rebase", "--autostash", "origin", "main")
if ($PullRes.Code -ne 0) {
    Write-Log "WARN: git pull exit=$($PullRes.Code): $($PullRes.Output.Trim())"
}

$PyExe = Join-Path $RepoDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    $PyExe = "python"
}

$ExitCode = 0
if ($CleanupOnly) {
    $JobOut = & $PyExe "runner.py" "--job" "surajthoughts_cleanup_published" 2>&1 | Out-String
    $JobCode = $LASTEXITCODE
    if ($JobCode -ne 0) { $ExitCode = $JobCode }
    Write-Log "runner.py (surajthoughts_cleanup_published) exit=$JobCode`n$JobOut"
} else {
    $ShortsArgs = @("runner.py", "--job", "surajthoughts_drive_shorts", "--approve-public")
    if ($ForceShorts) { $ShortsArgs += "--force" }
    $ShortsOut = & $PyExe @ShortsArgs 2>&1 | Out-String
    $ShortsCode = $LASTEXITCODE
    if ($ShortsCode -ne 0) { $ExitCode = $ShortsCode }
    Write-Log "runner.py (surajthoughts_drive_shorts) exit=$ShortsCode`n$ShortsOut"

    $LongArgs = @("runner.py", "--job", "surajthoughts_alternate_long", "--approve-public")
    if ($ForceLong) { $LongArgs += "--force" }
    $LongOut = & $PyExe @LongArgs 2>&1 | Out-String
    $LongCode = $LASTEXITCODE
    if ($LongCode -ne 0) { $ExitCode = $LongCode }
    Write-Log "runner.py (surajthoughts_alternate_long) exit=$LongCode`n$LongOut"
}

$StateFiles = @(
    "run_surajthoughts_pc.ps1",
    "state/surajthoughts_drive_state.json",
    "state/surajthoughts_publish_duplicate_ledger.csv",
    "state/surajthoughts_drive_inventory.json"
)
& git add @StateFiles 2>$null | Out-Null
$HasStaged = (& git diff --cached --name-only 2>&1 | Out-String).Trim()
if ($HasStaged) {
    $CommitOut = & git commit -m "chore(surajthoughts): PC sync Shorts & 2-day Long state [skip ci]" 2>&1 | Out-String
    Write-Log $CommitOut.Trim()
    for ($i = 1; $i -le 3; $i++) {
        $P1 = Invoke-GitWithOwner @("pull", "--rebase", "--autostash", "origin", "main")
        $P2 = Invoke-GitWithOwner @("push", "origin", "main")
        if ($P2.Code -eq 0) { break }
        Write-Log "WARN: push retry $i failed: $($P1.Output.Trim()) | $($P2.Output.Trim())"
        Start-Sleep -Seconds 4
    }
}

exit $ExitCode
