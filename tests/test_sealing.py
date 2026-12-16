"""Commit-reveal (ADR-0005 §3), automation (§4) and the synthetic end-to-end run (§5).

Synthetic data only; the key pairs are generated in memory per test and never stored.
"""

from __future__ import annotations

import json

import pytest

from layer9db import OpError, automation, query, sealing, synthetic, tasks
from layer9db.cli import main as cli_main

from .conftest import World

KEYS = sealing.generate_keypair()
PRIV = sealing.private_key(KEYS[0])
PUB = KEYS[1]


# ── the primitive ────────────────────────────────────────────────────────────────────────────

CTX = sealing.context("cid", "R-1", "I-2", "ph")
REVIEW = {"verdict": "support", "rationale": "synthetic SECRET-RATIONALE"}


def test_seal_roundtrip_and_binding():
    s = sealing.seal(PUB, CTX, REVIEW)
    review, nonce = sealing.open_sealed(PRIV, CTX, s["ciphertext"], s["commitment"])
    assert review == REVIEW and len(nonce) == 64
    for other in (sealing.context("cid", "R-2", "I-2", "ph"),     # another round
                  sealing.context("cid", "R-1", "I-3", "ph"),     # another reviewer
                  sealing.context("cid2", "R-1", "I-2", "ph"),    # another claim version
                  sealing.context("cid", "R-1", "I-2", "ph2")):   # another input packet
        with pytest.raises(sealing.SealError, match="decryption failed"):
            sealing.open_sealed(PRIV, other, s["ciphertext"], s["commitment"])


def test_nonce_is_fresh_and_commitment_hides_equal_reviews():
    a, b = sealing.seal(PUB, CTX, REVIEW), sealing.seal(PUB, CTX, REVIEW)
    assert a["commitment"] != b["commitment"] and a["ciphertext"] != b["ciphertext"]


@pytest.mark.parametrize("damage", ["flip", "truncate", "empty", "missing", "garbage"])
def test_damaged_or_missing_ciphertext_never_opens(damage):
    s = sealing.seal(PUB, CTX, REVIEW)
    ct = s["ciphertext"]
    ct = {"flip": ct[:40] + ("A" if ct[40] != "A" else "B") + ct[41:],
          "truncate": ct[:-30], "empty": "", "missing": None, "garbage": "!!" * 50}[damage]
    with pytest.raises(sealing.SealError):
        sealing.open_sealed(PRIV, CTX, ct, s["commitment"])


def test_wrong_key_and_wrong_commitment_fail():
    s = sealing.seal(PUB, CTX, REVIEW)
    other = sealing.private_key(sealing.generate_keypair()[0])
    with pytest.raises(sealing.SealError, match="decryption failed"):
        sealing.open_sealed(other, CTX, s["ciphertext"], s["commitment"])
    with pytest.raises(sealing.SealError, match="commitment mismatch"):
        sealing.open_sealed(PRIV, CTX, s["ciphertext"], "sha256:" + "0" * 64)


def test_padding_hides_length_within_a_bucket():
    short = sealing.seal(PUB, CTX, {"r": "x"})["ciphertext"]
    longer = sealing.seal(PUB, CTX, {"r": "x" * 900})["ciphertext"]
    assert len(short) == len(longer)


def test_key_errors_never_echo_the_value():
    with pytest.raises(sealing.SealError) as exc:
        sealing.private_key("not-a-key-SECRETVALUE")
    assert "SECRETVALUE" not in str(exc.value)


# ── the engine ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def sw(w: World):
    """A world with an automation identity, an LLM-authored accepted claim and a sealed round."""
    w.bot = w.db.submit("register_identity", {"kind": "tool", "label": "automation",
                                              "automation": True}, actor=w.human).handle
    w.author = w.llm("mistral", "author model")
    a = w.assumption()
    w.c = w.db.submit("claim", {"statement": "the synthetic series converges",
                                "category": "MODEL", "modality": "hypothesis",
                                "assumptions": [a]}, actor=w.human, via=[w.author]).handle
    w.op("accept", {"target": w.c})
    w.rnd = w.open(w.c, [w.claude, w.gpt, w.gemini], sealed=True,
                   dropout_rule="premature_disclosure", min_reviews=2).handle
    return w


