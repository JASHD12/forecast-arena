"""A small inference-engine simulator (T477): paged KV cache, chunked prefill, prefix caching.

This is a **simulation, not a measurement**. It counts tokens and KV blocks for a workload of
prompts under three prefix-cache policies and a token-budget scheduler; it never times anything and
never runs a model. Its numbers say how much prefill work a given engine design could skip on the
project's own prompts, and nothing about latency. Everything is deterministic (no clock, no
randomness) and nothing here touches the ledger or a forecast (I1, I4).

Ideas modelled (see docs/explainers/17-inference-engines.md):
- paged KV: the cache is a pool of fixed-size blocks, a sequence owns a list of blocks;
- chunked prefill with a token budget per step, decodes scheduled first;
- prefix caching, two ways: `hash_chain` (vLLM style: only full blocks, each block keyed by a hash
  of its parent block and its own tokens) and `radix` (SGLang style: the longest shared prefix at
  token granularity, found in a trie). Both share KV *blocks* through one index keyed by the prefix
  of each full block, so for radix the saved prefill tokens are exact but the memory is slightly
  overestimated (SGLang's default page size of one token shares the last partial block too).
Both cache policies count every cached prompt token as saved (real engines still recompute the
last prompt token to get its logits).
Tokenisation is a stated proxy: `CHARS_PER_TOKEN` characters per token, taken as consecutive chunks
of the text (identical prefixes give identical tokens). It is not the model's tokenizer.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

CHARS_PER_TOKEN = 4
POLICIES = ("none", "hash_chain", "radix")


def tokenize(text: str, chars_per_token: int = CHARS_PER_TOKEN) -> tuple[str, ...]:
    """The proxy tokenizer: consecutive chunks of `chars_per_token` characters."""
    if chars_per_token < 1:
        raise ValueError("chars_per_token must be at least 1")
    return tuple(text[i : i + chars_per_token] for i in range(0, len(text), chars_per_token))


@dataclass
class BlockAllocator:
    """A pool of `num_blocks` KV blocks of `block_size` tokens with reference counts."""

    num_blocks: int
    block_size: int
    refs: dict[int, int] = field(default_factory=dict)
    free: list[int] = field(default_factory=list)
    peak_used: int = 0

    def __post_init__(self) -> None:
        if self.num_blocks < 1 or self.block_size < 1:
            raise ValueError("pool and block size must be positive")
        self.free = list(range(self.num_blocks - 1, -1, -1))

    @property
    def used(self) -> int:
        """Blocks currently referenced."""
        return len(self.refs)

    def allocate(self) -> int | None:
        """A free block (refcount 1), or None when the pool is exhausted."""
        if not self.free:
            return None
        b = self.free.pop()
        self.refs[b] = 1
        self.peak_used = max(self.peak_used, self.used)
        return b

    def share(self, block: int) -> None:
        """One more owner of `block`."""
        self.refs[block] += 1

    def release(self, block: int) -> None:
        """Drop one owner; the block returns to the pool at zero."""
        self.refs[block] -= 1
        if self.refs[block] == 0:
            del self.refs[block]
            self.free.append(block)


@dataclass(frozen=True)
class Request:
    """A prompt (as tokens) and the number of tokens it will generate."""

    tokens: tuple[str, ...]
    decode_tokens: int = 1

    def __post_init__(self) -> None:
        if not self.tokens or self.decode_tokens < 1:
            raise ValueError("a request needs a prompt and at least one decode token")


@dataclass(frozen=True)
class SimResult:
    """What a run counted. `prefill_saved` tokens were found in the prefix cache."""

    policy: str
    requests: int
    prompt_tokens: int
    prefill_computed: int
    prefill_saved: int
    decode_tokens: int
    steps: int
    peak_blocks: int
    preempted: int

    @property
    def hit_rate(self) -> float:
        """Share of prompt tokens served from the cache."""
        return self.prefill_saved / self.prompt_tokens if self.prompt_tokens else 0.0


def _chain_keys(tokens: Sequence[str], bs: int) -> list[tuple[object, ...]]:
    """Key of every full block: hash-chain style, (parent key, block tokens)."""
    keys: list[tuple[object, ...]] = []
    parent: tuple[object, ...] = ()
    for i in range(len(tokens) // bs):
        parent = (parent, tuple(tokens[i * bs : (i + 1) * bs]))
        keys.append(parent)
    return keys


class _Trie:
    """SGLang style radix match over tokens (a plain trie; the whole prompt is inserted)."""

    def __init__(self) -> None:
        self.root: dict[str, dict[str, object]] = {}

    def match_and_insert(self, tokens: Sequence[str]) -> int:
        """Length of the longest prefix already present; then the prompt is inserted."""
        node: dict[str, dict[str, object]] = self.root
        matched, walking = 0, True
        for t in tokens:
            nxt = node.get(t)
            if nxt is None:
                walking = False
                nxt = {}
                node[t] = nxt
            elif walking:
                matched += 1
            node = nxt  # type: ignore[assignment]
        return matched


@dataclass
class _Seq:
    req: Request
    index: int
    todo: int  # prompt tokens still to compute
    gen: int = 0  # tokens generated so far
    blocks: list[int] = field(default_factory=list)


def simulate(  # noqa: C901, PLR0915
    requests: Sequence[Request],
    *,
    policy: str = "none",
    block_size: int = 16,
    num_blocks: int = 4096,
    token_budget: int = 512,
    max_batch: int = 16,
) -> SimResult:
    """Run `requests` (all present at step 0, served first come first served).

    Each step gives one token to every running decode first, then spends what is left of
    `token_budget` on prompt chunks (chunked prefill): first the admitted sequences still in
    prefill, then new ones, at most `max_batch` sequences at a time. A request is admitted only if
    the pool can hold its non-cached blocks (prompt plus decode tokens); otherwise it waits. A
    running sequence is never evicted, so `preempted` is always 0; a pool too small for even one
    request raises ValueError. Cached blocks are never evicted either (the pool is a sizing input,
    not a cache-eviction study).
    """
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}")
    if token_budget < 1 or max_batch < 1:
        raise ValueError("token_budget and max_batch must be positive")
    pool = BlockAllocator(num_blocks, block_size)
    bs = block_size
    cache: dict[tuple[object, ...], int] = {}  # block key -> block id (the cache holds one ref)
    trie = _Trie()
    waiting = list(enumerate(requests))
    running: list[_Seq] = []
    computed = saved = steps = 0

    def blocks_for(n: int) -> int:
        return math.ceil(n / bs)

    def finish(seq: _Seq) -> None:
        running.remove(seq)
        for b in seq.blocks:
            pool.release(b)

    while waiting or running:
        steps += 1
        budget = token_budget
        for seq in running:  # decodes first
            if seq.todo == 0 and budget > 0:
                seq.gen += 1
                budget -= 1
                if seq.gen >= seq.req.decode_tokens:
                    finish(seq)
        for seq in running:  # chunked prefill of admitted sequences
            if seq.todo and budget > 0:
                take = min(budget, seq.todo)
                seq.todo -= take
                computed += take
                budget -= take
        while waiting and len(running) < max_batch and budget > 0:
            idx, req = waiting[0]
            n = len(req.tokens)
            keys = _chain_keys(req.tokens, bs) if policy != "none" else []
            if policy == "hash_chain":
                hit = 0
                while hit < len(keys) and keys[hit] in cache:
                    hit += 1
                hit_tokens, shared = hit * bs, hit
            elif policy == "radix":
                hit_tokens = trie.match_and_insert(req.tokens)
                shared = 0
                while (
                    shared < len(keys) and keys[shared] in cache and (shared + 1) * bs <= hit_tokens
                ):
                    shared += 1
            else:
                hit_tokens, shared = 0, 0
            need = blocks_for(n + req.decode_tokens) - shared
            if need > len(pool.free):
                if not running:
                    raise ValueError("the pool cannot hold even one request")
                break
            waiting.pop(0)
            seq = _Seq(req, idx, todo=n - hit_tokens)
            for i in range(shared):
                pool.share(cache[keys[i]])
                seq.blocks.append(cache[keys[i]])
            for i in range(shared, blocks_for(n + req.decode_tokens)):
                b = pool.allocate()
                assert b is not None  # noqa: S101
                seq.blocks.append(b)
                if i < len(keys):  # a full prompt block becomes shareable
                    cache[keys[i]] = b
                    pool.share(b)
            saved += hit_tokens
            take = min(budget, seq.todo)
            seq.todo -= take
            computed += take
            budget -= take
            running.append(seq)
    return SimResult(
        policy=policy,
        requests=len(requests),
        prompt_tokens=sum(len(r.tokens) for r in requests),
        prefill_computed=computed,
        prefill_saved=saved,
        decode_tokens=sum(r.decode_tokens for r in requests),
        steps=steps,
        peak_blocks=pool.peak_used,
        preempted=0,
    )


def compare(requests: Sequence[Request], **kw: int) -> list[SimResult]:
    """The same workload under every policy, for the card."""
    return [simulate(requests, policy=p, **kw) for p in POLICIES]


def prompt_requests(
    prompts: Sequence[str], decode_tokens: int = 100, chars_per_token: int = CHARS_PER_TOKEN
) -> list[Request]:
    """Requests from prompt texts with the proxy tokenizer (the output length is an input)."""
    return [Request(tokenize(p, chars_per_token), decode_tokens) for p in prompts if p]


def card(
    results: Sequence[SimResult], *, source: str, chars_per_token: int, block_size: int
) -> dict[str, object]:
    """A JSON-ready result with the labels the site and docs must show."""
    return {
        "label": "simulation, not a measurement",
        "source": source,
        "chars_per_token_proxy": chars_per_token,
        "block_size": block_size,
        "policies": [
            {
                "policy": r.policy,
                "requests": r.requests,
                "prompt_tokens": r.prompt_tokens,
                "prefill_computed": r.prefill_computed,
                "prefill_saved": r.prefill_saved,
                "hit_rate": round(r.hit_rate, 4),
                "steps": r.steps,
                "peak_blocks": r.peak_blocks,
            }
            for r in results
        ],
    }
