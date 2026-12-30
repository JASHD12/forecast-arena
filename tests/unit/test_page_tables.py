"""Changes to finished pages: dates, folded tables and named cells."""


def test_dates_in_text_do_not_break_but_attributes_and_head_are_untouched() -> None:
    from arena.site.typography import nowrap_dates

    page = (
        "<head><title>Run 2026-11-19</title></head><main>"
        '<p aria-label="Run 2026-11-19">Run 2026-11-19 and 2026-11-20.</p>'
        '<a href="q/x-2026-11-19-v2.html">link</a><script>var d = 2026-11-19;</script></main>'
    )
    out = nowrap_dates(page)
    assert out.count('<span class="nw">2026-11-19</span>') == 1  # only the text node
    assert '<span class="nw">2026-11-20</span>' in out
    assert "<title>Run 2026-11-19</title>" in out and 'aria-label="Run 2026-11-19"' in out
    assert 'href="q/x-2026-11-19-v2.html"' in out and "var d = 2026-11-19;" in out
    assert nowrap_dates("<p>no main 2026-11-19</p>") == "<p>no main 2026-11-19</p>"


def test_long_tables_fold_and_short_ones_stay_open() -> None:
    """T582: a table with more than MAX_OPEN_ROWS body rows starts inside a closed <details>."""
    from arena.site.tables import MAX_OPEN_ROWS, fold_tables

    def table(n: int) -> str:
        rows = "".join(f"<tr><td>{i}</td></tr>" for i in range(n))
        return (
            '<div class="table-scroll" tabindex="0" role="region" aria-label="Runs (scrolls '
            'sideways on small screens)"><table><thead><tr><th>x</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></div>"
        )

    short, long = table(MAX_OPEN_ROWS), table(MAX_OPEN_ROWS + 1)
    assert fold_tables(short) == short
    folded = fold_tables(long)
    assert folded.startswith('<details class="fold-table"><summary>Show Runs (16 rows)</summary>')
    assert long in folded and folded.endswith("</details>")
    assert fold_tables(folded) == folded  # idempotent
