[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Preflight", "Inspect", "Status", "Review", "Prepare", "Research", "Backfill", "Finalize", "Compile", "Verify", "Preview")]
    [string]$Phase,

    [string]$RunId = (Get-Date -Format "yyyy-MM-dd"),

    [ValidateRange(1, 100)]
    [int]$Limit,

    [switch]$ExecuteAgent
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$previousLocation = Get-Location
$dailySchedulePath = Join-Path $repositoryRoot "config\schedules\daily.json"
$dailySchedule = Get-Content -LiteralPath $dailySchedulePath -Raw | ConvertFrom-Json
$configuredResearchBudget = [int]$dailySchedule.research_budget_per_cycle
if ($configuredResearchBudget -lt 1) {
    throw "config/schedules/daily.json must define a positive research_budget_per_cycle."
}
$backfillSelectionStrategy = [string]$dailySchedule.automatic_backfill.selection_strategy
if ($backfillSelectionStrategy -notin @("recent_first", "stable_sample", "trend_balanced")) {
    throw "config/schedules/daily.json defines an unsupported automatic backfill selection strategy."
}
$effectiveResearchLimit = if ($PSBoundParameters.ContainsKey("Limit")) {
    $Limit
}
else {
    $configuredResearchBudget
}
if ($ExecuteAgent -and $Phase -ne "Research") {
    throw "-ExecuteAgent is only valid with -Phase Research."
}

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

function Read-AnalysisCoverage {
    $coverageJson = & uv run python -m cid_insights inspect-coverage
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to inspect formal Insight coverage."
    }
    return $coverageJson | ConvertFrom-Json
}

function Invoke-CodexResearch {
    param(
        [Parameter(Mandatory = $true)]
        [string]$HandoffPath
    )

    $codexCommand = Get-Command "codex" -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $codexCommand) {
        throw "Codex CLI is unavailable. Install or expose 'codex', then retry; the generated manual handoff remains at $HandoffPath."
    }

    $agentSummaryPath = Join-Path $repositoryRoot "data\owner\agent-last-message.md"
    $codexArguments = @(
        "exec",
        "--cd", $repositoryRoot,
        "--model", "gpt-5.6-sol",
        "--config", 'model_reasoning_effort="medium"',
        "--config", 'approval_policy="never"',
        "--config", 'web_search="live"',
        "--sandbox", "workspace-write",
        "--output-last-message", $agentSummaryPath,
        "-"
    )

    Get-Content -LiteralPath $HandoffPath -Raw | & $codexCommand.Source @codexArguments
    if ($LASTEXITCODE -ne 0) {
        throw "Codex research failed with exit code $LASTEXITCODE. Inspect the terminal output and retry the same run; do not create a replacement run."
    }

    Write-Host "Codex research finished. Agent summary: $agentSummaryPath"
    Write-Host "Run Finalize separately so deterministic validation and publication remain an explicit owner action."
}

function Assert-GeneratedContractsCurrent {
    $temporaryContractsRoot = Join-Path (
        [System.IO.Path]::GetTempPath()
    ) ("cid-insights-contracts-" + [System.Guid]::NewGuid().ToString("N"))
    $resolvedTemporaryRoot = [System.IO.Path]::GetFullPath($temporaryContractsRoot)
    $resolvedSystemTempRoot = [System.IO.Path]::GetFullPath(
        [System.IO.Path]::GetTempPath()
    )
    if (
        -not $resolvedTemporaryRoot.StartsWith(
            $resolvedSystemTempRoot,
            [System.StringComparison]::OrdinalIgnoreCase
        ) -or
        -not ([System.IO.Path]::GetFileName($resolvedTemporaryRoot)).StartsWith(
            "cid-insights-contracts-",
            [System.StringComparison]::Ordinal
        )
    ) {
        throw "Refusing to use an unexpected temporary contracts directory: $resolvedTemporaryRoot"
    }

    New-Item -ItemType Directory -Path $resolvedTemporaryRoot | Out-Null
    try {
        Invoke-Checked "uv" @(
            "run", "python", "-m", "cid_insights",
            "export-schemas", "--output", $resolvedTemporaryRoot
        )

        $committedContractsRoot = Join-Path $repositoryRoot "packages\contracts\schema"
        $generatedFiles = Get-ChildItem -LiteralPath $resolvedTemporaryRoot -File
        $committedFiles = Get-ChildItem -LiteralPath $committedContractsRoot -File
        if ($generatedFiles.Count -ne $committedFiles.Count) {
            throw "Generated contract count differs from packages/contracts/schema. Regenerate and review the public schemas."
        }

        foreach ($generatedFile in $generatedFiles) {
            $committedPath = Join-Path $committedContractsRoot $generatedFile.Name
            if (-not (Test-Path -LiteralPath $committedPath -PathType Leaf)) {
                throw "Generated contract is missing from packages/contracts/schema: $($generatedFile.Name)"
            }
            $generatedHash = (Get-FileHash -LiteralPath $generatedFile.FullName -Algorithm SHA256).Hash
            $committedHash = (Get-FileHash -LiteralPath $committedPath -Algorithm SHA256).Hash
            if ($generatedHash -ne $committedHash) {
                throw "Generated contract is stale: packages/contracts/schema/$($generatedFile.Name)"
            }
        }
    }
    finally {
        if (Test-Path -LiteralPath $resolvedTemporaryRoot -PathType Container) {
            [System.IO.Directory]::Delete($resolvedTemporaryRoot, $true)
        }
    }
}

