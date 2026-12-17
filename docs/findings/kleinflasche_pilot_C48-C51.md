# Kleinflasche · Pilot C-48 bis C-51 (Prüfvorschlag, angewandt)

**Angewandt am 2026-12-17** nach dem Gegenreview durch ChatGPT (Skripte selbst ausgeführt, Hashes
gleich) und auf ausdrückliche Freigabe des Nutzers. Journal `data/`, Operationen 188–210:
- Identität I-3;
- Klassifikationen Z-1 bis Z-4;
- Methoden M-1 und M-2;
- Prüfungen U-1 bis U-8.

Kein Status und kein Flag hat sich geändert. Der Abschnitt unten beschreibt den Stand vor der
Anwendung.

Fortsetzung: `docs/findings/kleinflasche_validierung_C48-C51.md` (Gegenrechnung ChatGPT, Voraussetzungen, ADR-0011).

Stand: ADR-0010, Auftrag §7. Ausführender: Claude (gehostetes Modell, Identität nur
`declared`). **Dies ist ein nachvollziehbarer Prüfvorschlag, keine fachliche Freigabe.** Das
öffentliche Journal `data/` ist unverändert. Der Vorschlag liegt in
`research/kleinflasche/pilot/proposal.json` und wird erst nach Freigabe angewandt:

```bash
python tools/apply_proposal.py data research/kleinflasche/pilot/proposal.json          # Probelauf auf einer Kopie
python tools/apply_proposal.py data research/kleinflasche/pilot/proposal.json --write  # echter Knoten
```

## Claims

| Claim | Aussage (aus dem Journal) |
|---|---|
| C-48 | Eine einzelne Spiegelung mit intrinsisch ungerader Dreiform liefert (28, −28, 0). |
| C-49 | Eine Ebenendrehung um π liefert (16, 0, 0) und hat Determinante +1. |
| C-50 | Ohne intrinsisches Minus der Dreiform liefert die Einzelspiegelung (28, 28, 0). |
| C-51 | Für periodische Überlagerungstranslationen bleiben 16 Superladungen und 64 + 64 masselose Polarisationen. |

Die Tripel sind die Spuren auf (Graviton 44, Dreiform 84, Gravitino 128) der masselosen
11D-Supergravitation, mit der kleinen Gruppe SO(9) bzw. Pin(9) auf dem Lichtkegel.

## Zwei Prüfwege

| | Weg A · `path_a_characters.py` | Weg B · `path_b_matrices.py` |
|---|---|---|
| Prinzip | Charaktere, kombinatorisch/analytisch: Newton-Identitäten für Sym²₀ und Λ³ aus den Eigenwerten; Spinorcharakter analytisch (Spiegelung: Spur 0; Halbdrehung: Produkt der Halbwinkelfaktoren = 0) | explizite Darstellungsmatrizen in exakter rationaler Arithmetik: reelle Cl(9) aus Oktonionen-Linksmultiplikation, Spiegelung und Halbdrehung um **nicht achsparallele** Vektoren n = (1,2,2)/3, m = (2,1,−2)/3 plus Achsen-Kontrolle, beide Liftvorzeichen |
| Projektionen | invariante Dimension = (dim + Spur)/2 | Projektor auf spurfreie symmetrische Tensoren entlang der Metrik; Gamma-Spur-Projektor P = 1 − TᵀT/9; Rang der Projektoren auf dem invarianten Unterraum; Cl(10,1) mit 32 Komponenten für die Superladungen |
| SHA-256 Skript | `9e2568…3269` | `cae2d4…9999` |
| SHA-256 Ausgabe | `a6dc05…c5e3` | `438ee8…e7` |
| Laufzeit | < 1 s | ≈ 3 s |

Beide Ausgaben werden in `tests/test_kleinflasche_pilot.py` bei jedem CI-Lauf neu erzeugt und
gegen die gespeicherten Dateien und Hashes verglichen.

## Ergebnisse

| Größe | Weg A | Weg B (alle vier Läufe) | Claim |
|---|---|---|---|
| Spiegelung, ungerade Dreiform | (28, −28, 0), det −1 | (28, −28, 0), det −1 | C-48 stimmt |
| Halbdrehung | (16, 0, 0), det +1 | (16, 0, 0), det +1 | C-49 stimmt |
| Spiegelung, gewöhnliche Dreiform | (28, 28, 0) | (28, 28, 0) | C-50 stimmt |
| invariante Polarisationen | 36 + 28 = 64 Bosonen, 64 Fermionen | 36 + 28 = 64, 64 | C-51 Zählung stimmt |
| erhaltene Superladungen | 16 von 32 | 16 von 32 (beide Liftvorzeichen) | C-51 Zählung stimmt |

Kontrolle in A: Der Lift der Halbdrehung quadriert zu −1. Für C-49 wird deshalb keine
invariante Spinorzahl behauptet, nur die Spur.

