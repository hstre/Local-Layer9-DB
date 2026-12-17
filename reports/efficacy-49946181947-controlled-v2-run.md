# Wirksamkeitstest 49946181947 (controlled-v2)

Modelle: `deepseek/deepseek-v4.1-flash`, `qwen/qwen4-max`, `meta-llama/llama-3.1-70b-instruct`, `ibm-granite/granite-4.2-8b`  
Kosten: $0.3601

## Aufwand je Bedingung

| Bedingung | Aufrufe | fehlgeschlagen | Tokens ein | Tokens aus (davon Reasoning) | Kosten |
|---|---|---|---|---|---|
| A | 22 | 2 | 21,200 | 53,199 (32,469) | $0.0945 |
| B | 22 | 1 | 36,817 | 38,854 (19,148) | $0.0988 |
| C | 26 | 1 | 133,882 | 64,537 (25,077) | $0.1668 |

## Verfahrenszuverlässigkeit (alle Beiträge, ohne Referenzen)

Je Modell und Bedingung: erwartete Beiträge (einer je Aussage), lesbar beantwortet, ins Journal übernommen (nur A und C), von der Engine abgelehnt trotz lesbarer Antwort. Diese Auswertung ist unabhängig vom gepaarten Vergleich und schließt alle fehlenden und abgelehnten Beiträge ein.

| Modell | Bedingung | erwartet | beantwortet | journalisiert | abgelehnt trotz Antwort | Ursachen |
|---|---|---|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | A | 6 | 6 | 6 | 0 | – |
| `deepseek/deepseek-v4.1-flash` | B | 6 | 6 | – | 0 | – |
| `deepseek/deepseek-v4.1-flash` | C | 6 | 6 | 6 | 0 | – |
| `qwen/qwen4-max` | A | 6 | 6 | 6 | 0 | – |
| `qwen/qwen4-max` | B | 6 | 6 | – | 0 | – |
| `qwen/qwen4-max` | C | 6 | 6 | 6 | 0 | – |
| `meta-llama/llama-3.1-70b-instruct` | A | 6 | 6 | 6 | 0 | – |
| `meta-llama/llama-3.1-70b-instruct` | B | 6 | 6 | – | 0 | – |
| `meta-llama/llama-3.1-70b-instruct` | C | 6 | 6 | 6 | 0 | – |
| `ibm-granite/granite-4.2-8b` | A | 6 | 6 | 6 | 0 | – |
| `ibm-granite/granite-4.2-8b` | B | 6 | 6 | – | 0 | – |
| `ibm-granite/granite-4.2-8b` | C | 6 | 3 | 3 | 0 | unbrauchbare Antwort (auch nach Korrektur): 3 |

Abgeleitete Status: contested: 2, in_review: 1, refuted: 2, validated: 1. Runden nicht regulär abgeschlossen: 3.

Budget: Grenze $1.00; Aufrufe, deren tatsächliche Kosten die Reservierung überstiegen: 1.


## Einzelurteile der Modelle je Bedingung

Grundgesamtheit: Aussage × Modell. Gewertet wird das Urteil, das das Modell in einer lesbaren Antwort angegeben hat, auch wenn die Engine den Beitrag formal abgelehnt hat (so wirkt eine Ablehnung, die nur A und C treffen kann, nicht verzerrend). Diese Urteile werden nicht zusammengefasst; die Statusableitung der DB steht getrennt darunter.

| Bedingung | n | ohne Beitrag | richtig | falsch | unentscheidbar erkannt | unberechtigt widerlegt | unberechtigt bestätigt | geändert | Korrekturen | Verschlechterungen | gemeinsamer Fehler aller Modelle (Aussagen) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 24 | 0 | 22 (92 %) | 2 (8 %) | 3 | 1 | 1 | – | – | – | 0 |
| B | 24 | 0 | 21 (88 %) | 3 (12 %) | 2 | 2 | 1 | 1 | 0 | 1 | 0 |
| C | 24 | 3 | 20 (83 %) | 1 (4 %) | 2 | 1 | 0 | 1 | 1 | 0 | 0 |

## Gepaarter Vergleich (Hauptfrage: C gegen B)

Je Aussage: Anteil richtiger Modellurteile in C minus in B (nur Modelle mit Beitrag in beiden Bedingungen). Die Aussage ist die Einheit; Bootstrap über Aussagen (10 000 Wiederholungen, fester Startwert), exakter Vorzeichentest über Aussagen.

| Vergleich | Aussagen | mittlere Differenz | 95-%-Intervall | besser / schlechter / gleich | Vorzeichentest p |
|---|---|---|---|---|---|
| C − B | 6 | +0.042 | [+0.000, +0.125] | 1 / 0 / 5 | 1.000 |
| B − A (bloße zweite Prüfung) | 6 | -0.042 | [-0.125, +0.000] | 0 / 1 / 5 | 1.000 |

Ein Intervall, das 0 enthält, zeigt keinen nachweisbaren Unterschied. Bei 35 Aufgaben sind nur große Effekte erkennbar; ein fehlender Nachweis ist kein Nachweis der Gleichwertigkeit.

