# F-15 · Abgelehnte Quellen galten weiter als geprüft

Befund aus dem Gegenreview von `4443a9f` (ChatGPT, mit synthetischen Daten reproduziert). Das
öffentliche Journal `data/` ist nicht verändert.

**Grundsatz:** Das Journal bewahrt die Vergangenheit. Der aktuelle Forschungsstand ergibt sich
aus den gegenwärtig gültigen Beziehungen.

## Befund und Ursache

- **Befund:** Ein Mensch lehnt den Beleg einer anderen Identität ab. Die Quellenprüfung blieb
  trotzdem geschlossen, auch nach einem Rebuild.
- **Ursache:**
  - `tasks._source_checked` zählte das historische Unterstützungsereignis, ohne den heutigen
    Zustand der Belegverknüpfung zu prüfen.
  - `query.support_counts` macht es richtig: Es zählt nur, solange der Link aktiv ist. Diese
    Regel hatte ich in der neuen Funktion nicht übernommen.

## Untersuchung der übrigen Stellen

Reproduziert auf `4443a9f`, jeweils mit Test:

| Fall | Wirkung vorher |
|---|---|
| abgelehnte Belegverknüpfung (`reject` → `retired`) | Quellenprüfung blieb geschlossen (F-15) |
| zurückgezogene Quelle (`deprecate`) | Quellenprüfung blieb geschlossen |
| zurückgezogener Einwand `evidence_gap` | Quellenprüfung blieb geschlossen |
| Antwort von einem zurückgezogenen Claim | Frage galt als beantwortet |
| zurückgezogene, zuvor angenommene Belegstelle | Claim galt als belegt (EVIDENCE_LOCATION fehlte) |

Abgelehnte Belegstellen-*Knoten* waren schon richtig: `reject` setzt deren vorgeschlagene Links
auf `retired`. `deprecate` tut das bei angenommenen Knoten nicht. Deshalb muss der Zustand der
Endpunkte mitgeprüft werden.

## Korrektur (nur die Ableitung des Arbeitsvorrats, keine Statusregel)

- `tasks._node_live` und `tasks._link_live` sind eine gemeinsame Regel für alle Aufgaben. Sie
  verlangen:
  - der Link ist nicht `retired`;
  - beide Enden sind weder `deprecated` noch `superseded`;
  - bei Belegstellen gilt dasselbe auch für ihre Quelle.
- Angewandt auf:
  - Quellenprüfung (Unterstützung nur über gültige Links; Einwände nur, solange sie `open` oder
    `sustained` sind);
  - Belegstellen (EVIDENCE_LOCATION und EXTRACTION_CHECK);
  - Antworten auf Fragen, angenommen und vorgeschlagen.
- Ein *vorgeschlagener* Beleg schließt die Quellenprüfung weiterhin. Die Arbeit ist getan, die
  Annahme steht aus. Wird er abgelehnt, öffnet sie wieder.
- Bewusst historisch bleibt `conflicts.py` (wer *vor* einer Runde unterstützt hat, ist
  `contaminated`). Ebenso bleibt `prior_results` (F-14) historisch, weil es Vorarbeit ist.
- Keine Änderung der Generation: Das betrifft nur die Sicht, keine Operation. Alte Journale
  laufen unverändert ab.

## Tests

`tests/test_current_relations.py` enthält 6 Tests, jeweils vor und nach Rebuild. Vier davon
schlugen vor der Korrektur fehl. Gesamt: 391 grün, `ruff` sauber (auch mit der CI-Version).

Klassifikationsvorschlag auf einer Kopie: Die Verteilung ist unverändert gegenüber F-14 (keine
der Kleinflaschen-Daten enthält abgelehnte oder zurückgezogene Beziehungen).

## F-15b · Statusregel (Generation 9, umgesetzt)

**Befund:** Derselbe Grundsatz war in der **Statusableitung** verletzt. `query.lit_status` und
`query.support_counts` prüften den Link, nicht aber den Zustand der Quelle bzw. Belegstelle.

- **Probe:** Ein Claim stützt sich auf ein Paper, das danach zurückgezogen wird (`deprecate`).
  Er blieb `supported` / `provisionally_supported`.

