"""Can this machine run Qwen4-35B-A3B on LiteRT-LM? (T487)

The model card (https://huggingface.co/litert-community/Qwen4-35B-A3B, read 2026-12-04) states the
minimums: a GPU with 24 GB or more of VRAM, or 32 GB or more of RAM for CPU only (Apple Silicon
needs 36 GB; this lab runs on Linux). The check is a pure function over measured numbers; the
notebook measures them first and stops with a recorded `not_runnable` result instead of trying
(nothing is estimated, I5). Free Colab is not assumed to meet it: the numbers come from the session.
"""

from __future__ import annotations

MIN_RAM_GB = 32.0
MIN_VRAM_GB = 24.0


def not_runnable(ram_gb: float | None, vram_gb: float | None) -> str | None:
    """None if the model card's minimums are met, else the reason (unknown counts as unmet)."""
    ram_ok = ram_gb is not None and ram_gb >= MIN_RAM_GB
    vram_ok = vram_gb is not None and vram_gb >= MIN_VRAM_GB
    if ram_ok or vram_ok:
        return None
    r = "unknown" if ram_gb is None else f"{ram_gb:g} GB"
    v = "none or unknown" if vram_gb is None else f"{vram_gb:g} GB"
    return (
        f"RAM {r} is below {MIN_RAM_GB:g} GB (CPU) and GPU memory {v} is below {MIN_VRAM_GB:g} GB: "
        "the model card's minimums are not met"
    )


def largest_vram_gb(gpus: list[dict[str, float | str]]) -> float | None:
    """The largest GPU memory of a `serve_bench.gpu_info()` list, None without a GPU."""
    sizes = [float(g["vram_gb"]) for g in gpus if "vram_gb" in g]
    return max(sizes) if sizes else None
