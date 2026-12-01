from scripts.prepare_comment_partition_evidence import business_url, normalized


def test_tmall_business_id_preserved_and_tracking_removed() -> None:
    assert (
        business_url("https://detail.tmall.com/item.htm?id=123&spm=private#x")
        == "https://detail.tmall.com/item.htm?id=123"
    )


def test_generic_tmall_url_not_invented() -> None:
    assert business_url("https://detail.tmall.com/item.htm") is None
    assert business_url("https://detail.tmall.com/item.htm?id=123&id=456") is None


def test_credentials_rejected() -> None:
    assert business_url("https://secret@detail.tmall.com/item.htm?id=123") is None


def test_jd_tracking_removed() -> None:
    assert (
        business_url("https://item.jd.com/123.html?tracking=x")
        == "https://item.jd.com/123.html"
    )


def test_normalization_matches_frozen_candidate_rules() -> None:
    assert normalized("Ａ\x00  B\n") == "A B"
