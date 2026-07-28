import pytest
from cid_insights.contracts.review import HumanReviewResolution
from pydantic import ValidationError


def _resolution_payload() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "job_id": "job-demo",
        "run_id": "run-demo",
        "project_id": "project-demo",
        "reviewer_note": "Recorded a bounded correction.",
        "initial_reasons": [],
        "resolved_at": "2026-07-29T00:30:00Z",
    }


def test_metadata_correction_accepts_previously_approved_analysis() -> None:
    resolution = HumanReviewResolution.model_validate(
        {
            **_resolution_payload(),
            "resolution": "metadata_correction",
            "initial_disposition": "approved",
        }
    )

    assert resolution.resolution == "metadata_correction"


@pytest.mark.parametrize(
    ("resolution", "initial_disposition"),
    [
        ("metadata_correction", "review_required"),
        ("requeue_after_review", "approved"),
    ],
)
def test_resolution_kind_must_match_initial_disposition(
    resolution: str,
    initial_disposition: str,
) -> None:
    with pytest.raises(ValidationError, match="requires an initial"):
        HumanReviewResolution.model_validate(
            {
                **_resolution_payload(),
                "resolution": resolution,
                "initial_disposition": initial_disposition,
            }
        )
