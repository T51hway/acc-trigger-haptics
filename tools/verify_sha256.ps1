$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rootFull = [System.IO.Path]::GetFullPath($root)
$manifest = Join-Path $root "SHA256SUMS.txt"

if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
    Write-Host "[FAIL] SHA256SUMS.txt not found next to this script."
    exit 1
}

try {
    $lines = [System.IO.File]::ReadAllLines($manifest, [System.Text.Encoding]::UTF8)
} catch {
    Write-Host "[FAIL] Could not read SHA256SUMS.txt: $($_.Exception.Message)"
    exit 1
}

$failed = 0
$checked = 0
foreach ($line in $lines) {
    $trim = $line.Trim()
    if ($trim.Length -eq 0 -or $trim.StartsWith("#")) { continue }
    if ($trim -notmatch '^([0-9A-Fa-f]{64})  (.+)$') {
        Write-Host "[FAIL] Invalid manifest line: $trim"
        $failed = 1
        continue
    }
    $expected = $Matches[1].ToLowerInvariant()
    $relative = $Matches[2].Trim()
    $candidate = Join-Path $rootFull ($relative -replace '/', [System.IO.Path]::DirectorySeparatorChar)
    $full = [System.IO.Path]::GetFullPath($candidate)
    $prefix = $rootFull.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
    if (-not $full.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        Write-Host "[FAIL] Path escapes package root: $relative"
        $failed = 1
        continue
    }
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) {
        Write-Host "[MISSING] $relative"
        $failed = 1
        continue
    }
    $actual = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        Write-Host "[MISMATCH] $relative"
        Write-Host "  expected $expected"
        Write-Host "  actual   $actual"
        $failed = 1
    } else {
        $checked++
    }
}

if ($failed -ne 0) {
    Write-Host "Result: FAILED"
    exit 1
}
if ($checked -eq 0) {
    Write-Host "[FAIL] SHA256SUMS.txt has no file entries."
    exit 1
}
Write-Host "Result: OK ($checked files verified)"
exit 0
