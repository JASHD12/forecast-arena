"""`arena hub ...`: build and check the Hugging Face copies (T556, T558; SPEC 17.z).

These commands only build and compare folders. Uploading happens in `hf-publish.yml` with the
`hf` CLI and a Trusted Publisher token; nothing here talks to the network.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import click

from arena.cli import Ctx, hub


def _read_manifest(path: Path | None) -> dict[str, Any] | None:
    """A MANIFEST.json, or None when the file is absent or empty (nothing published yet)."""
    if path is None or not path.is_file() or not path.read_text(encoding="utf-8").strip():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise click.ClickException(f"{path} is not a manifest")
    return data


@hub.command("build-dataset")
@click.option("--out", type=click.Path(path_type=Path), required=True, help="Folder to write.")
@click.option(
    "--results-dir",
    type=click.Path(path_type=Path),
    default=Path("evals/results"),
    show_default=True,
    help="Lab results (for the estimate gate).",
)
@click.option("--code-commit", default=None, help="Commit of this repository (recorded).")
@click.pass_obj
def hub_build_dataset(obj: Ctx, out: Path, results_dir: Path, code_commit: str | None) -> None:
    """Build the dataset folder (tables, standings, estimates, MANIFEST, card) from the ledger."""
    from arena.hub import HubError
    from arena.hub.dataset import build_dataset

    try:
        m = build_dataset(
            obj.ledger,
            out,
            results_dir=results_dir,
            code_commit=code_commit,
            namespace=obj.settings.hf_namespace,
            site_url=obj.settings.site_url,
        )
    except HubError as exc:
        raise click.ClickException(str(exc)) from exc
    rows = ", ".join(f"{k} {v}" for k, v in m["rows"].items())
    click.echo(f"built {out}: {rows}; ledger {m['ledger_commit'] or 'no git'}")


@hub.command("check-extension")
@click.option(
    "--published",
    type=click.Path(path_type=Path),
    default=None,
    help="MANIFEST.json now on the Hub (absent or empty: nothing published yet).",
)
@click.option("--new", "new_path", type=click.Path(path_type=Path, exists=True), required=True)
@click.option(
    "--github-output",
    type=click.Path(path_type=Path),
    default=None,
    help="Append `changed=true|false` here (the step output file of GitHub Actions).",
)
@click.pass_obj
def hub_check_extension(
    obj: Ctx, published: Path | None, new_path: Path, github_output: Path | None
) -> None:
    """Fail unless the new copy only extends the published one (I2); say whether it changed."""
    from arena.hub.dataset import check_extension, unchanged

    old = _read_manifest(published)
    new = _read_manifest(new_path)
    if new is None:
        raise click.ClickException(f"{new_path} is empty")
    errors = check_extension(old, new, obj.ledger.root)
    for e in errors:
        click.echo(f"refused: {e}", err=True)
    if errors:
        sys.exit(1)
    changed = not unchanged(old, new)
    click.echo("first copy" if old is None else ("extends the copy" if changed else "unchanged"))
    if github_output is not None:
        with github_output.open("a", encoding="utf-8") as fh:
            fh.write(f"changed={'true' if changed else 'false'}\n")


@hub.command("check-card")
@click.argument("folder", type=click.Path(path_type=Path, exists=True, file_okay=False))
def hub_check_card(folder: Path) -> None:
    """Fail if README.md differs from the card generated now (dataset or model folder)."""
    from arena.hub.cards import dataset_card, repo_card
    from arena.hub.models import REPO_ROOT, entry_for, load_manifest

    provenance = folder / "PROVENANCE.json"
    if provenance.is_file():
        prov = json.loads(provenance.read_text(encoding="utf-8"))
        readme = (folder / "README.md").read_text(encoding="utf-8")
        entry = entry_for(prov["repo"], load_manifest())
        if readme != repo_card(entry, prov.get("namespace"), REPO_ROOT):
            click.echo("README.md is not the generated card", err=True)
            sys.exit(1)
        click.echo("card up to date")
        return
    manifest = _read_manifest(folder / "MANIFEST.json")
    if manifest is None:
        raise click.ClickException("no MANIFEST.json")
    summary = json.loads((folder / "standings" / "summary.json").read_text(encoding="utf-8"))
    if (folder / "README.md").read_text(encoding="utf-8") != dataset_card(manifest, summary):
        click.echo("README.md is not the generated card", err=True)
        sys.exit(1)
    click.echo("card up to date")


@hub.command("audit-input")
@click.option(
    "--data",
    required=True,
    help="Prefix of the Parquet tables: a folder ending in / or hf://datasets/<ns>/<repo>/data/.",
)
@click.option("--out", type=click.Path(path_type=Path), required=True, help="Folder to write.")
@click.option("--since", default=None, help="Keep questions asked on or after this day.")
@click.option("--forecasters", default=None, help="Comma-separated forecaster ids (default all).")
def hub_audit_input(data: str, out: Path, since: str | None, forecasters: str | None) -> None:
    """Write cases.csv and predictions.csv for examples/forecast-audit from the dataset copy."""
    from datetime import date

    from arena.hub.audit_input import write_audit_input

    if not data.endswith("/"):
        data += "/"
    ids = [f.strip() for f in forecasters.split(",") if f.strip()] if forecasters else None
    got = write_audit_input(data, out, date.fromisoformat(since) if since else None, ids)
    click.echo(f"wrote {out}: {len(got.cases)} cases, {len(got.predictions)} predictions")


@hub.command("build-model")
@click.option("--repo", "name", required=True, help="A repository named in hub/manifest.json.")
@click.option(
    "--assets",
    type=click.Path(path_type=Path, file_okay=False),
    default=Path("release-assets"),
    show_default=True,
    help="Folder holding the downloaded release assets the manifest names.",
)
@click.option("--out", type=click.Path(path_type=Path), required=True, help="Folder to write.")
@click.option("--code-commit", default=None, help="Commit of this repository (recorded).")
@click.pass_obj
def hub_build_model(obj: Ctx, name: str, assets: Path, out: Path, code_commit: str | None) -> None:
    """Build the folder of one model or lab-dataset repository (files checked against pins)."""
    from arena.hub import HubError
    from arena.hub.models import build_repo

    try:
        result = build_repo(
            name, out, assets=assets, namespace=obj.settings.hf_namespace, code_commit=code_commit
        )
    except HubError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"built {out}: {len(result['files'])} files, every pin matched")


@hub.command("list-models")
def hub_list_models() -> None:
    """Print the repository names of hub/manifest.json, one per line (for the workflow)."""
    from arena.hub.models import load_manifest

    for entry in load_manifest()["repos"]:
        click.echo(entry["name"])


@hub.command("open-eval")
@click.option(
    "--golden",
    "goldens",
    multiple=True,
    default=("power-2026-11a.jsonl", "replay-weather-attention-2026-11-25.jsonl"),
    show_default=True,
)
@click.option("--max-usd", type=float, default=0.80, show_default=True, help="Hard USD cap.")
@click.option("--fake", is_flag=True, help="Canned answers through the real client (no network).")
@click.option(
    "--out",
    "out_dir",
    type=click.Path(path_type=Path, file_okay=False),
    default=Path("evals/results"),
    show_default=True,
)
@click.pass_obj
def hub_open_eval(
    obj: Ctx, goldens: tuple[str, ...], max_usd: float, fake: bool, out_dir: Path
) -> None:
    """Run the pre-registered open-weights arm (hf-open-r1) through Inference Providers."""
    import hashlib
    import os

    from arena.hub import HubError
    from arena.hub.open_eval import (
        OPEN_CAP_USD,
        OUT_TOKENS,
        PREREG,
        ROUTER,
        check_hf_budget,
        run_open_eval,
    )
    from arena.llm.openai_compatible import OpenAICompatibleLLM

    root = Path.cwd()
    if max_usd > OPEN_CAP_USD + 1e-9:
        raise click.ClickException(f"refused: the pre-registered cap is {OPEN_CAP_USD:.2f} USD")
    month = obj.clock.now().strftime("%Y-%m")
    post: Any = None
    if fake:
        answer = json.dumps({"probability": 0.5, "rationale": "fake", "key_factors": []})

        def post(url: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
            sent = json.loads(body)
            assert sent["max_completion_tokens"] <= OUT_TOKENS  # noqa: S101
            reply = {
                "choices": [
                    {"message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}
                ],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 60},
            }
            return 200, json.dumps(reply).encode()

        key = "fake"
    else:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise click.ClickException(
                "refused: paid calls run only inside GitHub Actions (AGENTS.md S8)"
            )
        token = obj.settings.hf_inference_token
        if token is None:
            raise click.ClickException("model_missing: ARENA_HF_INFERENCE_TOKEN is not set")
        key = token.get_secret_value()
        try:
            check_hf_budget(out_dir, month, max_usd)
        except HubError as exc:
            raise click.ClickException(str(exc)) from exc

    def make_client(m: Any) -> OpenAICompatibleLLM:
        kw: dict[str, Any] = {"retries": 0, "extra_body": dict(m.extra)}
        if post is not None:
            kw["post"] = post
        return OpenAICompatibleLLM(m.routed, key, ROUTER, temperature=0.0, **kw)

    try:
        runs, spent = run_open_eval(root, goldens, make_client, obj.clock, cap_usd=max_usd)
    except HubError as exc:
        raise click.ClickException(str(exc)) from exc
    result = {
        "experiment": "hf-open-r1",
        "kind": "fake" if fake else "live",
        "created_at": obj.clock.now().isoformat(),
        "cost_usd": 0.0 if fake else spent,
        "cap_usd": max_usd,
        "prereg": PREREG,
        "prereg_sha256": hashlib.sha256((root / PREREG).read_bytes()).hexdigest(),
        "runs": runs,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("fake-hf-open-r1.json" if fake else "hf-open-r1.json")
    path.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    skips = sum(1 for r in runs for row in r["rows"] if row.get("skip"))
    answered = sum(1 for r in runs for row in r["rows"] if row.get("probability") is not None)
    click.echo(
        f"{path}: {len(runs)} runs, {answered} answers, {skips} skips, "
        f"{'fake' if fake else f'{spent:.4f} USD'} of {max_usd:.2f} USD"
    )
