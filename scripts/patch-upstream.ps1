# Apply Pocket Studio TW build-environment patches to a fresh upstream
# Pocket Monitor checkout. Only build-script path discovery is changed;
# no upstream source code is modified in this stage.
#
# Upstream build-tauri-release.ps1 assumes a developer machine:
#   - Visual Studio 2022 *BuildTools* under "Program Files (x86)"
# GitHub windows-latest runners ship Visual Studio Enterprise under
# "Program Files". This patch widens the MSVC search to all editions.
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
# Pocket Studio TW patch: find MSVC in any VS2022 edition / install root
# (GitHub windows-latest has Enterprise under "Program Files").
$msvcRoot = @(
    'C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Tools\MSVC',
    'C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Tools\MSVC',
    'C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Tools\MSVC',
    'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC'
) | Where-Object { Test-Path $_ } | ForEach-Object {
    Get-ChildItem $_ -Directory | Sort-Object Name -Descending | Select-Object -First 1
} | Select-Object -First 1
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

Write-Host 'Patch step done.'
