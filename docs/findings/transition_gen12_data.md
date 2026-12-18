# Übergang von `data/` auf Engine-Generation 12 (ADR-0013)

Datum: 2026-12-18.
Freigabe: Projektleiter, nachdem ChatGPT die Korrektur F-28 unabhängig nachgeprüft und
bestätigt hatte. Wortlaut: „ADR-0013 ist für den Übergang freigegeben. Generation 12
beibehalten. Vorher und nachher Journalintegrität, sämtliche Claim-Status und den
Arbeitsvorrat vergleichen. Anschließend den vollständigen SQLite-Neuaufbau prüfen und alle
Veränderungen dokumentieren. Keine Claims automatisch annehmen oder validieren.“
Engine-Stand: `5428c0f` (ADR-0013 mit Korrektur F-28).

## 1. Der Übergangs-Record

Es gibt genau einen neuen Record, Operation 285:

- Operation `annotate` auf den Link L-124 (C-54 → C-53, DERIVED_FROM, Zustand `proposed`).
  Daraus entsteht die Annotation X-3.
- Handelnd ist I-1, der Projektleiter, als Verwalter.
- Der Text sagt, dass dies der Übergang auf Generation 12 ist und keine fachliche Aussage
  enthält. L-124 bleibt vorgeschlagen.
- Notiz der Engine: „generation 12 (ADR-0013): every claim re-evaluated once (54) …“.

Was dieser Record nicht tut:

- Er nimmt keinen Claim an.
- Er validiert nichts.
- Er aktiviert keinen Link.
- Er legt keinen Link an.
- Er schreibt keine Prüfung und kein Gutachten.

Eine Annotation ist die kleinste dokumentierte Operation, die den Übergang auslöst. Sie hat
keine Wirkung auf Status oder Aufgaben.

## 2. Vorher und nachher

| Prüfpunkt | vorher (284) | nachher (285) |
|---|---|---|
| `verify` | ok, 284 Operationen | ok, 285 Operationen |
| Journal-Kopf | `2f48b40d55b83237…` | `0ba027f7c784a34b…` |
| Bestehende Records 1–284 | — | unverändert (`git diff`: eine Zeile angehängt) |
| Claims | 54 | 54 |
| Status | 54 × `unchecked` | 54 × `unchecked`; **0 Wechsel** |
| Flags | alle 0 | alle 0; **0 Wechsel** |
| `status_json` | — | bei allen 54 nur das neue Feld `own_status` (= `unchecked`) |
| `own_status` ≠ Status | — | bei keinem Claim |
| abgeleitete Aufgaben | 217 | 217, identisch (Typ, Ziel, Schlüssel) |
| `WORK_QUEUE.md` | — | nur die Zeile „Journal-Kopf“ geändert |
| `status_history` | 54 Zeilen, letzte bei 271 | unverändert (kein Eintrag bei 285) |
| `reevaluations` | 54 (Regelwechsel bei 282) | 108; neu 54 Zeilen bei 285 mit der Bewertung vor dem Übergang |

**Tabellen des Caches.** Verglichen wurden die Zeilenzahl und ein sha256 der sortierten
Zeilen. Geändert haben sich nur diese fünf:

- `nodes`: nur die Spalte `status_json`. Ein Spaltenvergleich mit einem Neuaufbau des alten
  Journals bestätigt das.
- `annotations`: X-3 kam hinzu.
- `reevaluations`: siehe Tabelle oben.
- `meta`: `branch_gen = 12` kam hinzu, dazu der neue Kopf.
- `counters`: der Zähler für Annotationen.

Alle anderen 25 Tabellen sind gleich, darunter `links`, `provenance`, `classifications`,
`checks`, `status_history`, `tasks` und `task_events`.

**Warum sich kein Status ändert:**

- Der einzige DERIVED_FROM-Link in `data/` ist L-124. Er ist `proposed`, nicht aktiv.
- Zweigzweifel folgt nur aktiven, sichtbaren Links. Er greift deshalb nirgends.
- Selbst bei aktivem Link verbände er zwei `unchecked` Claims. `unchecked` ist kein Zweifel
  im Sinn von `BRANCH_DOUBT`.

Das entspricht der Probe auf einer Kopie (ADR-0013 §3).

## 3. Vollständiger SQLite-Neuaufbau

Ablauf:

1. Den Live-Cache nach dem Übergang beiseitegelegt.
2. `Layer9("data")` neu geöffnet. Dabei wird der Cache vollständig aus `ops.jsonl` aufgebaut,
   alle 285 Records mit der Generation, die jeder Record trägt.
3. Denselben Schnappschuss erneut gezogen.

Ergebnis: Der Schnappschuss ist **identisch** mit dem Live-Stand. Das gilt für Kopf, alle
Claim-Status, Flags, `status_json`, Aufgaben, DERIVED_FROM-Links und alle Tabellen-Fingerabdrücke,
einschließlich `meta`, `reevaluations` und `status_history`. Danach meldete `verify` „ok, 285
Operationen“.

Der Übergang ist damit eine deterministische Funktion des Journals. Ein Neuaufbau setzt ihn
an derselben Stelle (Operation 285) mit demselben Ergebnis.

## 4. Tests

- Die gesamte Suite ist grün, `ruff` sauber.
- `tests/test_replay_history.py` und `tests/test_cross_generation_replay.py` sind grün.
- Die historischen Fixtures prüfen eigene Journale, nicht den Kopf von `data/`. Keines musste
  angepasst werden.

## 5. Was offen bleibt

- Alle 54 Claims bleiben `unchecked`. Der Übergang ändert daran nichts, und das ist so
  gewollt.
- L-124 bleibt vorgeschlagen. Ob C-54 aus C-53 hergeleitet wird, ist eine fachliche
  Entscheidung des Projektleiters, keine des Übergangs.
- Die Grenzen aus ADR-0013 §4 bleiben bestehen:
  - Methoden-Zyklen sind nicht getestet;
  - die Kosten bei großen Graphen sind nur bis etwa 220 Claims gemessen.

## 6. Nachvollziehen

```bash
python -m layer9db --home data verify          # ok: 285 operations, head 0ba027f7…
rm -rf data/.cache && python -m layer9db --home data verify
python -m layer9db --home data queue            # entspricht WORK_QUEUE.md
```
