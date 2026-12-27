from cid_insights.document_blocks import format_summary_ratio


def test_summary_distinguishes_small_gaps_from_full_coverage() -> None:
    assert format_summary_ratio(4805 / 4806) == "99.98%"
    assert format_summary_ratio(33143 / 33145) == "99.99%"
    assert format_summary_ratio(99999 / 100000) == ">99.99%"
    assert format_summary_ratio(1) == "100.0%"
    assert format_summary_ratio(0.64) == "64.0%"
