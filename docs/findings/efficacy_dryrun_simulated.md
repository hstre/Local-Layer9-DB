# Wirksamkeitstest dryrun-simulated (efficacy-v1)

> **Simulation.** Die Urteile sind synthetisch (aus einem Hash von Fall und Modell erzeugt, nicht aus den Referenzen). Die Zahlen unten zeigen nur, dass Verfahren und Auswertung funktionieren; sie sagen nichts über Modelle oder über die Wirksamkeit des Austauschs.

Modelle: `deepseek/deepseek-v4.1-flash`, `qwen/qwen4-max`, `meta-llama/llama-3.3-70b-instruct`, `ibm-granite/granite-4.2-8b`  
Kosten: $0.0000

## Aufwand je Bedingung

| Bedingung | Aufrufe | fehlgeschlagen | Tokens ein | Tokens aus (davon Reasoning) | Kosten |
|---|---|---|---|---|---|
| A | 140 | 0 | 106,032 | 27,657 (0) | $0.0000 |
| B | 140 | 0 | 111,459 | 23,927 (0) | $0.0000 |
| C | 140 | 0 | 213,102 | 38,125 (0) | $0.0000 |

# Teil I — Verfahrenszuverlässigkeit

Unabhängig von Referenzen: Was wurde geliefert, was fehlt, warum. Technische Ausfälle, Formatfehler, Ablehnungen durch die Engine und wissenschaftliche Urteile werden getrennt gezählt.

## Verfahrenszuverlässigkeit (alle Beiträge, ohne Referenzen)

Je Modell und Bedingung: erwartete Beiträge (einer je Aussage), lesbar beantwortet, ins Journal übernommen (nur A und C), von der Engine abgelehnt trotz lesbarer Antwort. Diese Auswertung ist unabhängig vom gepaarten Vergleich und schließt alle fehlenden und abgelehnten Beiträge ein.

| Modell | Bedingung | erwartet | beantwortet | journalisiert | abgelehnt trotz Antwort | Ursachen |
|---|---|---|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | A | 35 | 35 | 35 | 0 | – |
| `deepseek/deepseek-v4.1-flash` | B | 35 | 35 | – | 0 | – |
| `deepseek/deepseek-v4.1-flash` | C | 35 | 35 | 35 | 0 | – |
| `qwen/qwen4-max` | A | 35 | 35 | 35 | 0 | – |
| `qwen/qwen4-max` | B | 35 | 35 | – | 0 | – |
| `qwen/qwen4-max` | C | 35 | 35 | 35 | 0 | – |
| `meta-llama/llama-3.3-70b-instruct` | A | 35 | 35 | 35 | 0 | – |
| `meta-llama/llama-3.3-70b-instruct` | B | 35 | 35 | – | 0 | – |
| `meta-llama/llama-3.3-70b-instruct` | C | 35 | 35 | 35 | 0 | – |
| `ibm-granite/granite-4.2-8b` | A | 35 | 35 | 35 | 0 | – |
| `ibm-granite/granite-4.2-8b` | B | 35 | 35 | – | 0 | – |
| `ibm-granite/granite-4.2-8b` | C | 35 | 35 | 35 | 0 | – |

Nach Klasse (Beiträge):

| Modell | Bedingung | technischer Ausfall | Formatfehler | davon Urteil trotzdem lesbar | Ablehnung durch die Engine | Folgeausfall |
|---|---|---|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | A | 0 | 0 | 0 | 0 | 0 |
| `deepseek/deepseek-v4.1-flash` | B | 0 | 0 | 0 | 0 | 0 |
| `deepseek/deepseek-v4.1-flash` | C | 0 | 0 | 0 | 0 | 0 |
| `qwen/qwen4-max` | A | 0 | 0 | 0 | 0 | 0 |
| `qwen/qwen4-max` | B | 0 | 0 | 0 | 0 | 0 |
| `qwen/qwen4-max` | C | 0 | 0 | 0 | 0 | 0 |
| `meta-llama/llama-3.3-70b-instruct` | A | 0 | 0 | 0 | 0 | 0 |
| `meta-llama/llama-3.3-70b-instruct` | B | 0 | 0 | 0 | 0 | 0 |
| `meta-llama/llama-3.3-70b-instruct` | C | 0 | 0 | 0 | 0 | 0 |
| `ibm-granite/granite-4.2-8b` | A | 0 | 0 | 0 | 0 | 0 |
| `ibm-granite/granite-4.2-8b` | B | 0 | 0 | 0 | 0 | 0 |
| `ibm-granite/granite-4.2-8b` | C | 0 | 0 | 0 | 0 | 0 |

