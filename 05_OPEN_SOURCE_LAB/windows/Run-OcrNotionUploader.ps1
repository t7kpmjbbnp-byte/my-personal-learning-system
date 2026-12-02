[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][ValidatePattern('^[^\\/]+\.txt$')][string]$FileName,
 [string]$Root = "C:\SACH_TROI_OCR_AUTO",
 [string]$CredentialPath = "$env:LOCALAPPDATA\SACH_TROI_OCR\notion.credential.xml",
 [switch]$DryRun
)
$ErrorActionPreference = "Stop"
$scriptPath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\scripts\dropbox_ocr_intake.py"))
$python = Join-Path $Root "venv\Scripts\python.exe"
$resultsDirectory = Join-Path $Root "results"
if (-not (Test-Path -LiteralPath $python)) { throw "Khong tim thay Python venv: $python" }
if (-not (Test-Path -LiteralPath $scriptPath)) { throw "Khong tim thay uploader: $scriptPath" }
if (-not (Test-Path -LiteralPath (Join-Path $resultsDirectory $FileName))) { throw "Khong tim thay tep OCR: $FileName" }
if ($FileName -like "region_*.txt") { throw "Region OCR fragments trong work khong phai bao cao hoan chinh; khong duoc upload rieng." }
Write-Host "OCR final reports: $resultsDirectory"
Write-Host "OCR intermediate work: $(Join-Path $Root 'work') (khong upload region_*.txt)"
Write-Host "Upload checkpoint: $(Join-Path (Join-Path $Root 'work') 'notion_upload_state.json')"
if ($DryRun) { Write-Host "DRY RUN: khong goi Notion va khong tao upload checkpoint." }
$env:SACH_TROI_OCR_RESULTS = $resultsDirectory
$env:SACH_TROI_OCR_STATE = Join-Path (Join-Path $Root "work") "notion_upload_state.json"
$env:NOTION_OCR_QUEUE_PAGE_ID = "4295a63d-7bde-81e1-adfe-c5ebb5ae8be9"
$env:DRY_RUN = if ($DryRun) { "true" } else { "false" }
try {
 if ($DryRun) {
   Remove-Item Env:NOTION_API_TOKEN -ErrorAction SilentlyContinue
 } else {
   if (-not (Test-Path -LiteralPath $CredentialPath)) { throw "Chua co credential DPAPI. Chay Set-NotionCredential.ps1 truoc." }
   $credential = Import-Clixml -LiteralPath $CredentialPath
   $env:NOTION_API_TOKEN = $credential.GetNetworkCredential().Password
 }
 & $python $scriptPath --file $FileName
 if ($LASTEXITCODE -ne 0) { throw "Uploader ket thuc voi ma loi $LASTEXITCODE" }
} finally {
 Remove-Item Env:NOTION_API_TOKEN,Env:SACH_TROI_OCR_RESULTS,Env:SACH_TROI_OCR_STATE,Env:NOTION_OCR_QUEUE_PAGE_ID,Env:DRY_RUN -ErrorAction SilentlyContinue
}
