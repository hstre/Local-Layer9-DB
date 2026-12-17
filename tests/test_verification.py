"""ADR-0009: verification procedures by strength — recorded checks, independent examination of
formalisations and counterexamples, suspension by objections, method dependence, check planning.

Synthetic data only. The precisions of the user's approval (2026-12-17) are referenced as P1-P9.
"""

from __future__ import annotations

import hashlib

import pytest

from layer9db import OpError, metrics, query
from layer9db.research.check_plan import check_plan

from .conftest import run_round


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _ref(name: str) -> dict:
    return {"ref": f"artifacts/{name}", "sha256": _sha(name)}


def _tool(w, label):
    return w.op("register_identity", {"kind": "tool", "label": label}).handle


def _method(w, kind="enumeration", *, scope=None, title=None, artifact="enum.py", actor=None,
            **extra):
    payload = {"type": "method", "title": title or f"synthetic {kind} method",
               "check_kind": kind, "preconditions": ["inputs are integers"],
               "limits": ["only the stated domain"],
               "scope": scope or {"formal_proof": "general", "symbolic": "general",
                                  "enumeration": "general", "numerical": "bounded",
                                  "empirical_data": "sample"}[kind], **extra}
    if artifact:
        payload["artifact"] = _ref(artifact)
    if actor:
        return w.db.submit("create", payload, actor=actor).handle
    return w.op("create", payload).handle


def _claim(w, text="every n in 1..10 satisfies P"):
    return w.claim(text, assumptions=[w.assumption("synthetic: n ranges over 1..10")]).handle


def _check(w, actor, claim, method, *, result="holds", scope="general", out="out-1",
           inp="in-1", reproduces=None, **extra):
    payload = {"target": claim, "method": method, "result": result, "scope": scope,
               "description": "synthetic run of the method on the stated input",
               "input": _ref(inp), "output": _ref(out), **extra}
    kind = w.db.conn.execute("SELECT json_extract(data_json, '$.check_kind') FROM nodes "
                             "WHERE handle=?", (method,)).fetchone()[0]
    if kind in ("formal_proof", "symbolic", "enumeration"):
        payload.setdefault("formalization", "forall n in [1, 10], P n")
    if kind == "enumeration" and scope == "general":
        payload.setdefault("domain", "the integers 1..10, all ten enumerated")
    if result == "witness_against":
        payload.setdefault("witness", {"n": 7})
    if reproduces:
        payload["reproduces"] = reproduces
    return w.db.submit("record_check", payload, actor=actor)


def _witness(w, actor, check, *, via=(), met=True, refutes=True):
    return w.db.submit("check_witness", {
        "check": check, "preconditions_met": met, "refutes": refutes,
        "preconditions": "n = 7 lies in 1..10 and meets every assumption of the claim",
        "refutation": "P(7) is false, so 'every n in 1..10 satisfies P' fails as stated"},
        actor=actor, via=via)


def _faithful(w, actor, check, *, via=(), verdict="faithful"):
    return w.db.submit("check_formalization", {
        "check": check, "verdict": verdict,
        "reason": "the formal statement quantifies over exactly the claim's domain and "
                  "uses its definition of P"}, actor=actor, via=via)


def _examined(w, actor, method, verdict="fit"):
    """ADR-0010 E2: an identity other than the method's author examines its fitness."""
    return w.db.submit("examine_method", {
        "method": method, "verdict": verdict,
        "reason": "the script implements the stated check and its preconditions are tested",
        "scope": "claims over the stated finite domain"}, actor=actor)


@pytest.fixture
def tools(w):
    return _tool(w, "ci-runner-a"), _tool(w, "ci-runner-b"), _tool(w, "ci-runner-c")


def _refuting_check(w, tools, claim=None, method=None):
    """A counterexample check, reproduced by another tool and confirmed independently — all
    without a human in the chain."""
    a, b, c = tools
    claim = claim or _claim(w)
    method = method or _method(w, "numerical", actor=a)
    chk = _check(w, a, claim, method, result="witness_against", scope="bounded",
                 bound="n in 1..10").handle
    _check(w, b, claim, method, result="witness_against", scope="bounded",
           bound="n in 1..10", reproduces=chk)
    _witness(w, c, chk, via=[w.gpt])
    return claim, method, chk


