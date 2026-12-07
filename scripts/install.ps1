<#
.SYNOPSIS
  Install the cursor-miaoda-driver skill into Cursor and check its dependencies.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts/install.ps1
  powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -Project F:\my-app   # also copy the rule template
#>
param(
  [string]$Target = (Join-Path $HOME ".cursor\skills"),
  [string]$Project = "",
  [switch]$Force
)

$ErrorActionPreference = "Stop"
$Name = "cursor-miaoda-driver"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Source = Join-Path $RepoRoot "skills\$Name"
$Dest = Join-Path $Target $Name
$Version = (Get-Content (Join-Path $RepoRoot "VERSION") -Raw).Trim()

function Ok($msg)   { Write-Host "[ok]   $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "[warn] $msg" -ForegroundColor Yellow }

if (Test-Path $Dest) {
  $installed = ""
  $marker = Join-Path $Dest "VERSION"
  if (Test-Path $marker) { $installed = (Get-Content $marker -Raw).Trim() }
  if ($installed -eq $Version -and -not $Force) {
    Ok "$Name $Version already installed at $Dest (use -Force to reinstall)"
  } else {
    Warn "replacing $Name $installed -> $Version at $Dest"
    Remove-Item -Recurse -Force $Dest
  }
}
if (-not (Test-Path $Dest)) {
  New-Item -ItemType Directory -Force -Path $Target | Out-Null
  Copy-Item -Recurse $Source $Dest
  Set-Content -Path (Join-Path $Dest "VERSION") -Value $Version -Encoding ascii
  Ok "installed $Name $Version to $Dest"
}

if ($Project) {
  $rulesDir = Join-Path $Project ".cursor\rules"
  New-Item -ItemType Directory -Force -Path $rulesDir | Out-Null
  Copy-Item -Force (Join-Path $RepoRoot "rules\miaoda-driver.mdc") $rulesDir
  Ok "rule template copied to $rulesDir"
}

# Dependencies
$lark = Get-Command lark-cli -ErrorAction SilentlyContinue
if ($lark) {
  Ok ("lark-cli " + ((& lark-cli --version) -join " "))
} else {
  Warn "lark-cli not found: install it (npm install -g @larksuite/cli) and re-run"
}
if (Get-Command git -ErrorAction SilentlyContinue) { Ok "git available" } else { Warn "git not found" }
if (Get-Command python -ErrorAction SilentlyContinue) { Ok "python available" } else { Warn "python not found (needed for miaoda_push.py)" }

$skillRoots = @(
  (Join-Path $HOME ".cursor\skills"),
  (Join-Path $HOME ".agents\skills"),
  ".agents\skills",
  ".cursor\skills"
)
foreach ($dep in @("lark-apps", "lark-shared")) {
  $found = $skillRoots | Where-Object { Test-Path (Join-Path $_ "$dep\SKILL.md") } | Select-Object -First 1
  if ($found) {
    Ok "$dep skill found in $found"
  } elseif ($lark) {
    $note = if ($dep -eq "lark-apps") { " (embedded copy has no creative-design assets)" } else { "" }
    Warn "$dep skill not installed; the skill will fall back to 'lark-cli skills read $dep'$note"
  } else {
    Warn "$dep skill not installed"
  }
}

if ($lark) {
  $status = (& lark-cli auth status 2>$null) -join "`n"
  try {
    $user = ($status | ConvertFrom-Json).identities.user
    if ($user.available) { Ok "lark-cli user identity ready" }
    else { Warn "lark-cli user identity missing: run 'lark-cli auth login --domain apps'" }
  } catch {
    Warn "could not parse 'lark-cli auth status'"
  }
}
