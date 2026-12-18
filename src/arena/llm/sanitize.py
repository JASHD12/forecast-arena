"""Neutralise chat-template control strings inside untrusted text (T513, lesson of minbpe).

llama.cpp turns the formatted chat prompt into token ids with special-token parsing on, so a
news title or page text that contains ``<|im_end|>`` could close a turn and start a new one.
Source text is data (S11), never a control token. The sanitiser puts a zero-width space after
the opening ``<`` of every ``<|...|>`` string and of the thinking and tool tags of the Qwen
family, so the tokenizer no longer sees them as one token. Text without such strings is returned
unchanged, byte for byte (I8: no live prompt changes).
"""

from __future__ import annotations

import re

ZWSP = "​"
_CONTROL = re.compile(r"<(\|[A-Za-z0-9_]+\||/?(?:think|tool_call|tool_response)>)")


def neutralise_special(text: str) -> str:
    """`text` with control-token look-alikes broken by a zero-width space; others unchanged."""
    return _CONTROL.sub(lambda m: "<" + ZWSP + m.group(1), text)