# ── E1: method description (rule 5, rule 6) ───────────────────────────────────────────────────

def test_a_check_method_documents_preconditions_limits_and_scope(w):
    with pytest.raises(OpError, match="preconditions"):
        w.op("create", {"type": "method", "title": "m", "check_kind": "symbolic",
                        "limits": ["real inputs only"], "scope": "general"})
    with pytest.raises(OpError, match="limits"):
        w.op("create", {"type": "method", "title": "m", "check_kind": "symbolic",
                        "preconditions": ["polynomial input"], "scope": "general"})
    with pytest.raises(OpError, match="scope"):   # rule 2: numerical is never general
        _method(w, "numerical", scope="general")
    with pytest.raises(OpError, match="check_kind"):
        _method(w, "guesswork", scope="general")
    # a method without check kind (proof idea, prompt template) keeps working as before
    assert w.op("create", {"type": "method", "title": "a proof idea"}).handle.startswith("M-")


def test_existing_methods_are_pointed_out_never_merged(w):
    m1 = _method(w, "symbolic", title="Groebner basis check", artifact="gb.py")
    r = w.op("create", {"type": "method", "title": "Groebner basis check",
                        "check_kind": "symbolic", "preconditions": ["polynomial ideal"],
                        "limits": ["char 0"], "scope": "general", "artifact": _ref("gb.py")})
    assert r.handle != m1
    assert any(m1 in n and "same artifact" in n for n in r.notes)
    assert any("possible duplicate method" in n for n in r.notes)
    found = query.methods_for(w.db.conn, "symbolic")
    assert [m["method"] for m in found] == [m1, r.handle]


def test_a_new_version_keeps_the_kind_and_starts_its_own_record(w, tools):
    old = _method(w, "numerical", artifact="v1.py")
    new = _method(w, "numerical", artifact="v2.py")
    w.op("link", {"src": new, "rel": "SUPERSEDES", "dst": old})
    assert query.method_versions(w.db.conn, old) == [old, new]
    other = _method(w, "symbolic", artifact="s.py")
    with pytest.raises(OpError, match="check kind"):
        w.op("link", {"src": other, "rel": "SUPERSEDES", "dst": old})
    c = _claim(w)
    _check(w, tools[0], c, old, scope="bounded", bound="n <= 10")
    assert query.method_record(w.db.conn, old)["uses"] == 1
    assert query.method_record(w.db.conn, new)["uses"] == 0   # nothing inherited (DESi S7)


# ── E2: recorded checks ───────────────────────────────────────────────────────────────────────

def test_record_check_validates_scope_formalization_and_witness(w, tools):
    a = tools[0]
    c = _claim(w)
    num = _method(w, "numerical")
    with pytest.raises(OpError, match="scope"):
        _check(w, a, c, num, scope="general")            # rule 2
    with pytest.raises(OpError, match="bound"):
        _check(w, a, c, num, scope="bounded")
    enum = _method(w, "enumeration")
    with pytest.raises(OpError, match="domain"):
        _check(w, a, c, enum, domain="")
    proof = _method(w, "formal_proof", artifact="Proof.lean")
    with pytest.raises(OpError, match="formalization"):
        _check(w, a, c, proof, formalization="")
    with pytest.raises(OpError, match="witness"):
        _check(w, a, c, num, result="witness_against", scope="bounded", bound="n<=10",
               witness="")
    plain = w.op("create", {"type": "method", "title": "a proof idea"}).handle
    with pytest.raises(OpError, match="no method for recorded checks"):
        _check(w, a, c, plain)
    with pytest.raises(OpError, match="sha256"):
        _check(w, a, c, num, scope="bounded", bound="n<=10", input={"ref": "x"})


