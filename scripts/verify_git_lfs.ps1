[CmdletBinding()]
param(
    [ValidateRange(10485760, 1073741824)]
    [long]$SizeBytes = 10485760
)

$ErrorActionPreference = "Stop"

function Invoke-Git {
    param([Parameter(Mandatory)][string[]]$Arguments)

    $output = & git @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "git $($Arguments -join ' ') failed:`n$($output -join "`n")"
    }
    return $output
}

$repoRoot = (Invoke-Git -Arguments @("rev-parse", "--show-toplevel") | Select-Object -First 1).Trim()
$relativePath = "data/cases/.lfs-probe/probe.png"
$probePath = Join-Path -Path $repoRoot -ChildPath $relativePath
$probeDirectory = Split-Path -Parent $probePath
$wasStaged = $false

if (Test-Path -LiteralPath $probePath) {
    throw "Refusing to overwrite existing probe path: $probePath"
}

try {
    $null = Invoke-Git -Arguments @("lfs", "version")
    $filterResult = Invoke-Git -Arguments @("check-attr", "filter", "--", $relativePath)
    if (($filterResult -join "`n") -notmatch "filter:\s+lfs$") {
        throw "$relativePath is not covered by a Git LFS filter."
    }

    New-Item -ItemType Directory -Path $probeDirectory -Force | Out-Null
    $stream = [System.IO.File]::Open(
        $probePath,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::None
    )
    try {
        $stream.SetLength($SizeBytes)
    }
    finally {
        $stream.Dispose()
    }

    $actualHash = (Get-FileHash -LiteralPath $probePath -Algorithm SHA256).Hash.ToLowerInvariant()
    $null = Invoke-Git -Arguments @("add", "--", $relativePath)
    $wasStaged = $true
    $pointer = (Invoke-Git -Arguments @("show", ":$relativePath")) -join "`n"

    if ($pointer -notmatch "version https://git-lfs.github.com/spec/v1") {
        throw "The staged object is not a Git LFS pointer."
    }
    if ($pointer -notmatch "oid sha256:([0-9a-f]{64})") {
        throw "The staged Git LFS pointer has no SHA-256 object ID."
    }
    $pointerHash = $Matches[1]
    if ($pointer -notmatch "size ([0-9]+)") {
        throw "The staged Git LFS pointer has no size."
    }
    $pointerSize = [long]$Matches[1]

    if ($pointerHash -ne $actualHash) {
        throw "Git LFS pointer hash does not match the probe file."
    }
    if ($pointerSize -ne $SizeBytes) {
        throw "Git LFS pointer size $pointerSize does not match $SizeBytes."
    }

    [PSCustomObject]@{
        Status       = "PASS"
        ProbePath    = $relativePath
        SizeBytes    = $SizeBytes
        Sha256       = $actualHash
        Filter       = "lfs"
        PointerValid = $true
    }
}
finally {
    if ($wasStaged) {
        $null = Invoke-Git -Arguments @("restore", "--staged", "--", $relativePath)
    }
    if (Test-Path -LiteralPath $probePath) {
        Remove-Item -LiteralPath $probePath -Force
    }
    if (
        (Test-Path -LiteralPath $probeDirectory) -and
        -not (Get-ChildItem -LiteralPath $probeDirectory -Force | Select-Object -First 1)
    ) {
        Remove-Item -LiteralPath $probeDirectory
    }
}
