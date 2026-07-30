[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Preflight", "Inspect", "Status", "Review", "Prepare", "Research", "Backfill", "Analyze", "Finalize", "Compile", "DatabaseMigrate", "DatabaseSync", "DatabaseStatus", "Verify", "Preview")]
    [string]$Phase,

    [string]$RunId,

    [ValidateRange(1, 100)]
    [int]$Limit,

    [string[]]$ProjectId,

    [switch]$ExecuteAgent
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
