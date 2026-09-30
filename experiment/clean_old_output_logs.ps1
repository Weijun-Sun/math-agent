param([switch]$Execute)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\output')).Path.TrimEnd('\')
$cutoff = [datetime]'2026-09-28'

# Keep a run when it has at least one numbered solve event written on or after the cutoff.
$keep = @(
    Get-ChildItem -LiteralPath $root -Directory | Where-Object {
        @(Get-ChildItem -LiteralPath $_.FullName -File | Where-Object {
            $_.Name -match '^\d+\.events\.jsonl$' -and $_.LastWriteTime -ge $cutoff
        }).Count -gt 0
    } | Select-Object -ExpandProperty Name
)
$remove = @(Get-ChildItem -LiteralPath $root -Force | Where-Object { $_.Name -notin $keep })

foreach ($item in $remove) {
    $resolved = (Resolve-Path -LiteralPath $item.FullName).Path
    if ([IO.Path]::GetDirectoryName($resolved) -ne $root -or
        ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unsafe deletion target: $resolved"
    }
    if ($item.PSIsContainer) {
        $links = @(Get-ChildItem -LiteralPath $resolved -Recurse -Force -Attributes ReparsePoint)
        if ($links.Count -gt 0) { throw "Reparse point below deletion target: $resolved" }
    }
}

Write-Host "Keep $($keep.Count) solve-log directories:" 
$keep | Sort-Object | ForEach-Object { Write-Host "  $_" }
Write-Host "Remove $($remove.Count) other top-level entries:" 
$remove | ForEach-Object { Write-Host "  $($_.Name)" }

if (-not $Execute) {
    Write-Host 'Preview only. Re-run with -Execute to delete the listed entries.'
    return
}

foreach ($item in $remove) {
    Remove-Item -LiteralPath $item.FullName -Recurse -Force
}
Write-Host "Done. Retained $($keep.Count) solve-log directories."
