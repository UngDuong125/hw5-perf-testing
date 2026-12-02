# Usage: powershell -File scripts/post_issues.ps1 [-DryRun]
# Needs: gh installed and `gh auth login` done. Posts docs/issues/*.md to the repo below, then comments on #5.
param([switch]$DryRun)
$repo = "UngDuong125/eshop-sut"
$gh = "C:\Program Files\GitHub CLI\gh.exe"
$dir = Join-Path (Split-Path $PSScriptRoot -Parent) "docs\issues"
if (-not $DryRun) { & $gh auth status; if ($LASTEXITCODE -ne 0) { Write-Error "Run: gh auth login"; exit 1 } }
foreach ($n in 1..6) {
  $title = (Get-Content "$dir\$n.title" -Raw -Encoding UTF8).Trim()
  if ($DryRun) { "WOULD CREATE: $title"; continue }
  & $gh issue create --repo $repo --title $title --body-file "$dir\$n.md"
}
if ($DryRun) { "WOULD COMMENT on #5"; exit 0 }
& $gh issue comment 5 --repo $repo --body-file "$dir\comment-5.md"
