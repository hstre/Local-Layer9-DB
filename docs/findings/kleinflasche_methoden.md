# Kleinflasche · Methodeninventar (lesbare Fassung)

Erzeugt aus `research/kleinflasche/methods.json` durch `research/kleinflasche/survey.py`.
Quellrepositorium `hstre/Geometry-Topology-and-Operational-Clocks` bei Commit `0cf317320e5536d9e5b7ae47f9a0101a6b08ef24`, Referenzumgebung: Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, SymPy 1.14.0 (documentation/reproduction.md).

Herleitungslinie: All scripts of the source repository come from the manuscripts' author (the README of Part IV mentions model-assisted cross-checks). They are not independent of the claims they check. The pilot scripts (KF-P-*) were written by Claude in this repository.

**Prüfstatus aller Methoden: ungeprüft.** Keine Methode wurde bisher von einer anderen Identität als ihrem Autor begutachtet (`examine_method`). Eine ungeprüfte Methode kann unter Generation 6 keinen Claim formal verifizieren, und keine Methode kann sich selbst bestätigen (ADR-0010 E2). Die Zuordnung zu Claims ist markiert: *stated* steht so in der Quelle, *inferred* ist aus Docstring und Ausgabe gelesen, *unclear* ist offen. Inferierte Zuordnungen sind noch nicht als `TESTS`-Verknüpfung eingetragen.

## KF-M1a · `Two-Photons-I/correction/verify.py` · `mapping_tori`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `5471a8cdca95a095791af8cb3e69f1d2ecd8700b9c735a2c7db94386747067d6`, Autor: manuscript author
- Art: symbolic · Prüfwege: symbolic_derivation · Reichweite: general
- Prinzip: Smith normal form of the evaluated Fox derivatives of the mapping-tori relations (SymPy); counting of orientation lifts mod 4
- Eingaben: k in {0,1}, sign in {+1,-1} · Ausgaben: Smith entries and number of orientation lifts
- Voraussetzungen: the presentation of the mapping tori Y_k as written in the script is the one of the manuscript; assertions enabled (no -O)
- Grenzen: k in {0, 1} only; checks the stated presentation, not its derivation from the geometry
- Abhängigkeiten: –
- Kopien: verification/checks-II/verify.py
- geeignet für: C-18 (inferred)

## KF-M1b · `Two-Photons-I/correction/verify.py` · `geometry`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `5471a8cdca95a095791af8cb3e69f1d2ecd8700b9c735a2c7db94386747067d6`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: complete enumeration of a quarter-coordinate grid (Z/4)^5 under the generators a, h and the shift; fixed points, h-fixed circles, OM5 links
- Eingaben: k in {0,1} · Ausgaben: compact OM5 count, A1 circles, brane orbits and charges
- Voraussetzungen: the quarter grid contains every fixed point of the actions (exactness of the grid); the generators a, h are those of the manuscript
- Grenzen: grid model of the quotient; continuity of fixed sets is assumed, not checked; k in {0, 1}
- Abhängigkeiten: –
- Kopien: verification/checks-II/verify.py
- geeignet für: C-9 (inferred), C-12 (inferred), C-17 (inferred)

## KF-M1c · `Two-Photons-I/correction/verify.py` · `local_gauge`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `5471a8cdca95a095791af8cb3e69f1d2ecd8700b9c735a2c7db94386747067d6`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: exhaustive check of 2^17 local combinations on one tetrahedron: a flat A is a vertex coboundary, parity identity of the change
- Eingaben: all bit assignments on one tetrahedron · Ausgaben: count of checked combinations
- Voraussetzungen: one tetrahedron represents the local situation
- Grenzen: local statement only; no global cohomology
- Abhängigkeiten: –
- Kopien: verification/checks-II/verify.py
- geeignet für: C-19 (unclear: local ingredient only)

## KF-M1d · `Two-Photons-I/correction/verify.py` · `spinors`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `5471a8cdca95a095791af8cb3e69f1d2ecd8700b9c735a2c7db94386747067d6`, Autor: manuscript author
- Art: numerical · Prüfwege: numerical_reproduction · Reichweite: instance
- Prinzip: complex 32-dim Clifford matrices from Pauli products; ranks of stacked conditions give kernel dimensions 16 and 8
- Eingaben: fixed gamma matrices and projections · Ausgaben: kernel dimensions
- Voraussetzungen: the 55 condition matrices encode the spinor ansatz of the addendum; floating-point ranks of integer-valued matrices are exact here
- Grenzen: one ansatz and one set of projections; rank by numpy (floating point)
- Abhängigkeiten: –
- Kopien: verification/checks-II/verify.py
- geeignet für: C-16 (inferred)

