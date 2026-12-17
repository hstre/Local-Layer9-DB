# Dashboard-Demo (synthetisch)

Diese Seiten sind **vollständig synthetisch** (ADR-0012 §2.8). Identitäten, Dokumente,
Sitzungen und Behauptungen sind erfunden. Sie zeigen nur, wie Tätigkeitsnachweis, Abdeckung und
Overclaiming-Monitor aussehen. Es gibt keine echte Tätigkeit und keine Live-Daten.

- `public/`: öffentliche Ansicht, nur Felder aus `activity.PUBLIC_FIELDS`.
  - Der Auftrag O-2 zur Begutachtung des Claims C-2 ist blind und fehlt vollständig.
- `private/`: private Ansicht. O-2 fehlt auch hier, weil der Leser kein Teilnehmer ist.

Erzeugt mit:

    python -m layer9db site --demo --out research/activity_demo/public
    python -m layer9db site --demo --view private --out research/activity_demo/private

Die Ausgabe ist deterministisch: Zwei Läufe liefern dieselben Bytes
(`tests/test_site.py`).

## Fälle der Demo

| Teilnehmer | Fall | Urteil |
|---|---|---|
| Modell A | Anhang ausgelassen, „vollständig“ behauptet | widerlegt |
| Modell A | Selbstkorrektur | gedeckt |
| Modell B | vollständig gelesen, bearbeitet, Skript ausgeführt | gedeckt |
| Modell A | Ergebnis übernommen, „ausgeführt“ behauptet | widerlegt |
| Modell C | außerhalb jedes beobachteten Kanals gearbeitet | nicht entscheidbar |

Die Selbstkorrektur behält die ursprüngliche Behauptung. Die Seiten zeigen außerdem:
- eine gekürzte Auslieferung;
- eine veraltete Version, die nicht zählt;
- einen fehlgeschlagenen Abruf;
- eine abgebrochene Sitzung.

Öffnen: `public/index.html` direkt im Browser, auch auf dem iPad aus den Dateien. Die
Daten sind eingebettet. Das Neuladen holt `data.json`, wenn die Seite über einen Server läuft.
