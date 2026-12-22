# Apply Pocket Studio TW patches to a fresh upstream Pocket Monitor
# checkout: build-script path discovery (below), then the phase-2 UI
# increment (one-click home hero + zh-TW copy) driven by
# overlay/pocket-studio/ui/replacements.json. Anchors in the manifest are
# verbatim upstream strings; matching is newline-format insensitive and
# idempotent, and a missing anchor fails the build loudly instead of
# silently shipping an unpatched UI.
#
# Upstream build-tauri-release.ps1 assumes a developer machine:
#   - Visual Studio 2022 *BuildTools* under "Program Files (x86)"
# GitHub windows-latest may ship a newer VS (2026/18.x) under
# "Program Files". This patch widens the MSVC search to any
# version / edition under both install roots.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$UpstreamDir
)

$ErrorActionPreference = 'Stop'

$script = Join-Path $UpstreamDir 'Apps\Desktop\build-tauri-release.ps1'
if (-not (Test-Path $script)) { throw "Upstream build script not found: $script" }

$text = (Get-Content $script -Raw) -replace "`r`n", "`n"

$old = @'
$msvcRoot = Get-ChildItem 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC' -Directory |
    Sort-Object Name -Descending | Select-Object -First 1
'@

$new = @'
# Pocket Studio TW patch: find MSVC under any VS version / edition.
# windows-latest may ship VS2026 (18.x) instead of VS2022, so do not
# hardcode year or edition: wildcard both install roots.
$msvcRoot = @(
    'C:\Program Files\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*',
    'C:\Program Files (x86)\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*',
    'C:\Program Files\Microsoft Visual Studio\*\VC\Tools\MSVC\*',
    'C:\Program Files (x86)\Microsoft Visual Studio\*\VC\Tools\MSVC\*'
) | ForEach-Object {
    Get-ChildItem $_ -Directory -ErrorAction SilentlyContinue
} | Sort-Object Name -Descending | Select-Object -First 1
if (-not $msvcRoot) {
    foreach ($vsRoot in 'C:\Program Files\Microsoft Visual Studio', 'C:\Program Files (x86)\Microsoft Visual Studio') {
        Write-Host "MSVC search: $vsRoot exists=$(Test-Path $vsRoot)"
        if (Test-Path $vsRoot) {
            Get-ChildItem $vsRoot -Directory -Recurse -Depth 2 -ErrorAction SilentlyContinue |
                ForEach-Object { Write-Host "  $($_.FullName)" }
        }
    }
}
'@

$old = $old -replace "`r`n", "`n"
$new = $new -replace "`r`n", "`n"

if ($text.Contains($new)) {
    Write-Host 'MSVC discovery patch already applied, skipping.'
}
elseif ($text.Contains($old)) {
    $text = $text.Replace($old, $new)
    Set-Content -Path $script -Value $text -Encoding utf8
    Write-Host 'Applied MSVC discovery patch to build-tauri-release.ps1'
}
else {
    throw 'Expected MSVC discovery block not found in build-tauri-release.ps1. Upstream may have changed; update scripts/patch-upstream.ps1.'
}

# --- Phase 2 UI increment: overlay copies + manifest replacements ---
$repoRoot = Split-Path $PSScriptRoot -Parent
$manifestPath = Join-Path $repoRoot 'overlay\pocket-studio\ui\replacements.json'
if (-not (Test-Path $manifestPath)) { throw "UI patch manifest not found: $manifestPath" }
$manifest = Get-Content $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json

foreach ($copy in $manifest.copies) {
    $src = Join-Path $repoRoot ($copy.from -replace '/', '\')
    $dst = Join-Path $UpstreamDir ($copy.to -replace '/', '\')
    if (-not (Test-Path $src)) { throw "Overlay file not found: $src" }
    $dstDir = Split-Path $dst -Parent
    if (-not (Test-Path $dstDir)) { New-Item -ItemType Directory -Force -Path $dstDir | Out-Null }
    Copy-Item $src $dst -Force
    Write-Host "Copied overlay $($copy.from) -> $($copy.to)"
}

$texts = @{}
$paths = @{}
$applied = 0
$skipped = 0
foreach ($r in $manifest.replacements) {
    $rel = $r.file
    if (-not $texts.ContainsKey($rel)) {
        $path = Join-Path $UpstreamDir ($rel -replace '/', '\')
        if (-not (Test-Path $path)) { throw "Upstream file not found for UI patch: $path" }
        $paths[$rel] = $path
        $texts[$rel] = (Get-Content $path -Raw -Encoding utf8) -replace "`r`n", "`n"
    }
    $old = $r.old -replace "`r`n", "`n"
    $new = $r.new -replace "`r`n", "`n"
    # Insertion patches keep the anchor inside $new, so for those check
    # $new first or they would re-apply on every run. Plain replacements
    # check $old first: their short $new may already appear elsewhere.
    if ($r.insert -and $texts[$rel].Contains($new)) {
        $skipped++
    }
    elseif ($texts[$rel].Contains($old)) {
        $texts[$rel] = $texts[$rel].Replace($old, $new)
        $applied++
    }
    elseif ($texts[$rel].Contains($new)) {
        $skipped++
    }
    else {
        $preview = $old.Substring(0, [Math]::Min(80, $old.Length))
        throw "UI patch anchor not found in ${rel}: $preview ... Upstream may have changed; update overlay/pocket-studio/ui/replacements.json."
    }
}
foreach ($rel in $texts.Keys) {
    [System.IO.File]::WriteAllText($paths[$rel], $texts[$rel], [System.Text.UTF8Encoding]::new($false))
}
Write-Host "UI patch: $applied replacements applied, $skipped already present, $($texts.Count) files touched."

Write-Host 'Patch step done.'
