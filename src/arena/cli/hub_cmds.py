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
