# Kleinflasche · Bestandsaufnahme der 52 Claims (Prüfvorschlag)

Erzeugt aus `research/kleinflasche/survey.py`. Vorschlag von Claude; keine fachliche Freigabe, kein Urteil über einen Claim. Methoden-IDs: `research/kleinflasche/methods.json`. Zuordnungen „inferred“ sind aus Docstrings und Ausgaben gelesen und selbst zu prüfen.

Legende:
- **deterministisch** heißt: Es gibt einen Prüfweg ohne Urteil.
- **Jury nötig: ja** heißt: Kein deterministischer Weg ist bekannt. **ergänzend** heißt: Der primäre Weg ist deterministisch; nur ein Teil (Deutung, physikalische Identifikation) braucht zusätzlich ein Urteil.
- **begrenzt** heißt: Die vorhandene Prüfung reicht nur über einen endlichen Bereich und ist nie eine allgemeine Verifikation.

| Claim | geeignete Prüfwege (Reichweite) | vorhandene Methode | fehlende Methode | zuerst klären | hängt ab von | deterministisch | Jury nötig |
|---|---|---|---|---|---|---|---|
| C-1 | symbolic_derivation (general) | – | invariant zero-mode count with local coefficients | sign of the orientation twist on the two-form | – | ja | nein |
| C-2 | symbolic_derivation (general) | – | lattice action script | – | – | ja | nein |
| C-3 | symbolic_derivation (general); finite_enumeration (bounded) | – | lattice parity check | – | C-2 | ja | nein |
| C-4 | symbolic_derivation (general); numerical_sample (bounded) | – | spectrum scan over r | which spectrum formula of I is meant | C-3 | ja | nein |
| C-5 | symbolic_derivation (general) | – | none needed beyond a one-line Smith form | – | – | ja | nein |
| C-6 | symbolic_derivation (general); formal_proof (general) | KF-M2 (unclear) | cellular H^*(K;o) script | – | – | ja | nein |
| C-7 | symbolic_derivation (general) | – | as C-6 | – | C-6 | ja | nein |
| C-8 | symbolic_derivation (general) | – | zero-mode action script | – | C-1 | ja | nein |
| C-9 | finite_enumeration (bounded); symbolic_derivation (general) | KF-M1b | – | exactness of the quarter grid | – | ja | nein |
| C-10 | expert_review (judgement) | – | – | – | – | nein | ja |
| C-11 | symbolic_derivation (general) | – | induced-map script | – | C-6 | ja | nein |
| C-12 | finite_enumeration (bounded); symbolic_derivation (general) | KF-M1b | – | – | C-11 | ja | nein |
| C-13 | numerical_reproduction (instance); source_check (provenance) | – | count script for H, V, T | exact source of both spectra | – | ja | nein |
| C-14 | symbolic_derivation (general); expert_review (judgement) | – | tensor transformation script | – | – | ja | ergänzend |
| C-15 | symbolic_derivation (general) | – | period computation | – | – | ja | nein |
| C-16 | numerical_reproduction (instance); symbolic_derivation (general) | KF-M1d | – | – | – | ja | nein |
| C-17 | symbolic_derivation (general) | KF-M1b (charges) | – | – | – | ja | nein |
| C-18 | symbolic_derivation (general) | KF-M1a | – | – | – | ja | nein |
| C-19 | symbolic_derivation (general); formal_proof (general) | KF-M1c (local ingredient only) | global obstruction check | – | – | ja | nein |
| C-20 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M3 (evaluates the formula, not naturality) | – | – | – | ja | nein |
| C-21 | symbolic_derivation (general); expert_review (judgement) | – | quotient count N_E = N_L/\|<u>\| on a finite model | – | C-20 | ja | ergänzend |
| C-22 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M2 | – | – | – | ja | nein |
| C-23 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M2 (bounded) | – | – | C-22 | ja | nein |
| C-24 | symbolic_derivation (general) | – | example check | – | – | ja | nein |
| C-25 | symbolic_derivation (general) | – | class computation | – | C-19, C-20 | ja | nein |
| C-26 | symbolic_derivation (general) | – | symbolic expansion (SymPy) | – | – | ja | nein |
| C-27 | symbolic_derivation (general) | – | as C-26 | – | C-26 | ja | nein |
| C-28 | symbolic_derivation (general) | – | as C-26 | – | C-26 | ja | nein |
| C-29 | symbolic_derivation (general); formal_proof (general) | KF-M4 (unclear) | Gysin-sequence check | – | – | ja | nein |
| C-30 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M4 | – | – | C-29 | ja | nein |
| C-31 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M7 | – | – | C-29, C-30 | ja | nein |
| C-32 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M5 | – | – | – | ja | nein |
| C-33 | symbolic_derivation (general); finite_enumeration (bounded) | KF-M6 (bounded) | – | – | C-32 | ja | nein |
| C-34 | symbolic_derivation (general) | – | cohomology computation of P_N | – | – | ja | nein |
| C-35 | symbolic_derivation (general) | – | characteristic class computation | definition of lambda including the torsion part | – | ja | nein |
| C-36 | symbolic_derivation (general) | – | as C-26 | – | C-26 | ja | nein |
| C-37 | symbolic_derivation (general); analytic_counterexample (bounded) | – | symbolic reduction of the field equations | exact list of ansatz assumptions (A-7) | – | ja | nein |
| C-38 | symbolic_derivation (general); numerical_sample (bounded) | KF-M9 (sample), KF-M10 (sample) | general symbolic proof | – | – | ja | nein |
| C-39 | symbolic_derivation (general) | – | argument check | – | C-38 | ja | nein |
| C-40 | symbolic_derivation (general); numerical_sample (bounded) | KF-M9 (sample) | – | – | – | ja | nein |
| C-41 | finite_enumeration (general) | KF-M9 (lattice sample) | complete enumeration over the cosine set | – | C-38 | ja | nein |
| C-42 | finite_enumeration (general) | – | character table script (KF-P-A extends) | – | C-38 | ja | nein |
| C-43 | symbolic_derivation (general) | KF-M9 | – | – | C-38 | ja | nein |
| C-44 | symbolic_derivation (general) | – | supertrace check | – | C-38, C-40 | ja | nein |
| C-45 | finite_enumeration (general) | – | sign enumeration | – | C-39 | ja | nein |
| C-46 | symbolic_derivation (general); numerical_reproduction (instance) | KF-M11 (unclear) | – | – | – | ja | nein |
| C-47 | numerical_reproduction (instance); source_check (provenance) | KF-M11 | – | – | – | ja | nein |
| C-48 | Pilot: symbolic_derivation (general); C-51 zusätzlich expert_review | KF-M8 (bosons), KF-P-A, KF-P-B | – | – | – | ja | nein |
| C-49 | Pilot: symbolic_derivation (general); C-51 zusätzlich expert_review | KF-M8 (bosons), KF-P-A, KF-P-B | – | – | C-48 | ja | nein |
| C-50 | Pilot: symbolic_derivation (general); C-51 zusätzlich expert_review | KF-M8 (bosons), KF-P-A, KF-P-B | – | – | C-48 | ja | nein |
| C-51 | Pilot: symbolic_derivation (general); C-51 zusätzlich expert_review | KF-M8 (bosons), KF-P-A, KF-P-B | – | – | C-48 | ja | ergänzend |
| C-52 | source_check (provenance); symbolic_derivation (general); expert_review (judgement) | – | – | the full text of the theorem, not only its short description | – | ja | ergänzend |

## Zählung (Zählungen, keine Quoten)

- Claims mit mindestens einem deterministischen Prüfweg: 51 von 52.
- Jury oder Fachbegutachtung als einziger Weg: C-10.
- Jury oder Fachbegutachtung nur ergänzend zu einem deterministischen Weg: C-14, C-21, C-51, C-52.
- Claims, deren vorhandene Prüfung nur begrenzt reicht: C-23, C-33, C-38, C-40, C-41.
- Gemeinsame Herkunft: Alle vorhandenen Skripte stammen vom Autor der Manuskripte. Sie sind keine unabhängigen Herleitungen der Claims.

## Abhängigkeiten (Vorschlag)

Die Spalte „hängt ab von“ ist eine Lesart der Texte. Sie ist noch nicht als Verknüpfung im Journal eingetragen; das wäre ein eigener Vorschlag (`DERIVED_FROM`), sobald ein Modell oder der Autor sie bestätigt.

