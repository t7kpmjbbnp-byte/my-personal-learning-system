[CmdletBinding()]
param(
    [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path,
    [string]$GraphRoot = (Join-Path $env:LOCALAPPDATA "SACH_TROI\Graphify"),
    [switch]$SkipInstall,
    [switch]$SkipJCodeConfig
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$pythonCommand = Get-Command python -ErrorAction Stop
$pythonExe = (& $pythonCommand.Source -c "import sys; print(sys.executable)").Trim()
$pythonVersion = (& $pythonExe -c "import json,sys; print(json.dumps({'major':sys.version_info.major,'minor':sys.version_info.minor,'micro':sys.version_info.micro}))" | ConvertFrom-Json)

$tooOld = ($pythonVersion.major -lt 3) -or
    ($pythonVersion.major -eq 3 -and $pythonVersion.minor -lt 11) -or
    ($pythonVersion.major -eq 3 -and $pythonVersion.minor -eq 11 -and $pythonVersion.micro -lt 5)
$tooNew = ($pythonVersion.major -gt 3) -or
    ($pythonVersion.major -eq 3 -and $pythonVersion.minor -ge 15)
if ($tooOld -or $tooNew) {
    throw "Graphify 0.9.124 requires Python >=3.11.5 and <3.15. Found $($pythonVersion.major).$($pythonVersion.minor).$($pythonVersion.micro)."
}

$RepoRoot = (Resolve-Path $RepoRoot).Path
$builder = Join-Path $RepoRoot "05_OPEN_SOURCE_LAB\scripts\run_graphify_code_only_pilot.py"
if (-not (Test-Path -LiteralPath $builder -PathType Leaf)) {
    throw "Graphify build script not found: $builder"
}

if (-not $SkipInstall) {
    Write-Host "Installing the pinned Graphify package and its MCP transport..."
    & $pythonExe -m pip install --disable-pip-version-check "graphifyy[mcp]==0.9.124"
    if ($LASTEXITCODE -ne 0) {
        throw "Graphify installation failed (exit $LASTEXITCODE)."
    }
} else {
    & $pythonExe -c "import graphify, mcp; from graphify import serve"
    if ($LASTEXITCODE -ne 0) {
        throw "SkipInstall was requested, but Graphify 0.9.124 and its MCP extra are not importable."
    }
}

New-Item -ItemType Directory -Force -Path $GraphRoot | Out-Null
Write-Host "Building the full-repository code graph..."
& $pythonExe $builder --repo-root $RepoRoot --output-dir $GraphRoot
if ($LASTEXITCODE -ne 0) {
    throw "Graphify build failed (exit $LASTEXITCODE)."
}

$graphPath = Join-Path $GraphRoot "graphify-out\graph.json"
if (-not (Test-Path -LiteralPath $graphPath -PathType Leaf)) {
    throw "Graphify did not produce graph.json: $graphPath"
}
& $pythonExe -c "from graphify.serve import _build_server; import sys; _build_server(sys.argv[1]); print('Graphify MCP server import and graph load: OK')" $graphPath
if ($LASTEXITCODE -ne 0) {
    throw "Graphify MCP server could not load the generated graph."
}

$serverName = "sach-troi-graphify"
$serverEntry = [pscustomobject]@{
    command = $pythonExe
    args = @("-m", "graphify.serve", "--graph", $graphPath)
}

if (-not $SkipJCodeConfig) {
    $jcodeHome = Join-Path $env:USERPROFILE ".jcode"
    if (Test-Path -LiteralPath $jcodeHome -PathType Container) {
        $mcpConfigPath = Join-Path $jcodeHome "mcp.json"
        if (Test-Path -LiteralPath $mcpConfigPath -PathType Leaf) {
            try {
                $config = Get-Content -LiteralPath $mcpConfigPath -Raw | ConvertFrom-Json
            } catch {
                throw "Existing JCode MCP config is invalid JSON; it was not changed: $mcpConfigPath"
            }
        } else {
            $config = [pscustomobject]@{}
        }

        if ($null -eq $config.PSObject.Properties["mcpServers"]) {
            $config | Add-Member -MemberType NoteProperty -Name "mcpServers" -Value ([pscustomobject]@{})
        }
        if ($null -eq $config.mcpServers -or $config.mcpServers -is [string] -or $config.mcpServers -is [array]) {
            throw "The existing mcpServers value is not a JSON object; config was not changed."
        }

        $existing = $config.mcpServers.PSObject.Properties[$serverName]
        $newEntryJson = $serverEntry | ConvertTo-Json -Depth 10 -Compress
        $oldEntryJson = if ($null -ne $existing) { $existing.Value | ConvertTo-Json -Depth 10 -Compress } else { $null }
        if ($oldEntryJson -ne $newEntryJson) {
            if (Test-Path -LiteralPath $mcpConfigPath -PathType Leaf) {
                $backup = "$mcpConfigPath.bak.$(Get-Date -Format 'yyyyMMdd-HHmmss')"
                Copy-Item -LiteralPath $mcpConfigPath -Destination $backup
                Write-Host "Backed up previous JCode MCP config to: $backup"
            }
            $config.mcpServers | Add-Member -MemberType NoteProperty -Name $serverName -Value $serverEntry -Force
            $config | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $mcpConfigPath -Encoding UTF8
        }
        Write-Host "JCode MCP config ready: $mcpConfigPath"
        Write-Host "Next check: jcode mcp test $serverName"
    } else {
        $entryPath = Join-Path $GraphRoot "jcode-mcp-entry.json"
        [pscustomobject]@{
            mcpServers = [pscustomobject]@{ $serverName = $serverEntry }
        } | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $entryPath -Encoding UTF8
        Write-Host "JCode home was not found. A ready-to-merge MCP config entry was saved to: $entryPath"
    }
}

Write-Host ""
Write-Host "Graphify is ready."
Write-Host "Graph: $graphPath"
Write-Host "The MCP tools are read-only. No learner records, Notion data, Worker, secrets or deployment were changed."
