<#
.SYNOPSIS
    Bootstraps sibling fork clones and gitignored Windows directory junctions under repos/.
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

if (-not (Test-Path -LiteralPath $ReposDir)) {
    New-Item -ItemType Directory -Path $ReposDir | Out-Null
}

$repos = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json

foreach ($repo in $repos) {
    $siblingPath = Join-Path $ParentDir $repo.name
    $forkUrl = "https://github.com/$($repo.fork).git"
    $watchUpstream = if ($null -ne $repo.PSObject.Properties['watch_upstream']) { [bool]$repo.watch_upstream } else { $true }

    Write-Host "=== $($repo.name) ($($repo.license)) ===" -ForegroundColor Cyan

    if (-not (Test-Path -LiteralPath $siblingPath)) {
        Write-Host "Cloning $forkUrl -> $siblingPath"
        $cloneArgs = @("clone")
        if ($repo.recurse_submodules -eq $true) {
            $cloneArgs += "--recurse-submodules"
        }
        $cloneArgs += @($forkUrl, $siblingPath)
        & git @cloneArgs
        if ($LASTEXITCODE -ne 0) {
            throw "git clone failed for $($repo.name) (exit code $LASTEXITCODE)"
        }
    } else {
        Write-Host "Sibling clone exists: $siblingPath"
    }

    if ($watchUpstream -and $null -ne $repo.PSObject.Properties['upstream'] -and $repo.upstream) {
        $upstreamUrl = "https://github.com/$($repo.upstream).git"
        $remotes = & git -C $siblingPath remote
        if ($LASTEXITCODE -ne 0) {
            throw "git remote failed for $($repo.name)"
        }

        if ($remotes -contains "upstream") {
            $currentUpstream = (& git -C $siblingPath remote get-url upstream).Trim()
            if ($currentUpstream -ne $upstreamUrl) {
                Write-Host "Updating upstream remote -> $upstreamUrl"
                & git -C $siblingPath remote set-url upstream $upstreamUrl
                if ($LASTEXITCODE -ne 0) { throw "Failed to update upstream remote for $($repo.name)" }
            }
        } else {
            Write-Host "Adding upstream remote -> $upstreamUrl"
            & git -C $siblingPath remote add upstream $upstreamUrl
            if ($LASTEXITCODE -ne 0) { throw "Failed to add upstream remote for $($repo.name)" }
        }

        Write-Host "Fetching upstream..."
        & git -C $siblingPath fetch upstream
        if ($LASTEXITCODE -ne 0) {
            throw "git fetch upstream failed for $($repo.name)"
        }
    } else {
        Write-Host "Skipping upstream remote setup (watch_upstream=false)."
    }

    $junctionPath = Join-Path $ReposDir $repo.name
    if (-not (Test-Path -LiteralPath $junctionPath)) {
        Write-Host "Creating directory junction: $junctionPath -> $siblingPath"
        New-Item -ItemType Junction -Path $junctionPath -Target $siblingPath | Out-Null
    } else {
        Write-Host "Junction exists: $junctionPath"
    }
}

Write-Host "`nSetup complete. All sibling repositories and junctions are ready." -ForegroundColor Green