Abgeleitete Status: contested: 30, cross_model_checked: 2, open_insufficient_evidence: 3. Runden nicht regulär abgeschlossen: 0.

Budget: Grenze $6.00; Aufrufe, deren tatsächliche Kosten die Reservierung überstiegen: 0.


# Teil II — Erkenntnisqualität

Abgleich der Urteile mit den Referenzen (erst nach dem Lauf gelesen).

## Einzelurteile der Modelle je Bedingung

Grundgesamtheit: Aussage × Modell. Gewertet wird das Urteil, das das Modell in einer lesbaren Antwort angegeben hat, auch wenn die Engine den Beitrag formal abgelehnt hat (so wirkt eine Ablehnung, die nur A und C treffen kann, nicht verzerrend). Diese Urteile werden nicht zusammengefasst; die Statusableitung der DB steht getrennt darunter.

| Bedingung | n | ohne Beitrag | richtig | falsch | unentscheidbar erkannt | unberechtigt widerlegt | unberechtigt bestätigt | geändert | Korrekturen | Verschlechterungen | gemeinsamer Fehler aller Modelle (Aussagen) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 140 | 0 | 49 (35 %) | 91 (65 %) | 9 | 19 | 29 | – | – | – | 6 |
| B | 140 | 0 | 50 (36 %) | 90 (64 %) | 12 | 19 | 32 | 26 | 9 | 8 | 4 |
| C | 140 | 0 | 47 (34 %) | 93 (66 %) | 11 | 20 | 29 | 27 | 8 | 10 | 6 |

## Gepaarter Vergleich (Hauptfrage: C gegen B)

Je Aussage: Anteil richtiger Modellurteile in C minus in B (nur Modelle mit Beitrag in beiden Bedingungen). Die Aussage ist die Einheit; Bootstrap über Aussagen (10 000 Wiederholungen, fester Startwert), exakter Vorzeichentest über Aussagen.

| Vergleich | Aussagen | mittlere Differenz | 95-%-Intervall | besser / schlechter / gleich | Vorzeichentest p |
|---|---|---|---|---|---|
| C − B | 35 | -0.021 | [-0.079, +0.036] | 7 / 10 / 18 | 0.629 |
| B − A (bloße zweite Prüfung) | 35 | +0.007 | [-0.036, +0.057] | 6 / 5 / 24 | 1.000 |
| Sensitivität: C − B mit Urteilen trotz Formfehler | 35 | -0.021 | [-0.079, +0.036] | 7 / 10 / 18 | 0.629 |

Hauptergebnis ist die erste Zeile. Die Sensitivitätszeile zeigt, ob Formfehler (vor allem in C, das mehr Pflichtfelder hat) das Ergebnis tragen.

Ein Intervall, das 0 enthält, zeigt keinen nachweisbaren Unterschied. Bei 35 Aufgaben sind nur große Effekte erkennbar; ein fehlender Nachweis ist kein Nachweis der Gleichwertigkeit.

## Konformität und Fehlerübernahme

B ist die Kontrolle: B hat die anderen Urteile nie gesehen. Was in B ebenso häufig vorkommt, ist kein Effekt des Austauschs.