**Freigabe des Nutzers (mit Präzisierung):**
1. Zurückgezogene Belege zählen grundsätzlich nicht mehr.
2. Verbleibende gültige Belege werden neu bewertet.
3. Entfällt die tragende Prüfgrundlage, erhält der Claim `needs_rereview`.
4. Der Verlust eines Belegs widerlegt keine Hypothese.
5. Historische Journale bleiben reproduzierbar.

Betroffen: `query.support_counts`, `query.lit_status`, `rules.derive`.

**Umsetzung:**
- **Aufzeichnung.** Eine neue Cache-Tabelle `withdrawals` hält jede Zurückziehung eines Knotens
  (`state → deprecated`) fest, aber nur, wenn sie mit Generation ≥ 9 journalisiert wurde
  (`engine._set`). Ältere Zurückziehungen werden nicht eingetragen. Deshalb laufen historische
  Journale unverändert nach (Punkt 5). Der Cache bleibt eine deterministische Funktion des
  Journals, auch beim Neuaufbau.
- **Zählung.** `query.withdrawal(conn, handle)` meldet die Zurückziehung eines Knotens, bei einer
  Belegstelle auch die ihrer Quelle.
  - `lit_status` überspringt zurückgezogene Ziele, in beide Richtungen. Auch ein
    zurückgezogenes widersprechendes Paper (`CONTRADICTED_BY`) zählt nicht mehr.
  - `support_counts` zählt belegende Unterstützung nur bei aktivem Link und nicht
    zurückgezogenem Ziel (Punkt 1).
  - Was bleibt, wird nach den bestehenden Regeln bewertet (Punkt 2). Ein Claim mit zwei Papers,
    von denen eines zurückgezogen wird, bleibt `supported` / `provisionally_supported`.
- **Tragende Grundlage.** `rules._withdrawn_basis` hängt an `_lost_foundation`, derselben Stelle
  wie bei entzogenen Prüfgrundlagen nach ADR-0009 (Punkt 3).
  - *Mit abgeschlossener Runde:* Jeder Beleg aus den belegenden Links oder der Gutachtenbasis
    der letzten Runde, der *nach* deren Abschluss zurückgezogen wurde, ergibt `needs_rereview`.
  - *Ohne Runde:* Stützte sich `lit_status = supported` nur auf zurückgezogene Belege, ergibt das
    `needs_rereview` mit Grund „literature support rested on withdrawn evidence“.
- **Keine Widerlegung.** Das Ergebnis ist immer nur `needs_rereview`, nie `refuted` und nie
  `contradicted` (Punkt 4). Ein Urteil wird nicht umgekehrt.

**Grenzen, bewusst so:**
- Nur `deprecated` gilt als Zurückziehung. Ersetzte oder geänderte Quellen (`superseded`,
  `source_amendments`) behandelt weiter die bestehende Regel für Quellenänderungen.
- Eine Zurückziehung *vor* dem Abschluss einer Runde löst keine Neubegutachtung aus. Die Runde
  hat dann schon auf dem verkleinerten Bestand geurteilt.
- Wird der Link zu einem zurückgezogenen Paper selbst abgelehnt (`reject`), entfällt der Grund
  „literature support rested on withdrawn evidence“. Die Ablehnung ist dann der aktuelle Stand.
- Die Unterstützungshistorie in `conflicts.py` bleibt historisch (wie bei F-15).

**Tests:** `tests/test_withdrawn_evidence.py` (7), jeweils auch nach Neuaufbau:
- einzige Quelle zurückgezogen;
- eine von zwei Quellen zurückgezogen;
- Quelle einer Belegstelle zurückgezogen;
- validierter Claim verliert seine Grundlage;
- widersprechende Quelle zurückgezogen;
- Verlust widerlegt nie;
- Zurückziehung unter Generation 8 ändert nichts.

**Prüfungen:**
- Gesamtsuite grün (398), einschließlich Replay der historischen Journale;
- `data/` (210 Operationen) unverändert, Status nach Neuaufbau gleich;
- Trockenlauf des Klassifikationsvorschlags ergibt denselben Arbeitsvorrat wie unter
  Generation 8.
