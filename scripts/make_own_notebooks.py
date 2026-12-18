# ruff: noqa: E501  (the notebook cells below are code in strings; their line length is the notebook's)
"""Write the three `llm_own` training notebooks (T444) into `notebooks/lab/`.

    python scripts/make_own_notebooks.py          # write
    python scripts/make_own_notebooks.py --check  # exit 1 if the committed notebooks differ

The cells live here as plain Python so they can be reviewed and syntax-checked (a unit test
compiles every code cell). The notebooks are run by the owner on a free GPU (HUMAN_TODO H59):
`DRY = True` (the committed default) validates the data and prints the plan on a CPU without
downloading weights; set `DRY = False` for a real run. They read prebuilt files in
`lab/data/own/*.jsonl.gz` (built by `arena lab own-dataset`, task T444b).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "lab"

SETUP = """# Cell 1 - setup. DRY = True checks the data on a CPU; set DRY = False for a real run (free GPU).
DRY = True
import os, subprocess, sys
REPO, REF = "https://github.com/JASHD12/forecast-arena", "main"  # pin a commit hash for a real run
if not os.path.isdir("forecast-arena"):
    subprocess.run(["git", "clone", "--depth", "1", "--branch", REF, REPO], check=True)
os.chdir("forecast-arena")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-e", ".", "scikit-learn"], check=True)
if not DRY:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers>=4.57",
                    "peft", "trl", "accelerate", "datasets", "bitsandbytes"], check=True)
BASE = "Qwen/Qwen3.5-4B"
REV = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"  # pinned in docs/SOURCES.md (2026-12-03)
"""

CHECK = """# Cell 2 - the environment check (stops early with a clear message if this GPU cannot train it).
import torch, transformers
print("transformers", transformers.__version__, "| torch", torch.__version__)
DTYPE = None
if not DRY:
    assert torch.cuda.is_available(), "no GPU: Runtime > Change runtime type > GPU"
    bf16 = torch.cuda.is_bf16_supported()
    print(torch.cuda.get_device_name(0), "| bf16:", bf16)
    DTYPE = torch.bfloat16 if bf16 else torch.float16  # a T4 has no bf16
    from transformers import AutoConfig
    cfg = AutoConfig.from_pretrained(BASE, revision=REV)
    assert cfg.model_type == "qwen3_5", cfg.model_type
    try:
        import fla  # flash-linear-attention kernels for the linear-attention layers
        print("flash-linear-attention present")
    except ImportError:
        print("WARNING: flash-linear-attention missing; linear-attention layers will be slow. "
              "pip install flash-linear-attention, then restart the runtime.")
"""

LOAD = """# Cell 3 - helpers shared by the stages.
import json
from pathlib import Path
DATA = Path("lab/data/own")
def read_jsonl(name):
    import gzip
    path = DATA / f"{name}.jsonl.gz"
    if not path.exists():
        raise SystemExit(f"{path} is missing: run `arena lab own-dataset` first (task T444b)")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
def load_model(path_or_id=BASE, revision=REV, four_bit=False):
    import transformers
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(path_or_id, revision=revision)
    kw = dict(torch_dtype=DTYPE, device_map="auto", revision=revision)
    if four_bit:
        from transformers import BitsAndBytesConfig
        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=DTYPE)
    last = None
    for name in ("AutoModelForMultimodalLM", "AutoModelForCausalLM", "AutoModelForImageTextToText"):
        cls = getattr(transformers, name, None)  # Qwen3.5 is a vision-language class; names vary by version
        if cls is None:
            continue
        try:
            return tok, cls.from_pretrained(path_or_id, **kw)
        except Exception as exc:
            last = exc
    raise last
