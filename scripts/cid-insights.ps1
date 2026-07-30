[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Preflight", "Inspect", "Status", "Review", "Prepare", "Research", "Backfill", "Analyze", "Finalize", "Compile", "MacroPrepare", "MacroResearch", "MacroFinalize", "DatabaseMigrate", "DatabaseSync", "DatabaseStatus", "Verify", "Preview")]
    [string]$Phase,

    [string]$RunId,

    [ValidateRange(1, 100)]
    [int]$Limit,

    [string[]]$ProjectId,

    [switch]$ExecuteAgent,

    [ValidateSet("weekly", "monthly", "quarterly", "topic")]
    [string]$ReportType,

    [string]$PeriodStart,

    [string]$PeriodEnd,

    [string]$Topic
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$controlPlane = Join-Path $PSScriptRoot "cid_insights.py"
$arguments = @($controlPlane, $Phase.ToLowerInvariant())

if ($PSBoundParameters.ContainsKey("RunId")) {
    $arguments += @("--run-id", $RunId)
}
if ($PSBoundParameters.ContainsKey("Limit")) {
    $arguments += @("--limit", $Limit.ToString())
}
if ($ExecuteAgent) {
    $arguments += "--execute-agent"
}
if ($PSBoundParameters.ContainsKey("ProjectId")) {
    foreach ($selectedProjectId in $ProjectId) {
        $arguments += @("--project-id", $selectedProjectId)
    }
}
if ($PSBoundParameters.ContainsKey("ReportType")) {
    $arguments += @("--report-type", $ReportType)
}
if ($PSBoundParameters.ContainsKey("PeriodStart")) {
    $arguments += @("--period-start", $PeriodStart)
}
if ($PSBoundParameters.ContainsKey("PeriodEnd")) {
    $arguments += @("--period-end", $PeriodEnd)
}
if ($PSBoundParameters.ContainsKey("Topic")) {
    $arguments += @("--topic", $Topic)
}

Push-Location $repositoryRoot
try {
    & uv run python @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "CID Insights control plane failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
