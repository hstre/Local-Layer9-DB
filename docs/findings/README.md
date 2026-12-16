# Entwicklungsbefunde

Befunde aus unabhängiger Gegenprüfung. Sie bleiben dauerhaft dokumentiert. Sie sind Material
für die spätere Untersuchung des eigenen Forschungsprotokolls: Welche Fehler hat das
Implementierungsmodell gemacht, und welche hat die unabhängige Prüfung gefunden, die die
eigene Testsuite nicht fand?

| Befund | Geprüfter Stand | Gefunden von | Schwere | Ursache (kurz) | Korrektur | Regressionstests |
|---|---|---|---|---|---|---|
| F-1 Validierung ohne fachliche Begründung | `e9d856c` | ChatGPT (unabhängiges Review) | kritisch | Selbstauskunft `kind = own` setzte `INDEPENDENT_DERIVATION`; keine Begründungspflicht; Anti-Delphi nur formal | ADR-0002 §1, §4, §5 | `test_review_corrections.py::test_f1_*`, `test_unchanged_agreement…`, `test_cross_examination…`, `test_*_levels*` |
| F-2 Verletzung der Blindbegutachtung | `e9d856c` | ChatGPT | kritisch | Lese-Schutz nur in einer Funktion; Ableitung bezog versiegelte Inhalte ein; Offenlegung nach einem Gutachten | ADR-0002 §2 | `test_f2_*` |
| F-3 Claim-Identität ohne Annahmen | `e9d856c` | ChatGPT | kritisch | Annahmen nicht Teil von `claim_id`; Mitbehauptung verwarf neue Annahmen | ADR-0002 §3 | `test_f3_*` |
| F-4 Groß-/Kleinschreibung zerstört Claim-Identität | `8cb1416` | ChatGPT | kritisch | SPL-Kanonisierung (Kleinschreibung, Klammern entfernt) für wissenschaftliche Aussagen übernommen; eigene Tests schrieben das Zusammenführen sogar fest | ADR-0003 §1 | `test_review_corrections2.py::test_f4_*` |
| F-5 Informationsleck während der Blindphase | `8cb1416` | ChatGPT | kritisch | Versiegelt war nur der Runden-Inhalt; freie Einwände, Links, Quellenänderungen und der Status zum selben Claim wirkten sofort | ADR-0003 §2 | `test_review_corrections2.py::test_f5_*` |
| F-6 Selbstbestätigung durch Autor oder Mitbehaupter | `b23604d` | ChatGPT (früher gemeldet, hier erneut geprüft) | kritisch | Der Ausschluss der Autoren lebte nur in der Aufgabenverwaltung; `open_review`/`submit_review` prüften ihn nicht. Vorbefasste Gutachter galten als unabhängig. | ADR-0005 §1 (ab `gen` 4) | `test_review_corrections3.py::test_f6_*` |
| F-7 Aufgabe durch Ergebnis zu anderem Claim erledigt | `b23604d` | ChatGPT | hoch | `task_submit` prüfte Typ und Runde des Ergebnisses, aber nicht dessen Ziel | ADR-0005 §2 | `test_f7_*` |
| F-8 Gesperrte Aufgabe über `task_pack()` lesbar | `b23604d` | ChatGPT | hoch | Die Sperre lag nur in `list_tasks`; Einzelabruf, CLI und Aufgaben-Operationen hatten sie nicht | ADR-0005 §2 | `test_f8_*` |

Dateien:
- `repro_e9d856c.py` / `.out`: Reproduktion auf dem alten Stand, vor jeder Änderung. Das
  Skript nutzt die API von `e9d856c`. Auf dem neuen Stand bricht es bereits beim Öffnen der
  ersten Runde ab (`reviewers` fehlt), wie beabsichtigt.
- `regression_on_e9d856c.out`: die neuen Regressionstests gegen den alten Engine-Stand.
- `test_results.txt`: vollständige Testergebnisse des korrigierten Stands (ADR-0002).
- `repro_8cb1416.py` / `.out`: Reproduktion von F-4 und F-5 auf `8cb1416`, vor jeder Änderung.
- `regression_on_8cb1416.out`: die neuen Regressionstests gegen `8cb1416`. 26 schlagen fehl.
  8 Kontrollen bestehen: Paare ohne reine Schreibweisen-Differenz und die Rebuild-Probe.
