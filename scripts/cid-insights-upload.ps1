param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet(
        "capture-source",
        "capture-raw",
        "raw",
        "normalized",
        "project-insight",
        "analytics",
        "report",
        "web-release",
        "publication",
        "macro-insight"
    )]
    [string]$Kind,

    [Parameter(Position = 1)]
    [string]$Path,

    [string]$IdempotencyKey,

    [ValidateSet("current", "weekly", "monthly", "trend", "quarterly", "topic")]
    [string]$RunType,

    [string]$PeriodStart,

    [string]$PeriodEnd,

    [string]$AnalyticsRunId,

    [string[]]$ReportId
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
if ($RunType) {
    $arguments += @("--run-type", $RunType)
}
if ($PeriodStart) {
    $arguments += @("--period-start", $PeriodStart)
}
if ($PeriodEnd) {
    $arguments += @("--period-end", $PeriodEnd)
}
if ($AnalyticsRunId) {
    $arguments += @("--analytics-run-id", $AnalyticsRunId)
}
foreach ($selectedReportId in $ReportId) {
    $arguments += @("--report-id", $selectedReportId)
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