## KF-M2 · `verification/checks-II/finite.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `b2a2c601b601a667b62ab04058f8c6b2a39375b25b041974c5fd66c604ec6ee6`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: determinantal divisors of twisted relations; normalized bar chains mod 2; signed triangle tests; crossed homomorphisms enumerated
- Eingaben: twists (A,B), levels N · Ausgaben: free rank and torsion, pairings, test counts
- Voraussetzungen: the cellular and bar models in the script represent the spaces of Part II
- Grenzen: even N up to 64, crossed homomorphisms for N = 1..16: bounded, not general in N
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-22 (inferred), C-23 (inferred), C-6 (unclear)

## KF-M3 · `verification/checks-II/independent.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `4c3bf4988018319671d5a25bf034e532d38b8b1dfca5b31765891aae2c243c28`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: composition of transports and orbit counts; RP3 x S1 cellular cochains with an integral sign differential
- Eingaben: pairs of labels · Ausgaben: predicted nonzero d2 per pair
- Voraussetzungen: the cellular model of RP3 x S1 is the one of Part II
- Grenzen: the script itself says it 'evaluates the proposed formula, not a proof of spectral naturality'
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-20 (inferred)

## KF-M4 · `verification/checks-II/marked.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `6c56b2df64df3ff8dba674a6d0b2f000a60a390ae7c29ac422ee1fa3fee268ac`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: finite samples of exact group-cochain identities (531441 triples), Wang images for k = 0, 1
- Eingaben: group triples · Ausgaben: Wang image per k
- Voraussetzungen: the sampled group triples cover the identity in question
- Grenzen: finite sample of an identity over an infinite group: bounded
- Abhängigkeiten: –
- Kopien: verification/checks-III/marked.py
- geeignet für: C-30 (inferred), C-29 (unclear)

## KF-M5 · `verification/checks-III/cellular.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `e1734acd973fb0a9bb55a9dc34567e87e20e9132a09e955a82d3724acf71ecb6`, Autor: manuscript author
- Art: symbolic · Prüfwege: symbolic_derivation · Reichweite: bounded
- Prinzip: integer cellular chain complex of (S^3 x K)/C2 and Smith forms (SymPy) for levels N = 1..64
- Eingaben: twist k, level N · Ausgaben: free ranks, nonunit factors, |H1|, |H2|
- Voraussetzungen: the cell structure and glide action encoded in reduce_cell and action are correct
- Grenzen: levels 1..64 only: bounded in N
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-32 (inferred), C-34 (unclear)

## KF-M6 · `verification/checks-III/checks.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `f0561aafa980146db044766fa02b74b078a96bc70c4b4f423c16511f14d9b6ca`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: surface insertion via the cellular kernel of KF-M5; normalized surface trace for even levels
- Eingaben: twist k, even level N · Ausgaben: normalized surface trace
- Voraussetzungen: KF-M5 is correct (dependency)
- Grenzen: even N = 2..64 only; C-33 is stated for every even N: bounded, never a general verification
- Abhängigkeiten: KF-M5
- Kopien: –
- geeignet für: C-33 (stated in output, bounded)

## KF-M7 · `verification/checks-III/product.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `5c38aa44e587750bdde0f13e9aed093cd3d8eb28c3944a8ce552b42d71e2f82d`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: bounded
- Prinzip: twisted cup product on an ordered tetrahedron, cellular coefficient check on RP3 x S1
- Eingaben: cochain labels, levels N · Ausgaben: check counts, images for N = 4
- Voraussetzungen: the ordered-tetrahedron model of the product is the one of Part III
- Grenzen: even N up to 64
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-31 (inferred)

## KF-M8 · `Part-IV-Casimir/comparison.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `48b6bcd0a262556a0ef4e54a37f15e4ea6795695dc01deaeca87216c31069305`, Autor: manuscript author
- Art: enumeration · Prüfwege: finite_enumeration · Reichweite: general
- Prinzip: bosonic traces as sums of products of axis signs over index subsets (elementary symmetric functions of the eigenvalues), axis-aligned elements only; cross-check by removing two light-cone axes
- Eingaben: number of negative axes, parity · Ausgaben: graviton and three-form traces, projected bosonic modes
- Voraussetzungen: the transverse transformation is diagonal (axis-aligned); field content 44 + 84 and the intrinsic parity of the three-form as in IV §5
- Grenzen: bosons only: the gravitino trace 0 is not computed; no supercharge count
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-48 (stated in output (bosonic part)), C-49 (stated in output (bosonic part)), C-50 (stated in output (bosonic part)), C-51 (bosonic count 64 only)

## KF-M9 · `Part-IV-Casimir/holonomy.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `57e510b5bce98ba5f48dcb1a1723567f92d3b18156b84b9fdebe0695b346c351`, Autor: manuscript author
- Art: numerical · Prüfwege: numerical_sample, numerical_reproduction · Reichweite: bounded
- Prinzip: explicit matrices: complex Pauli gammas, gamma-traceless projector by null_space (144 -> 128), traces of R (x) U on random and lattice angle pairs
- Eingaben: angle pairs (a, b) · Ausgaben: total traces, observed value set, quarter-turn traces
- Voraussetzungen: reversing elements of the form rot(a) + rot(b) + (-1) + 1_4; floating-point tolerance 1e-10
- Grenzen: 100 random and 19 lattice pairs: a sample, never general; checks the sum of bosonic traces, not each component
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-40 (inferred (rs = 0)), C-41 (stated in output, bounded), C-43 (stated in output), C-38 (inferred, bounded)