- `test_results_adr0003.txt`: vollständige Testergebnisse nach ADR-0003.
- `repro_b23604d.py` / `.out`: Reproduktion von F-6, F-7 und F-8 auf `b23604d`, vor jeder
  Änderung. `repro_fixed.out`: dasselbe Skript auf dem korrigierten Stand. Alle drei Fälle werden
  dort abgewiesen.
- `regression_on_b23604d.out`: die neuen Regressionstests gegen `b23604d`. 14 schlagen fehl.
  3 Kontrollen bestehen.
- `test_results_adr0005.txt`: vollständige Testergebnisse nach ADR-0005 (216 Tests) und die
  Ausgabe des synthetischen Gesamtlaufs (vier Szenarien, ohne API).

Beobachtung für die Protokollforschung: Alle drei Fehler lagen in Bereichen, die die eigene
Testsuite mit „positiven“ Beispielen abdeckte. Die eigenen Tests prüften, dass Korrektes
durchgeht. Sie prüften nicht, dass Leeres, Verdecktes oder Verschiedenes abgewiesen wird. Die
unabhängige Prüfung hat gezielt Gegenproben konstruiert.

Beobachtung zur zweiten Runde:
- F-4 war ein Fehler, den ein eigener Test *festschrieb*. Der Test erwartete, dass „F(x)“/„X > 0“
  mit „f(x)“/„x > 0“ zusammenfällt. Ein Test schützt nur, was er richtig erwartet.
- F-5 lag an der Grenze zweier Begriffe (Runde und Claim). Die Korrektur von F-2 hatte genau den
  geprüften Begriff abgedichtet, nicht den benachbarten. Wieder fand die unabhängige Prüfung den
  Fall, indem sie einen Nebenweg wählte (freier Einwand statt Runden-Einwand).

Beobachtung zur dritten Runde:
- F-6 und F-8 haben dieselbe Form wie F-2 und F-5: Eine Regel wurde an *einem* Zugangsweg
  durchgesetzt (Aufgabenliste, Aufgabenverwaltung), nicht an der Stelle, die alle Wege teilen.
  Die Korrektur setzt die Regel deshalb in der Engine bzw. in einer gemeinsamen Funktion durch
  (`conflicts.claim_authors`, `tasks.embargoed`). Die Funktion gilt für Liste, Einzelabruf,
  CLI und Operationen gleich.
- F-7 ist ein Bindungsfehler: Der Auftrag kannte sein Ziel, das Ergebnis wurde aber nur nach
  seiner Art geprüft. Gegenprobe ist jetzt ein Ergebnis zu einem anderen Claim, auch indirekt
  über ein Einwand- oder Link-Handle.
- Folge von F-6, bewusst in Kauf genommen: Eine Wiederholungsrunde mit denselben Gutachtern
  kann nicht mehr validieren. Diese Gutachter haben die anderen Gutachten in der
  Anti-Delphi-Phase gesehen und sind nicht mehr blind. Drei bestehende Tests wurden deshalb auf
  neue Gutachter umgestellt (`test_review.py`, `test_review_corrections.py`, `test_sources.py`).

ADR-0006 (erster autonomer Forschungsdurchlauf, noch ohne bezahlten Lauf):
- `test_results_adr0006.txt`: vollständige Testergebnisse (246 Tests, davon 30 in
  `tests/test_research.py`).
- `simulated_run_adr0006.md`: Beispielbericht eines **simulierten** Laufs über die fünf
  kontrollierten Fälle. Die Urteile stammen aus einem festen Testplan
  (`simulate.PLAN_CONTROLLED_V1`), nicht von Modellen. Der Bericht zeigt nur, dass das Verfahren
  und der Bericht funktionieren.

ADR-0007 (Statuslogik 2):
- `repro_aac0a80.py` / `.out`: Statusableitung von `aac0a80` in sieben synthetischen
  Szenarien. Belegt: Eine Informationslücke wurde zur Widerlegung (2), ein fehlerhafter Beweis
  einer wahren Aussage widerlegte die Aussage (4), einstimmig „nicht entscheidbar“ wurde
  „strittig“ (1), und ein technischer Ausfall hielt die Runde endlos blind (7).
- `reevaluation_adr0007.md`: die vier bezahlten Läufe, nur lesend unter Logik 2 neu abgeleitet.
- Beobachtung: Dieselbe Form wie F-4: Eine Regel band eine Folge an ein Merkmal (Schwere), das
  diese Bedeutung nicht trägt. Und eine Korrektur (Logik 2 ohne Regel 2b) hätte einen bis dahin
  richtigen Fall (K4-b) verschlechtert; erst die Neuauswertung der echten Läufe hat das gezeigt.
