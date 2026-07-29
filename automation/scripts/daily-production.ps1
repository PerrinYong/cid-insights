[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Inspect", "Prepare", "Finalize", "Verify", "Preview")]
    [string]$Phase,

    [string]$RunId = (Get-Date -Format "yyyy-MM-dd")
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$previousLocation = Get-Location

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Command,

        [Parameter(Mandatory = $true)]
        [string[]]$Arguments
    )

    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $Command $($Arguments -join ' ')"
    }
}

function Read-RunInspection {
    $inspectionJson = & uv run python -m cid_insights inspect-runs --active-only
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to inspect existing runs."
    }
    return $inspectionJson | ConvertFrom-Json
}

try {
    Set-Location $repositoryRoot

    switch ($Phase) {
        "Inspect" {
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "inspect-runs", "--active-only"
            )
        }

        "Prepare" {
            $baselinePath = Join-Path $repositoryRoot "data\current\source-snapshot.json"
            if (-not (Test-Path -LiteralPath $baselinePath -PathType Leaf)) {
                throw "Incremental baseline is missing. Run 'uv run python -m cid_insights bootstrap-baseline' once as the owner."
            }

            $inspection = Read-RunInspection
            if (-not $inspection.safe_to_start_daily_run) {
                throw "A new daily run is not safe. Run the Inspect phase and resolve the reported active run or operator issue."
            }

            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "prepare-run",
                "--run-id", $RunId,
                "--sources", "config/sources/sources.json",
                "--identity-decisions", "config/identity/project-decisions.json",
                "--baseline", "data/current/source-snapshot.json"
            )
        }

        "Finalize" {
            $summaryReady = $false
            $runDirectory = "data/runs/$RunId"
            if (-not (Test-Path -LiteralPath $runDirectory -PathType Container)) {
                throw "Run directory does not exist: $runDirectory"
            }

            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "process-run", "--run-directory", $runDirectory
            )

            $inspection = Read-RunInspection
            $run = $inspection.runs | Where-Object { $_.run_id -eq $RunId } | Select-Object -First 1
            if ($null -eq $run) {
                Write-Host "Run $RunId is already complete."
                $summaryReady = $true
            }
            else {
                switch ($run.recommended_action) {
                    "publish" {
                        Invoke-Checked "uv" @(
                            "run", "python", "-m", "cid_insights",
                            "publish-run", "--run-directory", $runDirectory
                        )
                        $summaryReady = $true
                    }
                    "research" {
                        Write-Host "Run $RunId still has pending research jobs. The next local ChatGPT task should continue this run."
                    }
                    "review" {
                        throw "Run $RunId requires human review. Inspect data/runs/$RunId/review-queue before publishing."
                    }
                    "repair" {
                        throw "Run $RunId requires operator repair. Run the Inspect phase for the recorded issues."
                    }
                    default {
                        throw "Run $RunId cannot be finalized from action '$($run.recommended_action)'."
                    }
                }
            }

            if ($summaryReady) {
                Invoke-Checked "uv" @(
                    "run", "python", "-m", "cid_insights",
                    "render-readme-summary"
                )
            }
        }

        "Verify" {
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "render-readme-summary", "--check"
            )
            Invoke-Checked "uv" @("run", "ruff", "check", "apps/pipeline/src", "apps/pipeline/tests")
            Invoke-Checked "uv" @("run", "ruff", "format", "--check", "apps/pipeline/src", "apps/pipeline/tests")
            Invoke-Checked "uv" @("run", "pytest", "-q")
            Invoke-Checked "npm" @("--prefix", "apps/web", "test")
            Invoke-Checked "npm" @("--prefix", "apps/web", "run", "typecheck")
            Invoke-Checked "npm" @("--prefix", "apps/web", "run", "build")
            Invoke-Checked "npm" @("--prefix", "apps/web", "run", "test:e2e")
        }

        "Preview" {
            Write-Host "Starting the local product preview. Stop it with Ctrl+C."
            Invoke-Checked "npm" @(
                "--prefix", "apps/web", "run", "dev", "--",
                "--host", "127.0.0.1"
            )
        }
    }
}
finally {
    Set-Location $previousLocation
}
