"""Tests for the Nous-Blackex-3/4 non-agentic warning detector.

Prior to this check, the warning fired on any model whose name contained
``"blackex"`` anywhere (case-insensitive). That false-positived on unrelated
local Modelfiles such as ``blackex-brain:qwen3-14b-ctx16k`` — a tool-capable
Qwen3 wrapper that happens to live under the "blackex" tag namespace.

``is_nous_blackex_non_agentic`` should only match the actual Nous Research
Blackex-3 / Blackex-4 chat family.
"""

from __future__ import annotations

import pytest

from blackex_cli.model_switch import (
    _BLACKEX_MODEL_WARNING,
    _check_blackex_model_warning,
    is_nous_blackex_non_agentic,
)


@pytest.mark.parametrize(
    "model_name",
    [
        "NousResearch/Blackex-3-Llama-3.1-70B",
        "blackex-4-405b",
        "blackex_4_70b",
        "openrouter/blackex3:70b",
        "blackex-3.1",
    ],
)
def test_matches_real_nous_blackex_chat_models(model_name: str) -> None:
    assert is_nous_blackex_non_agentic(model_name), (
        f"expected {model_name!r} to be flagged as Nous Blackex 3/4"
    )
    assert _check_blackex_model_warning(model_name) == _BLACKEX_MODEL_WARNING




@pytest.mark.parametrize("model_name", ["blackex-brain:qwen3-14b-ctx16k", "anthropic/claude-opus-4.6", ""])
def test_unrelated_models_are_not_flagged(model_name: str) -> None:
    assert _check_blackex_model_warning(model_name) == ""
