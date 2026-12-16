"""Claim identity (paper §12) and MIVP actor identity (§10.8)."""

from __future__ import annotations

import hashlib

import pytest

from layer9db import OpError, mivp, query
from layer9db.canonical import spl_compat_id


def test_structured_claim_spl_compat_id_matches_spl_gateway_hash_claim():
    # spl_gateway.hash_claim: sha256("subject|predicate|object|scope") after canonicalisation.
    # Since ADR-0003 this is the documented SPL mapping, not the Layer-9 identity.
    expected = hashlib.sha256(b"paris|capital_of|france|").hexdigest()
    assert spl_compat_id("Paris is the capital of France", subject="Paris (city)",
                         predicate="capital_of", obj="  France ") == "sha256:" + expected


def test_same_proposition_is_a_co_assertion_not_a_new_claim(w):
    # ADR-0003 (F-4): spacing is typography and is normalised; case is not (see
    # test_review_corrections2 for the case-sensitive counterparts)
    c1 = w.claim("The Klein bottle   has NO inside").handle
    r = w.claim(" The Klein bottle has NO inside ", via=[w.claude])
    assert r.handle == c1
    assert any("co-assertion" in n for n in r.notes)
    assert w.db.conn.execute("SELECT COUNT(*) FROM nodes WHERE type='claim'").fetchone()[0] == 1
    roles = [p["role"] for p in query.get(w.db.conn, c1)["provenance"]]
    assert roles == ["claim", "co-assert"]


def test_same_proposition_with_other_category_is_refused(w):
    w.claim("x is the case")
    with pytest.raises(OpError, match="category_mismatch"):
        w.op("claim", {"statement": "x is the case", "category": "EMPIRICAL",
                       "modality": "hypothesis"})


def test_handles_are_short_and_deterministic(w):
    a = w.assumption()
    c = w.claim(assumptions=[a]).handle
    assert (a, c) == ("A-1", "C-1")
    view = query.get(w.db.conn, c)
    assert view["claim_id"].startswith("sha256:")
    assert view["canonicalization_lineage"] == [
        # ADR-0003 §1: claim_id = proposition (l9-canon-2) under its premises (l9-claim-2)
        {"spl_version": "l9-canon-2+l9-claim-2", "claim_id": view["claim_id"]}
    ]


def test_declared_identity_follows_mivp_layout():
    d = mivp.declared_identity("m", policy={"system": "p"}, runtime={"temperature": 0})
    mh, ph, rh = (bytes.fromhex(d[k]) for k in ("mh", "ph", "rh"))
    cih = hashlib.sha256(b"\x04MIVP-CIH-V1\x00" + mh + ph + rh).hexdigest()
    assert d["cih"] == cih
    assert d["verification"] == "declared"
    ph_expected = hashlib.sha256(b'\x02MIVP-POLICY-V1\x00{"system":"p"}').hexdigest()
    assert d["ph"] == ph_expected


def test_configuration_change_creates_new_identity_same_config_reuses(w):
    payload = {"kind": "llm", "label": "claude @ claude.ai", "model_family": "anthropic-claude",
               "declared_model": "claude-opus-5-5"}
    same = w.op("register_identity", payload)
    assert same.handle == w.claude
    changed = w.op("register_identity", {**payload, "policy": {"project": "klein v2"}})
    assert changed.handle not in (w.claude, w.gpt)
    assert any("configuration differs" in n for n in changed.notes)


def test_first_identity_must_be_human(tmp_path):
    from layer9db import Layer9
    db = Layer9(tmp_path / "x")
    with pytest.raises(OpError, match="bootstrap"):
        db.submit("register_identity", {"kind": "llm", "label": "a", "model_family": "f"},
                  actor=None)
    db.close()


def test_attested_levels_are_not_faked(w):
    with pytest.raises(OpError, match="not implemented"):
        w.op("register_identity", {"kind": "llm", "label": "local", "model_family": "llama",
                                   "verification": "soft"})