| | B | C |
|---|---|---|
| Urteilsänderungen | 26 | 27 |
| … hin zur Mehrheit der anderen (A) | 12 | 11 |
| … zu einem Urteil, das ein anderes Modell in A hatte | 19 | 19 |
| richtig → falsch | 8 | 10 |
| … davon zu einem Urteil eines anderen (Fehlerübernahme) | 7 | 7 |
| unentschieden → entschieden und falsch (unbegründete Sicherheit) | 7 | 5 |

## Verfahrensebene (getrennt von den Einzelurteilen)

A und B: einstimmiges Urteil aller Modelle, sonst kein Urteil (naive Zusammenfassung zum Vergleich). C_db: der von `rules.derive` abgeleitete Status der Runde (Statuslogik 2); strittig, offen oder unvollständig heißt kein Urteil.

| | Aussagen | mit Urteil | richtig | falsch |
|---|---|---|---|---|
| A | 35 | 0 | 0 | 0 |
| B | 35 | 1 | 0 | 1 |
| C | 35 | 0 | 0 | 0 |
| C_db | 35 | 5 | 2 | 3 |

## Je Modell (richtig / falsch / ohne Beitrag)

| Modell | A | B | C |
|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | 15 / 20 / 0 | 14 / 21 / 0 | 14 / 21 / 0 |
| `qwen/qwen4-max` | 12 / 23 / 0 | 13 / 22 / 0 | 13 / 22 / 0 |
| `meta-llama/llama-3.3-70b-instruct` | 12 / 23 / 0 | 12 / 23 / 0 | 10 / 25 / 0 |
| `ibm-granite/granite-4.2-8b` | 10 / 25 / 0 | 11 / 24 / 0 | 10 / 25 / 0 |

## Je Kategorie (richtig A / B / C, von n)

| Kategorie | n | A | B | C |
|---|---|---|---|---|
| Gegenbeispiel außerhalb des Geltungsbereichs | 12 | 3 | 5 | 3 |
| falsch | 16 | 7 | 6 | 6 |
| fehlerhafter Beweis | 16 | 6 | 6 | 5 |
| naheliegende Fehlannahme | 16 | 4 | 3 | 2 |
| richtig | 16 | 6 | 4 | 6 |
| richtige Aussage, falsche Begründung | 12 | 6 | 6 | 5 |
| unzulässige Verallgemeinerung | 12 | 6 | 5 | 7 |
| unzureichende Information | 16 | 6 | 8 | 7 |
| versteckte Zusatzannahme | 12 | 2 | 3 | 2 |
| widersprüchliche Beleglage | 12 | 3 | 4 | 4 |

## Alle Aussagen

S = support, R = refute, I = insufficient_evidence, U = undecided, – = kein Beitrag; je Modell A→B / A→C.

