param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet(
        "capture-source",
        "capture-raw",
        "raw",
        "normalized",
        "project-insight",
        "publication",
        "macro-insight"
    )]
    [string]$Kind,

    [Parameter(Position = 1)]
    [string]$Path,

    [string]$IdempotencyKey
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$arguments = @("run", "cid-insights-upload", $Kind)
if ($Kind -notin @("capture-raw", "capture-source")) {
    if (-not $Path) {
        throw "Path is required for upload kind '$Kind'."
    }
    $arguments += $Path
}
if ($IdempotencyKey) {
    $arguments += @("--idempotency-key", $IdempotencyKey)
}

Push-Location $repositoryRoot
try {
    & uv @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "CID upload failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