def test_reproduction_shows_reproducibility_only(w, tools):
    """P2: the same script with the same output hash is reproducible, not correct."""
    a, b, _ = tools
    c = _claim(w)
    m = _method(w, "numerical", actor=a)
    chk = _check(w, a, c, m, result="witness_against", scope="bounded", bound="n<=10").handle
    with pytest.raises(OpError, match="another identity"):
        _check(w, a, c, m, result="witness_against", scope="bounded", bound="n<=10",
               reproduces=chk)
    with pytest.raises(OpError, match="same method"):
        _check(w, b, c, _method(w, "numerical", artifact="other.py"),
               result="witness_against", scope="bounded", bound="n<=10", reproduces=chk)
    _check(w, b, c, m, result="witness_against", scope="bounded", bound="n<=10",
           reproduces=chk)
    st = query.checks_of(w.db.conn, c)[0]["derived"]
    assert st["level"] == "reproduced" and not st["witness_confirmed_by"]
    assert not st["refutes"]                         # reproduction alone refutes nothing
    assert w.status(c) != "refuted"


def test_a_failed_reproduction_raises_an_objection_and_suspends(w, tools):
    a, b, _ = tools
    c = _claim(w)
    m = _method(w, "numerical", actor=a)
    chk = _check(w, a, c, m, result="witness_against", scope="bounded", bound="n<=10").handle
    r = _check(w, b, c, m, result="witness_against", scope="bounded", bound="n<=10",
               reproduces=chk, out="out-different")
    assert any("does not reproduce" in n for n in r.notes)
    st = query.checks_of(w.db.conn, c)[0]["derived"]
    assert st["level"] == "documented" and st["suspended"]


# ── P1, P2: counterexample prevails over verdicts, without a human ────────────────────────────

def test_independently_confirmed_counterexample_refutes_against_unanimous_support(w, tools):
    c = _claim(w)
    run_round(w, c, {w.claude: {}, w.gpt: {}, w.gemini: {}})
    assert w.status(c) == "validated"
    _refuting_check(w, tools, claim=c)
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "refuted"
    assert "VERDICT_OBJECTION_CONFLICT" in view["flags"]       # dissent visible, not resolved
    assert any("verified counterexample" in r for r in view["status_reasons"])
    # no identity in the check chain is human
    kinds = {r[0] for r in w.db.conn.execute(
        "SELECT i.kind FROM provenance p JOIN identities i ON i.handle=p.actor "
        "WHERE p.handle LIKE 'U-%'")}
    assert kinds == {"tool"}


def test_witness_examination_is_independent_of_check_author_and_claim_author(w, tools):
    a, b, _ = tools
    c = _claim(w)
    m = _method(w, "numerical", actor=a)
    chk = _check(w, a, c, m, result="witness_against", scope="bounded", bound="n<=10").handle
    _check(w, b, c, m, result="witness_against", scope="bounded", bound="n<=10",
           reproduces=chk)
    with pytest.raises(OpError, match="another identity"):
        _witness(w, a, chk)
    with pytest.raises(OpError, match="asserted"):
        _witness(w, w.human, chk)               # the claim's author
    assert w.status(c) != "refuted"
    holds = _check(w, a, c, m, scope="bounded", bound="n<=10", inp="in-2").handle
    with pytest.raises(OpError, match="no counterexample"):
        _witness(w, b, holds)


def test_disputed_witness_suspends_and_marks_for_rereview(w, tools):
    a, b, c3 = tools
    claim, method, chk = _refuting_check(w, tools)
    assert w.status(claim) == "refuted"
    # another independent examiner disputes the preconditions: objection against the check
    _witness(w, b, chk, via=[w.gemini], met=False)
    view = query.get(w.db.conn, claim)
    assert view["epistemic_status"] == "needs_rereview"         # P6: no automatic reversal
    assert any("suspended" in r for r in view["status_reasons"])
    o = w.db.conn.execute("SELECT handle, kind, against FROM objections").fetchone()
    assert (o["kind"], o["against"]) == ("scope", chk)
    # the objection is about the check, not the claim: it does not make the claim contested
    assert "contested" not in view["epistemic_status"]
    # the disputer withdraws after re-checking: the counterexample takes effect again
    w.db.submit("respond_objection", {"objection": o["handle"], "stance": "withdraw",
                                      "reason": "re-checked: n = 7 is inside the domain"},
                actor=b, via=[w.gemini])
    assert w.status(claim) == "refuted"


# ── P3, P4, E5: formal verification ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind,bit", [("formal_proof", "FORMAL_PROOF_CHECKED"),
                                      ("symbolic", "SYMBOLICALLY_VERIFIED"),
                                      ("enumeration", "EXHAUSTIVELY_ENUMERATED")])