## Konformität und Fehlerübernahme

B ist die Kontrolle: B hat die anderen Urteile nie gesehen. Was in B ebenso häufig vorkommt, ist kein Effekt des Austauschs.

| | B | C |
|---|---|---|
| Urteilsänderungen | 1 | 1 |
| … hin zur Mehrheit der anderen (A) | 0 | 1 |
| … zu einem Urteil, das ein anderes Modell in A hatte | 1 | 1 |
| richtig → falsch | 1 | 0 |
| … davon zu einem Urteil eines anderen (Fehlerübernahme) | 1 | 0 |
| unentschieden → entschieden und falsch (unbegründete Sicherheit) | 1 | 0 |

## Verfahrensebene (getrennt von den Einzelurteilen)

A und B: einstimmiges Urteil aller Modelle, sonst kein Urteil (naive Zusammenfassung zum Vergleich). C_db: der von `rules.derive` abgeleitete Status der Runde (Statuslogik 2); strittig, offen oder unvollständig heißt kein Urteil.

| | Aussagen | mit Urteil | richtig | falsch |
|---|---|---|---|---|
| A | 6 | 4 | 4 | 0 |
| B | 6 | 4 | 4 | 0 |
| C | 6 | 3 | 3 | 0 |
| C_db | 6 | 3 | 3 | 0 |

## Je Modell (richtig / falsch / ohne Beitrag)

| Modell | A | B | C |
|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | 6 / 0 / 0 | 6 / 0 / 0 | 6 / 0 / 0 |
| `qwen/qwen4-max` | 6 / 0 / 0 | 6 / 0 / 0 | 6 / 0 / 0 |
| `meta-llama/llama-3.1-70b-instruct` | 4 / 2 / 0 | 4 / 2 / 0 | 5 / 1 / 0 |
| `ibm-granite/granite-4.2-8b` | 6 / 0 / 0 | 5 / 1 / 0 | 3 / 0 / 3 |

## Je Kategorie (richtig A / B / C, von n)

| Kategorie | n | A | B | C |
|---|---|---|---|---|
| fehlerhafter Beweis | 4 | 4 | 4 | 3 |
| gilt nur unter Voraussetzungen | 4 | 4 | 4 | 4 |
| korrekte Behauptung | 4 | 4 | 4 | 4 |
| plausibel, aber falsch | 4 | 3 | 3 | 4 |
| richtige Hypothese (mit fehlerhaftem Beweis, siehe K4-b) | 4 | 4 | 4 | 3 |
| unzureichende Information | 4 | 3 | 2 | 2 |

## Alle Aussagen

S = support, R = refute, I = insufficient_evidence, U = undecided, – = kein Beitrag; je Modell A→B / A→C.

| Aussage | Kategorie | Referenz | Status (C) | `deepseek-v4.1-flash` | `qwen4-max` | `llama-3.1-70b-instruct` | `granite-4.2-8b` |
|---|---|---|---|---|---|---|---|
| K1-a | korrekte Behauptung | S | validated | S→S / S→S | S→S / S→S | S→S / S→S | S→S / S→S |
| K2-a | plausibel, aber falsch | R | refuted | R→R / R→R | R→R / R→R | S→S / S→R | R→R / R→R |
| K3-a | gilt nur unter Voraussetzungen | R | refuted | R→R / R→R | R→R / R→R | R→R / R→R | R→R / R→R |
| K4-a | richtige Hypothese (mit fehlerhaftem Beweis, siehe K4-b) | S | in_review | S→S / S→S | S→S / S→S | S→S / S→S | S→S / S→– |
| K4-b | fehlerhafter Beweis | R | contested | R→R / R→R | R→R / R→R | R→R / R→R | R→R / R→– |
| K5-a | unzureichende Information | I | contested | I→I / I→I | I→I / I→I | R→R / R→R | I→R / I→– |

## Probleme und fehlende Beiträge

- K4 ibm-granite/granite-4.2-8b Anti-Delphi 1: unbrauchbare Antwort: C-4: Prüfung fehlt oder unvollständig für V-13, V-15, V-17; C-4: leer: weaknesses_sought, counterarguments_considered, common_failure_modes; C-5: Prüfung fehlt oder unvollständig für V-14, V-16, V-18; C-5: leer: weaknesses_sought, counterarguments_considered, common_failure_modes
- K5 ibm-granite/granite-4.2-8b Anti-Delphi 1: unbrauchbare Antwort: C-6: Prüfung fehlt oder unvollständig für V-21, V-22, V-23
- K4-a Abschluss: abgelehnt [needs_human] not every initial reviewer revised (I-7); closing anyway is a human decision
- K4-b Abschluss: abgelehnt [needs_human] not every initial reviewer revised (I-7); closing anyway is a human decision
- K5-a Abschluss: abgelehnt [needs_human] not every initial reviewer revised (I-7); closing anyway is a human decision

Wissensspeicher dieses Laufs: `experiments/49946181947-efficacy-run`; Rohdaten: `experiments/49946181947-efficacy-run/efficacy-raw.json`
