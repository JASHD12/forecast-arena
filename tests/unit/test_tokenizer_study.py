"""T517: the tokenizer study measures control strings and digit merging."""

from __future__ import annotations

from tokenizers import Tokenizer, models, pre_tokenizers

from arena.lab import tokenizer_study as ts


def tiny(merge_digits: bool) -> Tokenizer:
    vocab = {"[UNK]": 0, "<|im_end|>": 1, "x": 2, "<": 3, ">": 4, "|": 5, "​": 6}
    for i, c in enumerate("0123456789.-, "):
        vocab[c] = 10 + i
    merges: list[tuple[str, str]] = []
    if merge_digits:
        vocab["12"] = 40
        merges.append(("1", "2"))
    tok = Tokenizer(models.BPE(vocab=vocab, merges=merges, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Split(r"\s+", "removed")
    tok.add_special_tokens(["<|im_end|>"])
    return tok


def test_control_string_is_a_token_before_the_sanitiser_and_not_after() -> None:
    c = ts.control_check(tiny(False))
    assert c["raw_contains_control"] is True and c["sanitised_contains_control"] is False


def test_number_stats_detect_merged_digits() -> None:
    texts = ["price 87.35 and 5", "x 1.5"]
    split = ts.number_stats(tiny(False), texts)
    merged = ts.number_stats(tiny(True), ["12.5 and 3"])
    assert split["numbers"] == 3 and split["all_digits_single_pct"] == 100.0
    assert merged["numbers_with_merged_digits"] == 1


def test_study_rows_have_the_three_measurements() -> None:
    rows = ts.study(tiny(False), ["a 1.5"])
    assert set(rows) == {
        "control tokens / before the sanitiser",
        "control tokens / after the sanitiser",
        "numbers / our prompts",
    }
