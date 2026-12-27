[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Steps", "Preflight", "Inspect", "Status", "DataCompact", "Progress", "InsightRefreshProgress", "Review", "ResumeReview", "Prepare", "Research", "Backfill", "Analyze", "AnalyzeLoop", "DesktopAnalyze", "DesktopWorkerPool", "DesktopWorkers", "InsightRefresh", "InsightRefreshResume", "InsightRefreshStop", "InsightRefreshSupersede", "InsightRefreshAudit", "DesktopWorkerAdvance", "DesktopWorkerNext", "Finalize", "Compile", "MacroPrepare", "MacroResearch", "MacroFinalize", "DatabaseMigrate", "DatabaseStatus", "SubmitCurrent", "PublishOnline", "EcsPreflight", "EcsBootstrap", "EcsTlsConfigure", "ApiVerify", "CiVerify", "WebVerify", "EcsBuildApi", "EcsBuildWeb", "EcsPackage", "EcsCheck", "EcsActivate", "EcsBuild", "EcsStage", "EcsDeploy", "EcsDatabaseMigrate", "EcsStatus", "EcsSmoke", "AnalysisVerify", "ProductVerify", "Verify", "Preview")]
    [string]$Phase,

    [string]$Step,

    [ValidateSet("analysis", "product")]
    [string]$Layer,

    [ValidateSet("cn")]
    [string]$Target,

    [switch]$Json,

    [string]$RunId,

    [string]$ReleaseId,

    [string]$JobId,

    [ValidateRange(1, 10000)]
    [int]$Limit,

    [ValidateRange(1, 100)]
    [int]$BatchCount,

    [ValidateRange(1, 20)]
    [int]$WorkerCount,

    [ValidatePattern("^worker-[0-9]{2}$")]
    [string]$WorkerId,

    [string[]]$WorkerSession,

    [string[]]$ProjectId,

    [switch]$ExecuteAgent,

    [ValidateSet("weekly", "monthly", "trend", "quarterly", "topic")]
    [string]$ReportType,

    [string]$PeriodStart,

    [string]$PeriodEnd,

    [string]$Topic,

    [string]$ReviewNote,

    [string]$CompletedStep,

    [ValidateSet("success", "partial", "blocked", "failed")]
    [string]$Outcome,

    [string]$ProgressNote,

    [switch]$MigrateOnly,
    [switch]$Apply
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$controlPlane = Join-Path $PSScriptRoot "cid_insights.py"
$arguments = @($controlPlane, $Phase.ToLowerInvariant())

if ($PSBoundParameters.ContainsKey("Step")) {
    $arguments += @("--step", $Step)
}
if ($PSBoundParameters.ContainsKey("Layer")) {
    $arguments += @("--layer", $Layer)
}
if ($PSBoundParameters.ContainsKey("Target")) {
    $arguments += @("--target", $Target)
}
if ($Json) {
    $arguments += "--json"
}
if ($PSBoundParameters.ContainsKey("RunId")) {
    $arguments += @("--run-id", $RunId)
}
if ($PSBoundParameters.ContainsKey("ReleaseId")) {
    $arguments += @("--release-id", $ReleaseId)
}
if ($PSBoundParameters.ContainsKey("JobId")) {
    $arguments += @("--job-id", $JobId)
}
if ($PSBoundParameters.ContainsKey("Limit")) {
    $arguments += @("--limit", $Limit.ToString())
}
if ($PSBoundParameters.ContainsKey("BatchCount")) {
    $arguments += @("--batch-count", $BatchCount.ToString())
}
if ($PSBoundParameters.ContainsKey("WorkerCount")) {
    $arguments += @("--worker-count", $WorkerCount.ToString())
}
if ($PSBoundParameters.ContainsKey("WorkerId")) {
    $arguments += @("--worker-id", $WorkerId)
}
if ($PSBoundParameters.ContainsKey("WorkerSession")) {
    foreach ($workerBinding in $WorkerSession) {
        $arguments += @("--worker-session", $workerBinding)
    }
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
if ($PSBoundParameters.ContainsKey("ReviewNote")) {
    $arguments += @("--review-note", $ReviewNote)
}
if ($PSBoundParameters.ContainsKey("CompletedStep")) {
    $arguments += @("--completed-step", $CompletedStep)
}
if ($PSBoundParameters.ContainsKey("Outcome")) {
    $arguments += @("--outcome", $Outcome)
}
if ($PSBoundParameters.ContainsKey("ProgressNote")) {
    $arguments += @("--progress-note", $ProgressNote)
}
if ($MigrateOnly) {
    $arguments += "--migrate-only"
}
if ($Apply) {
    $arguments += "--apply"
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
