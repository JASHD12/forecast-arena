"""T558: model and lab-dataset folders for the Hugging Face copies, built from pinned files."""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from arena.hub import HubError
from arena.hub.cards import repo_card
from arena.hub.models import build_repo, check_allowed, entry_for, hf_resource, load_manifest

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = load_manifest(ROOT / "hub" / "manifest.json")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _fake_release(tmp: Path, entry: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    """Fake release assets for `entry` and a copy of the entry pinned to them."""
    assets = tmp / "assets"
    assets.mkdir(exist_ok=True)
    entry = copy.deepcopy(entry)
    members: dict[str, dict[str, bytes]] = {}
    for spec in entry["files"]:
        tag_asset, _, member = spec["source"].removeprefix("release:").partition("!")
        asset = tag_asset.split("/", 1)[1]
        data = f"fake {spec['path']}".encode()
        spec["sha256"] = _sha(data)
        if member:
            members.setdefault(asset, {})[member] = data
        else:
            (assets / asset).write_bytes(data)
    for asset, files in members.items():
        with zipfile.ZipFile(assets / asset, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)
    return assets, entry


def _manifest_with(entry: dict[str, Any]) -> dict[str, Any]:
    return {"schema": 1, "repos": [entry], "deny": MANIFEST["deny"]}


def test_manifest_pins_agree_with_the_live_pin_file() -> None:
    pin = json.loads((ROOT / "lab" / "artefacts" / "llm_local_ft.json").read_text())
    adapter = entry_for("forecast-arena-qwen2.5-1.5b-qlora", MANIFEST)
    gguf = entry_for("forecast-arena-qwen2.5-1.5b-qlora-gguf", MANIFEST)
    assert gguf["files"][0]["sha256"] == pin["sha256"]
    assert adapter["files"][0]["sha256"] == pin["adapter_sha256"]
    assert adapter["base_revision"] == pin["base_revision"]
    assert adapter["base_model"] == pin["base_model"]


def test_sft_pins_agree_with_the_data_manifest() -> None:
    data = json.loads((ROOT / "lab" / "data" / "forecast-sft" / "manifest.json").read_text())
    names = {"train": "train", "validation": "val", "test_oct": "test_oct", "test_nov": "test_nov"}
    for spec in entry_for("forecast-arena-sft", MANIFEST)["files"]:
        assert spec["sha256_gunzip"] == data["splits"][names[spec["split"]]]["sha256"]


@pytest.mark.parametrize(
    "name", ["forecast-arena-qwen2.5-1.5b-qlora", "forecast-arena-qwen2.5-1.5b-qlora-gguf"]
)
def test_release_files_are_copied_when_pins_match(tmp_path: Path, name: str) -> None:
    assets, entry = _fake_release(tmp_path, entry_for(name, MANIFEST))
    out = tmp_path / "out"
    build_repo(name, out, assets=assets, namespace="ns", manifest=_manifest_with(entry))
    for spec in entry["files"]:
        assert _sha((out / spec["path"]).read_bytes()) == spec["sha256"]
    prov = json.loads((out / "PROVENANCE.json").read_text())
    assert all(f["pin"] == f["sha256"] for f in prov["files"])
    assert (out / "README.md").read_text().startswith("---\nlicense: apache-2.0\n")
    assert not (tmp_path / "out.building").exists()


def test_hash_mismatch_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    name = "forecast-arena-qwen2.5-1.5b-qlora-gguf"
    assets, entry = _fake_release(tmp_path, entry_for(name, MANIFEST))
    (assets / "qwen2.5-1.5b-qlora-q4_k_m.gguf").write_bytes(b"tampered")
    with pytest.raises(HubError, match="does not match the pin"):
        build_repo(
            name, tmp_path / "out", assets=assets, namespace="ns", manifest=_manifest_with(entry)
        )
    assert not (tmp_path / "out").exists()


def test_missing_release_asset_is_refused(tmp_path: Path) -> None:
    name = "forecast-arena-qwen2.5-1.5b-qlora-gguf"
    with pytest.raises(HubError, match="release asset missing"):
        build_repo(name, tmp_path / "out", assets=tmp_path, namespace="ns", manifest=MANIFEST)


def test_gzip_pin_is_on_the_decompressed_content(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    raw = b'{"id": "q1"}\n'
    (tmp_path / "d" / "train.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    entry = copy.deepcopy(entry_for("forecast-arena-sft", MANIFEST))
    entry["files"] = [
        {
            "path": "data/train.jsonl.gz",
            "source": "repo:d/train.jsonl.gz",
            "sha256_gunzip": _sha(raw),
            "split": "train",
        }
    ]
    bad = copy.deepcopy(entry)
    bad["files"][0]["sha256_gunzip"] = _sha(b"other")
    with pytest.raises(HubError, match="decompressed"):
        build_repo(
            "forecast-arena-sft",
            tmp_path / "out",
            assets=tmp_path,
            namespace="ns",
            manifest=_manifest_with(bad),
            root=tmp_path,
        )


@pytest.mark.parametrize("word", ["distill", "dpo", "lora_0_5b"])
def test_denied_artefacts_are_refused(word: str) -> None:
    entry = {"name": f"forecast-arena-{word}", "files": [{"source": "release:x/y"}]}
    with pytest.raises(HubError, match="deny list"):
        check_allowed(entry, MANIFEST["deny"])
    sneaky = {"name": "ok", "files": [{"source": f"release:lab-{word}-r1/outputs.zip!a"}]}
    with pytest.raises(HubError, match="deny list"):
        check_allowed(sneaky, MANIFEST["deny"])


def test_manifest_with_a_denied_entry_does_not_load(tmp_path: Path) -> None:
    data = copy.deepcopy(MANIFEST)
    data["repos"].append({"name": "forecast-arena-distill", "files": []})
    path = tmp_path / "m.json"
    path.write_text(json.dumps(data))
    with pytest.raises(HubError):
        load_manifest(path)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"(?<![\w.])-?\d+\.\d+(?![\w.])", text))


def _flat_numbers(obj: Any) -> set[str]:
    out: set[str] = set()
    if isinstance(obj, dict):
        for v in obj.values():
            out |= _flat_numbers(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= _flat_numbers(v)
    elif isinstance(obj, float):
        out |= {str(obj), f"{obj:.4f}"}
    elif isinstance(obj, str):
        out |= _numbers(obj)
    return out


@pytest.mark.parametrize("name", [e["name"] for e in MANIFEST["repos"]])
def test_every_number_on_a_card_comes_from_its_sources(name: str) -> None:
    entry = entry_for(name, MANIFEST)
    card = repo_card(entry, "ns", ROOT)
    known: set[str] = {"0.01", "0.99", "2.0", "1.5", "0.5", "4.0", "2.5"}
    for key in ("result", "lineage", "data_manifest"):
        if entry.get(key):
            known |= _flat_numbers(json.loads((ROOT / entry[key]).read_text()))
    if entry.get("lab_card"):
        known |= _numbers((ROOT / entry["lab_card"]).read_text())
    missing = _numbers(card) - known
    assert not missing, f"{name}: numbers not in the sources: {sorted(missing)}"


def test_adapter_card_reads_the_paired_results() -> None:
    card = repo_card(entry_for("forecast-arena-qwen2.5-1.5b-qlora", MANIFEST), "ns", ROOT)
    result = json.loads((ROOT / "evals" / "results" / "lab-qlora-r1.json").read_text())
    for p in result["paired"]:
        if p["a"] == "qlora_1_5b":
            assert f"| {p['diff']:.4f} | [{p['lo']:.4f}, {p['hi']:.4f}] |" in card
    # the map of the 4-bit run on the adapter card, the GGUF map on the GGUF card (trap 5)
    lineage = json.loads((ROOT / "docs" / "lab" / "runs" / "qlora-r1.json").read_text())
    four_bit, gguf = (c["platt"] for c in lineage["calibrations"])
    assert str(four_bit[0]) in card and str(gguf[0]) not in card
    gcard = repo_card(entry_for("forecast-arena-qwen2.5-1.5b-qlora-gguf", MANIFEST), "ns", ROOT)
    assert str(gguf[0]) in gcard and str(four_bit[0]) not in gcard
    assert "base_model: ns/forecast-arena-qwen2.5-1.5b-qlora" in gcard
    assert "base_model_relation: quantized" in gcard


def test_cards_carry_the_notices_and_licences() -> None:
    for entry in MANIFEST["repos"]:
        card = repo_card(entry, "ns", ROOT)
        assert f"license: {entry['licence']}" in card
        assert "not advice" in card
        assert "AI" in card


def test_resource_names_follow_the_trusted_publisher_form() -> None:
    assert hf_resource(entry_for("forecast-arena-tsfm", MANIFEST), "ns") == "ns/forecast-arena-tsfm"
    assert (
        hf_resource(entry_for("forecast-arena-sft", MANIFEST), "ns")
        == "datasets/ns/forecast-arena-sft"
    )


def test_tsfm_export_equals_the_pt_file(tmp_path: Path) -> None:
    torch = pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    from safetensors.torch import load_file

    out = tmp_path / "tsfm"
    build_repo("forecast-arena-tsfm", out, assets=tmp_path, namespace="ns", manifest=MANIFEST)
    sd = torch.load(
        ROOT / "evals" / "tsfm" / "tsfm-own-r1.pt", map_location="cpu", weights_only=True
    )
    back = load_file(str(out / "model.safetensors"))
    assert set(back) == set(sd)
    assert all(torch.equal(back[k], sd[k]) for k in sd)
    config = json.loads((out / "config.json").read_text())
    result = json.loads((ROOT / "evals" / "results" / "lab-tsfm-own-r1.json").read_text())
    assert config["parameters"] == result["metrics"]["tsfm_own / size"]["params"]

    from arena.lab.tsfm.model import Config, TSModel

    model = TSModel(Config(depth=config["depth"]))
    model.load_state_dict(back)


def test_build_model_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from arena.cli import main

    monkeypatch.chdir(ROOT)
    res = CliRunner().invoke(main, ["hub", "list-models"])
    assert res.exit_code == 0, res.output
    assert res.output.split() == [e["name"] for e in MANIFEST["repos"]]
    res = CliRunner().invoke(
        main,
        [
            "hub",
            "build-model",
            "--repo",
            "forecast-arena-qwen2.5-1.5b-qlora-gguf",
            "--assets",
            str(tmp_path),
            "--out",
            str(tmp_path / "o"),
        ],
    )
    assert res.exit_code != 0 and "release asset missing" in res.output


def test_check_card_on_a_model_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from arena.cli import main

    name = "forecast-arena-qwen2.5-1.5b-qlora-gguf"
    assets, entry = _fake_release(tmp_path, entry_for(name, MANIFEST))
    out = tmp_path / "out"
    build_repo(name, out, assets=assets, namespace="ns", manifest=_manifest_with(entry))
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr("arena.hub.models.load_manifest", lambda *a: _manifest_with(entry))
    res = CliRunner().invoke(main, ["hub", "check-card", str(out)])
    assert res.exit_code == 0, res.output
    (out / "README.md").write_text("edited by hand")
    res = CliRunner().invoke(main, ["hub", "check-card", str(out)])
    assert res.exit_code == 1
