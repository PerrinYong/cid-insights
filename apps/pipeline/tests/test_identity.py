from cid_insights.identity import (
    canonicalize_public_url,
    create_developer_id,
    create_project_id,
)


def test_public_url_identity_removes_tracking_without_losing_product_identity() -> None:
    assert (
        canonicalize_public_url("http://WWW.Example.com/tool/?utm_source=list&version=2#intro")
        == "https://example.com/tool?version=2"
    )
    assert (
        canonicalize_public_url(
            "https://play.google.com/store/apps/details?id=com.example.app&utm_source=list"
        )
        == "https://play.google.com/store/apps/details?id=com.example.app"
    )


def test_project_identity_is_stable_across_cosmetic_url_variants() -> None:
    assert create_project_id("http://example.com/tool/") == create_project_id(
        "https://www.example.com/tool"
    )


def test_name_only_developers_are_not_merged_across_source_boards() -> None:
    consumer_id = create_developer_id(
        source_id="consumer",
        developer_name="Example",
        github_url=None,
        developer_links=[],
    )
    game_id = create_developer_id(
        source_id="game",
        developer_name="Example",
        github_url=None,
        developer_links=[],
    )

    assert consumer_id != game_id