def test_formal_kinds_stay_distinguishable(w, tools, kind, bit):
    a, b, _ = tools
    c = _claim(w)
    m = _method(w, kind, artifact=f"{kind}.src")
    chk = _check(w, a, c, m).handle
    assert "FORMALLY_VERIFIED" not in w.flags(c)              # documented only
    _check(w, b, c, m, reproduces=chk)
    assert "FORMALLY_VERIFIED" not in w.flags(c)              # formalization not examined
    _faithful(w, b, chk, via=[w.gpt])
    assert "FORMALLY_VERIFIED" not in w.flags(c)              # method unexamined (ADR-0010)
    _examined(w, tools[2], m)
    flags = w.flags(c)
    assert {"FORMALLY_VERIFIED", bit} <= flags
    others = {"FORMAL_PROOF_CHECKED", "SYMBOLICALLY_VERIFIED", "EXHAUSTIVELY_ENUMERATED"} - {bit}
    assert not (flags & others)
    assert query.get(w.db.conn, c)["flag_evidence"][bit] == [chk]


def test_numerical_or_bounded_checks_and_reviews_never_verify_formally(w, tools):
    a, b, _ = tools
    c = _claim(w)
    num = _method(w, "numerical")
    chk = _check(w, a, c, num, scope="bounded", bound="n<=10").handle
    _check(w, b, c, num, scope="bounded", bound="n<=10", reproduces=chk)
    sym = _method(w, "symbolic", artifact="cas.py")
    s = _check(w, a, c, sym, scope="bounded", bound="real n only").handle
    _check(w, b, c, sym, scope="bounded", bound="real n only", reproduces=s)
    _faithful(w, b, s, via=[w.gpt])
    run_round(w, c, {w.claude: {}, w.gpt: {}, w.gemini: {}})       # a unanimous jury
    assert "FORMALLY_VERIFIED" not in w.flags(c)
    assert w.status(c) == "validated"                               # procedure passed, no proof


def test_unfaithful_formalization_raises_an_objection_and_suspends(w, tools):
    a, b, _ = tools
    c = _claim(w)
    m = _method(w, "formal_proof", artifact="P.lean")
    chk = _check(w, a, c, m).handle
    _check(w, b, c, m, reproduces=chk)
    _faithful(w, b, chk, via=[w.gpt])
    _examined(w, tools[2], m)
    assert "FORMALLY_VERIFIED" in w.flags(c)
    _faithful(w, b, chk, via=[w.gemini], verdict="unfaithful")
    assert "FORMALLY_VERIFIED" not in w.flags(c)
    assert w.status(c) == "needs_rereview"
    with pytest.raises(OpError, match="another identity"):
        _faithful(w, a, chk)


def _one_line_round(w, c):
    """Two families support; only one has a documented own derivation (one line)."""
    run_round(w, c, {w.claude: {}, w.gpt: {"derivation": {"kind": "none"}}})


def _verified(w, tools, c, artifact="P.lean"):
    a, b, _ = tools
    m = _method(w, "formal_proof", artifact=artifact)
    chk = _check(w, a, c, m, inp=artifact).handle
    _check(w, b, c, m, reproduces=chk, inp=artifact)
    _faithful(w, b, chk, via=[w.gemini])
    _examined(w, tools[2], m)
    return chk


def test_formal_verification_is_one_derivation_line_under_logic_3(w, tools):
    w.op("set_ruleset", {"version": "rs-9", "params": {"status_logic": 3}})
    c = _claim(w)
    _verified(w, tools, c)
    _one_line_round(w, c)
    assert w.status(c) == "validated"


def test_logic_2_does_not_count_formal_verification_as_a_line(w, tools):
    w.op("set_ruleset", {"version": "rs-9", "params": {"status_logic": 2}})
    c = _claim(w)
    _verified(w, tools, c)
    _one_line_round(w, c)
    assert "FORMALLY_VERIFIED" in w.flags(c)
    assert w.status(c) != "validated"


