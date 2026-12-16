"""Offline tests of the OpenRouter smoke test's safety rails (no network, no key)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "openrouter_smoketest", Path(__file__).parents[1] / "tools" / "openrouter_smoketest.py")
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)

ON = {"L9_PAID_APIS": "enabled", "OPENROUTER_API_KEY": "dummy"}
CHEAP = {"prompt": "0.00000005", "completion": "0.00000048"}


@pytest.mark.parametrize("env,reason", [
    ({}, "not 'enabled'"),
    ({"L9_PAID_APIS": "yes", "OPENROUTER_API_KEY": "k"}, "not 'enabled'"),
    ({"L9_PAID_APIS": "enabled"}, "not set"),
])
def test_switched_off_without_variable_or_key(env, reason):
    with pytest.raises(st.Refused, match=reason):
        st.check(st.ALLOWED_MODELS[0], CHEAP, env)


def test_model_outside_allow_list_is_refused():
    with pytest.raises(st.Refused, match="allow-list"):
        st.check("openai/gpt-6.3-astra", CHEAP, ON)


def test_worst_case_above_cap_is_refused_even_for_allowed_model():
    expensive = {"prompt": "0.000008", "completion": "0.00004"}
    with pytest.raises(st.Refused, match="exceeds the cap"):
        st.check(st.ALLOWED_MODELS[0], expensive, ON)


def test_highest_price_tier_counts():
    tiered = {**CHEAP, "overrides": [{"prompt": "0.000001", "completion": "0.0001"}]}
    assert st.worst_case_usd(tiered, 1000, 800) >= 800 * 0.0001


def test_cheap_model_passes_and_bound_is_small():
    assert st.check(st.ALLOWED_MODELS[0], CHEAP, ON) < 0.001


def test_answer_block_parsing():
    assert st.extract_json('ok {"verdict": "support", "rationale": "r"} x')["verdict"] == "support"
    assert st.extract_json("no json here") is None