def _ctx(w, who):
    cfg = json.loads(w.db.conn.execute("SELECT config_json FROM rounds WHERE handle=?",
                                       (w.rnd,)).fetchone()[0])
    return sealing.context(cfg["claim_version"], w.rnd, who, w.packet_hash(w.rnd))


def _review(w, who, verdict="support"):
    return {"round": w.rnd, "stage": "initial", "verdict": verdict,
            "packet_hash": w.packet_hash(w.rnd),
            "rationale": f"SECRET {who} derives it from the premises",
            "derivation": {"kind": "own", "steps": [f"{who}: step 1", f"{who}: step 2"]},
            "independence_statement": "synthetic: fresh context"}


def _commit(w, who, review=None, pub=PUB, damage=False):
    s = sealing.seal(pub, _ctx(w, who), review or _review(w, who))
    if damage:
        i = len(s["ciphertext"]) // 2
        s["ciphertext"] = s["ciphertext"][:i] + ("A" if s["ciphertext"][i] != "A" else "B") \
            + s["ciphertext"][i + 1:]
    return w.db.submit("commit_review", {"round": w.rnd, **s}, actor=w.human, via=[who])


def _journal(w):
    return (w.root / "journal" / "ops.jsonl").read_text()


def _phase(w):
    return w.db.conn.execute("SELECT phase FROM rounds WHERE handle=?", (w.rnd,)).fetchone()[0]


def test_sealed_round_refuses_plaintext_reviews(sw):
    with pytest.raises(OpError, match="sealed_round"):
        sw.review(sw.rnd, sw.claude)
    with pytest.raises(OpError, match="never review text"):
        sw.db.submit("commit_review", {"round": sw.rnd, "commitment": "sha256:" + "0" * 64,
                                       "ciphertext": "x", "rationale": "SECRET"},
                     actor=sw.human, via=[sw.claude])
    assert "SECRET" not in _journal(sw)


def test_commit_checks(sw):
    _commit(sw, sw.claude)
    with pytest.raises(OpError, match="duplicate"):
        _commit(sw, sw.claude)
    with pytest.raises(OpError, match="not_planned"):
        _commit(sw, sw.expert)
    with pytest.raises(OpError, match="self_review"):
        _commit(sw, sw.author)
    with pytest.raises(OpError, match="ciphertext"):
        sw.db.submit("commit_review", {"round": sw.rnd, "commitment": "sha256:" + "1" * 64,
                                       "ciphertext": "c2hvcnQ"}, actor=sw.human, via=[sw.gpt])
    with pytest.raises(OpError, match="commitment must be"):
        s = sealing.seal(PUB, _ctx(sw, sw.gpt), _review(sw, sw.gpt))
        sw.db.submit("commit_review", {"round": sw.rnd, "commitment": "md5:x",
                                       "ciphertext": s["ciphertext"]},
                     actor=sw.human, via=[sw.gpt])


def test_regular_disclosure_by_automation(sw):
    for who in (sw.claude, sw.gpt, sw.gemini):
        _commit(sw, who)
    assert "SECRET" not in _journal(sw)
    assert query.get(sw.db.conn, sw.c)["epistemic_status"] == "in_review"
    assert automation.step(sw.db, sw.bot, None)[0]["result"].startswith("skipped")
    rep = automation.step(sw.db, sw.bot, PRIV)
    assert rep[0]["result"] == "disclosed" and rep[0]["verified"] == 3
    assert _phase(sw) == "anti_delphi"
    assert "SECRET" in _journal(sw)                       # disclosed now, not before
    assert sw.db.conn.execute("SELECT blind_complete FROM rounds WHERE handle=?",
                              (sw.rnd,)).fetchone()[0] == 1
    # the disclosed reviews keep the committers' provenance
    who = {r[0] for r in sw.db.conn.execute("SELECT reviewer FROM reviews WHERE round=?",
                                            (sw.rnd,))}
    assert who == {sw.claude, sw.gpt, sw.gemini}
    for who in (sw.claude, sw.gpt, sw.gemini):
        sw.revise(sw.rnd, who)
    assert automation.step(sw.db, sw.bot, PRIV)[0]["result"] == "done"
    assert _phase(sw) == "closed"
    assert sw.status(sw.c) == "validated"
    sw.db.rebuild()
    assert sw.status(sw.c) == "validated"