## KF-M10 · `Part-IV-Casimir/pin.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `711202fc96144d3e77dcf7917dedf4489c1ec3389acb6bd8351c55667c8b7897`, Autor: manuscript author
- Art: numerical · Prüfwege: numerical_sample · Reichweite: bounded
- Prinzip: det(1 - U) = C^2 for representative Pin lifts (both signs) on 328 angle pairs
- Eingaben: angle pairs · Ausgaben: maximum determinant error
- Voraussetzungen: representative lift G4 spin(a) spin(b); determinant tolerance 1e-10
- Grenzen: 328 cases: a sample; last digits vary by platform
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-38 (inferred, bounded), C-39 (unclear: the energy inequality needs more than the determinant)

## KF-M11 · `Part-IV-Casimir/spectrum.py`

- Version 0cf3173, Repo hstre/Geometry-Topology-and-Operational-Clocks, SHA-256 `800be1774ea10496f7c54dbd012bb5faeba74771f14a7f851c8e15c3cebee5d3`, Autor: manuscript author
- Art: numerical · Prüfwege: numerical_reproduction · Reichweite: instance
- Prinzip: momentum (KK) sums against winding sums for Z/V at cutoffs 96 and 144 on three test points; traces of the reflection by subset products
- Eingaben: lengths, shear, cutoff · Ausgaben: Z/V by both sums, worst relative deviation
- Voraussetzungen: free kernel; the three test points are those of IV Table
- Grenzen: three test points: instances, no bound on corrections from the evolving background (stated in IV)
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-47 (stated in output), C-46 (unclear)

## KF-P-A · `research/kleinflasche/pilot/path_a_characters.py`

- Version pilot-1, Repo hstre/Local-Layer9-DB, SHA-256 `9e256801a66b0fac6a0b17df78f3d556b03112d5714d63cdf899abf610ac3269`, Autor: Claude (this repository)
- Art: symbolic · Prüfwege: symbolic_derivation · Reichweite: general
- Prinzip: class functions from eigenvalues: Newton identities for Sym^2 and Lambda^3, analytic spinor character (anticommuting reflection lift; product of 2 cos(t/2)), (dim + trace)/2 for invariant subspaces of involutions
- Eingaben: eigenvalue list of g, parity, lift type · Ausgaben: three traces, determinant, invariant dimensions, supercharges kept
- Voraussetzungen: light-cone little group SO(9); field content 44 / 84 / 128; odd three-form: intrinsic parity equals det g; Pin lift of a reflection is n.Gamma; zero internal momentum (translation phase 1); C-51: periodic covering translations
- Grenzen: one element at a time; no statement about other spin structures; does not test the identification with the cited papers (AKP, Bento-Montero)
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-48 (computed), C-49 (computed), C-50 (computed), C-51 (computed under the stated preconditions)

## KF-P-B · `research/kleinflasche/pilot/path_b_matrices.py`

- Version pilot-1, Repo hstre/Local-Layer9-DB, SHA-256 `cae2d40ac65b7c73f41c8b07852bbefffc18864d745bb89bddab74fbf7449999`, Autor: Claude (this repository)
- Art: symbolic · Prüfwege: symbolic_derivation · Reichweite: general
- Prinzip: explicit representation matrices in exact rational arithmetic: real Cl(9) from octonion left multiplications, non-axis reflection and half-turn, traceless projector along the metric, gamma-traceless projector 1 - T^t T / 9, Cl(10,1) for the 32 supercharges; traces and projector ranks
- Eingaben: unit vectors n, m; parity; lift sign · Ausgaben: three traces, determinant, projected dimensions, supercharges kept
- Voraussetzungen: light-cone little group SO(9); field content 44 / 84 / 128; odd three-form: intrinsic parity equals det g; Pin+ lift n.Gamma, both signs run; zero internal momentum; C-51: periodic covering translations
- Grenzen: one element per run (non-axis and axis-aligned); shares the field-content and parity conventions with KF-P-A: not independent in those
- Abhängigkeiten: –
- Kopien: –
- geeignet für: C-48 (computed), C-49 (computed), C-50 (computed), C-51 (computed under the stated preconditions)

## Keine Methoden

- `verification/run.py`: runner: re-executes the scripts and compares outputs with the archived .txt files; a regression harness, not a check of a claim
- `verification/exploratory/*.py, working-notes/**`: exploratory notes; none is cited as evidence of the 52 claims
