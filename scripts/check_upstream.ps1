<#
.SYNOPSIS
    Fetches origin and upstream for all tracked keycap forks and reports divergence.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ParentDir = Split-Path -Parent $RepoRoot
$ManifestPath = Join-Path $PSScriptRoot "repos.json"
$ReposDir = Join-Path $RepoRoot "repos"

if (-not (Test-Path -LiteralPath $ManifestPath)) {
    throw "Manifest not found: $ManifestPath"
}

$repos = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json

foreach ($repo in $repos) {
    $watchUpstream = if ($null -ne $repo.PSObject.Properties['watch_upstream']) { [bool]$repo.watch_upstream } else { $true }
    if (-not $watchUpstream) {
        Write-Host "`nSkipping $($repo.name) (watch_upstream=false)" -ForegroundColor DarkGray
        continue
    }

    $siblingPath = Join-Path $ParentDir $repo.name
    $junctionPath = Join-Path $ReposDir $repo.name

    $targetPath = if (Test-Path -LiteralPath $siblingPath) {
        $siblingPath
    } elseif (Test-Path -LiteralPath $junctionPath) {
        $junctionPath
    } else {
        Write-Warning "$($repo.name) not found locally. Run scripts/setup_repos.ps1 first."
        continue
    }

    Write-Host "`n=== $($repo.name) ($($repo.default_branch)) ===" -ForegroundColor Cyan

    & git -C $targetPath fetch origin --quiet
    if ($LASTEXITCODE -ne 0) { throw "git fetch origin failed for $($repo.name)" }

    & git -C $targetPath fetch upstream --quiet
    if ($LASTEXITCODE -ne 0) { throw "git fetch upstream failed for $($repo.name)" }

    $currentBranch = (& git -C $targetPath rev-parse --abbrev-ref HEAD).Trim()
    $dirty = (& git -C $targetPath status --porcelain)
    $worktreeState = if ($dirty) { "dirty" } else { "clean" }

    $branch = $repo.default_branch
    $countsRaw = (& git -C $targetPath rev-list --left-right --count "origin/$branch...upstream/$branch").Trim()
    $parts = $countsRaw -split "\s+"
    $forkOnly = [int]$parts[0]
    $upstreamNew = [int]$parts[1]

    Write-Host "Path:          $targetPath"
    Write-Host "Checked out:   $currentBranch ($worktreeState)"
    Write-Host "Upstream new:  $upstreamNew commit(s) ahead of origin/$branch"
    Write-Host "Fork only:     $forkOnly commit(s) ahead of upstream/$branch"

    if ($upstreamNew -gt 0) {
        Write-Host "New upstream commits (up to 15):" -ForegroundColor Yellow
        & git -C $targetPath log --oneline -n 15 "origin/$branch..upstream/$branch"
    } else {
        Write-Host "Status:        Up to date with upstream/$branch" -ForegroundColor Green
    }
}
