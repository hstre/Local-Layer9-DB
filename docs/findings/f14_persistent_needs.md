# F-14 · Eine erledigte Aufgabe verdeckt einen fortbestehenden Bedarf

Befund aus dem Gegenreview von `8656798` (ChatGPT, mit synthetischen Daten reproduziert). Dazu
kommt mein eigener Nebenbefund aus F-11/F-12: Routen ohne Methode erzeugen keine Aufgabe.
Korrigiert in Engine-Generation 8. Das öffentliche Journal `data/` ist nicht verändert.

## Befund und Ursache

- **Befund:** Ein bloß vorgeschlagener `BLOCKS`-Link von Q-1 zu Q-2 erledigte die Aufgabe
  OPEN_QUESTION für Q-1, ebenso ein noch nicht angenommener `ANSWERS`-Link. Q-1 verschwand aus
  dem Vorrat, obwohl sie unbeantwortet blieb, auch nach einem Rebuild.
- **Ursache:**
  - Eine abgeleitete Aufgabe wird über ihren Schlüssel aus Typ, Ziel, Version und Eingabe
    erkannt.
  - `list_tasks` blendet jede abgeleitete Aufgabe aus, deren Schlüssel schon zu einer erledigten
    Aufgabe gehört.
  - Ein Ergebnis, das an der Ableitung nichts ändert (vorgeschlagener Link, Anmerkung), ließ den
    Schlüssel gleich. Damit war der Bedarf für immer verdeckt.

**Untersuchung aller Aufgabentypen:**
- **Derselbe Fehler:** SCOPE_CLARIFICATION und ASSUMPTION_REVIEW lassen sich durch eine Anmerkung
  erledigen, obwohl der Claim weiter ohne Geltungsbereich bzw. Annahmen ist.
- **Umgekehrter Fehler:** STALE_CHECK verschwand *nur* durch die Erledigung, nie durch den
  Zustand. Eine Neuprüfung außerhalb der Aufgabe hätte ihn nie geschlossen.

## Korrektur

1. **Grundsatz:** Ein Bedarf verschwindet nur durch den Zustand, nie durch die Buchführung der
   Aufgaben.
   - Hat ein abgeleiteter Bedarf den Schlüssel einer erledigten Aufgabe, wird er neu abgeleitet,
     mit den früheren Ergebnissen als `prior_results` und unter neuem Schlüssel
     (`tasks._persisting`).
   - Abgebrochene Aufgaben (`task_cancel`) bleiben ausgeblendet; das ist eine bewusste
     Entscheidung.
   - Ausnahme ist REASSESSMENT nach geänderter Annahme: Dort *ist* die Neubewertung die Arbeit.
2. **OPEN_QUESTION:**
   - Vorgeschlagene Antworten stehen als `pending_answers` im Paket, und der Grund nennt sie.
   - Erst ein angenommener `ANSWERS`-Link schließt die Frage (Regel unverändert).
3. **STALE_CHECK** schließt jetzt über den Zustand: Es gibt eine spätere Erstprüfung mit der
   aktuellen Methodenversion.
4. **REVIEW_ROUND** (neu): für klassifizierte Routen `expert_review` und `anti_delphi`.
   - Es ist ein **Angebot an die Verwaltung** und kann nicht als Aufgabe übernommen werden
     (`administrative`, Gen. 8).
   - Ein Mensch öffnet die Runde (`open_review`), mit Fachleuten oder einer Modelljury.
   - Keine Aufgabe löst einen Modellaufruf aus; bezahlte Läufe bleiben manuell hinter
     `L9_PAID_APIS`.
   - Priorität 1, wenn kein deterministischer Weg bekannt ist. Priorität 0, wenn die Begutachtung
     nur ergänzt: Mathematische Prüfwege haben Vorrang und behalten ihre eigenen Aufgaben.
   - Bei einem nur vorgeschlagenen Claim sagt das Angebot, dass er zuerst angenommen werden muss.
     Eine Runde setzt einen angenommenen Claim voraus.
   - Es schließt, sobald eine nicht abgebrochene Runde zur aktuellen Version besteht.
5. **SOURCE_CHECK** (neu): für die Route `source_check`.
   - Ergebnis ist `support` mit Beleg oder ein Einwand (`raise_objection`).
   - Es schließt bei belegender Unterstützung oder bei einem Einwand `evidence_gap`/`extraction`
     einer Identität, die nicht Autor des Claims ist.

## Rückwärtskompatibilität

- Die Ableitung ist eine Sicht und schreibt nichts.
- Ursprüngliche Schlüssel nicht erledigter Aufgaben bleiben gleich. Nachfolgeschlüssel entstehen
  nur für erledigte Schlüssel, die alte Journale ohnehin nicht mehr beanspruchen konnten.
- Die einzige neue Ablehnung (`administrative` beim Übernehmen eines Angebots) gilt ab Gen. 8.
- `tests/test_replay_history.py` ist grün.

## Tests

`tests/test_persistent_needs.py` enthält 7 Tests, jeweils vor und nach Rebuild:
- F-14 mit vorgeschlagenem `BLOCKS`- und `ANSWERS`-Link; die Annahme der Antwort schließt die
  Frage;
- derselbe Grundsatz bei SCOPE_CLARIFICATION;
- STALE_CHECK schließt über den Zustand;
- REVIEW_ROUND für einen reinen Urteilsfall und als ergänzende Begutachtung mit niedrigerer
  Priorität, einschließlich Anti-Delphi; nicht übernehmbar; schließt mit geöffneter Runde;
- SOURCE_CHECK mit Ablehnung eines falschen Ergebnisses und Schließen bei belegender
  Unterstützung.

Gesamt: 385 Tests grün, `ruff` sauber (auch mit der neueren CI-Version).

## Klassifikationsvorschlag nach der Korrektur

Isolierte Kopie des Journals mit 210 Operationen, nicht angewandt:

| Aufgabentyp | Anzahl |
|---|---|
| EXTRACTION_CHECK | 52 |
| METHOD_DEVELOPMENT | 66 |
| FORMALIZATION | 45 |
| CHECK_REPRODUCTION | 8 |
| SCOPE_CLARIFICATION | 7 |
| REVIEW_ROUND | 5: C-10 (einziger Weg, Priorität 1); C-14, C-21, C-51, C-52 (ergänzend, Priorität 0) |
| INDEPENDENT_DERIVATION | 4 |
| OPEN_QUESTION | 4 |
| SOURCE_CHECK | 3: C-13, C-47, C-52 |
| METHOD_EXAMINATION | 2 |

C-51 erscheint mit REVIEW_ROUND schon im aktuellen `WORK_QUEUE.md`, weil der Pilot die Route
`expert_review` eingetragen hat. Alle 52 Claims sind nur vorgeschlagen. Vor jeder Runde ist
deshalb eine Annahme durch einen Menschen nötig.
