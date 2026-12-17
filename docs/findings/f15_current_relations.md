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

## Offener Befund F-15b · Statusregel (nicht geändert)

Derselbe Grundsatz ist in der **Statusableitung** verletzt. `query.lit_status` und
`query.support_counts` prüfen den Link, nicht aber den Zustand der Quelle bzw. Belegstelle.

- **Probe:** Ein Claim stützt sich auf ein Paper, das danach zurückgezogen wird (`deprecate`).
  Er bleibt `supported` / `provisionally_supported`.
- **Warum nicht direkt geändert:** Das ändert abgeleitete Status (`rules.derive`). Historische
  Journale müssen byte-gleich nachlaufen (ADR-0007, ADR-0009). Die Änderung braucht deshalb eine
  Versionsschranke. Am saubersten wäre sie eine Regel nur für Zurückziehungen, die ab einer
  neuen Generation journalisiert wurden, oder ein Regelsatz-Parameter wie `status_logic`.
- **Vorschlag:** Ab Generation 9 zählt eine zurückgezogene oder ersetzte Quelle nicht mehr. Ein
  zuvor gestützter Claim wird `needs_rereview`, nicht automatisch herabgestuft. Das entspricht
  der Regel für entzogene Prüfgrundlagen in ADR-0009. **Braucht eine Entscheidung.**