def test_repeated_formal_verification_adds_no_independence(w, tools):
    """P3: however many checks, FORMALLY_VERIFIED is one line."""
    w.op("set_ruleset", {"version": "rs-9", "params": {"status_logic": 3,
                                                         "min_independent_lines": 4}})
    c = _claim(w)
    _verified(w, tools, c, "P1.lean")
    _verified(w, tools, c, "P2.lean")
    run_round(w, c, {w.claude: {}, w.gpt: {}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] != "validated"
    # two reviews with own derivations + one line for formal verification = 3 < 4
    assert any("fewer than 4 independent derivation lines" in r for r in view["status_reasons"])


# ── P3 rule 3: failed proofs do not refute ────────────────────────────────────────────────────

def test_rejected_or_undecided_checks_do_not_refute(w, tools):
    a = tools[0]
    c = _claim(w)
    m = _method(w, "formal_proof", artifact="P.lean")
    r = _check(w, a, c, m, result="rejected")
    assert any("does not refute" in n for n in r.notes)
    _check(w, a, c, m, result="undecided", inp="in-2")
    assert w.status(c) == "unchecked"
    assert {d["result"] for d in query.dead_ends(w.db.conn, c)} == {"rejected", "undecided"}


# ── P5: objections against a check or its method suspend both effects ────────────────────────

def test_objection_against_the_check_suspends_refutation(w, tools):
    claim, _, chk = _refuting_check(w, tools)
    o = w.db.submit("raise_objection", {
        "target": claim, "against": chk, "kind": "formal_error", "severity": "major",
        "text": "the script reads the domain as 0..9"}, actor=w.human, via=[w.claude]).handle
    assert w.status(claim) == "needs_rereview"
    w.db.submit("respond_objection", {"objection": o, "stance": "withdraw",
                                      "reason": "the domain is read correctly"},
                actor=w.human, via=[w.claude])
    assert w.status(claim) == "refuted"


def _object_to(w, claim, check, text="the reproduction ran a patched copy of the script"):
    return w.db.submit("raise_objection", {
        "target": claim, "against": check, "kind": "formal_error", "severity": "critical",
        "text": text}, actor=w.human, via=[w.claude]).handle


def _withdraw(w, o):
    w.db.submit("respond_objection", {"objection": o, "stance": "withdraw",
                                      "reason": "the copy was byte-identical after all"},
                actor=w.human, via=[w.claude])


def _state(w, claim):
    (st,) = [c["derived"] for c in query.checks_of(w.db.conn, claim) if "derived" in c]
    return st


def _reproductions(w, claim):
    return [r[0] for r in w.db.conn.execute(
        "SELECT handle FROM checks WHERE claim=? AND reproduces IS NOT NULL ORDER BY seq",
        (claim,))]


def test_contested_only_reproduction_suspends_refutation(w, tools):
    """Cross-review of ff4e424: an objection against the only reproduction left the claim
    refuted. A contested reproduction is no evidence; without a valid one the check is suspended
    and the claim needs re-review — no reversal, and the effect returns once the objection goes."""
    claim, _, chk = _refuting_check(w, tools)
    assert w.status(claim) == "refuted"
    (rep,) = _reproductions(w, claim)
    o = _object_to(w, claim, rep)
    assert w.status(claim) == "needs_rereview"
    st = _state(w, claim)
    assert st["level"] == "documented" and st["contested_reproductions"] == [rep]
    assert not st["refutes"] and st["would_refute"]
    assert any(rep in s for s in st["suspended"])
    _withdraw(w, o)
    assert w.status(claim) == "refuted"


def test_contested_only_reproduction_suspends_formal_verification(w, tools):
    c = _claim(w)
    chk = _verified(w, tools, c)
    assert "FORMALLY_VERIFIED" in w.flags(c)
    (rep,) = _reproductions(w, c)
    o = _object_to(w, c, rep)
    assert "FORMALLY_VERIFIED" not in w.flags(c)
    assert "FORMAL_PROOF_CHECKED" not in w.flags(c)
    assert w.status(c) == "needs_rereview"
    _withdraw(w, o)
    assert "FORMALLY_VERIFIED" in w.flags(c)
    assert chk


def test_one_contested_reproduction_among_several(w, tools):
    """Several reproductions, one contested: the others still carry the level and the effect;
    contesting all of them suspends it."""
    a, b, c3 = tools
    d = _tool(w, "ci-runner-d")
    claim, method, chk = _refuting_check(w, tools)
    _check(w, d, claim, method, result="witness_against", scope="bounded",
           bound="n in 1..10", reproduces=chk)
    r1, r2 = _reproductions(w, claim)
    _object_to(w, claim, r1)
    assert w.status(claim) == "refuted"
    st = _state(w, claim)
    assert st["reproduced_by"] == [r2] and st["contested_reproductions"] == [r1]
    _object_to(w, claim, r2, text="this run also used the patched copy")
    assert w.status(claim) == "needs_rereview"

    v = _claim(w, "every n in 1..10 satisfies Q")
    vchk = _verified(w, tools, v, artifact="Q.lean")
    m = w.db.conn.execute("SELECT method FROM checks WHERE handle=?", (vchk,)).fetchone()[0]
    _check(w, d, v, m, reproduces=vchk, inp="Q.lean")
    v1, v2 = _reproductions(w, v)
    _object_to(w, v, v1)
    assert "FORMALLY_VERIFIED" in w.flags(v)
    _object_to(w, v, v2, text="this run also used the patched copy")
    assert "FORMALLY_VERIFIED" not in w.flags(v) and w.status(v) == "needs_rereview"


def test_objection_against_the_method_suspends_verification_and_refutation(w, tools):
    c1 = _claim(w)
    chk = _verified(w, tools, c1)
    m = w.db.conn.execute("SELECT method FROM checks WHERE handle=?", (chk,)).fetchone()[0]
    c2, m2, _ = _refuting_check(w, tools)
    assert "FORMALLY_VERIFIED" in w.flags(c1) and w.status(c2) == "refuted"
    for method in (m, m2):
        w.db.submit("raise_objection", {
            "target": method, "kind": "formal_error", "severity": "major",
            "text": "the checker accepts sorry as a proof term"},
            actor=w.human, via=[w.claude])
    assert "FORMALLY_VERIFIED" not in w.flags(c1)
    assert w.status(c1) == "needs_rereview" and w.status(c2) == "needs_rereview"
    with pytest.raises(OpError, match="no round and no against"):
        w.db.submit("raise_objection", {"target": m, "against": chk, "kind": "other",
                                        "text": "x is wrong here"}, actor=w.human)


# ── P6: a faulty method: dependents identifiable, no automatic reversal ──────────────────────

def test_method_found_faulty_marks_dependents_without_reversing(w, tools):
    claim, method, chk = _refuting_check(w, tools)
    about = w.claim("the method decides P correctly for n in 1..10",
                    assumptions=[w.assumption("synthetic: P is decidable")]).handle
    w.op("link", {"src": about, "rel": "CONCERNS_METHOD", "dst": method})
    assert w.status(claim) == "refuted"
    deps = query.dependents_of_method(w.db.conn, method)
    assert {d["check"] for d in deps} >= {chk} and {d["claim"] for d in deps} == {claim}
    # the claim about the method is contested (an open counterexample objection)
    w.db.submit("raise_objection", {"target": about, "kind": "counterexample",
                                    "severity": "critical",
                                    "text": "for n = 3 the method answers wrongly"},
                actor=w.human, via=[w.gpt])
    assert w.status(about) == "contested"
    view = query.get(w.db.conn, claim)
    assert view["epistemic_status"] == "needs_rereview"     # not "supported", not "validated"
    assert any(f"claim {about} about method {method} is contested" in r
               for r in view["status_reasons"])
    rec = query.method_record(w.db.conn, method)
    assert rec["suspension"] and rec["claims_about_method"] == [about]
    assert rec["uses"] == 1 and rec["reproduced"] == 1


# ── embargo: a check of a blind claim is invisible and ineffective ───────────────────────────

def test_check_recorded_while_blind_is_embargoed(w, tools):
    c = _claim(w)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    status = w.status(c)
    _refuting_check(w, tools, claim=c)
    assert w.status(c) == status                          # frozen
    assert query.checks_of(w.db.conn, c) == []            # invisible to others
    assert len(query.checks_of(w.db.conn, c, reader=tools[0])) == 1   # its author sees it
    for who in (w.claude, w.gpt):
        w.review(rnd, who)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    assert w.status(c) == "refuted"


# ── E7: planning and the audit count ─────────────────────────────────────────────────────────

def test_plan_prefers_deterministic_checks_and_names_what_it_skips(w):
    """ADR-0010 E4 replaces the ADR-0009 fallback: a missing method is no reason for a jury."""
    c = _claim(w)
    plan = check_plan(w.db.conn, c, features={"formal": True, "finite_domain": True})
    assert plan["planned"] == [] and plan["jury"]["role"] == "not_planned"
    assert {s["reason"].split(" ")[0] for s in plan["skipped"]
            if s["kind"] in ("formal_proof", "symbolic", "enumeration")} == {"no_method"}
    assert {s["kind"] for s in plan["next_steps"]
            if s["task"] == "METHOD_DEVELOPMENT"} >= {"formal_proof", "symbolic", "enumeration"}
    m = _method(w, "enumeration")
    plan = check_plan(w.db.conn, c, features={"formal": True, "finite_domain": True})
    assert plan["planned"] == []                       # same kind, not linked: a candidate only
    assert any(m in s["reason"] for s in plan["skipped"] if s["kind"] == "enumeration")
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    plan = check_plan(w.db.conn, c, features={"formal": True, "finite_domain": True})
    assert [p["kind"] for p in plan["planned"]] == ["enumeration"]
    assert plan["jury"]["role"] == "complement" and plan["jury"]["approval_required"]
    assert {"task": "METHOD_EXAMINATION", "method": m} in plan["next_steps"]
    norm = w.claim("the procedure ought to be preferred", category="NORMATIVE").handle
    plan = check_plan(w.db.conn, norm, jury_cost_usd=0.12)
    assert plan["planned"] == [] and plan["jury"]["role"] == "primary"
    plan = check_plan(w.db.conn, norm, jury_cost_usd=2.0, max_cost_usd=1.0)
    assert plan["jury"]["role"] == "not_planned"
    assert any(s["reason"].startswith("cost") for s in plan["skipped"])


def test_plan_skips_suspended_methods(w, tools):
    c = _claim(w)
    m = _method(w, "enumeration")
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    w.db.submit("raise_objection", {"target": m, "kind": "formal_error",
                                    "text": "off by one in the loop bound"},
                actor=w.human, via=[w.gpt])
    plan = check_plan(w.db.conn, c, features={"formal": True, "finite_domain": True})
    assert plan["planned"] == [] and plan["jury"]["role"] == "not_planned"
    assert any("suspended" in s["reason"] for s in plan["skipped"])


def test_jury_despite_decisive_check_is_counted(w, tools):
    c, _, chk = _refuting_check(w, tools)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    assert metrics.jury_despite_check(w.db.conn) == [{"round": rnd, "claim": c,
                                                      "checks": [chk]}]


# ── P7: deterministic rebuild of a generation-5 journal ──────────────────────────────────────

def test_rebuild_reproduces_checks_and_their_effects(w, tools):
    from .test_journal import _snapshot
    claim, method, chk = _refuting_check(w, tools)
    c2 = _claim(w, "every n in 1..10 satisfies Q")
    _verified(w, tools, c2)
    w.db.submit("raise_objection", {"target": method, "kind": "formal_error",
                                    "text": "the loop skips n = 10"},
                actor=w.human, via=[w.claude])
    before = _snapshot(w.db)
    checks = w.db.conn.execute("SELECT * FROM checks ORDER BY handle").fetchall()
    statuses = {r[0]: (r[1], r[2], r[3]) for r in w.db.conn.execute(
        "SELECT handle, epistemic_status, flags, status_json FROM nodes")}
    w.db.rebuild()
    assert _snapshot(w.db) == before
    assert [tuple(r) for r in w.db.conn.execute("SELECT * FROM checks ORDER BY handle")] == [
        tuple(r) for r in checks]
    assert {r[0]: (r[1], r[2], r[3]) for r in w.db.conn.execute(
        "SELECT handle, epistemic_status, flags, status_json FROM nodes")} == statuses
    assert w.status(claim) == "needs_rereview" and "FORMALLY_VERIFIED" in w.flags(c2)