try {
    Set-Location $repositoryRoot

    switch ($Phase) {
        "Preflight" {
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "inspect-production-readiness"
            )
        }

        "Inspect" {
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "inspect-runs", "--active-only"
            )
        }

        "Status" {
            $coverage = Read-AnalysisCoverage
            $publicPointerPath = Join-Path $repositoryRoot "apps\web\public\data\current.json"
            if (-not (Test-Path -LiteralPath $publicPointerPath -PathType Leaf)) {
                throw "Published web data is missing. Run the Compile phase first."
            }

            $publicPointer = Get-Content -LiteralPath $publicPointerPath -Raw | ConvertFrom-Json
            $projectsPath = Join-Path (
                Join-Path $repositoryRoot "apps\web\public\data"
            ) "$($publicPointer.data_version)\projects.json"
            if (-not (Test-Path -LiteralPath $projectsPath -PathType Leaf)) {
                throw "Published project index is missing: $projectsPath"
            }

            $projectIndex = Get-Content -LiteralPath $projectsPath -Raw | ConvertFrom-Json
            $approvedProjectCount = @(
                $projectIndex.projects |
                    Where-Object { $_.analysis_status -eq "approved" }
            ).Count
            if (
                $projectIndex.projects.Count -ne [int]$coverage.project_count -or
                $approvedProjectCount -ne [int]$coverage.eligible_analyzed_project_count
            ) {
                throw "Published project status does not match the current formal coverage inspection."
            }

            $ownerDirectory = Join-Path $repositoryRoot "data\owner"
            New-Item -ItemType Directory -Path $ownerDirectory -Force | Out-Null
            $inventoryPath = Join-Path $ownerDirectory "analysis-progress.csv"
            $projectIndex.projects |
                Sort-Object analysis_status, collected_on, project_id |
                Select-Object `
                    project_id,
                    project_name,
                    developer_name,
                    analysis_status,
                    analysis_agent,
                    analysis_model,
                    analysis_prompt_version,
                    collected_on,
                    status,
                    primary_url,
                    @{Name = "source_boards"; Expression = { $_.source_boards -join "|" }} |
                Export-Csv -LiteralPath $inventoryPath -NoTypeInformation -Encoding utf8

            Write-Output ($coverage | ConvertTo-Json -Depth 8)
            Write-Host "Exact project inventory: $inventoryPath"
            Write-Host "Approved Insight: $approvedProjectCount / $($projectIndex.projects.Count)"
            Write-Host "Pending Insight: $($projectIndex.projects.Count - $approvedProjectCount)"
        }

        "Review" {
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "render-review-workspace",
                "--runs-root", "data/runs",
                "--output", "data/owner/review-workspace.html"
            )
            Write-Host "Open data/owner/review-workspace.html in a browser. The file is local-only and ignored by Git."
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

            $preparedInspection = Read-RunInspection
            $preparedRun = $preparedInspection.runs |
                Where-Object { $_.run_id -eq $RunId } |
                Select-Object -First 1
            if ($null -eq $preparedRun) {
                throw "Prepared run '$RunId' is absent from run inspection."
            }
            if (
                $preparedInspection.operator_attention_required -or
                $preparedRun.recommended_action -in @("review", "repair")
            ) {
                $issueCodes = @($preparedRun.issues | ForEach-Object { $_.code }) -join ", "
                throw "Prepared run '$RunId' requires operator attention: $issueCodes"
            }
        }

        "Research" {
            $runDirectory = Join-Path $repositoryRoot "data\runs\$RunId"
            if (-not (Test-Path -LiteralPath $runDirectory -PathType Container)) {
                throw "Run directory does not exist: $runDirectory"
            }
            $pendingDirectory = Join-Path $runDirectory "jobs\pending"
            $pendingJobs = @(
                Get-ChildItem -LiteralPath $pendingDirectory -Directory -ErrorAction SilentlyContinue
            )
            if ($pendingJobs.Count -eq 0) {
                throw "Run '$RunId' has no pending Insight jobs."
            }

            $templatePath = Join-Path (
                $repositoryRoot
            ) "automation\prompts\manual-insight-cycle.md"
            $ownerDirectory = Join-Path $repositoryRoot "data\owner"
            New-Item -ItemType Directory -Path $ownerDirectory -Force | Out-Null
            $handoffPath = Join-Path $ownerDirectory "manual-insight-request.md"
            $handoff = Get-Content -LiteralPath $templatePath -Raw
            $handoff = $handoff.Replace("{{RUN_ID}}", $RunId)
            $handoff = $handoff.Replace(
                "{{RESEARCH_LIMIT}}",
                [Math]::Min($effectiveResearchLimit, $pendingJobs.Count).ToString()
            )
            Set-Content -LiteralPath $handoffPath -Value $handoff -Encoding utf8

            Write-Host "Manual ChatGPT handoff: $handoffPath"
            Write-Host "Configured Agent: gpt-5.6-sol / medium"
            Write-Host "The Agent will only research pending jobs; run Finalize separately afterward."
            if ($ExecuteAgent) {
                Invoke-CodexResearch -HandoffPath $handoffPath
            }
            else {
                Write-Host "Run this phase again with -ExecuteAgent to invoke 'codex exec', or execute the handoff in ChatGPT Desktop."
            }
        }

        "Backfill" {
            $baselinePath = Join-Path $repositoryRoot "data\current\source-snapshot.json"
            if (-not (Test-Path -LiteralPath $baselinePath -PathType Leaf)) {
                throw "Incremental baseline is missing. Bootstrap the baseline before preparing historical research."
            }

            $inspection = Read-RunInspection
            if ($null -ne $inspection.selected_active_run_id) {
                throw "Finish the active daily run '$($inspection.selected_active_run_id)' before preparing backfill."
            }
            if ($null -ne $inspection.selected_maintenance_run_id) {
                throw "Resume maintenance run '$($inspection.selected_maintenance_run_id)' before creating another backfill."
            }

            $coverage = Read-AnalysisCoverage
            if ($coverage.coverage_complete) {
                Write-Host "Formal Insight coverage is complete under model policy $($coverage.minimum_model_family)."
                break
            }

            $boundedLimit = [Math]::Min(
                $effectiveResearchLimit,
                [int]$coverage.remaining_unqueued_project_count
            )
            $backfillRunId = if ($RunId.StartsWith("backfill-")) {
                $RunId
            }
            else {
                "backfill-$RunId"
            }
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "prepare-backfill",
                "--run-id", $backfillRunId,
                "--baseline", "data/current/source-snapshot.json",
                "--analysis-root", "data/analysis-artifacts",
                "--quality-policy", "config/quality/defaults.json",
                "--selection-strategy", $backfillSelectionStrategy,
                "--limit", $boundedLimit.ToString()
            )
        }

        "Finalize" {
            $summaryReady = $false
            $runDirectory = "data/runs/$RunId"
            if (-not (Test-Path -LiteralPath $runDirectory -PathType Container)) {
                throw "Run directory does not exist: $runDirectory"
            }

            $initialInspection = Read-RunInspection
            $initialRun = $initialInspection.runs |
                Where-Object { $_.run_id -eq $RunId } |
                Select-Object -First 1
            if ($null -ne $initialRun) {
                switch ($initialRun.recommended_action) {
                    "wait" {
                        Write-Host "Run $RunId has an active research attempt. Finalize did not process files while the Agent may still be writing."
                        break
                    }
                    "review" {
                        throw "Run $RunId requires human review. Inspect data/runs/$RunId/review-queue before processing or publishing."
                    }
                    "repair" {
                        throw "Run $RunId requires operator repair. Run the Inspect phase before processing or publishing."
                    }
                }
                if ($initialRun.recommended_action -eq "wait") {
                    break
                }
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
                        if ($run.run_kind -in @("manual_review", "backfill")) {
                            Invoke-Checked "uv" @(
                                "run", "python", "-m", "cid_insights",
                                "publish-approved", "--run-directory", $runDirectory
                            )
                        }
                        else {
                            Invoke-Checked "uv" @(
                                "run", "python", "-m", "cid_insights",
                                "publish-run", "--run-directory", $runDirectory
                            )
                        }
                        $summaryReady = $true
                    }
                    "research" {
                        if (
                            $run.run_kind -in @("manual_review", "backfill") -and
                            [int]$run.actual_job_counts.approved -gt 0
                        ) {
                            Invoke-Checked "uv" @(
                                "run", "python", "-m", "cid_insights",
                                "publish-approved", "--run-directory", $runDirectory
                            )
                            $summaryReady = $true
                        }
                        Write-Host "Run $RunId still has pending research jobs. The next local ChatGPT task should continue this run."
                    }
                    "wait" {
                        Write-Host "Run $RunId has an active research attempt. Finalize stopped without publishing."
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
                Invoke-Checked "uv" @(
                    "run", "python", "-m", "cid_insights",
                    "render-owner-status"
                )
                Invoke-Checked "npm" @(
                    "--prefix", "apps/web", "run", "capture:previews"
                )
            }
        }

        "Compile" {
            $baselinePath = Join-Path $repositoryRoot "data\current\source-snapshot.json"
            if (-not (Test-Path -LiteralPath $baselinePath -PathType Leaf)) {
                throw "Incremental baseline is missing. Bootstrap or complete a daily run first."
            }

            $servingArguments = @(
                "run", "python", "-m", "cid_insights",
                "build-serving",
                "--parsed-snapshot", "data/current/source-snapshot.json",
                "--analysis-root", "data/analysis-artifacts",
                "--output", "data/serving",
                "--taxonomy-version", "2026.1",
                "--quality-policy", "config/quality/defaults.json"
            )
            if (Test-Path -LiteralPath "data/current/link-health.json" -PathType Leaf) {
                $servingArguments += @(
                    "--link-health-snapshot", "data/current/link-health.json"
                )
            }
            if (Test-Path -LiteralPath "data/current/identity-review.json" -PathType Leaf) {
                $servingArguments += @(
                    "--identity-review", "data/current/identity-review.json"
                )
            }
            Invoke-Checked "uv" $servingArguments

            $servingPointer = Get-Content -LiteralPath "data/serving/current.json" -Raw |
                ConvertFrom-Json
            $servingManifestPath = "data/serving/$($servingPointer.manifest_path)"
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "build-analytical",
                "--serving-manifest", $servingManifestPath,
                "--output", "data/analytical"
            )
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "publish-web-data",
                "--serving-manifest", $servingManifestPath,
                "--output", "apps/web/public/data"
            )
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "render-readme-summary"
            )
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "render-owner-status"
            )
            Invoke-Checked "npm" @(
                "--prefix", "apps/web", "run", "capture:previews"
            )
            Write-Host "Compiled formal analyses to $servingManifestPath, DuckDB/Parquet, and browser data."
        }

        "Verify" {
            Assert-GeneratedContractsCurrent
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "render-readme-summary", "--check"
            )
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "render-owner-status", "--check"
            )
            Invoke-Checked "uv" @(
                "run", "python", "-m", "cid_insights",
                "check-semantic-regression"
            )
            Invoke-Checked "uv" @("run", "ruff", "check", "apps/pipeline/src", "apps/pipeline/tests")
            Invoke-Checked "uv" @("run", "ruff", "format", "--check", "apps/pipeline/src", "apps/pipeline/tests")
            Invoke-Checked "uv" @("run", "pytest", "-q")
            Invoke-Checked "npm" @("--prefix", "apps/web", "test")
            Invoke-Checked "npm" @("--prefix", "apps/web", "run", "test:previews")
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
