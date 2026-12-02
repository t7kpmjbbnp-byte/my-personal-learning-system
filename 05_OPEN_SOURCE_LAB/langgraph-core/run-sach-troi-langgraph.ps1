# SÁCH TRỜI — Windows laptop launcher
# Run from the extracted langgraph-core folder. This script never deploys or writes learner data.

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$LogRoot = Join-Path $env:LOCALAPPDATA "SACH_TROI\LangGraph"
New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null
$LogPath = Join-Path $LogRoot "launcher-latest.log"
try { Start-Transcript -Path $LogPath -Append -Force | Out-Null } catch { }


function Fail([string]$Message) {
    Write-Host ""
    Write-Host "[STOP] $Message" -ForegroundColor Red
    Write-Host "Diagnostic log: $LogPath" -ForegroundColor Yellow
    Read-Host "Press Enter to close"
    exit 1
}

$RequiredFiles = @(
    "app_bridge_server.py",
    "runtime.py",
    "source_adapter.py",
    "worker_read_adapter.py",
    "worker_learning_context.py",
    "requirements.txt",
    "import_source_artifacts.py"
)
foreach ($File in $RequiredFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $File) -PathType Leaf)) {
        Fail "Missing $File. Extract the complete PR #195 source ZIP and run this script from 05_OPEN_SOURCE_LAB\langgraph-core."
    }
}

# Probe runtimes without allowing a missing py.exe runtime (native stderr) to
# terminate PowerShell before the fallback and actionable error message run.
$PythonCommand = $null
$PythonPrefix = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($Version in @("3.12", "3.14", "3.13", "3.11")) {
        try {
            & $env:ComSpec /d /c "py -$Version --version >nul 2>&1"
            if ($LASTEXITCODE -eq 0) {
                $PythonCommand = "py"
                $PythonPrefix = @("-$Version")
                break
            }
        }
        catch {
            # Try the next supported Python runtime.
        }
    }
}
if (-not $PythonCommand -and (Get-Command python -ErrorAction SilentlyContinue)) {
    try {
        & python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $PythonCommand = "python"
        }
    }
    catch {
        # Ignore missing, broken, or too-old Python shims and show the install guidance below.
    }
}
if (-not $PythonCommand) {
    Fail "Python 3.11+ is required. Python 3.12 is preferred; Python 3.14 is also supported. Install one from https://www.python.org/downloads/windows/ and run this file again."
}

$DataRoot = Join-Path $env:LOCALAPPDATA "SACH_TROI\LangGraph"
$BundleRoot = Join-Path $DataRoot "approved-source-bundles"
$KeyPath = Join-Path $DataRoot "reviewer-hmac.key"
$DatabasePath = Join-Path $DataRoot "langgraph-checkpoints.sqlite3"
New-Item -ItemType Directory -Force -Path $DataRoot, $BundleRoot | Out-Null

# Keep installed packages outside the deeply nested Downloads/extraction path.
# This prevents Windows MAX_PATH / WinError 206 during dependency installation.
$VenvPath = Join-Path $DataRoot "venv-py312"
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$RebuildVenv = $false
if (Test-Path -LiteralPath $VenvPath) {
    if (-not (Test-Path -LiteralPath $VenvPython)) {
        $RebuildVenv = $true
    }
    else {
        $ExistingVenvVersion = & $VenvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>&1
        if ($LASTEXITCODE -ne 0 -or $ExistingVenvVersion.Trim() -ne "3.12") {
            $RebuildVenv = $true
        }
        else {
            # This venv is intentionally created with --without-pip. Do not
            # probe "venv-python -m pip" here: pip is bootstrapped in the base
            # interpreter and targets this venv via "pip --python".
            # A missing pip module inside the venv is therefore expected.
        }
    }
}
if ($RebuildVenv) {
    # Preserve every failed environment; never overwrite a previous recovery.
    $RecoveryPath = "$VenvPath.recovery-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    Move-Item -LiteralPath $VenvPath -Destination $RecoveryPath
    Write-Host "Moved the broken or mismatched virtual environment to $RecoveryPath (not deleted)." -ForegroundColor Yellow
}
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "[1/4] Creating an isolated Python 3.12 environment..." -ForegroundColor Cyan
    # Avoid the failing venv ensurepip phase seen on some Windows Python installs.
    $VenvOutput = & $PythonCommand @PythonPrefix -m venv --without-pip $VenvPath 2>&1
    $VenvExitCode = $LASTEXITCODE
    if ($VenvOutput) { $VenvOutput | ForEach-Object { Write-Host $_ } }
    if ($VenvExitCode -ne 0) {
        Write-Host "Selected interpreter: $PythonCommand $($PythonPrefix -join ' ')" -ForegroundColor Yellow
        & $PythonCommand @PythonPrefix --version
        Fail "Could not create the isolated Python environment. The diagnostic output is shown above."
    }
}
$CreatedVenvVersion = & $VenvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>&1
if ($LASTEXITCODE -ne 0 -or $CreatedVenvVersion.Trim() -ne "3.12") { Fail "The isolated environment is not running Python 3.12. See diagnostic log." }

