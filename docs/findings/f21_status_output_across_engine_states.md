# F-21: Statusausgabe über Engine-Stände hinweg

Stand: 2026-12-17. F-20 wurde von ChatGPT unabhängig bestätigt. Auftrag des Projektleiters:
1. F-21 durch eine versionsabhängige Rekonstruktion beheben.
2. Einen historischen Regressionstest für FORMALIZATION_CHECK ergänzen.
3. Prüfen, ob die vier Begründungstexte aus `3731d33` rekonstruierbar sind.
4. Den generationsübergreifenden Vergleich wiederholen.

## Ausgangslage

Zwei Generationen wurden jeweils von zwei Engine-Ständen geschrieben, die sich in ihrer
Ausgabe unterscheiden. In einem dritten Fall gab es Änderungen ohne Ausgabeunterschied.

| Generation | Stände | Unterschied | Im Journal unterscheidbar? |
|---|---|---|---|
| 5 | `ff4e424` → `acc69a6` (ADR-0009 K1, 43 Minuten später) | K1: Eine angefochtene Reproduktion ist kein Beleg mehr. Dazu kommt das Feld `contested_reproductions` je Prüfung in `status_json` und `rounds.frozen_json`. | nein, die Einträge sind gleich aufgebaut |
| 10 | `146b0e4` → `3731d33` (F-19) | Wortlaut der Lücke im deterministischen Weg; F-19-Statusregel | nein, außer im Fall „gemeinsames Artefakt“ (siehe unten) |
| 6, 7, 8 | `e112f7c`, `61d674f`, `853e7e8` | nur Code der Aufgabenableitung | Prüfung: kein Ausgabeunterschied in den Testjournalen |

Die bisherigen Einträge tragen nur die Generation, nicht den Engine-Stand. Ein Journal der
Generation 5 enthält daher keinen Hinweis darauf, ob `ff4e424` oder `acc69a6` es geschrieben hat.
Eine Rekonstruktion „aus dem Journal allein“ kann deshalb für Generation 5 nur einen der beiden
Stände exakt treffen. Das gilt für jede Wahl.

## Entscheidung und Umsetzung

**Standard: der Stand, unter dem die realen Journale stehen.**
- Für Generation 5 ist das `acc69a6`, also mit K1.
  - `data/` hat 187 Einträge der Generation 5, geschrieben um 03:20 mit dem Code nach `acc69a6`.
    Darunter sind keine Prüfungen.
  - Die Testjournale von `acc69a6` ergeben schon heute exakt ihren Stand.
- Für Generation 10 ist es `146b0e4`.

**Lesemodus für den anderen Stand.**
- Wer weiß, welcher Stand ein Journal geschrieben hat, rekonstruiert es exakt mit
  `Layer9(home, variants=["ff4e424"])` bzw. `variants=["3731d33"]`.
- Der Lesemodus wirkt nur auf Einträge seiner Generation:
  - Generation 5: Vor-K1-Zählung, ohne `contested_reproductions`.
  - Generation 10: Wortlaut von `3731d33`.
- Er nutzt einen eigenen Cache (`.cache/layer9-as-<stand>.sqlite`) und verweigert jedes
  Schreiben (`read_only`).
- Die Liste der Stände steht in `rules.HISTORICAL_VARIANTS`.

**Kein Umschreiben.** Kein Journal wurde verändert, es gibt keine neue Generation. Die Ausgabe
für Einträge ab Generation 11 bleibt gleich.

**Technik.**
- `rules.derive(…, gen, variants)` baut die Statusausgabe so, wie die Generation des gerade
  angewandten Eintrags sie gebaut hat. Die Engine übergibt `ctx.gen` beim Neuberechnen und beim
  Einfrieren einer Runde.
- `check_states(…, k1=False)` ist die Zählung von `ff4e424`.

## Punkt 3: die vier Begründungstexte aus `3731d33`

| Journal (Testsuite `3731d33`) | Rekonstruierbar aus dem Journal? |
|---|---|
| `test_f19_an_artifact_shared_with_an_earlier_version…` | **ja**, siehe unten |
| `test_one_path_is_not_enough` | nein, nur mit `variants=["3731d33"]` |
| `test_two_paths_of_one_principal` | nein, nur mit `variants=["3731d33"]` |
| `test_a_path_by_someone_who_saw…` | nein, nur mit `variants=["3731d33"]` |

