# ADR-0013 — Zweifel entlang des ganzen Ableitungszweigs

Status: **angenommen und in `data/` übernommen**, Engine-Generation 12, korrigiert nach F-28.
F-28 wurde von ChatGPT unabhängig nachgeprüft. Den Übergang hat der Projektleiter am
2026-12-18 freigegeben; er erfolgte mit Operation 285
(`docs/findings/transition_gen12_data.md`).
Datum: 2026-12-18.
Anlass: [Auftrag #1](https://github.com/hstre/Local-Layer9-DB/issues/1) von Steffen,
„Offene Widersprüche über den gesamten Ableitungszweig weitergeben“.
Grundlage: Alexandria Protocol v2.2, § VII.6 (S. 36) und Anhang F.3 (S. 115):
Fortpflanzung von Unsicherheit entlang DERIVED_FROM.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

**Gefunden:**
- **ADR-0001 §5.2:** `needs_rereview` heißt „Grundlage verloren“. Bisher lösten das eine
  verworfene Annahme und eine widerlegte, überholte, zurückgezogene oder selbst
  überprüfungsbedürftige *direkte* Prämisse aus.
- **ADR-0007:** Ein Zweifel widerlegt nicht. Nur ein bestätigtes Gegenbeispiel widerlegt.
- **ADR-0009 Regel 6:** Ein ausgesetzter Check führt zu `needs_rereview`, er kehrt kein Urteil
  um. Das ist dasselbe Muster wie hier.
- **F-15b, Generation 9:** Eine zurückgezogene Grundlage führt zu `needs_rereview`, nicht zu
  einer Widerlegung.
- **F-21:** Jede Änderung abgeleiteter Ausgaben braucht eine neue Generation. Die ältere Form
  bleibt erhalten.
- **Vorarbeit AleXiona** (`backend/routers/graph.py`): laut Auftrag berücksichtigt sie
  explizite Ableitungen, ihre Anzeige ist ungerichtet. Ich hatte keinen Zugriff auf das
  Repository und habe sie nicht gelesen. Hier wird ausschließlich gerichtet verfolgt.

**Nicht gefunden:** frühere Arbeiten zu Mehrfachherleitungen oder Zyklen im Status.

## 1. Befund (reproduziert auf `aea3609`, Generation 11)

1. **`contested` wurde nicht weitergegeben.**
   - `_lost_foundation` prüfte bei DERIVED_FROM nur `refuted`, `superseded`, `withdrawn` und
     `needs_rereview`.
   - Testfall: A → B → C, Seitenzweig A → D, unabhängiges E, nur vorgeschlagener Link F → A.
     A ist `contested`. B, C und D blieben `unchecked`.
2. **Die Weitergabe brach still ab.**
   - `_recompute` zählte Statuswechsel gegen ein Limit von `50 × (Startliste + 1)`.
   - In einer Kette von 200 Claims mit verworfener Wurzelannahme wurden nur 100 Claims
     `needs_rereview`. Die übrigen 100 behielten ohne Hinweis ihren veralteten Status.
   - Das betraf schon die bisherige Weitergabe, nicht erst `contested`.
3. **Zyklen hätten sich selbst festgehalten.**
   - X ⇄ Y: Die bisherige Regel liest den *abgeleiteten* Status der Prämisse.
   - Hätte man `contested` nur zur Liste hinzugefügt, hätten sich X und Y nach Auflösung des
     Einwands gegenseitig in `needs_rereview` gehalten.
   - Bei verworfener Annahme in einem Zyklus besteht das schon heute (Fixture
     `g11-…-cycle`).

## 2. Regel (Generation 12)

**R1 · Eigener Status und geerbter Zweifel.**
- Jeder Claim hat einen eigenen Status (`own_status`). Er wird ohne DERIVED_FROM-Prämissen
  abgeleitet, aus eigenen Einwänden, Runden, Checks, Annahmen und Quellen.
- Darauf setzt der geerbte Zweifel aus dem Zweig auf (`rules.branch_doubt`).

**R2 · Zweifelhaft** ist ein Knoten des Zweigs, wenn
- sein eigener Status in `BRANCH_DOUBT` liegt (`refuted`, `superseded`, `withdrawn`,
  `needs_rereview`, `contested`), oder
- eine seiner Prämissen zweifelhaft ist und keine seiner Herleitungsrouten ihn trägt.

Berechnet wird der kleinste Fixpunkt dieser Regel über den Zweig oberhalb des Claims, ohne den
Claim selbst. Daraus folgt:
- Ein Zyklus ohne eigenen Zweifel bleibt unverdächtig.
- Der eigene Zweifel eines Claims kehrt nie über einen Zyklus zu ihm zurück.
- Das Ergebnis hängt nur vom Graphen und von den eigenen Status ab, nicht von der Reihenfolge
  der Auswertung.
- Gefolgt wird nur aktiven, sichtbaren DERIVED_FROM-Links (`access.visible_links`). Nur
  vorgeschlagene Links und Geschwister zählen nicht.

**R3 · Folge.**
- Ein Claim mit geerbtem Zweifel wird `needs_rereview`. Er gilt nicht als widerlegt.
- Eigenständige Widerlegungen und Rücknahmen bleiben bestehen: `refuted`, `withdrawn` und
  `superseded` gehen vor.
- Eigene offene Einwände bleiben in den Gründen stehen. Sie wirken über `own_status` weiter
  nach unten.

**R4 · Nachvollziehbarkeit.**
- Die Gründe nennen jede Ursache mit Pfad, z. B.
  `derivation branch: C-1 is contested (C-3 ← C-2 ← C-1)`.
- `status_json.branch` enthält die bezweifelten Routen und je Ursache: Prämisse, Wurzel, deren
  Status und Pfad.
- Bei zusammenlaufenden Pfaden wird jeder Pfad genannt. Ursache ist jeweils der nächste
  Knoten mit eigenem Zweifel.

**R5 · Mehrfachherleitungen.**
- Ein DERIVED_FROM-Link kann eine Route nennen (Link-Feld `derivation`, nicht leerer Text).
  Links ohne Angabe bilden die Standardroute.
- Die Prämissen *einer* Route gelten zusammen (Konjunktion). Verschiedene Routen sind
  Alternativen.
- Eine Route **trägt**, wenn
  - jede ihrer Prämissen für sich `validated` ist, und
  - oberhalb ihrer Prämissen kein Knoten mit eigenem Zweifel liegt.
- Ein getragener Claim behält seinen eigenen Status. Die bezweifelte Route bleibt in
  `status_json.branch` und in den Gründen gekennzeichnet (`carried_by`).
- Eine nur unbezweifelte, aber ungeprüfte Route trägt nicht.
- **F-28:** Eine Route trägt nur, wenn ihr vollständiger Ableitungsgraph weder den getragenen
  Knoten noch den zu bewertenden Claim enthält. Eine zirkuläre Route ist nie unabhängig.

**R6 · Neuberechnung ohne stillen Abbruch.**
- Jeder betroffene Claim und alles darunter wird neu abgeleitet. Ändert sich ein eigener
  Status, kommt der Zweig darunter erneut auf die Liste.
- Eigene Status hängen nicht vom Zweig ab, deshalb endet das. Die einzige Ausnahme sind
  Zyklen über den Status von Methoden-Claims (ADR-0009 Regel 6).
- Endet es nicht innerhalb von `50 × (Claims + 1)` Änderungen, wird die Operation mit
  `propagation_limit` abgewiesen. Es bleiben keine veralteten Status zurück.

**R7 · Blindrunden.**
- Ein eingefrorener Claim behält seinen Zustand (ADR-0003 §2).
- Sein eingefrorenes `own_status` wird nach unten weitergegeben. Zweifel oberhalb von ihm
  erreicht den Zweig darunter trotzdem.

## 3. Versionierung und Übergang

- Records unter Generation 12 werden wie bisher abgeleitet, einschließlich des stillen
  Abbruchs nach Generation 11. Historische Journale bleiben byte-gleich.
- Vier neue Gen-11-Fixtures sichern das ab, jeweils mit dem Fingerabdruck des unveränderten
  Engines `aea3609`: Zweig, Kettenabbruch, Zyklus, validiert-dann-angefochten.
- Der **erste Record der Generation 12** in einem Journal bewertet jeden Claim einmal neu:
  - die vorherige Bewertung bleibt in `reevaluations`;
  - Statuswechsel stehen mit dieser Sequenznummer in `status_history`;
  - die Operation meldet den Übergang in ihren Notizen.
  So bleiben keine Status nach alter Regel stehen.
- **`data/`** wurde auf einer Kopie geprüft:
  - Übergang mit einer Annotation: 54 Claims neu bewertet, **kein Statuswechsel**, keine
    Änderung abgeleiteter Aufgaben;
  - der Grund: der einzige DERIVED_FROM-Link (C-54 → C-53) verbindet zwei `unchecked` Claims;
  - neu ist nur `own_status` in `status_json`.
  - **Übergang vollzogen** (Freigabe des Projektleiters, 2026-12-18):
    - Operation 285 ist eine Annotation von I-1 auf L-124, ohne fachliche Aussage.
    - Kein Statuswechsel, keine Aufgabenänderung.
    - Der Neuaufbau ist identisch mit dem Live-Stand.
    - Bericht: `docs/findings/transition_gen12_data.md`.
- **Lesewerkzeuge** ohne Generationsangabe (`tools/reevaluate_runs.py`) bewerten jetzt nach
  Generation 12.

## 4. Grenzen

- **Unabhängigkeit einer Route** wird strukturell geprüft: kein Zweifel oberhalb, Prämissen
  validiert. Ob die Route inhaltlich unabhängig ist, entscheidet, wer den Link aktiviert. Aktiv
  wird ein Link nur durch eine rein menschliche Identitätskette. Modelle können Routen nur
  vorschlagen.
- **Strenge der tragenden Route:** Liegt oberhalb einer Route irgendwo ein Knoten mit eigenem
  Zweifel, trägt sie nicht. Das gilt auch, wenn dieser Knoten selbst getragen wäre. Das ist
  bewusst konservativ.
- **Methoden-Claims:** Zyklen über ADR-0009 Regel 6 können theoretisch nicht konvergieren.
  Dann wird abgewiesen, nicht abgebrochen. Getestet ist dieser Fall nicht, weil er sich nicht
  einfach synthetisch erzeugen ließ.
- **Kosten:** Jede Änderung leitet den ganzen Zweig darunter neu ab. Bei sehr großen Graphen
  ist das langsamer. Gemessen ist das bisher nur bis etwa 220 Claims in den Tests.
- **Flags** bleiben unverändert. Geerbter Zweifel ändert den Status, nicht die Nachweisstufen
  des Claims.

## 5. Tests

`tests/test_branch_doubt.py`, 15 Tests:
- Zweig A–F mit Negativkontrollen E und F;
- Auflösung, wobei weitere Einwände wirksam bleiben;
- eigene Widerlegung und Rücknahme;
- B schon vorher überprüfungsbedürftig;
- tragende, nicht tragende und konjunktive Routen;
- Zyklus;
- tief (150), breit (60) und zusammenlaufend;
- Blindrunde;
- Feldprüfung `derivation`;
- Live gegen Rebuild, einschließlich Gründe und abgeleiteter Aufgaben;
- Übergang eines Gen-11-Journals.

Auf dem Gen-11-Engine scheitern 13 der 15 Tests. Dazu kommen die Fixtures in
`tests/test_cross_generation_replay.py`.

## 6. Korrektur F-28 (Zirkelschluss)

Siehe `docs/findings/f28_circular_route.md`.

- Fehler in `a4e75df`: Beim Prüfen einer tragenden Route wurde der zu bewertende Claim aus
  ihrem Ableitungsgraphen ausgelassen. Eine Route über G, das auf dem Claim selbst beruht,
  galt so als unabhängig.
- Jetzt trägt eine Route nur, wenn ihr Graph weder den getragenen Knoten noch den bewerteten
  Claim enthält.
- Die Korrektur bleibt in Generation 12, weil kein gespeichertes Journal Records dieser
  Generation enthält.

## 7. Nachtrag: Neuberechnung nur, wo sich Eingaben ändern (18.12.2026)

**Anlass.** Vergleich mit Claude Conjectures (`research/layer9/literatur/claude-conjectures/`).
Eine Wurzel mit n Ableitungen machte jeden neuen Link O(n) teuer: 2.000 Ableitungen brauchten
212 s Aufbau. `_recompute_branch` bewertete jedes Mal die ganze Nachkommenschaft beider
Linkenden neu, obwohl sich bei der Wurzel nichts geändert hatte.

**Änderung (keine Regeländerung, keine neue Generation).** Die Reihenfolge der Neuberechnung
bleibt die der bisherigen Form (`_settle_eager`, als Referenz erhalten). `_settle` lässt nur
Neuberechnungen weg, die nichts ändern können. Ein Claim unterhalb wird nur neu bewertet,
1. wenn der Record einen Claim über ihm anders als über einen Link berührt hat (wie bisher),
2. wenn er unter der **Quelle** eines DERIVED_FROM-Links liegt, den der Record angelegt,
   angenommen oder zurückgezogen hat (nur dort enthält der Zweig diesen Link), oder
3. wenn sich der eigene Status eines Vorfahren ändert (wie bisher).

Begründung: Der abgeleitete Zustand eines Claims hängt ab von
- seinen eigenen Eingaben und
- dem Zweig über ihm, also den aktiven, sichtbaren DERIVED_FROM-Links dort und den eigenen
  Status der Knoten dort (`rules.branch_doubt`).

Ein Link unterhalb ändert davon nichts. Damit das Engine-seitig unterscheidbar ist, merkt sich ein
Record Links in `_Ctx.links` statt ihre Enden in `touched`. Für den Startsatz und den
Embargo-Hinweis zählen sie wie bisher mit beiden Enden (`_all_touched`).

**Nachweis.** Byte-identisch zur Referenzform (alle Tabellen, Zeilenreihenfolge,
`status_history`):
- `data/`, alle Fixtures in `tests/fixtures/cross_generation`, die Experiment-Journale;
- 48 synthetische Zufallsjournale (`tests/test_branch_settle_equivalence.py`, 8 davon im CI).

Eine Mutationsprobe zeigt:
- Ohne Bedingung 2 schlägt der Test fehl.
- Ohne die Erhaltung der Reihenfolge schlägt er nicht fehl. Solche Fälle (mehrere
  Eigenstatuswechsel in einem Record) kommen in den Journalen nicht vor. Die Reihenfolge ist
  dennoch erhalten.

Messung: `probe/messung_2026-12-18_nach_settle.txt`. 2.000 Ableitungen: Aufbau 4,0 s statt
212 s, letzter Link 2,1 ms statt 228 ms.

**Grenze, nicht behoben.** `branch_doubt` läuft für jeden Claim den ganzen Zweig über ihm ab.
In einer Kette der Tiefe d kostet deshalb
- ein neuer Link unten O(d),
- ein Einwand oben O(d²): 11,8 s bei d = 600.

Abhilfe wäre, den Zweifelssatz innerhalb eines Records zwischen Claims zu teilen. Das ändert die
Auswertung nicht, ist aber ein eigener Schritt mit eigenem Gleichheitsnachweis.
