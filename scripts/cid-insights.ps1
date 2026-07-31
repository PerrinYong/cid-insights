[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Steps", "Preflight", "Inspect", "Status", "Review", "Prepare", "Research", "Backfill", "Analyze", "AnalyzeLoop", "DesktopAnalyze", "Finalize", "Compile", "MacroPrepare", "MacroResearch", "MacroFinalize", "MacroApprove", "DatabaseMigrate", "DatabaseStatus", "SubmitCurrent", "PublishOnline", "Verify", "Preview")]
    [string]$Phase,

    [string]$Step,

    [switch]$Json,

    [string]$RunId,

    [ValidateRange(1, 100)]
    [int]$Limit,

    [ValidateRange(1, 100)]
    [int]$BatchCount,

    [string[]]$ProjectId,

    [switch]$ExecuteAgent,

    [ValidateSet("weekly", "monthly", "trend", "quarterly", "topic")]
    [string]$ReportType,

    [string]$PeriodStart,

    [string]$PeriodEnd,

    [string]$Topic,

    [string]$Reviewer,

    [string]$ReviewNote
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$controlPlane = Join-Path $PSScriptRoot "cid_insights.py"
$arguments = @($controlPlane, $Phase.ToLowerInvariant())

if ($PSBoundParameters.ContainsKey("Step")) {
    $arguments += @("--step", $Step)
}
if ($Json) {
    $arguments += "--json"
}
if ($PSBoundParameters.ContainsKey("RunId")) {
    $arguments += @("--run-id", $RunId)
}
if ($PSBoundParameters.ContainsKey("Limit")) {
    $arguments += @("--limit", $Limit.ToString())
}
if ($PSBoundParameters.ContainsKey("BatchCount")) {
    $arguments += @("--batch-count", $BatchCount.ToString())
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
if ($PSBoundParameters.ContainsKey("Reviewer")) {
    $arguments += @("--reviewer", $Reviewer)
}
if ($PSBoundParameters.ContainsKey("ReviewNote")) {
    $arguments += @("--review-note", $ReviewNote)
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
