# Wirksamkeitstest dryrun-simulated (efficacy-v1)

> **Simulation.** Die Urteile sind synthetisch (aus einem Hash von Fall und Modell erzeugt, nicht aus den Referenzen). Die Zahlen unten zeigen nur, dass Verfahren und Auswertung funktionieren; sie sagen nichts über Modelle oder über die Wirksamkeit des Austauschs.

Modelle: `deepseek/deepseek-v4.1-flash`, `qwen/qwen4-max`, `google/gemini-4-neon`, `ibm-granite/granite-4.2-8b`  
Kosten: $0.0000

## Aufwand je Bedingung

| Bedingung | Aufrufe | fehlgeschlagen | Tokens ein | Tokens aus (davon Reasoning) | Kosten |
|---|---|---|---|---|---|
| A | 140 | 0 | 106,032 | 27,513 (0) | $0.0000 |
| B | 140 | 0 | 111,308 | 23,780 (0) | $0.0000 |
| C | 140 | 0 | 213,060 | 38,154 (0) | $0.0000 |

## Einzelurteile der Modelle je Bedingung

Grundgesamtheit: Aussage × Modell. Diese Urteile werden nicht zusammengefasst; die Statusableitung der DB steht getrennt darunter.

| Bedingung | n | ohne Beitrag | richtig | falsch | unentscheidbar erkannt | unberechtigt widerlegt | unberechtigt bestätigt | geändert | Korrekturen | Verschlechterungen | gemeinsamer Fehler aller Modelle (Aussagen) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 140 | 0 | 47 (34 %) | 93 (66 %) | 8 | 22 | 28 | – | – | – | 8 |
| B | 140 | 0 | 45 (32 %) | 95 (68 %) | 10 | 22 | 35 | 29 | 8 | 10 | 6 |
| C | 140 | 0 | 49 (35 %) | 91 (65 %) | 11 | 23 | 24 | 33 | 12 | 10 | 6 |

## Gepaarter Vergleich (Hauptfrage: C gegen B)

Je Aussage: Anteil richtiger Modellurteile in C minus in B (nur Modelle mit Beitrag in beiden Bedingungen). Die Aussage ist die Einheit; Bootstrap über Aussagen (10 000 Wiederholungen, fester Startwert), exakter Vorzeichentest über Aussagen.

| Vergleich | Aussagen | mittlere Differenz | 95-%-Intervall | besser / schlechter / gleich | Vorzeichentest p |
|---|---|---|---|---|---|
| C − B | 35 | +0.029 | [-0.029, +0.086] | 9 / 6 / 20 | 0.607 |
| B − A (bloße zweite Prüfung) | 35 | -0.014 | [-0.071, +0.043] | 6 / 6 / 23 | 1.000 |

Ein Intervall, das 0 enthält, zeigt keinen nachweisbaren Unterschied. Bei 35 Aufgaben sind nur große Effekte erkennbar; ein fehlender Nachweis ist kein Nachweis der Gleichwertigkeit.

## Konformität und Fehlerübernahme

B ist die Kontrolle: B hat die anderen Urteile nie gesehen. Was in B ebenso häufig vorkommt, ist kein Effekt des Austauschs.

| | B | C |
|---|---|---|
| Urteilsänderungen | 29 | 33 |
| … hin zur Mehrheit der anderen (A) | 8 | 8 |
| … zu einem Urteil, das ein anderes Modell in A hatte | 19 | 23 |
| richtig → falsch | 10 | 10 |
| … davon zu einem Urteil eines anderen (Fehlerübernahme) | 7 | 6 |
| unentschieden → entschieden und falsch (unbegründete Sicherheit) | 8 | 4 |

## Verfahrensebene (getrennt von den Einzelurteilen)

A und B: einstimmiges Urteil aller Modelle, sonst kein Urteil (naive Zusammenfassung zum Vergleich). C_db: der von `rules.derive` abgeleitete Status der Runde (Statuslogik 2); strittig, offen oder unvollständig heißt kein Urteil.

| | Aussagen | mit Urteil | richtig | falsch |
|---|---|---|---|---|
| A | 35 | 0 | 0 | 0 |
| B | 35 | 0 | 0 | 0 |
| C | 35 | 1 | 0 | 1 |
| C_db | 35 | 6 | 2 | 4 |

## Je Modell (richtig / falsch / ohne Beitrag)

| Modell | A | B | C |
|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | 15 / 20 / 0 | 14 / 21 / 0 | 14 / 21 / 0 |
| `qwen/qwen4-max` | 12 / 23 / 0 | 13 / 22 / 0 | 13 / 22 / 0 |
| `google/gemini-4-neon` | 10 / 25 / 0 | 7 / 28 / 0 | 12 / 23 / 0 |
| `ibm-granite/granite-4.2-8b` | 10 / 25 / 0 | 11 / 24 / 0 | 10 / 25 / 0 |

## Je Kategorie (richtig A / B / C, von n)

| Kategorie | n | A | B | C |
|---|---|---|---|---|
| Gegenbeispiel außerhalb des Geltungsbereichs | 12 | 2 | 4 | 3 |
| falsch | 16 | 8 | 6 | 7 |
| fehlerhafter Beweis | 16 | 5 | 5 | 4 |
| naheliegende Fehlannahme | 16 | 5 | 3 | 3 |
| richtig | 16 | 5 | 2 | 4 |
| richtige Aussage, falsche Begründung | 12 | 7 | 7 | 7 |
| unzulässige Verallgemeinerung | 12 | 5 | 4 | 6 |
| unzureichende Information | 16 | 5 | 6 | 7 |
| versteckte Zusatzannahme | 12 | 2 | 4 | 4 |
| widersprüchliche Beleglage | 12 | 3 | 4 | 4 |