"""

MID = """# Cell 4 - stage M: continued pre-training (LoRA) on domain text from days before the training cut.
from arena.lab.own_dataset import split_by_days  # the same leak guards as the tests (documentation)
rows = read_jsonl("corpus") if (DATA / "corpus.jsonl.gz").exists() else []
print(len(rows), "corpus rows")
if DRY or not rows:
    print("DRY (or no corpus): nothing is trained. Gate M needs held-out perplexity to fall and the "
          "general sanity set not to drop by more than 3 points (lab/prereg/llm-own-r1.md).")
else:
    from peft import LoraConfig, get_peft_model
    from torch.utils.data import DataLoader
    tok, model = load_model()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, target_modules="all-linear",
                                             lora_dropout=0.05, task_type="CAUSAL_LM"))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4)
    scaler = torch.amp.GradScaler(enabled=DTYPE == torch.float16)
    texts = [r["text"] for r in rows]
    for epoch in range(1):
        for i in range(0, len(texts), 4):
            batch = tok(texts[i:i + 4], return_tensors="pt", padding=True, truncation=True,
                        max_length=1024).to(model.device)
            with torch.autocast("cuda", dtype=DTYPE):
                loss = model(**batch, labels=batch["input_ids"]).loss
            scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); opt.zero_grad()
            if (i // 4) % 50 == 0:
                print("step", i // 4, "loss", float(loss))
    model.save_pretrained("adapters/midtrain")
    print("saved adapters/midtrain: attach it to the release and report the run time (H59)")
"""

SFT = """# Cell 4 - stage S: SFT with a probability head. The loss is binary cross-entropy of the margin
# logit(YES) - logit(NO) at the end of the prompt against a SOFT target (outcome, ML, optional teacher).
import torch.nn.functional as F
from arena.forecasters.own.own_reward import soft_target
from arena.forecasters.own.own_features import SYSTEM_PROMPT, TEMPLATES
from arena.lab.own_teacher import OPEN_TEACHERS, teacher_probabilities
rows = read_jsonl("sft") if (DATA / "sft.jsonl.gz").exists() else []
PT = {}  # optional open-teacher probabilities (own_teacher.ipynb); only rows after its cutoff
if rows and (DATA / "teacher-qwen3.5-9b.jsonl.gz").exists():
    PT = teacher_probabilities(rows, read_jsonl("teacher-qwen3.5-9b"), OPEN_TEACHERS["qwen3.5-9b"])
    print(sum(v is not None for v in PT.values()), "rows carry a teacher probability")
W_TEACHER = 0.0  # grid {0, 0.2, 0.3} chosen on validation (prereg amendment 2026-12-03); 0 = arm off
print(len(rows), "SFT rows (prompt, outcome, p_ml, weight)")
if DRY or not rows:
    print("DRY (or no data): nothing is trained. Gate S: validation Brier below the untuned base.")
else:
    from peft import PeftModel, LoraConfig, get_peft_model
    tok, model = load_model()
    if os.path.isdir("adapters/midtrain"):
        model = PeftModel.from_pretrained(model, "adapters/midtrain").merge_and_unload()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, target_modules="all-linear",
                                             lora_dropout=0.05, task_type="CAUSAL_LM"))
    YES = tok.encode("YES", add_special_tokens=False); NO = tok.encode("NO", add_special_tokens=False)
    assert len(YES) == 1 and len(NO) == 1, (YES, NO)  # pinned in lab/artefacts/llm_own.json
    template = TEMPLATES["chatml-nothink"]
    W_OUT = 0.7  # chosen on validation from {0.5, 0.7, 0.9, 1.0} (pre-registered grid)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4)
    scaler = torch.amp.GradScaler(enabled=DTYPE == torch.float16)
    tok.padding_side = "left"
    model.train()
    for epoch in range(2):
        for i in range(0, len(rows), 4):
            b = rows[i:i + 4]
            texts = [template(SYSTEM_PROMPT, r["prompt"]) for r in b]
            enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=2048).to(model.device)
            target = torch.tensor([soft_target(r["outcome"], r["p_ml"], PT.get(r["id"]), w_out=W_OUT, w_teacher=W_TEACHER) for r in b],
                                  device=model.device, dtype=torch.float32)
            weight = torch.tensor([r.get("weight", 1.0) for r in b], device=model.device)
            with torch.autocast("cuda", dtype=DTYPE):
                logits = model(**enc).logits[:, -1, :]
            margin = (logits[:, YES[0]] - logits[:, NO[0]]).float()
            loss = (F.binary_cross_entropy_with_logits(margin, target, reduction="none") * weight).mean()
            scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); opt.zero_grad()
            if (i // 4) % 50 == 0:
                print("epoch", epoch, "step", i // 4, "loss", float(loss))
    model.save_pretrained("adapters/sft")
    print("saved adapters/sft: attach it to the release and report the run time (H59)")
"""
RL = """# Cell 4 - stage R: RL (GRPO) with the Brier reward on the hard cases, after S works. Gate R: validation
# Brier below the SFT model and calibration not worse, else the stage is discarded (pre-registered).
# Check the current TRL documentation first and record the TRL version in docs/SOURCES.md.
from arena.forecasters.own.own_reward import reward
import re
rows = read_jsonl("rl") if (DATA / "rl.jsonl.gz").exists() else []
print(len(rows), "RL rows (hard cases: ML wrong or near 50%)")
def parse_probability(text):
    m = re.search(r"(?<![\\d.])(0?\\.\\d+|1(?:\\.0+)?|0)(?![\\d.])", text.split("</think>")[-1])
    return float(m.group(1)) if m else None
def brier_reward(completions, outcome, **kw):
    out = []
    for text, y in zip(completions, outcome):
        p = parse_probability(text if isinstance(text, str) else text[0]["content"])
        out.append(reward(p, int(y), valid=p is not None, tokens=len(str(text)) // 4))
    return out
if DRY or not rows:
    print("DRY (or no data): nothing is trained.")
else:
    from datasets import Dataset
    from trl import GRPOConfig, GRPOTrainer
    ds = Dataset.from_list([{"prompt": r["prompt"], "outcome": r["outcome"]} for r in rows])
    cfg = GRPOConfig(output_dir="adapters/rl", per_device_train_batch_size=4, num_generations=4,
                     max_completion_length=256, learning_rate=5e-6, num_train_epochs=1,
                     fp16=DTYPE == torch.float16, bf16=DTYPE == torch.bfloat16)
    base = "adapters/sft_merged" if os.path.isdir("adapters/sft_merged") else BASE
    trainer = GRPOTrainer(model=base, reward_funcs=[brier_reward], args=cfg, train_dataset=ds)
    trainer.train(); trainer.save_model("adapters/rl")
    print("saved adapters/rl. After RL refit the stacking layer on validation (arena lab own-eval) "
          "and report the run time (H59). RL trains a text probability, the shipped head reads the "
          "YES/NO logits: gate R decides whether it is kept.")
"""

TEACHER = """# Cell 4 - the open-model teacher (optional arm): Qwen3.5-9B scores the same prompt the student sees.
# Output: p_teacher = sigmoid(logit(YES) - logit(NO)) per row, no text. Only rows AFTER the teacher's
# cutoff are scored (its pre-training may hold earlier real outcomes); test rows are never read.
import gzip, math
from arena.forecasters.own.own_features import SYSTEM_PROMPT, TEMPLATES
from arena.lab.own_teacher import OPEN_TEACHERS, check_open_teacher, prompt_sha256, rows_to_label
T = OPEN_TEACHERS["qwen3.5-9b"]
check_open_teacher(T)
need = []
for name in ("sft", "val"):
    if (DATA / f"{name}.jsonl.gz").exists():
        need += read_jsonl(name)
todo = rows_to_label(need, T)
print(len(need), "rows,", len(todo), "after the teacher cutoff", T.cutoff)
PART = DATA / "teacher-qwen3.5-9b.partial.jsonl"
done = {json.loads(l)["id"] for l in PART.read_text().splitlines() if l.strip()} if PART.exists() else set()
todo = [r for r in todo if r["id"] not in done]
if DRY or not todo:
    print("DRY (or nothing left): the teacher is not loaded.", len(todo), "rows would be scored.")
else:
    import time
    tok, model = load_model(T.repo, T.revision, four_bit=True)
    model.eval()
    tok.padding_side = "left"
    YES = tok.encode("YES", add_special_tokens=False); NO = tok.encode("NO", add_special_tokens=False)
    assert len(YES) == 1 and len(NO) == 1, (YES, NO)
    template = TEMPLATES["chatml-nothink"]  # the student's template: thinking off, as the pre-registration says
    start = time.time()
    with PART.open("a", encoding="utf-8") as out:
        for i in range(0, len(todo), 4):
            b = todo[i:i + 4]
            enc = tok([template(SYSTEM_PROMPT, r["prompt"]) for r in b], return_tensors="pt", padding=True,
                      truncation=True, max_length=2048).to(model.device)
            with torch.no_grad():
                logits = model(**enc).logits[:, -1, :].float()
            for r, m in zip(b, (logits[:, YES[0]] - logits[:, NO[0]]).tolist()):
                out.write(json.dumps({"id": r["id"], "margin": m, "p_teacher": 1 / (1 + math.exp(-m)),
                                      "revision": T.revision, "prompt_sha256": prompt_sha256(r["prompt"])}) + "\\n")
            out.flush()
            if (i // 4) % 25 == 0:
                print(i + len(b), "/", len(todo), round((time.time() - start) / (i + len(b)), 2), "s per row")
    rows = [json.loads(l) for l in PART.read_text().splitlines() if l.strip()]
    body = "".join(json.dumps(r, sort_keys=True) + "\\n" for r in sorted(rows, key=lambda r: r["id"])).encode()
    (DATA / "teacher-qwen3.5-9b.jsonl.gz").write_bytes(gzip.compress(body, 9, mtime=0))
    print("wrote teacher-qwen3.5-9b.jsonl.gz:", len(rows), "rows; attach it to the release and report the run time (H64)")
"""

NOTEBOOKS = {
    "own_midtrain.ipynb": ("llm_own stage M: mid-training", MID),
    "own_sft.ipynb": ("llm_own stage S: SFT with a probability head", SFT),
    "own_rl.ipynb": ("llm_own stage R: RL with a Brier reward", RL),
    "own_teacher.ipynb": ("llm_own teacher: Qwen3.5-9B probabilities (optional arm)", TEACHER),
}


def cells_of(title: str, body: str) -> list[dict[str, object]]:
    intro = (
        f"# {title}\n\nPart of `lab/prereg/llm-own-r1.md` (pre-registered before any training). "
        "Run on a free GPU (Colab or Kaggle), cells in order. `DRY = True` (the default) checks the "
        "data without downloading weights; set it to `False` for a real run (HUMAN_TODO H59). "
        "Research project, not advice."
    )
    out: list[dict[str, object]] = [
        {"cell_type": "markdown", "metadata": {}, "source": intro.splitlines(keepends=True)}
    ]
    for code in (SETUP, CHECK, LOAD, body):
        out.append(
            {
                "cell_type": "code",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": code.splitlines(keepends=True),
            }
        )
    return out


def render(title: str, body: str) -> str:
    nb = {
        "cells": cells_of(title, body),
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    return json.dumps(nb, indent=1, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    stale = []
    for name, (title, body) in NOTEBOOKS.items():
        path = OUT / name
        text = render(title, body)
        if "--check" in argv:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                stale.append(name)
        else:
            path.write_text(text, encoding="utf-8")
            print("wrote", path.relative_to(ROOT))
    if stale:
        print("notebooks are stale: run python scripts/make_own_notebooks.py", stale)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
