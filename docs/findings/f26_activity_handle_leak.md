# F-26 · Journalnummern in der Tätigkeitsansicht

**Gemeldet:** Gegenprüfung durch ChatGPT, geprüfter Stand `db18c89`. Unabhängig reproduziert.
**Korrigiert:** im Commit nach `a6fbed8`.

## Befund

- Die Abdeckung von Skripten (eingeführt in `db18c89`) listete ihre Ausführungen unter
  `executed` mit Journalnummern (`AE-n`).
- Diese Liste lief als einzige nicht durch `remap()`.
- In der öffentlichen Ansicht erschien deshalb
  - mit verborgener Blindrunde `AE-14`,
  - ohne Blindrunde `AE-10`.
- Aus der Differenz lässt sich auf Tätigkeit in einer verborgenen Blindrunde schließen.
  Das verletzt ADR-0012 §2.7 und Auftrag §9: keine indirekte Preisgabe durch Ereigniszahlen.

## Weitergehender Befund bei der Korrektur

Dieselbe Art von Spur bestand in den **privaten** Ansichten:

- Sie zeigten Journalnummern (`AE-n`) als Verweise.
- Ereignisse und Urteile trugen zusätzlich das Feld `seq`, die Sequenznummer im Journal.
- Beide haben Lücken, wo Einträge verborgen sind. Verborgen sind sie vor dem Verwalter
  (F-22: er sieht nichts von blinden Aufträgen) und vor einem Teilnehmer einer Blindrunde
  (er sieht nur seine eigenen Einträge).
- Gefunden hat das der erweiterte Regressionstest, der alle Ansichten vergleicht.

## Korrektur

- Jede Ansicht nummeriert nur, was sie zeigt (`P-n`). Das gilt öffentlich und privat, für
  jeden Leser.
- `executed` läuft durch `remap()`.
- `seq` wird aus Ereignissen und Urteilen entfernt.
- Sicherung „fail closed“: Erscheint ein `AE-n` irgendwo in einer Ansicht, verweigert
  `export` die Ausgabe (`journal_handle_in_view`). Das greift auch bei Feldern, die künftig
  hinzukommen.
  - Folge: Ein Mensch, der in einen Auftragstext oder ein Label wörtlich „AE-3“ schreibt,
    blockiert die Ansicht. Das ist bewusst so gewählt: lieber keine Seite als eine undichte.
- `view_refs(act, view, reader)` liefert die Zuordnung Journalnummer → Ansichtsnummer für
  Werkzeuge und Tests. Sie wird nur aus den sichtbaren Einträgen gebildet.

## Tests

- `tests/test_activity.py::test_f26_script_runs_reveal_no_hidden_activity_in_any_view`
  - Prüft zwei Welten, mit und ohne verborgene Blindrunde mit drei Skriptausführungen.
  - Sie müssen in allen vier Ansichten byte-gleich sein: öffentlich, privat, Verwalter,
    Teilnehmer.
  - Auf `db18c89` scheitert der Test öffentlich an `AE-10` gegen `AE-16`.
- `test_f26_no_journal_handle_reaches_a_view`.

## Folge für vorhandene Daten

- Das private Tätigkeitsjournal (AE-1 bis AE-15) ist unverändert; nur die Ansicht ändert sich.
- Neu gebaut zeigt die private Seite dieselben drei Urteile „gedeckt“. Die Ausführungen heißen
  jetzt P-9, P-11 und P-13.
