"""Table of contents for long pages: ids, order, and nothing for short pages."""

from arena.site.toc import MIN_SECTIONS, add_toc, mark_fold, short_label

HEAD = '<main><header class="page-head"><h1>T</h1></header>'
#: Fills a page of three headings up to the length that gets a list.
REST = [f"<h2>R{i}</h2>" for i in range(MIN_SECTIONS - 3)]


def _page(*h2: str, extra: str = "") -> str:
    return HEAD + "".join(f"<section>{h}<p>x</p></section>" for h in h2) + extra + "</main>"


def test_adds_ids_and_a_list_after_the_head_in_order() -> None:
    out = add_toc(_page("<h2>One</h2>", "<h2>Two things</h2>", "<h2>Three</h2>", *REST))
    assert '<h2 id="one">One</h2>' in out and '<h2 id="two-things">Two things</h2>' in out
    toc_at = out.index('class="toc"')
    assert out.index("</header>") < toc_at < out.index("<section>")
    labels = [x for x in ("One", "Two things", "Three", "R0") if f">{x}</a>" in out]
    assert labels == ["One", "Two things", "Three", "R0"]
    assert f"{MIN_SECTIONS} sections" in out


def test_existing_ids_are_kept_and_duplicates_get_new_ones() -> None:
    out = add_toc(
        _page(
            '<h2 id="start">Start</h2>',
            "<h2>Data</h2>",
            "<h2>Data</h2>",
            "<h2><b>Bold</b> Title</h2>",
            *REST,
        )
    )
    assert 'id="start"' in out and 'href="#start"' in out
    assert 'id="data"' in out and 'id="data-2"' in out
    assert 'href="#bold-title"' in out and ">Bold Title</a>" in out


def test_short_pages_and_pages_without_a_head_are_untouched() -> None:
    short = _page(*[f"<h2>H{i}</h2>" for i in range(MIN_SECTIONS - 1)])
    assert add_toc(short) == short
    no_head = "<main>" + "".join(f"<h2>H{i}</h2>" for i in range(6)) + "</main>"
    assert add_toc(no_head) == no_head


def test_mark_fold_flags_main_for_the_phone_script() -> None:
    assert "data-fold" in mark_fold('<main id="main"><div>x</div></main>')
    assert mark_fold("<p>no main</p>") == "<p>no main</p>"


def test_contents_labels_drop_a_trailing_backtest_and_id_but_headings_keep_them() -> None:
    assert short_label("ml for power (power-gbq, revision 1) backtest") == "ml for power"
    assert short_label("Backtest slices: where ml beats persistence (power) backtest") == (
        "Backtest slices: where ml beats persistence"
    )
    assert short_label("Scoring") == "Scoring"
    assert short_label("(x)") == "(x)"
    out = add_toc(_page(*[f"<h2>Model{i} (id-{i}) backtest</h2>" for i in range(MIN_SECTIONS)]))
    assert (
        ">Model0</a>" in out and '<h2 id="model0-id-0-backtest">Model0 (id-0) backtest</h2>' in out
    )


def test_long_headings_are_cut_in_the_contents_list_only() -> None:
    long = (
        "On purely numeric domains (electricity prices, weather), the classical ML forecaster wins"
    )
    out = short_label(long)
    assert out.endswith("\u2026") and len(out) <= 49 and " " not in out[-2:]
    assert short_label("Short heading") == "Short heading"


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
    from arena.site.toc import MAX_OPEN_ROWS, fold_tables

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
