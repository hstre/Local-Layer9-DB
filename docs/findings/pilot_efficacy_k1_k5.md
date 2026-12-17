# Pilot des Wirksamkeitstests auf den Dev-Fällen K1–K5 (Lauf 49946181947)

Stand: ADR-0008 Fassung 3 (`d1e2694`). Freigabe: höchstens $1. Bericht:
`reports/efficacy-49946181947-controlled-v2-run.md`; Rohdaten:
`experiments/49946181947-efficacy-run/efficacy-raw.json`. Der Pilot ist nicht Teil der
Auswertung des Hauptversuchs. Die 35 Versuchsfälle wurden nicht berührt.

## Kosten und Aufwand

- Ausgegeben: **$0,36** von höchstens $1. Erwartet war $0,36, pessimistisch $0,65.
- Laufzeit: 15 Minuten bei 2 parallelen Aufrufen; 70 Aufrufe.
- Ausgabetokens je Aufruf, Reasoning eingeschlossen; die Schätzung nahm 2500 an:

  | Bedingung | Ausgabetokens je Aufruf |
  |---|---|
  | A | etwa 2400 |
  | B | etwa 1800 |
  | C | etwa 2500 |

- Der Anteil verdeckten Reasonings an der Ausgabe ist hoch: 61 % in A, 49 % in B, 39 % in C.

## Befunde zur Verfahrenszuverlässigkeit

1. **Granite 8B scheitert an der Form von C.** In 3 von 6 Aussagen (K4-a, K4-b, K5-a) fehlt
   der C-Beitrag, auch nach der Korrekturanfrage. Es fehlten die Prüfung der fremden
   Gutachten (`examined`) und Pflichtlisten. In A und B lieferte Granite alle 6 Beiträge.
   - Diese Ausfälle treffen nur C, weil nur C diese Pflichtfelder hat (ADR-0008 §2).
   - Im Hauptversuch ist mit Ähnlichem zu rechnen. Die Paare C/B fehlen dann für Granite
     **nicht zufällig**, sondern gehäuft bei den schwierigeren Aufgaben. Das kann den
     gepaarten Vergleich verzerren.
   - Das von Granite angegebene Urteil ist in diesen Antworten vermutlich enthalten. Weil die
     Form nicht erfüllt ist, wird es derzeit nicht festgehalten.
2. **Nicht abgeschlossene Runden.** Wegen der fehlenden Granite-Revisionen konnten 3 Runden
   nicht regulär schließen (`needs_human`). Der DB-Status blieb `in_review` bzw.
   `contested`. Für Revisionen gibt es kein Gegenstück zu `report_review_failure`.
3. **Budgetreserve zu knapp für DeepSeek.** Ein DeepSeek-Aufruf (K5, C) kostete $0,0067 bei
   $0,0047 Reservierung, das 1,43-Fache. Rechnerisch entspricht das etwa 14 000
   Ausgabetokens bei einer Grenze von 6000: Der Anbieter berechnet Reasoning über
   `max_tokens` hinaus. Das ist genau die in ADR-0008 §7 genannte Unsicherheit, aber größer
   als der Faktor 1,5 abdeckt. Absolut ist der Betrag klein; bei Qwen 4 Max wäre derselbe
   Effekt etwa zehnmal so teuer.
4. **Ursachen nicht sichtbar.** Vier einzelne Aufrufversuche schlugen fehl und wurden
   erfolgreich wiederholt (A 2, B 1, C 1). Ihre Ursache ist in den Rohdaten nicht
   festgehalten, nur ihre Zahl.
5. **Kein Problem bei:** Llama 3.1 70B ohne JSON-Modus (alle 18 Beiträge lesbar),
   Inhaltsfiltern (keine), doppelten Schlüsseln (keine), Ablehnungen durch die Engine
   (keine), der Durchgangsregel (keine Antwortpflicht-Ablehnung).

## Zu den Urteilen (nur beschreibend)

Die Dev-Fälle sind für diese Modelle weitgehend gelöst: In A waren 22 von 24 Urteilen richtig.
Über die Wirksamkeit des Austauschs sagt der Pilot deshalb nichts. Er war dafür auch nicht
gedacht.

Einzelbeobachtungen:

- Llama korrigierte K2 in C (support → refute), nicht in B.
- Granite wechselte bei K5 in B von „nicht entscheidbar“ zu „widerlegt“ (falsch).

## Vorschläge vor dem Hauptversuch (nur nach Freigabe)

Alle vier ergeben sich aus dem Pilot auf den Dev-Fällen, keiner aus den 35 Versuchsfällen.

- **A — Angegebenes Urteil bei unvollständiger Form festhalten.** Lässt sich aus einer
  formal unvollständigen Antwort ein gültiges Urteil eindeutig lesen, wird es als `C_stated`
  dokumentiert, ohne Einreichung bei der Engine.
  - Der Hauptendpunkt bleibt bei formgerechten Antworten.
  - Eine vorab festgelegte Sensitivitätsanalyse rechnet C − B zusätzlich mit `C_stated`.
- **B — Technischer Ausfall einer Revision.** `report_review_failure` deckt künftig auch
  fehlende Revisionen ab (nur Statuslogik 2). Die Runde schließt dann regulär; das
  Erstgutachten bleibt das letzte Wort dieses Gutachters, und die Runde ist als unvollständig
  markiert.
- **C — Reservefaktor 1,5 → 2,5.** Die nötige Grenze steigt von $5,24 auf $5,65 und bleibt
  unter $6.
- **D — Protokoll je Aufruf in den Rohdaten.** Modell, Zweck, Abbruchgrund, Fehler, Tokens
  und Kosten, damit auch wiederholte Fehlversuche eine Ursache haben.
