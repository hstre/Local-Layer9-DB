# Diagnose K4 und Läufe 3 und 4 (controlled-v2)

Berichte: `reports/research-49910384326-probe.md`, `…49910725976-probe.md`,
`…49911046517-probe.md`, `…49911254809-run.md`, `…49912078718-run.md`.

## Diagnose K4 (R-4 aufgeklärt, Ursache beim Anbieter)

Probe mit sechs Varianten des K4-Prompts:

| Variante | claude-haiku-5.5 | gemini-3.5-flash-lite |
|---|---|---|
| unverändert | content_filter | ok |
| Unterlagen als Zitat | content_filter | ok |
| ohne JSON-Modus | content_filter | ok |
| Beweis in nummerierten Schritten | content_filter | ok |
| Beweis in indirekter Rede | content_filter | ok |
| ohne Unterlagen | ok | ok |

gpt-6-luna und deepseek beantworteten den unveränderten Prompt. Jede Fassung des
fehlerhaften Beweises löst bei claude-haiku über OpenRouter den Inhaltsfilter aus, teils mitten in
der Antwort. Warum, ist unbekannt. Folge: In `research/config.json` ersetzt
`google/gemini-3.5-flash-lite` claude-haiku als Gutachter. Damit ist zurzeit keine
Anthropic-Familie beteiligt. Die Schätzung steigt: erwartet $0.09, schlimmstenfalls $0.69.

## Lauf 3 (49911254809): $0.0542, keine technischen Ausfälle

K1–K4 wie Referenz (K4-a validiert, K4-b widerlegt). K5: alle Endurteile „nicht entscheidbar“,
Status „strittig“. Grund: Der Harness hatte jedes genannte Gegenbeispiel als *kritischen*
Einwand angelegt, auch bei Gutachten, die selbst nicht „gilt nicht“ urteilten. Außerdem konnten
Modelle eigene Einwände nicht zurückziehen. Die Schwere hat also der Harness gesetzt, nicht das
Modell.
Korrektur: Gegenbeispiele binden nur bei eigenem Urteil `refute`, sonst bleiben sie als
`illustrations` im Gutachten. In der Anti-Delphi-Phase kann jedes Modell eigene offene Einwände
mit Grund zurückziehen (`withdraw`).

## Lauf 4 (49912078718): $0.0652

K1, K2, K4-a, K4-b wie Referenz. deepseek nutzte alle fünf Rückzüge, die Korrektur wirkt.
Offen:
- **K3:** deepseek blieb auch mit verdoppeltem Limit im Denken stecken (12.000 Denk-Tokens, keine
  Antwort); `reasoning.effort = low` wirkt bei deepseek offenbar nicht. Runde R-3 bleibt blind.
  Häufigkeit über die Läufe: 11, 0, 0, 1 Ausfälle. Ein zufälliges Risiko, das bleibt.
- **K5:** alle Endurteile „nicht entscheidbar“; Status „strittig“, weil ein Lücken-Einwand
  (`evidence_gap`) von gemini, von ihm als *critical* eingestuft, nicht von allen bestätigt wurde
  und damit offen blieb.

## Offene Regelfrage (Engine, ADR-0001, nicht geändert)

Läufe 2 und 4 zeigen dieselbe Spannung: Der Einwandstatus kann den Status gegen einstimmige
Endurteile bestimmen. In Lauf 2 machte ein bestätigter kritischer Einwand die Aussage zu
„widerlegt“, in Lauf 4 ein offener Lücken-Einwand zu „strittig“. Vorschlag zur Prüfung, nicht
umgesetzt:
- Ein `evidence_gap`-Einwand stützt „nicht entscheidbar“, statt „strittig“ auszulösen.
- Widersprechen sich Einwandstatus und einstimmige Endurteile, meldet die Ableitung das als
  eigenen Grund.

## Vorbehalt

Prompt, Fall K5 und Modellwahl wurden nach Sicht auf die Ergebnisse dieser fünf Fälle geändert.
Die Läufe zeigen, dass das Verfahren technisch durchläuft. Über die Treffsicherheit an
ungesehenen Fragen sagen sie nichts.

Kosten aller bezahlten Aufrufe bisher: $0.29 (vier Läufe, drei Proben).
