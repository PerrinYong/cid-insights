[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Preflight", "Inspect", "Status", "Review", "Prepare", "Research", "Backfill", "Finalize", "Compile", "Verify", "Preview")]
    [string]$Phase,

    [string]$RunId,

    [ValidateRange(1, 100)]
    [int]$Limit,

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
