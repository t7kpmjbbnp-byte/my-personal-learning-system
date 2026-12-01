[CmdletBinding()]
param([string]$CredentialPath = "$env:LOCALAPPDATA\SACH_TROI_OCR\notion.credential.xml")
$ErrorActionPreference = "Stop"
$directory = Split-Path -Parent $CredentialPath
New-Item -ItemType Directory -Force -Path $directory | Out-Null
Write-Host "Nhap Notion integration token. Token duoc ma hoa bang Windows DPAPI cho tai khoan nay."
$secureToken = Read-Host "Notion API token" -AsSecureString
if ($secureToken.Length -lt 20) { throw "Token qua ngan hoac rong; khong luu." }
[PSCredential]::new("NOTION_API_TOKEN", $secureToken) | Export-Clixml -LiteralPath $CredentialPath -Force
Write-Host "Da luu credential DPAPI tai: $CredentialPath"
Write-Host "Chi tai khoan Windows nay tren may nay giai ma duoc. Khong dong bo tep nay len Dropbox/Git."
