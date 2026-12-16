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
