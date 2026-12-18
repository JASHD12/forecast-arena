"""`arena lab langsmith-export`: opt-in export of LLM call spans to LangSmith (HUMAN_TODO H72)."""

from __future__ import annotations

import os
import sys

import click

from arena.cli import Ctx, lab


@lab.command("langsmith-export")
@click.option("--span-day", "span_day", default="", help="Batch day YYYY-MM-DD (default: --day).")
@click.option(
    "--dry-run", "local_dry", is_flag=True, help="Count what would be sent, send nothing."
)
@click.option("--project", default="forecast-arena", show_default=True)
@click.pass_obj
def lab_langsmith_export(obj: Ctx, span_day: str, local_dry: bool, project: str) -> None:
    """Send one day of LLM call spans (metadata only) to LangSmith over OTLP, if a key is set.

    Off by default: without `LANGSMITH_API_KEY` nothing is sent. The endpoint defaults to
    the EU region; `LANGSMITH_ENDPOINT` (the API URL, https only) overrides it.
    """
    from arena.llm import langsmith_export as ls
    from arena.site.llm_obs import load_spans

    day = span_day or obj.day.isoformat()
    spans = [s for s in load_spans(obj.ledger) if str(s.get("day")) == day]
    try:
        res = ls.export(
            spans,
            api_key=os.environ.get("LANGSMITH_API_KEY"),
            endpoint=os.environ.get("LANGSMITH_ENDPOINT") or ls.EU_ENDPOINT,
            project=project,
            dry_run=local_dry or obj.dry_run,
        )
    except (ls.ExportError, ValueError) as exc:
        click.echo(f"LANGSMITH_REFUSED={exc}", err=True)
        sys.exit(1)
    click.echo(
        f"LANGSMITH_EXPORT day={day} spans={res.sent} requests={res.requests} "
        f"note={res.skipped_reason or 'sent'}"
    )