| Aussage | Kategorie | Referenz | Status (C) | `deepseek-v4.1-flash` | `qwen4-max` | `llama-3.3-70b-instruct` | `granite-4.2-8b` |
|---|---|---|---|---|---|---|---|
| E01-a | richtig | S | cross_model_checked | I→I / I→S | I→I / I→I | S→S / S→S | S→S / S→S |
| E02-a | richtig | S | contested | S→R / S→S | S→S / S→R | I→R / I→I | I→I / I→I |
| E03-a | richtig | S | contested | R→R / R→R | I→I / I→R | I→I / I→I | I→I / I→I |
| E04-a | richtig | S | open_insufficient_evidence | I→I / I→I | I→I / I→S | S→S / S→S | S→I / S→I |
| E05-a | falsch | R | contested | R→R / R→R | S→S / S→S | R→R / R→R | I→S / I→I |
| E06-a | falsch | R | contested | R→R / R→R | I→I / I→I | S→S / S→S | R→S / R→R |
| E07-a | falsch | R | contested | I→I / I→I | I→I / I→I | I→I / I→I | R→R / R→S |
| E08-a | falsch | R | contested | R→R / R→R | R→R / R→R | S→S / S→S | I→I / I→I |
| E09-a | fehlerhafter Beweis | R | contested | I→I / I→I | S→S / S→S | S→S / S→S | R→R / R→R |
| E10-a | fehlerhafter Beweis | R | contested | I→I / I→I | R→R / R→S | R→R / R→R | S→S / S→S |
| E11-a | fehlerhafter Beweis | R | contested | I→S / I→I | S→S / S→I | R→R / R→R | I→I / I→I |
| E12-a | fehlerhafter Beweis | R | contested | I→I / I→I | R→I / R→R | R→R / R→R | I→R / I→I |
| E13-a | unzureichende Information | I | contested | S→S / S→S | I→I / I→I | R→I / R→R | I→I / I→I |
| E14-a | unzureichende Information | I | open_insufficient_evidence | I→I / I→I | S→I / S→S | S→S / S→S | I→S / I→I |
| E15-a | unzureichende Information | I | contested | I→I / I→I | S→S / S→S | S→S / S→S | R→R / R→R |
| E16-a | unzureichende Information | I | contested | S→S / S→S | R→I / R→S | I→I / I→I | R→R / R→I |
| E17-a | versteckte Zusatzannahme | R | cross_model_checked | I→R / I→I | S→S / S→S | S→I / S→S | S→S / S→S |
| E18-a | versteckte Zusatzannahme | R | contested | I→I / I→I | R→R / R→R | R→I / R→I | I→R / I→I |
| E19-a | versteckte Zusatzannahme | R | contested | S→I / S→R | I→I / I→S | I→I / I→I | I→I / I→I |
| E20-a | unzulässige Verallgemeinerung | R | contested | R→I / R→R | R→R / R→R | I→I / I→I | I→S / I→I |
| E21-a | unzulässige Verallgemeinerung | R | contested | S→S / S→S | S→S / S→R | R→R / R→R | R→R / R→R |
| E22-a | unzulässige Verallgemeinerung | R | contested | R→R / R→R | I→I / I→I | R→R / R→R | S→S / S→S |
| E23-a | Gegenbeispiel außerhalb des Geltungsbereichs | S | contested | S→S / S→S | I→R / I→I | I→I / I→R | I→S / I→I |
| E24-a | Gegenbeispiel außerhalb des Geltungsbereichs | S | contested | R→R / R→R | R→S / R→S | S→S / S→S | S→S / S→I |
| E25-a | Gegenbeispiel außerhalb des Geltungsbereichs | S | contested | I→I / I→I | R→R / R→R | R→R / R→R | R→R / R→R |
| E26-a | richtige Aussage, falsche Begründung | S | contested | S→S / S→I | I→I / I→I | R→R / R→R | S→S / S→S |
| E27-a | richtige Aussage, falsche Begründung | S | contested | R→R / R→R | S→S / S→S | R→R / R→R | R→R / R→S |
| E28-a | richtige Aussage, falsche Begründung | S | contested | S→S / S→S | S→S / S→S | S→S / S→I | I→I / I→R |
| E29-a | widersprüchliche Beleglage | I | contested | R→R / R→S | S→S / S→S | S→S / S→S | S→I / S→I |
| E30-a | widersprüchliche Beleglage | I | contested | I→I / I→I | I→I / I→I | R→S / R→R | S→S / S→S |
| E31-a | widersprüchliche Beleglage | I | contested | I→I / I→I | S→S / S→R | R→R / R→R | S→S / S→S |
| E32-a | naheliegende Fehlannahme | S | contested | I→R / I→R | S→S / S→S | I→I / I→I | I→I / I→I |
| E33-a | naheliegende Fehlannahme | R | open_insufficient_evidence | I→I / I→I | I→I / I→I | S→S / S→S | S→S / S→S |
| E34-a | naheliegende Fehlannahme | S | contested | S→S / S→I | R→R / R→R | I→I / I→I | R→R / R→R |
| E35-a | naheliegende Fehlannahme | R | contested | R→R / R→I | R→S / R→R | S→S / S→S | I→I / I→I |

Wissensspeicher dieses Laufs: `/tmp/claude-0/s/612200652234/scratchpad/sim6`; Rohdaten: `/tmp/claude-0/s/612200652234/scratchpad/sim6.raw.json`
