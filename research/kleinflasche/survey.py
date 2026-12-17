# ruff: noqa: E501  (data table: one claim per entry, readability over line length)
"""Inventory of the 52 public Kleinflasche claims (ADR-0010, assignment §8): suitable checks,
existing and missing methods, open preconditions, dependencies, and where a jury is needed.

A proposal by Claude, written from the claim texts in data/ and the method inventory; nothing
here is a verdict on a claim. ``python -m research.kleinflasche.survey`` regenerates
``docs/findings/kleinflasche_bestand.md`` and ``research/kleinflasche/classification_proposal.json``
(classifications of the 48 claims outside the pilot; the pilot proposes its own).

Route tuples: (route, reach, reason, domain). Reach never exceeds what the route can reach
(vocab.ROUTE_REACH); a bounded enumeration is never presented as general.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

S, E, N, X, J = ("symbolic_derivation", "finite_enumeration", "numerical_reproduction",
                 "expert_review", "source_check")
SAMPLE, FP, CE = "numerical_sample", "formal_proof", "analytic_counterexample"

# claim: (routes, existing methods, missing method, preconditions to settle, depends on, note)
SURVEY: dict[str, dict] = {
    "C-1": dict(routes=[(S, "general", "count of invariant harmonic one-forms of metric and twisted two-form on the flat Klein bottle", "flat K, free reduction, vanishing field strengths (A-1)")],
                missing="invariant zero-mode count with local coefficients", pre=["sign of the orientation twist on the two-form"]),
    "C-2": dict(routes=[(S, "general", "action of the residual reflection on the momentum-winding lattice", "AOA normalisation of I (A-1)")],
                missing="lattice action script"),
    "C-3": dict(routes=[(S, "general", "parity of (N+W, N-W) follows from the lattice definition", "AOA normalisation"), (E, "bounded", "direct check on a finite window of the lattice", "|N|, |W| below a stated bound")],
                missing="lattice parity check", depends=["C-2"]),
    "C-4": dict(routes=[(S, "general", "massless charged vectors exist only at the self-dual radius", "the stated AOA spectrum"), (SAMPLE, "bounded", "scan of the spectrum over r", "a grid of radii")],
                missing="spectrum scan over r", pre=["which spectrum formula of I is meant"], depends=["C-3"]),
    "C-5": dict(routes=[(S, "general", "coinvariants Z^2/(1-c)Z^2 for c = -1", "c = -1 on Z^2, before screening")],
                missing="none needed beyond a one-line Smith form"),
    "C-6": dict(routes=[(S, "general", "cellular cohomology of K with orientation coefficients (Smith form)", "integral orientation coefficients o (A-2)"), (FP, "general", "small enough for a proof assistant once local coefficients are available", "integral orientation coefficients o (A-2)")],
                existing=["KF-M2 (unclear)"], missing="cellular H^*(K;o) script", note="correction of I §11.3 has priority"),
    "C-7": dict(routes=[(S, "general", "cellular homology with local coefficients", "A-2")], missing="as C-6", depends=["C-6"]),
    "C-8": dict(routes=[(S, "general", "action of S(y,z) = (y+1/2, z) on the two vector zero modes", "A-2")], missing="zero-mode action script", depends=["C-1"]),
    "C-9": dict(routes=[(E, "bounded", "fixed-set enumeration on the quarter grid", "the grid model, k = 0"), (S, "general", "fixed-point sets of the generators", "k = 0, I §9")],
                existing=["KF-M1b"], pre=["exactness of the quarter grid"]),
    "C-10": dict(routes=[(X, "judgement", "a statement about what does not follow: logical scope of an argument", "the tension formula of the correction")],
                jury=True, note="no deterministic check of 'does not follow'; related open question Q-1"),
    "C-11": dict(routes=[(S, "general", "induced action on H^1(K;o) in the stated basis", "A-2, basis x, tau")], missing="induced-map script", depends=["C-6"]),
    "C-12": dict(routes=[(E, "bounded", "fixed-set enumeration on the quarter grid", "the grid model, k = 1"), (S, "general", "fixed-point sets for k = 1", "k = 1")],
                existing=["KF-M1b"], depends=["C-11"]),
    "C-13": dict(routes=[(N, "instance", "arithmetic on the two compact spectra", "the spectra as listed in the correction"), (J, "provenance", "the spectra are taken from the literature", "cited sources")],
                missing="count script for H, V, T", pre=["exact source of both spectra"]),
    "C-14": dict(routes=[(S, "general", "transformation of C_{mu y u} under the product action", "K x S^1_u"), (X, "judgement", "whether the transfer to C_{mu y z} holds needs an identification, a modelling choice", "the original AOA field")],
                missing="tensor transformation script", jury=True),
    "C-15": dict(routes=[(S, "general", "periods of the lift on the links and the outer boundary", "excised X with periodic lifts (A-3)")], missing="period computation"),
    "C-16": dict(routes=[(N, "instance", "kernel dimension of the stacked spinor conditions", "the ansatz of the addendum"), (S, "general", "exact rank of the conditions", "the ansatz of the addendum")],
                existing=["KF-M1d"]),
    "C-17": dict(routes=[(S, "general", "Fourier transform of the charge array in u", "the stated M5/OM5 array")], existing=["KF-M1b (charges)"]),
    "C-18": dict(routes=[(S, "general", "Stiefel-Whitney classes w2 and w2 + w1^2 of Y_k", "mapping tori of II (A-4)")], existing=["KF-M1a"]),
    "C-19": dict(routes=[(S, "general", "exact sequence of coefficient systems", "A-4"), (FP, "general", "a short homological argument", "mapping tori of A-4")],
                existing=["KF-M1c (local ingredient only)"], missing="global obstruction check"),
    "C-20": dict(routes=[(S, "general", "degree argument in the Leray-Serre spectral sequence", "the bundle of II"), (E, "bounded", "cellular model evaluation", "RP3 x S1 model")],
                existing=["KF-M3 (evaluates the formula, not naturality)"]),
    "C-21": dict(routes=[(S, "general", "the quotient by <u>, u = i_*(B^2), follows from the d_2 differential of the Leray-Serre sequence (II, Theorem trans and Corollary cor, with proof): N_E = N_L/|<i_*(B^2)>|", "A-4, finite M, admissible flux, zero fiber integral"), (X, "judgement", "supplementary only: whether N_E is the physically intended count; II states that path-integral normalisation is not specified", "the counting discussion of II")],
                missing="quotient count N_E = N_L/|<u>| on a finite model", jury=True, depends=["C-20"],
                note="corrected after cross-review (F-13): first classified as a counting convention for expert review only"),
    "C-22": dict(routes=[(S, "general", "2-adic argument for the projected test", "N = 2^r h"), (E, "bounded", "all classes for N up to a bound", "even N <= 64")],
                existing=["KF-M2"]),
    "C-23": dict(routes=[(S, "general", "proof for every even N", "M1, M0"), (E, "bounded", "examples for N up to a bound", "N <= 16")],
                existing=["KF-M2 (bounded)"], depends=["C-22"]),
    "C-24": dict(routes=[(S, "general", "an existence claim: one explicit example with A = 0 settles it", "the example stated in II")], missing="example check"),
    "C-25": dict(routes=[(S, "general", "restriction of the mixed class and the differential for B = A", "A-4")], missing="class computation", depends=["C-19", "C-20"]),
    "C-26": dict(routes=[(S, "general", "quadratic expansion of the 6D action of III", "A-5")], missing="symbolic expansion (SymPy)"),
    "C-27": dict(routes=[(S, "general", "same expansion: no quadratic term for the metric vector", "A-5")], missing="as C-26", depends=["C-26"]),
    "C-28": dict(routes=[(S, "general", "same expansion: scalar mass", "A-5")], missing="as C-26", depends=["C-26"]),
    "C-29": dict(routes=[(S, "general", "Gysin sequence of the circle fibrations", "A-6"), (FP, "general", "a homological equivalence", "circle fibrations of A-6")],
                existing=["KF-M4 (unclear)"], missing="Gysin-sequence check"),
    "C-30": dict(routes=[(S, "general", "images for k = 0, 1 on RP3 x S1", "fixed sign, A-6"), (E, "bounded", "Wang images on finite samples", "sampled group triples")],
                existing=["KF-M4"], depends=["C-29"]),
    "C-31": dict(routes=[(S, "general", "projected and full test in the suspension marking", "A-6"), (E, "bounded", "twisted product checks", "even N <= 64")],
                existing=["KF-M7"], depends=["C-29", "C-30"]),
    "C-32": dict(routes=[(S, "general", "Smith forms of the cellular complex for all N", "(S^3 x K)/C2"), (E, "bounded", "Smith forms for N = 1..64", "N <= 64")],
                existing=["KF-M5"]),
    "C-33": dict(routes=[(S, "general", "surface trace for every even N", "A-6"), (E, "bounded", "evaluation for even N = 2..64", "N <= 64")],
                existing=["KF-M6 (bounded)"], depends=["C-32"]),
    "C-34": dict(routes=[(S, "general", "splitting in the Leray-Serre or Gysin sequence", "P_N of III")], missing="cohomology computation of P_N", jury=False),
    "C-35": dict(routes=[(S, "general", "characteristic class lambda(TX) in both backgrounds", "projective backgrounds of III")], missing="characteristic class computation", pre=["definition of lambda including the torsion part"]),
    "C-36": dict(routes=[(S, "general", "mass in the local product ansatz", "embedding of III")], missing="as C-26", depends=["C-26"]),
    "C-37": dict(routes=[(S, "general", "no-go from the Einstein equations with positive warp factor", "A-7"), (CE, "bounded", "a solution would refute it", "the ansatz of A-7")],
                missing="symbolic reduction of the field equations", pre=["exact list of ansatz assumptions (A-7)"], note="related open question Q-2"),
    "C-38": dict(routes=[(S, "general", "trace identity for every reversing element", "A-8"), (SAMPLE, "bounded", "sampled angle pairs", "328 + 119 pairs")],
                existing=["KF-M9 (sample)", "KF-M10 (sample)"], missing="general symbolic proof"),
    "C-39": dict(routes=[(S, "general", "follows from C-38 and positivity of the weights", "common subtraction")], missing="argument check", depends=["C-38"]),
    "C-40": dict(routes=[(S, "general", "fixed-axis argument for the gravitino trace", "A-8, fixed momenta"), (SAMPLE, "bounded", "sampled reversing elements", "angle pairs of KF-M9")],
                existing=["KF-M9 (sample)"]),
    "C-41": dict(routes=[(E, "general", "4(c1 - c2)^2 over the finitely many crystallographic cosines", "cos in {0, +-1/2, +-1}")],
                existing=["KF-M9 (lattice sample)"], missing="complete enumeration over the cosine set", depends=["C-38"]),
    "C-42": dict(routes=[(E, "general", "characters for 1, 3, 5 mirrored axes", "no further rotation")], missing="character table script (KF-P-A extends)", depends=["C-38"]),
    "C-43": dict(routes=[(S, "general", "quarter-turn traces in the cyclic example", "the free cyclic example")], existing=["KF-M9"], depends=["C-38"]),
    "C-44": dict(routes=[(S, "general", "supertrace vanishes with periodic translations", "determinant model of IV")], missing="supertrace check", depends=["C-38", "C-40"]),
    "C-45": dict(routes=[(E, "general", "all compatible translation signs of K x T^5", "2^5 sign choices")], missing="sign enumeration", depends=["C-39"]),
    "C-46": dict(routes=[(S, "general", "sign of U_J from the winding sum", "the antiperiodic choice"), (N, "instance", "numerical winding sums", "the test points")],
                existing=["KF-M11 (unclear)"]),
    "C-47": dict(routes=[(N, "instance", "re-run of the momentum and winding sums", "cutoff 144, three test points"), (J, "provenance", "the claim reports a result", "IV table")],
                existing=["KF-M11"]),
    "C-48": dict(routes=[], existing=["KF-M8 (bosons)", "KF-P-A", "KF-P-B"], pilot=True),
    "C-49": dict(routes=[], existing=["KF-M8 (bosons)", "KF-P-A", "KF-P-B"], pilot=True, depends=["C-48"]),
    "C-50": dict(routes=[], existing=["KF-M8 (bosons)", "KF-P-A", "KF-P-B"], pilot=True, depends=["C-48"]),
    "C-51": dict(routes=[], existing=["KF-M8 (bosons)", "KF-P-A", "KF-P-B"], pilot=True, jury=True, depends=["C-48"]),
    "C-52": dict(routes=[(J, "provenance", "only the short description is in Layer 9; the full statement must be located first", "Zenodo record"), (S, "general", "holonomy argument once the statement is fixed", "A-10"), (X, "judgement", "which assumptions are needed is open (Q-4)", "A-10")],
                jury=True, pre=["the full text of the theorem, not only its short description"]),
}


def classification_ops() -> list[dict]:
    ops: list[dict] = [{"ref": "$claude", "op": "register_identity", "actor": "I-1", "payload": {
        "kind": "llm", "label": "Claude · Bestandsaufnahme Kleinflasche (Prüfvorschlag)",
        "model_family": "anthropic", "declared_model": "Claude (hosted model, identity declared)"}}]
    for claim, s in SURVEY.items():
        if s.get("pilot"):
            continue
        payload: dict = {"target": claim, "routes": [
            {"route": r, "reach": reach, "reason": reason, "domain": domain}
            for r, reach, reason, domain in s["routes"]]}
        if s.get("pre"):
            payload["scope_unclear"] = "to settle first: " + "; ".join(s["pre"])
        ops.append({"op": "classify_check", "actor": "I-1", "via": ["$claude"],
                    "payload": payload})
    return ops


def markdown() -> str:
    lines = [
        "# Kleinflasche · Bestandsaufnahme der 52 Claims (Prüfvorschlag)",
        "",
        "Erzeugt aus `research/kleinflasche/survey.py`. Vorschlag von Claude; keine fachliche "
        "Freigabe, kein Urteil über einen Claim. Methoden-IDs: `research/kleinflasche/methods.json`. "
        "Zuordnungen „inferred“ sind aus Docstrings und Ausgaben gelesen und selbst zu prüfen.",
        "",
        "Legende:",
        "- **deterministisch** heißt: Es gibt einen Prüfweg ohne Urteil.",
        "- **Jury nötig: ja** heißt: Kein deterministischer Weg ist bekannt. **ergänzend** "
        "heißt: Der primäre Weg ist deterministisch; nur ein Teil (Deutung, physikalische "
        "Identifikation) braucht zusätzlich ein Urteil.",
        "- **begrenzt** heißt: Die vorhandene Prüfung reicht nur über einen endlichen Bereich und "
        "ist nie eine allgemeine Verifikation.",
        "",
        "| Claim | geeignete Prüfwege (Reichweite) | vorhandene Methode | fehlende Methode | "
        "zuerst klären | hängt ab von | deterministisch | Jury nötig |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for claim, s in SURVEY.items():
        if s.get("pilot"):
            routes = "Pilot: symbolic_derivation (general); C-51 zusätzlich expert_review"
        else:
            routes = "; ".join(f"{r} ({reach})" for r, reach, *_ in s["routes"])
        det = any(r not in (X,) and r != J for r, *_ in s["routes"]) or s.get("pilot")
        lines.append("| " + " | ".join(str(x).replace("|", "\\|") for x in [
            claim, routes, ", ".join(s.get("existing", [])) or "–", s.get("missing", "–"),
            "; ".join(s.get("pre", [])) or "–", ", ".join(s.get("depends", [])) or "–",
            "ja" if det else "nein",
            ("ergänzend" if det else "ja") if s.get("jury") else "nein"]) + " |")
    det_n = sum(1 for s in SURVEY.values()
                if s.get("pilot") or any(r not in (X, J) for r, *_ in s["routes"]))
    jury_only = [c for c, s in SURVEY.items() if s.get("jury") and not s.get("pilot")
                 and not any(r not in (X, J) for r, *_ in s["routes"])]
    jury_extra = [c for c, s in SURVEY.items() if s.get("jury") and c not in jury_only]
    bounded = sorted(c for c, s in SURVEY.items() if any("bounded" in e or "sample" in e
                                                         for e in s.get("existing", [])))
    lines += [
        "",
        "## Zählung (Zählungen, keine Quoten)",
        "",
        f"- Claims mit mindestens einem deterministischen Prüfweg: {det_n} von {len(SURVEY)}.",
        f"- Jury oder Fachbegutachtung als einziger Weg: {', '.join(jury_only) or '–'}.",
        f"- Jury oder Fachbegutachtung nur ergänzend zu einem deterministischen Weg: "
        f"{', '.join(jury_extra)}.",
        f"- Claims, deren vorhandene Prüfung nur begrenzt reicht: {', '.join(bounded)}.",
        "- Gemeinsame Herkunft: Alle vorhandenen Skripte stammen vom Autor der Manuskripte. Sie "
        "sind keine unabhängigen Herleitungen der Claims.",
        "",
        "## Abhängigkeiten (Vorschlag)",
        "",
        "Die Spalte „hängt ab von“ ist eine Lesart der Texte. Sie ist noch nicht als Verknüpfung "
        "im Journal eingetragen; das wäre ein eigener Vorschlag (`DERIVED_FROM`), sobald ein "
        "Modell oder der Autor sie bestätigt.",
        "",
    ]
    return "\n".join(lines) + "\n"


def methods_markdown() -> str:
    d = json.loads((ROOT / "research" / "kleinflasche" / "methods.json").read_text())
    lines = [
        "# Kleinflasche · Methodeninventar (lesbare Fassung)",
        "",
        "Erzeugt aus `research/kleinflasche/methods.json` durch `research/kleinflasche/survey.py`.",
        f"Quellrepositorium `{d['source_repo']}` bei Commit `{d['source_commit']}`, "
        f"Referenzumgebung: {d['reference_environment']}.",
        "",
        f"Herleitungslinie: {d['lineage_note']}",
        "",
        "**Prüfstatus aller Methoden: ungeprüft.** Keine Methode wurde bisher von einer anderen "
        "Identität als ihrem Autor begutachtet (`examine_method`). Eine ungeprüfte Methode kann "
        "unter Generation 6 keinen Claim formal verifizieren, und keine Methode kann sich selbst "
        "bestätigen (ADR-0010 E2). Die Zuordnung zu Claims ist markiert: *stated* steht so in der "
        "Quelle, *inferred* ist aus Docstring und Ausgabe gelesen, *unclear* ist offen. Inferierte "
        "Zuordnungen sind noch nicht als `TESTS`-Verknüpfung eingetragen.",
        "",
    ]
    for m in d["methods"]:
        claims = ", ".join(f"{c['claim']} ({c['basis']})" for c in m.get("claims", [])) or "–"
        lines += [
            f"## {m['id']} · `{m['path']}`" + (f" · `{m['entry']}`" if m.get("entry") else ""),
            "",
            f"- Version {m['version']}, Repo {m.get('repo', d['source_repo'])}, "
            f"SHA-256 `{m['sha256']}`, Autor: {m['author']}",
            f"- Art: {m['kind']} · Prüfwege: {', '.join(m['routes'])} · Reichweite: {m['scope']}",
            f"- Prinzip: {m['principle']}",
            f"- Eingaben: {m['inputs']} · Ausgaben: {m['outputs']}",
            "- Voraussetzungen: " + "; ".join(m.get("preconditions", [])),
            "- Grenzen: " + "; ".join(m.get("limits", [])),
            "- Abhängigkeiten: " + (", ".join(m.get("depends_on", [])) or "–"),
            "- Kopien: " + (", ".join(m.get("copies", [])) or "–"),
            f"- geeignet für: {claims}",
            "",
        ]
    lines += ["## Keine Methoden", ""]
    lines += [f"- `{n['path']}`: {n['why']}" for n in d.get("not_methods", [])]
    return "\n".join(lines) + "\n"


def main() -> None:
    (ROOT / "docs" / "findings" / "kleinflasche_methoden.md").write_text(methods_markdown(),
                                                                         encoding="utf-8")
    (ROOT / "docs" / "findings" / "kleinflasche_bestand.md").write_text(markdown(),
                                                                        encoding="utf-8")
    prop = {"about": "Klassifikationsvorschlag für die 48 Kleinflaschen-Claims außerhalb des "
                     "Piloten (ADR-0010 E1). Nicht angewandt. Anwenden nur nach Freigabe: "
                     "python tools/apply_proposal.py data "
                     "research/kleinflasche/classification_proposal.json --write",
            "base_journal": "data/journal/ops.jsonl at aadaf52 (187 operations)",
            "ops": classification_ops()}
    (ROOT / "research" / "kleinflasche" / "classification_proposal.json").write_text(
        json.dumps(prop, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
