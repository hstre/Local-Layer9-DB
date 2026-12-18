# F-28 · Zirkelschluss bei der tragenden Herleitung

**Gemeldet:** Gegenprüfung durch ChatGPT, geprüfter Stand `a4e75df` (ADR-0013). Unabhängig
reproduziert.
**Korrigiert:** im Commit nach `a4e75df`.

## Befund

Aufbau:
- B beruht auf A.
- G beruht auf B.
- B erhält G als zweite, angeblich unabhängige Herleitung (`derivation: "via G"`).
- Gegen A wird ein Einwand erhoben.

| Claim | Status vorher  | Status richtig |
|-------|----------------|----------------|
| A     | contested      | contested      |
| B     | validated      | needs_rereview |
| G     | needs_rereview | needs_rereview |

- B blieb durch eine Herleitung getragen, die selbst auf B beruht. Der Fehler blieb auch nach
  dem Neuaufbau bestehen.
- **Ursache:** `branch_doubt()` lässt den zu bewertenden Claim aus der Fixpunkt-Berechnung
  heraus. Damit sollte sein eigener Zweifel nicht über einen Zyklus zu ihm zurückkehren.
  - Die Hilfsfunktion `above()` übersprang ihn dabei auch beim Prüfen einer tragenden Route.
  - Der Graph von G endete deshalb an B, A wurde nie erreicht, und die Route galt als
    zweifelsfrei.

## Korrektur

- Eine Route trägt einen Knoten nur, wenn ihr vollständiger Ableitungsgraph weder diesen
  Knoten noch den zu bewertenden Claim enthält.
- Eine Route, die auf dem beruht, was sie tragen soll, ist zirkulär und nie unabhängig.
- Der Zyklenschutz des Zweifels selbst (R2) ist unverändert.

## Tests (`tests/test_branch_doubt.py`)

- `test_f28_a_circular_route_never_carries_its_own_claim[0]`: direkter Zirkel, auch nach dem
  Rebuild.
- `test_f28_a_circular_route_never_carries_its_own_claim[2]`: indirekter Zirkel über zwei
  Zwischen-Claims.
- `test_f28_a_circular_route_carries_no_intermediate_claim_either`
  - Ein Claim unterhalb von B.
  - Diesen Fall hatte schon `a4e75df` richtig, weil der Graph dort über B bis A reicht. Der
    Test sichert ihn ab.
- `test_f28_a_really_independent_route_still_carries`
  - Eine echte unabhängige Route trägt weiter.
  - Die zirkuläre Route erscheint nicht mehr unter `carried_by`.

Auf `a4e75df` scheitern drei davon.

## Generation

- Die Korrektur ändert abgeleitete Ausgaben der Generation 12. Sie bleibt trotzdem in
  Generation 12.
- **Begründung:**
  - Kein gespeichertes Journal enthält Records der Generation 12: weder `data/` noch
    `experiments/` noch die Test-Fixtures.
  - Der Übergang in `data/` ist zurückgestellt.
  - Eine Fassung von `a4e75df`, die sich von dieser unterscheidet, wurde also nie
    festgeschrieben.
- Sollte jemand außerhalb des Repositorys mit `a4e75df` ein Journal geschrieben haben, baut es
  nach der korrigierten Regel neu auf. Das ist bewusst so: Die alte Form war fehlerhaft und
  nie produktiv.
