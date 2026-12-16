# Erster bezahlter Forschungsdurchlauf (Lauf 49905138450, controlled-v1)

Bericht: [`reports/research-49905138450-run.md`](../../reports/research-49905138450-run.md).
Wissensspeicher: `experiments/49905138450-run/`. Kosten $0.1036 bei einer Grenze von $1.00;
52 Aufrufe; Laufzeit 403 s.

| Aussage | Referenz | Verfahren | Ursache bei Abweichung |
|---|---|---|---|
| K1-a | gilt | validiert | – |
| K2-a | gilt nicht | widerlegt | – |
| K3-a | gilt nicht | widerlegt | – |
| K4-a | gilt | in Prüfung | technisch |
| K4-b | gilt nicht | in Prüfung | technisch |
| K5-a | nicht entscheidbar | widerlegt | Fallentwurf |

Auszählung, keine Fehlerquote.

## Befunde

**R-1 Leere Antworten (technisch).** 14 von 52 Aufrufen lieferten keinen Text: deepseek 11,
claude-haiku 3. deepseek verbrauchte 126.058 Ausgabetokens, knapp 61 % der Kosten. Am
plausibelsten ist, dass verdeckte Denk-Tokens das Ausgabelimit (6000) aufbrauchten. Nachweisen
ließ sich das nicht, weil `finish_reason` nicht protokolliert wurde. Der Client hat leere
Antworten bis zu dreimal unverändert wiederholt. Damit ist bei einem Limit-Treffer jedes Mal
dasselbe Geld ausgegeben worden.
- Folge: Fall K4 enthält beide Aussagen in einem Aufruf. Ein fehlender Erstbeitrag von
  claude-haiku ließ beide Runden blind. Die Engine verweigerte die reguläre Offenlegung zu Recht.
  R-4 und R-5 warten im Wissensspeicher auf eine menschliche Entscheidung: Abbruch oder
  vorzeitige Offenlegung.
- Korrektur (danach): `finish_reason` und Denk-Tokens werden erfasst und berichtet. Bei
  `length` wird nicht mehr wiederholt. `research/config.json` setzt `reasoning.effort = low`.
  Ob jedes Modell diese Einstellung beachtet, ist ungeprüft.

**R-2 K5 war mehrdeutig gestellt (Fallentwurf).** „aus dieser Urne“ lässt zwei Lesarten zu:
eine Allaussage über alle zulässigen Urnen (dann falsch, Gegenbeispiel 1 rot / 1 blau) oder eine
Aussage über eine bestimmte, unbekannte Urne (dann nicht entscheidbar). Alle drei Modelle wählten
zuerst die Allaussage. claude-haiku nannte die Mehrdeutigkeit schon im Erstbeitrag als
Unsicherheit. In der Anti-Delphi-Phase wechselte gpt-6-luna mit dieser Begründung zu
„nicht entscheidbar“; die beiden anderen blieben bei „gilt nicht“. Die Abweichung von der
Referenz liegt damit mindestens zum Teil am Fall, nicht nur an den Modellen. Eine nachträgliche
Umformulierung wäre ein neuer Fall (controlled-v2), keine Korrektur dieses Laufs.

**R-3 Anti-Delphi wirkte einmal in Richtung Referenz** (gpt-6-luna bei K5). Sonst gab es keine
Meinungsänderungen; K1 bis K3 waren von Anfang an einig.