**Warum der erste Fall eindeutig ist:** Mit einem gemeinsamen Artefakt hätte `146b0e4` den Claim
validiert. Diesen Zustand stellt F-19 bewusst nicht wieder her. Die einzige Engine, die für ein
solches Journal „nicht validiert“ geschrieben hat, ist `3731d33`. Ein Eintrag der Generation 10
mit gemeinsamem Artefakt erhält deshalb automatisch den Wortlaut von `3731d33`, Wort für Wort.

**Warum die drei anderen nicht eindeutig sind:**
- Sie übernehmen keine Aufgabe, also fehlt auch der Schlüssel als Indiz.
- Beide Stände hätten denselben Status geschrieben, nur mit anderem Text.
- Im Standard erhalten sie den Text von `146b0e4`. Status und Flags sind gleich.

**Grenze:** Der ursprüngliche Engine-Stand ist für diese drei Journale aus dem Journal nicht
bestimmbar.

## Punkt 2: FORMALIZATION_CHECK

Mit dem Code von `146b0e4` und von `3731d33` (beide Generation 10) wurde je ein Journal
geschrieben (`tests/fixtures/cross_generation/g10-*-test_hist_formalization_check_0`). Darin:
- zwei Aufgaben FORMALIZATION_CHECK über den Schlüssel übernommen und über `task_submit` mit
  `check_formalization` beantwortet;
- danach alle übrigen offenen abgeleiteten Aufgaben des Claims übernommen.

Beide Journale ergeben mit dem aktuellen Code exakt den Stand ihres schreibenden Codes.

## Punkt 4: Wiederholung des Vergleichs

**Umfang:**
- Alle 16 Engine-Stände, die seit Generation 3 Engine-Code geändert haben, als Schreiber.
  Neu gegenüber F-20 sind `acc69a6`, `e112f7c`, `61d674f` und `853e7e8`.
- Je die eigene Testsuite, dazu die zwei historischen FORMALIZATION_CHECK-Szenarien.
- Neuaufbau mit dem schreibenden und mit dem aktuellen Code, Vergleich des gesamten Caches auf
  den Spalten des Schreibers.

**Ergebnis:**

| | Journale | Abbrüche | Abweichungen |
|---|---|---|---|
| Standard | 4 471 | 0 | 21 Claims und 5 Runden in Journalen von `ff4e424` (F-21, Feld); 3 Begründungstexte in Journalen von `3731d33` |
| mit `variants` für `ff4e424` bzw. `3731d33` | 631 | 0 | keine |

Nicht mitgezählt sind die absichtlich manipulierten Journale aus `test_tampering_is_detected`.
Sie scheitern mit beiden Codeständen, wie vorgesehen.

**Gesamtbefund:** Jedes Journal der 16 Stände lässt sich exakt rekonstruieren. Für zwei Stände
muss man dazu wissen, welcher Stand das Journal geschrieben hat.

## Regressionstest

`tests/test_cross_generation_replay.py`:
- 44 historische Journale. Neu sind:
  - `ff4e424` mit Lesemodus;
  - `acc69a6` mit angefochtener Reproduktion;
  - zweimal FORMALIZATION_CHECK;
  - das F-19-Journal mit gemeinsamem Artefakt;
  - ein `3731d33`-Journal mit Lesemodus.
- Ein eigener Test zeigt, dass ein Generation-5-Journal in genau einer von zwei Formen entsteht,
  dass der Lesemodus nicht schreibt und dass ein unbekannter Stand abgewiesen wird.

## Lehre für künftige Änderungen

Diese Fehler hatten alle dieselbe Ursache: eine Änderung der abgeleiteten Ausgabe ohne neue
Generation (K1, F-19). Das gilt für Status, Gründe, Felder, Aufgabenpakete und Aufgabenzeilen.
Künftig braucht jede solche Änderung eine Generation, und die ältere Form bleibt erhalten.
`test_cross_generation_replay.py` erkennt Verstöße gegen diese Regel, aber nur für Lagen, die in
den Testjournalen vorkommen.
