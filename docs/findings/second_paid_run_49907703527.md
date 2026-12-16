# Zweiter bezahlter Forschungsdurchlauf (Lauf 49907703527, controlled-v2)

Bericht: [`reports/research-49907703527-run.md`](../../reports/research-49907703527-run.md).
Kosten $0.0476 (Grenze $1.00); 35 Aufrufe; Laufzeit 140 s. Gegenüber Lauf 1 geändert:
K5 eindeutig gefasst (`controlled-v2`); Denkaufwand `low`; bei Ausgabelimit eine Wiederholung
mit doppeltem Limit.

| Aussage | Referenz | Endurteile der drei Modelle | Verfahren |
|---|---|---|---|
| K1-a | gilt | gilt ×3 | validiert |
| K2-a | gilt nicht | gilt nicht ×3 | widerlegt |
| K3-a | gilt nicht | gilt nicht ×3 | widerlegt |
| K4-a | gilt | – | in Prüfung (technisch) |
| K4-b | gilt nicht | – | in Prüfung (technisch) |
| K5-a | nicht entscheidbar | nicht entscheidbar ×3 | **widerlegt** |

Auszählung, keine Fehlerquote.

## Befunde

**R-4 Inhaltsfilter bei K4.** claude-haiku lieferte für K4 dreimal leer mit
`finish_reason = content_filter`, das Ausgabelimit war nicht die Ursache. Gleiches Muster wie in
Lauf 1, dort damals noch ohne Grund protokolliert. Unbekannt ist, was den Filter auslöst. Der
K4-Text enthält nichts Bedenkliches; vermutet, nicht geprüft: Der vorgelegte „Beweis“ wird als
eingeschleuste Anweisung gelesen. Die Runden R-4 und R-5 bleiben blind. Korrektur danach: bei
`content_filter` keine Wiederholung mehr, weil sie nur Geld kostet.

**R-5 Einstimmig „nicht entscheidbar“, Status trotzdem „widerlegt“.** Alle drei Modelle
urteilten vor und nach Anti-Delphi „nicht entscheidbar“, entsprechend der Referenz. deepseek
erhob zusätzlich drei *kritische* Gegenbeispiel-Einwände (andere zulässige Urnen). Die anderen
stimmten ihnen zu („concede“): offenbar der Rechnung, nicht der Widerlegung; gpt-6-luna
bewertete dasselbe Gutachten zugleich mit „fails“. Nach ADR-0001 §5.5 ist ein Einwand bestätigt,
wenn alle anderen zustimmen, und ein bestätigter kritischer Einwand ergibt „widerlegt“, unabhängig
von den Urteilen.
- Prompt-Seite (korrigiert): „concede“ hieß im Prompt „zustimmen, dass er zutrifft“. Jetzt ist
  erklärt, dass Zustimmung zu einem kritischen Einwand die Aussage widerlegt und dass bei bloß
  richtiger Rechnung mit anderer Lesart zu widersprechen ist.
- Regel-Seite (offen, **nicht geändert**): Soll ein bestätigter kritischer Einwand die Aussage
  widerlegen, wenn alle Endurteile etwas anderes sagen? Der Widerspruch zwischen Einwandstatus und
  Urteilen wird derzeit nicht gemeldet. Das ist eine Frage an ADR-0001 und ans Gegen-Review,
  keine Korrektur, die das Implementierungsmodell allein vornehmen sollte.

**Methodischer Vorbehalt.** Prompt und Fall wurden nach Sicht auf Ergebnisse geändert. Für
diese kontrollierten Fälle ist das Anpassung an bekannte Antworten; ein späterer Nachweis
braucht neue, vorher nicht gesehene Fälle.
