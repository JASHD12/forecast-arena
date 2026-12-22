"""Plain links to the project's Hugging Face repositories, for the site (T567).

The site shows them only when the owner switches them on (`ARENA_HF_LINKS=1`, H96) and a
namespace is set; they are ordinary links, so no page loads anything from huggingface.co.
The model and fine-tuning-set names come from `hub/manifest.json`, the list that is published.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from arena.hub.models import MANIFEST, load_manifest

HUB = "https://huggingface.co"


@dataclass(frozen=True)
class HubLink:
    """One repository: what it is, and its page on the Hub."""

    label: str
    what: str
    url: str


def site_namespace(namespace: str | None, links_on: bool) -> str | None:
    """The namespace the site may link to: only when the links are switched on."""
    return namespace if links_on and namespace else None


def mcp_url(namespace: str) -> str:
    """The address of the Space's MCP server, as `apps/hf_space/app.py` shows it."""
    return f"https://{namespace.lower()}-forecast-arena.hf.space/gradio_api/mcp/"


def hub_links(namespace: str, manifest: Path = MANIFEST) -> list[HubLink]:
    """The Space, the record dataset, then every repository of the manifest, in its order."""
    ns = namespace
    out = [
        HubLink(
            "Space",
            "the record, read-only SQL and five read-only MCP tools for AI clients",
            f"{HUB}/spaces/{ns}/forecast-arena",
        ),
        HubLink(
            "Dataset",
            "the public record as Parquet, rebuilt from the ledger",
            f"{HUB}/datasets/{ns}/forecast-arena",
        ),
    ]
    for entry in load_manifest(manifest)["repos"]:
        name = str(entry["name"])
        if entry["type"] == "dataset":
            url = f"{HUB}/datasets/{ns}/{name}"
            out.append(HubLink("Dataset", f"{name}: the fine-tuning set", url))
        else:
            out.append(HubLink("Model", name, f"{HUB}/{ns}/{name}"))
    return out
