from scripts.render_material_review_ledger import (
    DEFAULT_OUTPUT,
    markdown_cell,
    render_summary,
)
from scripts.validate_material_review_ledger import DEFAULT_LEDGER, load_ledger


def test_committed_summary_matches_ledger() -> None:
    rendered = render_summary(load_ledger(DEFAULT_LEDGER))
    assert DEFAULT_OUTPUT.read_text(encoding="utf-8") == rendered


def test_summary_has_each_batch_exactly_once() -> None:
    payload = load_ledger(DEFAULT_LEDGER)
    rendered = render_summary(payload)
    for record in payload["records"]:
        assert rendered.count(f"| {record['id']} |") == 1


def test_markdown_cell_escapes_table_breakers() -> None:
    assert markdown_cell("one|two\nthree") == "one\\|two three"