Write-Host "[2/4] Preparing pip and installing the pinned, free Python dependencies..." -ForegroundColor Cyan
# Bootstrap pip in the base Python 3.12 installation, then let that known-good
# pip target the isolated venv. This avoids invoking the broken venv pip/ensurepip.
& $PythonCommand @PythonPrefix -m ensurepip --upgrade
if ($LASTEXITCODE -ne 0) { Fail "Could not prepare pip in the base Python 3.12 installation. See diagnostic log." }
& $PythonCommand @PythonPrefix -m pip --version
if ($LASTEXITCODE -ne 0) { Fail "The base Python 3.12 pip is unavailable. See diagnostic log." }
& $PythonCommand @PythonPrefix -m pip --python $VenvPython install --disable-pip-version-check -r (Join-Path $PSScriptRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { Fail "Dependency installation failed after pip was verified. Check the diagnostic log and network access." }

if (-not (Test-Path -LiteralPath $KeyPath)) {
    Write-Host "[3/4] Creating a private local reviewer-signing key..." -ForegroundColor Cyan
    $GeneratedKey = & $VenvPython -c "import secrets; print(secrets.token_hex(32))"
    if ($LASTEXITCODE -ne 0 -or $GeneratedKey.Length -lt 64) { Fail "Could not generate the local signing key." }
    [System.IO.File]::WriteAllText($KeyPath, $GeneratedKey.Trim(), [System.Text.UTF8Encoding]::new($false))
    $Identity = "$env:USERDOMAIN\$env:USERNAME"
    & icacls $KeyPath /inheritance:r /grant:r "$($Identity):(F)" "SYSTEM:(F)" | Out-Null
    if ($LASTEXITCODE -ne 0) { Remove-Item -LiteralPath $KeyPath -Force; Fail "Could not restrict access to the local signing key." }
}

$env:SACH_TROI_REVIEWER_HMAC_KEY = (Get-Content -LiteralPath $KeyPath -Raw).Trim()
$env:SACH_TROI_SOURCE_BUNDLE_DIR = $BundleRoot
$env:SACH_TROI_LANGGRAPH_DB = $DatabasePath

Write-Host "[3.5/4] Checking retained local OCR handoffs (read-only source, create-only pending bundles)..." -ForegroundColor Cyan
$SourceArtifactRoot = Join-Path $env:LOCALAPPDATA "SACH_TROI\SourceArtifacts"
$ImportOutput = & $VenvPython (Join-Path $PSScriptRoot "import_source_artifacts.py") --source-artifact-dir $SourceArtifactRoot --bundle-dir $BundleRoot 2>&1
$ImportExitCode = $LASTEXITCODE
if ($ImportOutput) { $ImportOutput | ForEach-Object { Write-Host $_ } }
if ($ImportExitCode -ne 0) { Fail "One or more OCR handoffs were rejected. No approval was granted; review the diagnostic output above." }

Write-Host ""
Write-Host "[4/4] Starting the laptop-local LangGraph bridge..." -ForegroundColor Cyan
Write-Host "Address: http://127.0.0.1:8766"
Write-Host "Health:  http://127.0.0.1:8766/api/health"
Write-Host "Private data: $DataRoot"
Write-Host "This process is loopback-only. Press Ctrl+C to stop."
Write-Host "No Worker writes, Notion writes, Cloudflare deployment, or paid AI calls."
Push-Location $PSScriptRoot
try {
    & $VenvPython (Join-Path $PSScriptRoot "app_bridge_server.py")
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "The bridge exited with an error. Review the message above." -ForegroundColor Yellow
        Read-Host "Press Enter to close"
    }
}
finally {
    Pop-Location
}
