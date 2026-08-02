from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cid_insights.analysis_catalog import load_latest_eligible_analysis_bundles
from cid_insights.quality import load_quality_policy


def _load_regression_definition(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != "1.0":
        raise ValueError("semantic regression definition must use schema_version 1.0")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("semantic regression definition must contain at least one case")
    return payload


def inspect_semantic_regressions(
    *,
    regression_path: Path,
    analysis_root: Path,
    quality_policy_path: Path,
) -> dict[str, Any]:
    """Check curated semantic anchors against the latest publishable analyses."""
    definition = _load_regression_definition(regression_path)
    bundles = load_latest_eligible_analysis_bundles(
        analysis_root,
        load_quality_policy(quality_policy_path),
    )
    results: list[dict[str, Any]] = []
    human_reviewed_count = 0

    for case in definition["cases"]:
        project_id = str(case.get("project_id", ""))
        issues: list[str] = []
        bundle = bundles.get(project_id)
        review_status = case.get("review_status", {})
        if review_status.get("owner_approval") == "approved":
            human_reviewed_count += 1

        if bundle is None:
            issues.append("no provenance-eligible published analysis exists")
        else:
            analysis = bundle.analysis
            expected = case.get("expected", {})
            exact_fields = {
                "project_name": analysis.identity.project_name,
                "primary_domain": analysis.taxonomy.primary_domain,
                "primary_jtbd": analysis.taxonomy.primary_jtbd,
                "ai_role": analysis.product_model.ai_role.value,
            }
            for field_name, actual_value in exact_fields.items():
                expected_value = expected.get(field_name)
                if expected_value is not None and actual_value != expected_value:
                    issues.append(
                        f"{field_name} changed from {expected_value!r} to {actual_value!r}"
                    )

            claim_kinds = {claim.kind.value for claim in analysis.claims}
            for required_kind in expected.get("required_claim_kinds", []):
                if required_kind not in claim_kinds:
                    issues.append(f"required claim kind is missing: {required_kind}")

            minimum_claim_count = int(expected.get("minimum_claim_count", 1))
            if len(analysis.claims) < minimum_claim_count:
                issues.append(f"claim count {len(analysis.claims)} is below {minimum_claim_count}")

            minimum_evidence_coverage = float(expected.get("minimum_evidence_coverage", 0))
            if analysis.quality.evidence_coverage < minimum_evidence_coverage:
                issues.append(
                    "evidence coverage "
                    f"{analysis.quality.evidence_coverage:.2f} is below "
                    f"{minimum_evidence_coverage:.2f}"
                )

            editorial_text = "\n".join(
                (
                    analysis.editorial.one_sentence,
                    analysis.editorial.short_summary,
                    analysis.editorial.why_it_matters,
                    *analysis.editorial.key_takeaways,
                )
            ).casefold()
            for concept in expected.get("required_editorial_concepts", []):
                if str(concept).casefold() not in editorial_text:
                    issues.append(f"required editorial concept is missing: {concept}")

            business = analysis.business_and_technology.business_perspective
            technical = analysis.business_and_technology.technical_implementation
            business_text = "\n".join(
                (
                    (business.real_world_problem or "") if business is not None else "",
                    *(business.demand_origins if business is not None else []),
                )
            ).casefold()
            technical_text = "\n".join(
                (
                    (technical.technical_problem or "") if technical is not None else "",
                    technical.architecture_summary if technical is not None else "",
                )
            ).casefold()
            for concept in expected.get("required_business_concepts", []):
                if str(concept).casefold() not in business_text:
                    issues.append(f"required business concept is missing: {concept}")
            for concept in expected.get("required_technical_concepts", []):
                if str(concept).casefold() not in technical_text:
                    issues.append(f"required technical concept is missing: {concept}")

            required_taxonomy_tags = {
                "required_human_need_tags": set(analysis.taxonomy.human_need_tags),
                "required_technical_domain_tags": set(analysis.taxonomy.technical_domain_tags),
                "required_technical_layer_tags": set(analysis.taxonomy.technical_layer_tags),
            }
            for expectation_name, actual_tags in required_taxonomy_tags.items():
                for required_tag in expected.get(expectation_name, []):
                    if required_tag not in actual_tags:
                        issues.append(
                            f"required taxonomy tag is missing ({expectation_name}): {required_tag}"
                        )

        results.append(
            {
                "project_id": project_id,
                "label": case.get("label", project_id),
                "owner_approval": review_status.get("owner_approval", "pending"),
                "status": "passed" if not issues else "failed",
                "issues": issues,
            }
        )

    failed_count = sum(result["status"] == "failed" for result in results)
    return {
        "schema_version": "1.0",
        "regression_version": definition.get("version"),
        "case_count": len(results),
        "passed_count": len(results) - failed_count,
        "failed_count": failed_count,
        "human_reviewed_count": human_reviewed_count,
        "agent_curated_count": len(results) - human_reviewed_count,
        "ready": failed_count == 0,
        "results": results,
    }
