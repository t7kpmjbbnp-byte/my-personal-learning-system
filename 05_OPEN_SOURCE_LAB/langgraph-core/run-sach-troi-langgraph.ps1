# SÁCH TRỜI — Windows laptop launcher
# Run from the extracted langgraph-core folder. This script never deploys or writes learner data.

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Fail([string]$Message) {
    Write-Host ""
    Write-Host "[STOP] $Message" -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}

$RequiredFiles = @(
    "app_bridge_server.py",
    "runtime.py",
    "source_adapter.py",
    "worker_read_adapter.py",
    "worker_learning_context.py",
    "requirements.txt"
)
foreach ($File in $RequiredFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $File) -PathType Leaf)) {
        Fail "Missing $File. Extract the complete PR #195 source ZIP and run this script from 05_OPEN_SOURCE_LAB\langgraph-core."
    }
}

# Prefer the Python Launcher with Python 3.12; otherwise accept installed Python 3.11+.
$PythonCommand = $null
$PythonPrefix = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.12 --version *> $null
    if ($LASTEXITCODE -eq 0) {
        $PythonCommand = "py"
        $PythonPrefix = @("-3.12")
    }
}
if (-not $PythonCommand -and (Get-Command python -ErrorAction SilentlyContinue)) {
    $VersionText = & python --version 2>&1
    if ($VersionText -match "Python\s+(\d+)\.(\d+)\.(\d+)") {
        $Major = [int]$Matches[1]
        $Minor = [int]$Matches[2]
        if (($Major -gt 3) -or ($Major -eq 3 -and $Minor -ge 11)) {
            $PythonCommand = "python"
        }
    }
}
if (-not $PythonCommand) {
    Fail "Python 3.11+ is required. Install Python 3.12 from https://www.python.org/downloads/windows/ and run this file again."
}

$DataRoot = Join-Path $env:LOCALAPPDATA "SACH_TROI\LangGraph"
$BundleRoot = Join-Path $DataRoot "approved-source-bundles"
$KeyPath = Join-Path $DataRoot "reviewer-hmac.key"
$DatabasePath = Join-Path $DataRoot "langgraph-checkpoints.sqlite3"
New-Item -ItemType Directory -Force -Path $DataRoot, $BundleRoot | Out-Null

$VenvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "[1/4] Creating an isolated Python environment..." -ForegroundColor Cyan
    & $PythonCommand @PythonPrefix -m venv (Join-Path $PSScriptRoot ".venv")
    if ($LASTEXITCODE -ne 0) { Fail "Could not create the Python virtual environment." }
}

Write-Host "[2/4] Installing the pinned, free Python dependencies..." -ForegroundColor Cyan
& $VenvPython -m pip install --disable-pip-version-check -r (Join-Path $PSScriptRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { Fail "Dependency installation failed. Check internet access and try again." }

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
