"""ADR-0012 §2.8: the dashboard is a derived, deterministic view; the public one carries only
released fields and nothing about orders on claims under blind review."""

from __future__ import annotations

import json

from layer9db import site
from layer9db.cli import main as cli


def test_demo_is_deterministic_and_labelled_synthetic(tmp_path):
    a = site.demo(tmp_path / "w1", tmp_path / "a")
    b = site.demo(tmp_path / "w2", tmp_path / "b")
    for f in ("index.html", "data.json"):
        assert (a / f).read_bytes() == (b / f).read_bytes(), f
    d = json.loads((a / "data.json").read_text())
    assert d["synthetic"] is True and "keine Echtzeit" in d["refresh"]
    assert "SYNTHETISCH" in (a / "index.html").read_text()


def test_public_demo_hides_the_blind_order_and_private_names(tmp_path):
    pub = site.demo(tmp_path / "w1", tmp_path / "pub")
    priv = site.demo(tmp_path / "w2", tmp_path / "priv", view="private")
    p = (pub / "data.json").read_text()
    for secret in ("O-2", "s-r1", "Synthetisches Paper v2", "count.py", "AE-",
                   "Begutachtung (blind)"):
        assert secret not in p, secret
    q = json.loads((priv / "data.json").read_text())
    assert "O-2" not in {o["order"] for o in q["activity"]["orders"]}  # not even privately
    verdicts = {(v["participant"], v["level"]): v["verdict"]
                for v in json.loads(p)["activity"]["verdicts"]}
    assert verdicts[("I-3", "processed")] == "gedeckt"
    assert verdicts[("I-4", "delivered")] == "nicht entscheidbar"


def test_embedded_data_cannot_close_the_script_tag(tmp_path, w):
    w.claim("a claim with </script><b>markup</b>")
    out = site.build(w.db, None, tmp_path / "s", view="private", generated_at="t")
    html = (out / "index.html").read_text()
    assert "</script><b>" not in html


def test_cli_builds_the_demo_and_the_main_view(tmp_path, w, capsys):
    assert cli(["site", "--demo", "--out", str(tmp_path / "d")]) == 0
    assert cli(["--home", str(w.root), "site", "--out", str(tmp_path / "m")]) == 0
    d = json.loads((tmp_path / "m" / "data.json").read_text())
    assert d["activity"] is None and d["synthetic"] is False
    assert cli(["--home", str(w.root), "site", "--view", "public", "--out", str(tmp_path / "x"),
                "--reader", "I-1"]) == 1


def test_public_pages_carry_only_synthetic_data_for_now(tmp_path, w, capsys):
    """Decision on ADR-0012 §5 question 4."""
    assert site.PUBLIC_REAL_DATA is False
    assert cli(["--home", str(w.root), "site", "--view", "public",
                "--out", str(tmp_path / "p")]) == 1
    assert "synthetic" in capsys.readouterr().err
    assert not (tmp_path / "p").exists()
    assert cli(["site", "--demo", "--view", "public", "--out", str(tmp_path / "d")]) == 0


def test_activity_data_never_lives_in_the_public_repository(tmp_path, w):
    """Decision on ADR-0012 §5 question 1: a private repository."""
    import pytest

    from layer9db.activity import PUBLIC_REPO, Activity, ActivityError
    if not (PUBLIC_REPO / ".git").exists():
        pytest.skip("not run from a repository checkout")
    with pytest.raises(ActivityError, match="public_location"):
        Activity(PUBLIC_REPO / "activity", w.db)
    assert not (PUBLIC_REPO / "activity").exists()
