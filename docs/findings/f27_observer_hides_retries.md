# F-27 · Der Beobachter verschweigt Wiederholungsversuche

**Gemeldet:** Gegenprüfung durch ChatGPT, geprüfter Stand `a6fbed8`. Unabhängig reproduziert
mit zwei simulierten API-Antworten, ohne Netz und ohne Kosten.
**Korrigiert:** im Commit nach `b598e14`.

## Befund

|                | tatsächlich | Tätigkeitsprotokoll |
|----------------|-------------|---------------------|
| Aufrufversuche | 2           | 1                   |
| Kosten         | 0,03 $      | 0,02 $              |

- Der erste Versuch scheiterte am Ausgabelimit. Der erfolgreiche zweite Versuch verdeckte ihn.
- Ursache: `research/observer.py` beobachtete den Gesamtaufruf. Die Wiederholungen liefen
  innerhalb von `research/models.py` ab, nämlich bei Serverfehlern, Netzfehlern und
  Ausgabelimit mit verdoppeltem Limit.
- Trotzdem war der Kostenkanal als vollständig angemeldet.

## Weitergehender Befund bei der Korrektur

Der Beobachter schrieb jeden gebuchten Betrag als `source: api_response`. Das stimmte nicht
immer:

- **Netzfehler:** Gebucht wird der reservierte Höchstbetrag, damit die Obergrenze hält. Das ist
  eine Sicherheitsbuchung, keine gemeldete Kosten.
- **`usage.cost` fehlt:** Gebucht wird Tokens × Listenpreis, also eine Schätzung.
- **HTTP-Fehler:** Gebucht werden 0 $. Ob der Anbieter etwas berechnet hat, ist unbekannt.

Außerdem fehlten Kosten von 0 $ ganz.

## Korrektur

- **Client:** `Completion.attempts` bzw. `exc.attempts` listet jeden Versuch.
  - Jeder `Call` trägt `cost_source`: `api_response`, `listed_price`, `reserved_worst_case`,
    `simulated` oder `None`.
  - Das Budgetverhalten ist unverändert.
- **Beobachter:** Je Aufruf eine Sitzung, darin jeder Versuch mit seiner Nummer (`attempt`):
  - `delivered` nur, wenn eine Antwort zurückkam;
  - `processed` für den zurückgegebenen Versuch;
  - `failed` für jeden anderen Versuch, mit Ursache;
  - `cost` nur für vom Anbieter gemeldete Beträge, auch für 0 $.
- **Kostenkanal einer Sitzung:** nur vollständig, wenn *jeder* Versuch gemeldete Kosten hat.
  Sonst wird er nicht beansprucht. Der Vorschlag nennt die Zahl dieser Sitzungen
  (`sessions_without_complete_cost`).
- **Client ohne Versuchsliste:** Für ihn wird in der Sitzung kein Kanal als vollständig
  beansprucht.
- **Budgetabweisung vor dem ersten Versuch:** `failed`, nichts ausgeliefert.

## Tests (`tests/test_research_observer.py`)

- `test_f27_a_retry_after_the_output_limit_is_recorded_with_its_cost`
  - Prüft zwei Versuche und die Kosten 0,01 + 0,02 $.
  - Die Summe muss der Budgetbuchung gleichen.
- `test_f27_cost_not_reported_by_the_provider_is_no_cost_event_and_not_complete`
  - Fälle: Listenpreis, HTTP 503 und Netzfehler.
- `test_f27_a_failed_attempt_without_response_is_never_delivered`
- `test_f27_a_call_that_fails_in_every_attempt_lists_every_attempt`
- `test_f27_a_client_that_lists_no_attempts_claims_no_complete_channel`

## Folge für vorhandene Daten

- Bisher wurde kein Vorschlag des Forschungs-Harness angewandt. Kein echter Lauf wurde
  beobachtet.
- Das private Tätigkeitsjournal enthält nur die CI-Reproduktion (F-27 betrifft sie nicht).