def test_a_forged_reveal_is_refused_and_not_journaled(sw):
    for who in (sw.claude, sw.gpt, sw.gemini):
        _commit(sw, who)
    reveals, _ = automation.reveal_round(sw.db.conn, sw.rnd, PRIV)
    forged = [dict(x) for x in reveals]
    forged[0]["review"] = {**forged[0]["review"], "verdict": "refute"}
    before = _journal(sw)
    with pytest.raises(OpError, match="commitment_mismatch"):
        sw.db.submit("disclose_round", {"round": sw.rnd, "reveals": forged}, actor=sw.bot)
    assert _journal(sw) == before and _phase(sw) == "blind"


def test_only_automation_or_humans_disclose(sw):
    plain_tool = sw.db.submit("register_identity", {"kind": "tool", "label": "plain"},
                              actor=sw.human).handle
    for actor, via in ((plain_tool, []), (sw.human, [sw.claude])):
        with pytest.raises(OpError, match="forbidden"):
            sw.db.submit("disclose_round", {"round": sw.rnd, "failures": []},
                         actor=actor, via=via)
    with pytest.raises(OpError, match="only a tool"):
        sw.op("register_identity", {"kind": "human", "label": "x", "automation": True})


def test_missing_commitment_blocks_regular_disclosure(sw):
    _commit(sw, sw.claude)
    _commit(sw, sw.gpt)
    reveals, failures = automation.reveal_round(sw.db.conn, sw.rnd, PRIV)
    assert not failures
    with pytest.raises(OpError, match="disclosure_not_allowed"):
        sw.db.submit("disclose_round", {"round": sw.rnd, "reveals": reveals}, actor=sw.bot)
    assert automation.ready(sw.db.conn) == []            # nothing regular to do yet


@pytest.mark.parametrize("fault", ["damage", "wrong_key"])
def test_failed_artifact_never_validates(sw, fault):
    _commit(sw, sw.claude)
    if fault == "damage":
        _commit(sw, sw.gpt, damage=True)
    else:
        _commit(sw, sw.gpt, pub=sealing.generate_keypair()[1])
    _commit(sw, sw.gemini)
    rep = automation.step(sw.db, sw.bot, PRIV)
    assert rep[0]["result"] == "failures recorded"
    assert _phase(sw) == "blind" and "SECRET" not in _journal(sw)
    att = automation.attention(sw.db.conn)
    assert att[0]["kind"] == "reveal_failed" and sw.gpt in att[0]["detail"]
    assert sw.rnd in query.open_items(sw.db.conn)["rounds_needing_a_human"]
    # nothing more happens automatically
    assert automation.ready(sw.db.conn) == []
    # a human authorises a premature disclosure; the failed review stays missing
    sw.op("advance_review", {"round": sw.rnd, "to": "anti_delphi", "premature": True,
                             "reason": "synthetic: one artifact could not be verified"})
    assert _phase(sw) == "blind"
    rep = automation.step(sw.db, sw.bot, PRIV)
    assert rep[0]["result"] == "disclosed" and rep[0]["verified"] == 2
    for who in (sw.claude, sw.gemini):
        sw.revise(sw.rnd, who)
    automation.step(sw.db, sw.bot, PRIV)
    assert _phase(sw) == "closed"
    assert sw.status(sw.c) != "validated"
    assert "BLIND_REVIEW_COMPLETED" not in sw.flags(sw.c)


def test_invalid_sealed_review_becomes_a_failure_without_leaking(sw):
    bad = _review(sw, sw.gpt)
    bad["rationale"] = "ok"                                # a bare verdict, not a reason
    _commit(sw, sw.claude)
    _commit(sw, sw.gpt, review=bad)
    _commit(sw, sw.gemini)
    rep = automation.step(sw.db, sw.bot, PRIV)
    assert rep[0]["result"] == "failures recorded"
    assert "bare_justification" in rep[0]["failures"][0]["reason"]
    assert '"ok"' not in json.dumps(rep) and "SECRET" not in _journal(sw)


def test_sealed_round_needs_premature_reason_and_rule(sw):
    with pytest.raises(OpError, match="sealed_round"):
        sw.op("advance_review", {"round": sw.rnd, "to": "anti_delphi"})


def test_blind_review_task_carries_seal_context(sw):
    t = [x for x in tasks.list_tasks(sw.db.conn) if x["task_type"] == "BLIND_REVIEW"][0]
    pack = tasks.task_pack(sw.db.conn, t["task_key"])
    assert pack["result_ops"] == ["commit_review"]
    assert pack["input"]["seal_context"]["reviewer"] == t["eligible_agents"][0]


