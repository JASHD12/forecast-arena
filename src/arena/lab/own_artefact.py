"""The pinned artefact of `llm_own` (T443, SPEC 17 rule L4).

`lab/artefacts/llm_own.json` is committed only after the owner has run the training notebooks
(HUMAN_TODO H59) and the pre-registered gates were read (H60). Until then `load_own_artefact`
returns None and the forecaster records `model_missing` skips. The licence of the base model is
part of the pin and a test fails unless it is on the allow-list or an owner decision id is
recorded next to it (plan Step 0).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "lab" / "artefacts" / "llm_own.json"
ALLOWED_LICENCES = ("Apache-2.0", "MIT")
#: Coefficients `(a, b, c)` of the stacking layer per topic; `default` is used for any other topic.
Stack = dict[str, tuple[float, float, float]]


@dataclass(frozen=True)
class OwnArtefact:
    """What is needed to run, version and audit `llm_own`."""

    name: str  # e.g. "qwen3.5-4b-own-r1"
    url: str  # GitHub release asset of the GGUF file
    sha256: str  # of the GGUF file
    filename: str
    yes_id: int
    no_id: int
    base_model: str  # "Qwen/Qwen3.5-4B"
    base_revision: str
    licence: str  # of the base model, verified in Step 0
    adapter_sha256: str
    run_id: str
    prereg_sha256: str
    template: str = (
        "chatml-nothink"  # the chat text up to the answer (checked against the tokenizer)
    )
    stack: Stack = field(default_factory=dict)
    licence_decision_id: str | None = None  # owner decision if the licence is not on the allow-list
    daily_version: str | None = None  # `llm_own-r1-dYYYYMMDD` of the promoted daily adapter

    def stack_for(self, domain: str) -> tuple[float, float, float]:
        """The topic's stacking coefficients, else `default`, else the identity on ML."""
        return self.stack.get(domain) or self.stack.get("default") or (0.0, 1.0, 0.0)

    def version(self, tag: str) -> str:
        """Changes with the file, the stacking layer, the prompt features and the daily adapter."""
        blob = json.dumps(self.stack, sort_keys=True).encode()
        sig = hashlib.sha256(blob).hexdigest()[:8]
        daily = f"|{self.daily_version}" if self.daily_version else ""
        return f"{self.name}|gguf-{self.sha256[:8]}|stack-{sig}|{tag}{daily}"


def check_licence(art: OwnArtefact) -> None:
    """Refuse a pin whose base-model licence is off the allow-list without an owner decision."""
    if art.licence not in ALLOWED_LICENCES and not art.licence_decision_id:
        raise ValueError(
            f"base-model licence {art.licence!r} is not in {ALLOWED_LICENCES} and no owner "
            "decision id is recorded (plan Step 0)"
        )


def load_own_artefact(path: Path = DEFAULT_PATH) -> OwnArtefact | None:
    """The committed pin, or None if `llm_own` has not been published yet."""
    if not path.is_file():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    d["stack"] = {k: (float(v[0]), float(v[1]), float(v[2])) for k, v in d.get("stack", {}).items()}
    art = OwnArtefact(**d)
    check_licence(art)
    return art
