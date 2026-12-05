[CmdletBinding()]
param(
    [switch]$RefreshOnly,
    [switch]$DryRun,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$GraphifyVersion = "0.9.124"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

$LocalAppData = $env:LOCALAPPDATA
if ([string]::IsNullOrWhiteSpace($LocalAppData)) {
    $LocalAppData = Join-Path $env:USERPROFILE "AppData\Local"
}
$StateRoot = Join-Path $LocalAppData "SachTroi\graphify-mcp"
$VenvPath = Join-Path $StateRoot ".venv"
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$GraphJson = Join-Path $RepoRoot "graphify-out\graph.json"
$PreviousGraph = Join-Path $StateRoot "graph.json.previous"
$JCodeConfig = Join-Path $HOME ".jcode\config.json"

if ($DryRun) {
    Write-Host "DRY RUN — no files, packages, graph data, or JCode configuration will be changed."
    Write-Host "Repository: $RepoRoot"
    Write-Host "State directory: $StateRoot"
    Write-Host "Python environment: $VenvPath"
    Write-Host "Graph JSON (ignored local output): $GraphJson"
    Write-Host "Previous graph backup: $PreviousGraph"
    Write-Host "Graphify pin: graphifyy[mcp]==$GraphifyVersion"
    Write-Host "Build: python -m graphify extract <repo> --code-only --force --out <repo-root>"
    Write-Host "Cluster: python -m graphify cluster-only <repo-root> --no-label"
    if (-not $RefreshOnly) {
        Write-Host "Register: jcode mcp add graphify --type stdio --env GRAPHIFY_QUERY_LOG_DISABLE=1 -- <venv-python> -m graphify.serve <graph-json>"
    }
    exit 0
}

if (-not (Test-Path $VenvPython)) {
    if ($RefreshOnly) {
        throw "Graphify virtual environment not found. Run the setup script once without -RefreshOnly."
    }

    $PythonLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($PythonLauncher) {
        $BasePythonCommand = $PythonLauncher.Source
        $BasePythonArgs = @("-3")
    } else {
        $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
        if (-not $PythonCommand) {
            throw "Python 3.11.5+ is required. Install Python and retry."
        }
        $BasePythonCommand = $PythonCommand.Source
        $BasePythonArgs = @()
    }

    $VersionText = & $BasePythonCommand @BasePythonArgs -c "import sys; print('%d.%d.%d' % sys.version_info[:3])"
    if ($LASTEXITCODE -ne 0) { throw "Could not query the Python version." }
    $PythonVersion = [version]$VersionText.Trim()
    if ($PythonVersion -lt [version]"3.11.5") {
        throw "Graphify requires Python 3.11.5 or newer; found $PythonVersion."
    }

    New-Item -ItemType Directory -Force -Path $StateRoot | Out-Null
    & $BasePythonCommand @BasePythonArgs -m venv $VenvPath
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the Graphify virtual environment." }
}

if (-not (Test-Path $VenvPython)) {
    throw "The Graphify virtual environment is incomplete: $VenvPython"
}

if (-not $RefreshOnly) {
    & $VenvPython -m pip install --disable-pip-version-check "graphifyy[mcp]==$GraphifyVersion"
    if ($LASTEXITCODE -ne 0) { throw "Failed to install Graphify MCP." }
} else {
    $InstalledVersion = & $VenvPython -c "import importlib.metadata as m; print(m.version('graphifyy'))"
    if ($LASTEXITCODE -ne 0 -or $InstalledVersion.Trim() -ne $GraphifyVersion) {
        throw "Expected graphifyy $GraphifyVersion in the existing venv; run setup again without -RefreshOnly."
    }
}

New-Item -ItemType Directory -Force -Path $StateRoot | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $RepoRoot "graphify-out") | Out-Null
if (Test-Path $GraphJson) {
    Copy-Item -Path $GraphJson -Destination $PreviousGraph -Force
}
& $VenvPython -m graphify extract $RepoRoot --code-only --force --out $RepoRoot --timing --exclude "03_KNOWLEDGE_GRAPH/vendor/**"
if ($LASTEXITCODE -ne 0) {
    if (Test-Path $PreviousGraph) {
        Copy-Item -Path $PreviousGraph -Destination $GraphJson -Force
        Write-Warning "Graphify extraction failed; previous graph restored."
    }
    throw "Graphify extraction failed."
}

& $VenvPython -m graphify cluster-only $RepoRoot --no-label
if ($LASTEXITCODE -ne 0) {
    if (Test-Path $PreviousGraph) {
        Copy-Item -Path $PreviousGraph -Destination $GraphJson -Force
        Write-Warning "Graphify clustering failed; previous graph restored."
    }
    throw "Graphify clustering failed."
}

if (-not (Test-Path $GraphJson)) {
    if (Test-Path $PreviousGraph) {
        Copy-Item -Path $PreviousGraph -Destination $GraphJson -Force
        Write-Warning "Graphify graph output is missing; previous graph restored."
    }
    throw "Graphify did not produce the expected graph file: $GraphJson"
}

Write-Host "Graphify graph ready: $GraphJson"
if ($RefreshOnly) {
    Write-Host "Graphify MCP watches the graph file and reloads updated data. No JCode config changes were made."
    exit 0
}

if (-not (Get-Command jcode -ErrorAction SilentlyContinue)) {
    throw "Graph was built, but the JCode CLI was not found in PATH. Install/enable JCode, then rerun this script."
}

$ExistingGraphify = $false
if (Test-Path $JCodeConfig) {
    try {
        $ConfigObject = Get-Content -Raw -Path $JCodeConfig | ConvertFrom-Json
        $Servers = $ConfigObject.mcp_servers
        if ($Servers -and $Servers.PSObject.Properties.Name -contains "graphify") {
            $ExistingGraphify = $true
        }
    } catch {
        throw "Could not safely read $JCodeConfig. No JCode configuration was changed."
    }
}

if ($ExistingGraphify -and -not $Force) {
    $Answer = Read-Host "A Graphify MCP server already exists in JCode. Replace it? (y/N)"
    if ($Answer -notmatch "^(y|yes)$") {
        Write-Host "Graph rebuilt; existing JCode configuration was left unchanged."
        exit 0
    }
}

$BackupPath = $null
if (Test-Path $JCodeConfig) {
    $BackupPath = "$JCodeConfig.bak-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    Copy-Item -Path $JCodeConfig -Destination $BackupPath
    Write-Host "JCode config backup: $BackupPath"
}

& jcode mcp add graphify --type stdio --env "GRAPHIFY_QUERY_LOG_DISABLE=1" -- $VenvPython -m graphify.serve $GraphJson
if ($LASTEXITCODE -ne 0) {
    if ($BackupPath -and (Test-Path $BackupPath)) {
        Copy-Item -Path $BackupPath -Destination $JCodeConfig -Force
        Write-Warning "JCode registration failed; previous config was restored from backup."
    }
    throw "Failed to register the Graphify MCP server."
}

Write-Host "Graphify MCP registered in JCode using local stdio."
Write-Host "Verify with: jcode mcp list"
Write-Host "Refresh the graph later with: .\05_OPEN_SOURCE_LAB\windows\Setup-Graphify-JCode-MCP.ps1 -RefreshOnly"