# ── automation of ordinary rounds, overdue reports ─────────────────────────────────────────

def test_auto_advance_regular_and_exceptions(w):
    bot = w.db.submit("register_identity", {"kind": "tool", "label": "automation",
                                            "automation": True}, actor=w.human).handle
    c = w.db.submit("claim", {"statement": "synthetic: two plus two is four", "category": "MODEL",
                              "modality": "hypothesis", "assumptions": [w.assumption()]},
                    actor=w.human, via=[w.claude]).handle
    w.op("accept", {"target": c})
    rnd = w.open(c, [w.gpt, w.gemini]).handle
    w.review(rnd, w.gpt)
    with pytest.raises(OpError, match="reviews_outstanding"):
        w.db.submit("auto_advance", {"round": rnd, "to": "anti_delphi"}, actor=bot)
    w.review(rnd, w.gemini)
    assert automation.ready(w.db.conn) == [{"round": rnd, "action": "auto_advance",
                                            "to": "anti_delphi"}]
    automation.step(w.db, bot)
    w.revise(rnd, w.gpt)
    with pytest.raises(OpError, match="needs_human"):
        w.db.submit("auto_advance", {"round": rnd, "to": "closed"}, actor=bot)
    with pytest.raises(OpError, match="forbidden"):
        w.db.submit("auto_advance", {"round": rnd, "to": "closed"}, actor=w.human,
                    via=[w.claude])


def test_overdue_rounds_and_tasks_are_reported(sw):
    assert automation.attention(sw.db.conn) == []
    later = tasks.add_hours(tasks.journal_now(sw.db.conn), automation.ROUND_ATTENTION_HOURS + 1)
    kinds = {x["kind"] for x in automation.attention(sw.db.conn, later)}
    assert "round_overdue" in kinds
    key = [x for x in tasks.list_tasks(sw.db.conn)
           if x["eligible_agents"] == [sw.claude]][0]["task_key"]
    w_ = sw.db.submit("task_claim", {"task": key}, actor=sw.human, via=[sw.claude]).handles[0]
    far = tasks.add_hours(tasks.journal_now(sw.db.conn), tasks.LEASE_HOURS + 1)
    assert any(t["task_id"] == w_ and k == "lease_expired"
               for t, k, _, _ in automation.overdue(sw.db.conn, far))


def test_cli_auto_status_and_step_without_key(sw, capsys, monkeypatch):
    monkeypatch.delenv(sealing.PRIVATE_ENV, raising=False)
    for who in (sw.claude, sw.gpt, sw.gemini):
        _commit(sw, who)
    home = str(sw.root)
    sw.db.close()
    assert cli_main(["--home", home, "auto", "status"]) == 0
    assert json.loads(capsys.readouterr().out)["ready"][0]["action"] == "disclose_round"
    assert cli_main(["--home", home, "auto", "step", "--actor", sw.bot]) == 0
    assert "skipped" in capsys.readouterr().out
    monkeypatch.setenv(sealing.PRIVATE_ENV, KEYS[0])
    assert cli_main(["--home", home, "auto", "step", "--actor", sw.bot]) == 0
    out = capsys.readouterr()
    assert "disclosed" in out.out and "SECRET" not in out.out + out.err
    assert KEYS[0] not in out.out + out.err
    assert cli_main(["--home", home, "task", "overdue"]) == 0


# ── the synthetic end-to-end run ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scenario,status,regular", [
    ("agree", "validated", True),
    ("dissent", "contested", True),
    ("corrupt", "cross_model_checked", False),
    ("wrong_key", "cross_model_checked", False),
])
def test_synthetic_end_to_end(tmp_path, scenario, status, regular):
    r = synthetic.run(tmp_path / "l9", scenario)
    assert r["phase"] == "closed"
    assert r["epistemic_status"] == status
    assert r["regular_disclosure"] is regular
    assert r["plaintext_in_journal_before_disclosure"] is False
    assert r["rebuild_identical"] is True
    assert r["task_states"] == ["done"]
    if not regular:
        assert "BLIND_REVIEW_COMPLETED" not in r["flags"]
        assert any("premature disclosure authorised" in x for x in r["log"])