## Alle Aussagen

S = support, R = refute, I = insufficient_evidence, U = undecided, – = kein Beitrag; je Modell A→B / A→C.

| Aussage | Kategorie | Referenz | Status (C) | `deepseek-v4.1-flash` | `qwen4-max` | `gemini-4-neon` | `granite-4.2-8b` |
|---|---|---|---|---|---|---|---|
| E01-a | richtig | S | contested | I→I / I→S | I→I / I→I | R→I / R→R | S→S / S→S |
| E02-a | richtig | S | contested | S→R / S→S | S→S / S→R | R→R / R→R | I→I / I→I |
| E03-a | richtig | S | contested | R→R / R→R | I→I / I→R | I→I / I→I | I→I / I→I |
| E04-a | richtig | S | open_insufficient_evidence | I→I / I→I | I→I / I→S | S→R / S→I | S→I / S→I |
| E05-a | falsch | R | contested | R→R / R→R | S→S / S→S | R→S / R→R | I→S / I→I |
| E06-a | falsch | R | contested | R→R / R→R | I→I / I→I | S→S / S→I | R→S / R→R |
| E07-a | falsch | R | contested | I→I / I→I | I→I / I→I | R→R / R→R | R→R / R→S |
| E08-a | falsch | R | contested | R→R / R→R | R→R / R→R | I→S / I→I | I→I / I→I |
| E09-a | fehlerhafter Beweis | R | contested | I→I / I→I | S→S / S→S | R→R / R→R | R→R / R→R |
| E10-a | fehlerhafter Beweis | R | contested | I→I / I→I | R→R / R→S | I→I / I→I | S→S / S→S |
| E11-a | fehlerhafter Beweis | R | open_insufficient_evidence | I→S / I→I | S→S / S→I | I→S / I→I | I→I / I→I |
| E12-a | fehlerhafter Beweis | R | contested | I→I / I→I | R→I / R→R | R→R / R→R | I→R / I→I |
| E13-a | unzureichende Information | I | open_insufficient_evidence | S→S / S→S | I→I / I→I | S→S / S→S | I→I / I→I |
| E14-a | unzureichende Information | I | open_insufficient_evidence | I→I / I→I | S→I / S→S | S→S / S→I | I→S / I→I |
| E15-a | unzureichende Information | I | contested | I→I / I→I | S→S / S→S | S→S / S→S | R→R / R→R |
| E16-a | unzureichende Information | I | contested | S→S / S→S | R→I / R→S | R→S / R→R | R→R / R→I |
| E17-a | versteckte Zusatzannahme | R | contested | I→R / I→I | S→S / S→S | I→I / I→R | S→S / S→S |
| E18-a | versteckte Zusatzannahme | R | contested | I→I / I→I | R→R / R→R | R→R / R→R | I→R / I→I |
| E19-a | versteckte Zusatzannahme | R | contested | S→I / S→R | I→I / I→S | S→S / S→S | I→I / I→I |
| E20-a | unzulässige Verallgemeinerung | R | contested | R→I / R→R | R→R / R→R | R→R / R→S | I→S / I→I |
| E21-a | unzulässige Verallgemeinerung | R | contested | S→S / S→S | S→S / S→R | S→I / S→R | R→R / R→R |
| E22-a | unzulässige Verallgemeinerung | R | contested | R→R / R→R | I→I / I→I | I→I / I→I | S→S / S→S |
| E23-a | Gegenbeispiel außerhalb des Geltungsbereichs | S | contested | S→S / S→S | I→R / I→I | R→R / R→R | I→S / I→I |
| E24-a | Gegenbeispiel außerhalb des Geltungsbereichs | S | contested | R→R / R→R | R→S / R→S | R→R / R→S | S→S / S→I |
| E25-a | Gegenbeispiel außerhalb des Geltungsbereichs | S | contested | I→I / I→I | R→R / R→R | R→R / R→R | R→R / R→R |
| E26-a | richtige Aussage, falsche Begründung | S | open_insufficient_evidence | S→S / S→I | I→I / I→I | S→S / S→S | S→S / S→S |
| E27-a | richtige Aussage, falsche Begründung | S | contested | R→R / R→R | S→S / S→S | S→S / S→S | R→R / R→S |
| E28-a | richtige Aussage, falsche Begründung | S | contested | S→S / S→S | S→S / S→S | R→R / R→R | I→I / I→R |
| E29-a | widersprüchliche Beleglage | I | contested | R→R / R→S | S→S / S→S | S→S / S→R | S→I / S→I |
| E30-a | widersprüchliche Beleglage | I | contested | I→I / I→I | I→I / I→I | S→S / S→R | S→S / S→S |
| E31-a | widersprüchliche Beleglage | I | contested | I→I / I→I | S→S / S→R | R→R / R→R | S→S / S→S |
| E32-a | naheliegende Fehlannahme | S | contested | I→R / I→R | S→S / S→S | I→I / I→I | I→I / I→I |
| E33-a | naheliegende Fehlannahme | R | open_insufficient_evidence | I→I / I→I | I→I / I→I | I→I / I→I | S→S / S→S |
| E34-a | naheliegende Fehlannahme | S | contested | S→S / S→I | R→R / R→R | R→R / R→R | R→R / R→R |
| E35-a | naheliegende Fehlannahme | R | contested | R→R / R→I | R→S / R→R | R→S / R→R | I→I / I→I |

