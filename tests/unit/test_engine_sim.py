"""T477: the engine simulator on tiny workloads whose answers are worked out by hand."""

import pytest

from arena.lab import engine_sim as sim


def toks(s: str) -> tuple[str, ...]:
    return tuple(s)


def test_proxy_tokenizer_chunks_text_and_keeps_prefixes() -> None:
    assert sim.tokenize("abcdefghi") == ("abcd", "efgh", "i")
    assert sim.tokenize("abcdWXYZ")[0] == sim.tokenize("abcdefgh")[0]
    with pytest.raises(ValueError):
        sim.tokenize("x", 0)


def test_allocator_reference_counts_and_exhaustion() -> None:
    p = sim.BlockAllocator(2, 4)
    a, b = p.allocate(), p.allocate()
    assert a is not None and b is not None and p.allocate() is None
    p.share(a)
    p.release(a)
    assert p.used == 2  # one owner left
    p.release(a)
    assert p.used == 1 and p.peak_used == 2 and p.allocate() == a


def test_single_request_counts() -> None:
    # 10 prompt tokens + 3 decode tokens, blocks of 4: ceil(13 / 4) = 4 blocks; one step of prefill
    # (budget 512), then three decode steps
    r = sim.simulate([sim.Request(toks("abcdefghij"), 3)], block_size=4)
    assert (r.prefill_computed, r.prefill_saved, r.steps, r.peak_blocks) == (10, 0, 4, 4)
    assert r.hit_rate == 0.0


def test_chunked_prefill_takes_more_steps_but_computes_the_same() -> None:
    # budget 4: prefill 4 + 4 + 2 in steps 1 to 3, then 3 decodes in steps 4 to 6
    r = sim.simulate([sim.Request(toks("abcdefghij"), 3)], block_size=4, token_budget=4)
    assert (r.prefill_computed, r.steps) == (10, 6)


def test_decodes_are_scheduled_before_prefill() -> None:
    # A (4 tokens, 2 decode) is running when B (8 tokens) is admitted with a budget of 5.
    # Step 1: A prefill 4 (budget 1 left), B admitted with 1 token. Step 2: A decodes (1), B gets 4.
    r = sim.simulate(
        [sim.Request(toks("aaaa"), 2), sim.Request(toks("bbbbbbbb"), 1)],
        block_size=4,
        token_budget=5,
        max_batch=4,
    )
    # step 3: A decodes (finishes), B gets 3 more (1 + 4 + 3 = 8), step 4: B decodes
    assert (r.prefill_computed, r.steps) == (12, 4)


def test_hash_chain_shares_only_full_blocks() -> None:
    same = [sim.Request(toks("abcdefghij"), 1)] * 2
    none, hc, rx = (sim.simulate(same, policy=p, block_size=4) for p in sim.POLICIES)
    assert (none.prefill_computed, none.prefill_saved, none.peak_blocks) == (20, 0, 6)
    # B reuses A's two full blocks (8 tokens) and recomputes 2; three blocks for A, one more for B
    assert (hc.prefill_computed, hc.prefill_saved, hc.peak_blocks) == (12, 8, 4)
    # radix matches all 10 identical tokens, but shares blocks only up to the last full block
    assert (rx.prefill_computed, rx.prefill_saved, rx.peak_blocks) == (10, 10, 4)


def test_radix_matches_a_partial_block_that_hash_chain_cannot() -> None:
    w = [sim.Request(toks("abcdefghij"), 1), sim.Request(toks("abcdefXYZW"), 1)]
    hc = sim.simulate(w, policy="hash_chain", block_size=4)
    rx = sim.simulate(w, policy="radix", block_size=4)
    assert hc.prefill_saved == 4  # block 0 only: block 1 differs at its 3rd token
    assert rx.prefill_saved == 6  # six identical leading tokens
    assert rx.hit_rate == pytest.approx(6 / 20) and hc.hit_rate == pytest.approx(4 / 20)


def test_no_shared_prefix_means_no_savings() -> None:
    w = [sim.Request(toks("abcdefgh"), 1), sim.Request(toks("ijklmnop"), 1)]
    for p in ("hash_chain", "radix"):
        assert sim.simulate(w, policy=p, block_size=4).prefill_saved == 0


def test_a_small_pool_makes_requests_wait_but_work_is_unchanged() -> None:
    w = [sim.Request(toks("abcdefghij"), 2)] * 3  # three blocks each (ceil(12 / 4))
    big = sim.simulate(w, block_size=4, num_blocks=100)
    small = sim.simulate(w, block_size=4, num_blocks=3)
    assert small.peak_blocks == 3 and big.peak_blocks == 9
    assert small.prefill_computed == big.prefill_computed == 30
    assert small.steps > big.steps
    with pytest.raises(ValueError, match="cannot hold"):
        sim.simulate(w, block_size=4, num_blocks=2)


def test_compare_orders_savings_and_input_checks() -> None:
    w = [sim.Request(toks("abcdefghij" + c), 1) for c in "xyz"]
    none, hc, rx = sim.compare(w, block_size=4)
    assert none.prefill_saved <= hc.prefill_saved <= rx.prefill_saved
    assert [r.policy for r in (none, hc, rx)] == list(sim.POLICIES)
    with pytest.raises(ValueError):
        sim.simulate(w, policy="lru")
    with pytest.raises(ValueError):
        sim.simulate(w, token_budget=0)
    with pytest.raises(ValueError):
        sim.Request((), 1)
    with pytest.raises(ValueError):
        sim.Request(toks("a"), 0)