## Abgedeckte Punkte des Auftrags

- Spiegelung: A und B, B auch für nicht achsparallele Normale.
- π-Drehung: A und B, B auch für eine schiefe Ebene.
- Parität der Dreiform: beide Konventionen (C-48 gegen C-50).
- Spurfreier symmetrischer Tensor: A über Sym²₀, B über den Projektor entlang der Metrik.
- Gamma-spurfreies Gravitino: A über die Zerlegung 128 = 16·9 − 16, B über den Projektor
  P = 1 − TᵀT/9 auf ψ_i.
- Projizierte Dimensionen: B über den Rang.
- Spin/Pin-Annahmen: Pin⁺-Lift n·Γ, beide Vorzeichen in B; das Ergebnis hängt in den gezählten
  Größen nicht vom Vorzeichen ab.

## Gemeinsame Annahmen (A und B sind darin nicht unabhängig)

1. Feldinhalt 44 / 84 / 128 und die kleine Gruppe SO(9) auf dem Lichtkegel.
2. Konvention der intrinsischen Parität: ungerade Dreiform heißt intrinsische Parität = det g.
3. Pin⁺-Lift; eine Pin⁻-Wahl wurde nicht gerechnet.
4. Null interner Impuls. Für C-51 kommen periodische Überlagerungstranslationen hinzu. Das ist
   die Voraussetzung des Claims, nicht etwas, das die Rechnung zeigt.
5. Beide Skripte stammen von derselben Identität (Claude) im selben Kontext. Nach ADR-0010 E3
   bleibt deshalb die Aufgabe INDEPENDENT_DERIVATION offen, obwohl zwei Prinzipien vorliegen.

## Mögliche gemeinsame Fehlerquellen

- Ein Fehler im Feldinhalt oder in der Paritätskonvention würde beide Wege gleich treffen.
- Die Identifikation „Superladungen = vom Projektor erhaltene Komponenten“ ist in beiden Wegen
  gleich modelliert.
- Weg A rechnet achsparallel. Weg B deckt schiefe Lagen ab, verwendet aber dieselbe
  Darstellungstheorie.

## Bezug zu vorhandenen Skripten der Quelle (Vorarbeit, nicht wiederholt)

- `comparison.py` und `spectrum.py` (KF-M8): bosonische Spuren über Teilmengenprodukte,
  achsparallel. Das ist dasselbe Prinzip wie Weg A, nur für die Bosonen.
- `holonomy.py`: explizite komplexe Matrizen mit gamma-spurfreiem Nullraum, aber nur für die
  Spursumme. Das ist dasselbe Prinzip wie Weg B, unabhängig implementiert.
- Alle Quellskripte stammen vom Autor der Manuskripte und sind keine unabhängige Prüfung.

## Was nicht geprüft ist

- **C-51, physikalische Identifikation:** Ob die gezählten Moden die masselosen Zustände der
  gemeinten Kompaktifizierung sind, ist keine Rechnung dieser Skripte. Dafür ist im Vorschlag
  `expert_review` klassifiziert; eine Jury ist hier ergänzend, nicht ersetzend.
- **Pin⁻-Lift** und **antiperiodische Translationen** wurden nicht gerechnet.
- Die Methoden KF-P-A und KF-P-B sind **ungeprüft**. Solange keine andere Identität sie mit
  `examine_method` als geeignet begutachtet, kann kein Claim daraus formal verifiziert werden.

## Was der Vorschlag im Journal bewirken würde (Probelauf auf einer Kopie)

- 23 Operationen:
  - 1 Identität: „Claude · Pilot Kleinflasche (Prüfvorschlag)“, Familie anthropic, ohne
    Modell-ID;
  - 4 Klassifikationen;
  - 2 Methoden mit `location` (Repo, Commit `e112f7c`, Pfad);
  - 8 `TESTS`-Verknüpfungen;
  - 8 `record_check` mit Ergebnis holds und Reichweite general.
- **Epistemischer Status aller vier Claims bleibt `unchecked`.** Es fehlen Reproduktion,
  Prüfung der Methode und bestätigte Formalisierung. Kein FORMALLY_VERIFIED.
- Arbeitsvorrat danach:

  | Aufgabentyp | Anzahl |
  |---|---|
  | CHECK_REPRODUCTION | 8 |
  | INDEPENDENT_DERIVATION | 4 |
  | METHOD_EXAMINATION | 2 |
  | CHECK_CLASSIFICATION | 48 statt 52 |

- Reproduktionsblindheit ist organisatorisch: Das Aufgabenpaket verbirgt den Ausgabe-Hash,
  das Journal ist aber öffentlich.

Das ist das erwartete Ergebnis. Zwei eigene Rechenwege einer Identität dokumentieren eine
Übereinstimmung; sie sind weder Beweis noch unabhängige Bestätigung.
