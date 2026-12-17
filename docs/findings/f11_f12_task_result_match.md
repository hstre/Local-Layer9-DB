# F-11 / F-12 · Aufgabenergebnis passt nicht zur Aufgabe

Befund aus dem Gegenreview von `2a1af16` (ChatGPT, mit synthetischen Daten reproduziert).
Korrigiert in Engine-Generation 7. Das öffentliche Journal `data/` ist nicht verändert.

## Befunde

| | Befund | Ursache |
|---|---|---|
| F-11 | Eine RUN_CHECK-Aufgabe für M-1 wurde durch `record_check` mit M-2 zum selben Claim erledigt; auch nach Rebuild. | `task_submit` prüfte nur den Ziel-Claim (F-7, Gen. 4), nicht die verlangte Methode. |
| F-12 | Eine OPEN_QUESTION-Aufgabe für Q-1 wurde durch `record_attempt` zu Q-2 erledigt; auch nach Rebuild. | Aufgaben ohne Ziel-Claim (OPEN_QUESTION, METHOD_EXAMINATION) wurden gar nicht abgeglichen. |

## Reproduktion auf `2a1af16`

Beide Befunde sind reproduziert. Die Untersuchung aller Aufgabentypen ergab vier weitere Fälle
derselben Art:
- CHECK_REPRODUCTION ließ sich durch die Reproduktion einer *anderen* Prüfung oder durch eine
  Erstprüfung erledigen.
- METHOD_EXAMINATION ließ sich durch die Begutachtung einer anderen Methode erledigen.
- METHOD_DEVELOPMENT ließ sich durch eine Methode der falschen Art erledigen.
- FORMALIZATION ließ sich durch eine Zuordnung ohne formale Aussage erledigen.

Die zugehörigen Tests in `tests/test_task_result_match.py` schlugen vor der Korrektur alle fehl.
Bestanden hat nur der Test, dass ein gescheiterter Versuch weder die Frage beantwortet noch etwas
widerlegt.

## Korrektur (Generation 7)

`tasks.result_mismatch` ist eine einzige Funktion für alle Wege, die ein Aufgabenergebnis
annehmen. `task_submit` ruft sie auf, nachdem der Ziel-Claim geprüft ist und **bevor** die
Ergebnisoperation ausgeführt wird. Bei Ablehnung rollt die Transaktion zurück: kein
Journaleintrag, Aufgabenstatus unverändert („claimed“).

| Aufgabentyp | Ergebnis muss … | Fehlercode |
|---|---|---|
| RUN_CHECK | genau die verlangte Methode verwenden (Handle = Version), keine Reproduktion sein | `wrong_method`, `wrong_check` |
| CHECK_REPRODUCTION | genau die genannte Prüfung reproduzieren, mit deren Methode | `wrong_check`, `wrong_method` |
| STALE_CHECK | die aktuelle Methodenversion verwenden | `wrong_method` |
| INDEPENDENT_DERIVATION | eine Prüfung außerhalb der zu meidenden Methodenkette sein; keine Reproduktion; ein bloßer Link genügt nicht mehr | `wrong_method`, `wrong_check`, `bad_result` |
| METHOD_EXAMINATION | genau die genannte Methode begutachten | `wrong_method` |
| EXTRACTION_CHECK | einen der genannten Belegstellen-Links prüfen | `wrong_link` |
| CHECK_CONFLICT | (`check_witness`) eine der widersprechenden Prüfungen betreffen | `wrong_check` |
| CHECK_CLASSIFICATION | mindestens einen Prüfweg nennen | `missing_routes` |
| FORMALIZATION | eine formale Aussage enthalten | `missing_formalization` |
| METHOD_DEVELOPMENT | eine Methode der zur Route passenden Art mit `TESTS` an den Claim binden | `wrong_link`, `wrong_method` |
| EVIDENCE_LOCATION | einen `HAS_EVIDENCE`-Link des Claims anlegen | `wrong_link` |
| OPEN_QUESTION | genau die Frage betreffen (Versuch zu ihr oder Link an sie); neue Knoten ohne Bezug genügen nicht mehr | `wrong_target`, `bad_result` |

Unverändert gelten die schon geprüften Regeln: Ziel-Claim (F-7), Runde, Eingabe-Hash und
Ausschlüsse.
Die übrigen Typen, darunter BLIND_REVIEW, ANTI_DELPHI, REASSESSMENT und LITERATURE_SEARCH,
nennen außer Claim oder Runde nichts, was abzugleichen wäre.
Fehlt in der Eingabe einer *vorgeschlagenen* Aufgabe ein Schlüssel, wird er nicht geprüft.

**Gescheiterter Versuch:**
- Er schließt die logistische Einheit, beantwortet die Frage aber nicht. Es entsteht kein
  `ANSWERS`-Link.
- Die Frage erscheint sofort mit neuem Schlüssel wieder im Vorrat, mit dem Versuch als Vorarbeit.
- Auf eine Hypothese angewandt bleibt er ein toter Weg und ist nie eine Widerlegung (ADR-0009
  Regel 3, getestet).

## Rückwärtskompatibilität

- Alle neuen Regeln gelten nur für Records mit `gen ≥ 7`. Ein Test schreibt eine falsche
  Erledigung mit Generation 6, baut neu auf und findet sie unverändert.
- `tests/test_replay_history.py` ist grün.
- `data/` enthält keine Aufgabenoperationen; es ist nicht betroffen.

## Tests

`tests/test_task_result_match.py` enthält 11 Tests, positiv und negativ, jeweils mit Rebuild.
Die Gesamtsuite: 374 grün, `ruff` sauber.

## Offener Nebenbefund (nicht geändert)

Routen ohne Methode (`expert_review`, `anti_delphi`, `source_check`) erzeugen keine Aufgabe.
- Betroffen: C-10 (nur Urteil), die ergänzende Begutachtung von C-14, C-21, C-51 und C-52 sowie
  die Quellenprüfung von C-13, C-47 und C-52.
- Der Planer nennt diese Routen. Im Arbeitsvorrat fehlt aber eine Aufgabe dafür.
- Vorschlag für später: eine Aufgabe REVIEW_ROUTE beziehungsweise SOURCE_CHECK. Das bräuchte eine
  eigene Entscheidung, weil damit die Jury in den Vorrat käme.
