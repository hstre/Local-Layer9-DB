# ADR-0003 — Zweite Korrekturrunde: Identität, eingefrorener Informationsstand, offene Forschungsinitiative

Status: **angenommen, umgesetzt**. Datum: 2026-12-16. Ergänzt [ADR-0001](ADR-0001-review-governance.md)
und [ADR-0002](ADR-0002-review-corrections.md); wo sie abweichen, gilt dieses Dokument.
Auftrag: „Zweite Korrekturrunde und Vorbereitung des autonomen Forschungsbetriebs“
(Gegenprüfung durch ChatGPT auf Commit `8cb1416`). Ausschließlich synthetische Daten.

## 0. Reproduktion

Beide Befunde wurden auf `8cb1416` reproduziert, bevor Code geändert wurde:
[`findings/repro_8cb1416.py`](findings/repro_8cb1416.py), Ausgabe in
[`findings/repro_8cb1416.out`](findings/repro_8cb1416.out).

- F-4: „1 mW = 0.001 W“ und „1 MW = 0.001 W“ wurden zu **einem** Claim. Ebenso „x > 0“ und
  „X > 0“ sowie die Annahmen x > 0 und X > 0.
- F-5: Ein geplanter Gutachter erhob während der Blindphase einen freien Einwand (ohne Runde).
  Der Einwand war sofort für alle sichtbar, und der Status wurde `contested`.

Die neuen Regressionstests ([`tests/test_review_corrections2.py`](../tests/test_review_corrections2.py))
laufen gegen den alten Stand mit 26 Fehlschlägen und 8 Erfolgen
([`findings/regression_on_8cb1416.out`](findings/regression_on_8cb1416.out)). Die 8 Erfolge sind
Kontrollen: Paare, die schon der alte Stand trennte (keine reine Groß-/Kleinschreibungsdifferenz),
und die Rebuild-Determinismusprobe.

## 1. F-4 Groß-/Kleinschreibung zerstört wissenschaftliche Identität

**Ursache.** `canonical.py` übernahm die Kanonisierung des SPL-Gateways (`spl-gw-1`). Diese
wandelt in Kleinbuchstaben um und entfernt bei Entitäten Klammerinhalte. Das ist für
Wissensgraph-Entitäten („Paris (city)“) gedacht. Für wissenschaftliche Aussagen ist es falsch:
Einheiten (mW/MW), Symbole (G/g, p/P), chemische Formeln (Co/CO) und Variablen (x/X) tragen
Bedeutung in der Schreibweise. Dieselbe Funktion bildete die Dedupe-Schlüssel von Annahmen,
Konzepten und Entitäten. Damit wurde auch dort zusammengeführt.

Ich hatte das in ADR-0002 §3 übernommen, ohne Gegenproben zu konstruieren. Die eigenen Tests
prüften sogar ausdrücklich, dass „F(x)“/„X > 0“ mit „f(x)“/„x > 0“ zusammenfällt. Das war ein
Testfall, der den Fehler festschrieb.

**Korrektur.**

1. **Neue, versionierte Identitätsfunktion `l9-canon-2 + l9-claim-2`**
   (`canonical.identity_text`, `IdentityFunction`). Sie entfernt nur Typografie:
   - Unicode-NFC (nur kanonische Äquivalenz; *kein* NFKC, das x² zu x2 und x₁ zu x1 machen würde);
   - eine feste Tabelle typografischer Doppelgänger:
     - Sonderleerzeichen werden zu Leerzeichen, Nullbreitenzeichen werden entfernt;
     - U+2212 MINUS wird zu `-`;
     - typografische Anführungszeichen werden zu geraden;
     - MICRO SIGN wird zu griechisch μ;
     - Ligaturen werden zu Buchstaben;
   - Trimmen und Leerzeichenfolgen zu einem Leerzeichen;
   - keine Leerzeichen an `= < > ≤ ≥ ≠ ≈ ≡ + × · * / ^ ( ) , [ ] { } ; : |`.

   Die Groß-/Kleinschreibung bleibt erhalten. Klammern und ihr Inhalt bleiben erhalten. Einheiten,
   chemische Symbole, Indizes und Operatoren bleiben unverändert.

   Bewusst **nicht** normalisiert:
   - Bindestrich-Abstände („a - b“, „a-b“): In Prosa ist ein Bindestrich kein Operator.
   - Ein Schlusspunkt.
   - Halbgeviertstriche.

   Grundsatz des Auftrags: Im Zweifel sind zwei getrennte Claims einem fälschlich
   zusammengeführten vorzuziehen.

2. **Gleiche Regeln für alle Identitätsbestandteile.** Proposition, Geltungsbereich (auch
   strukturierte: Werte werden rekursiv kanonisiert, Schlüssel bleiben), Annahmen, Definitionen,
   Bedingungen, Dedupe-Schlüssel von Annahmen, Konzepten und Entitäten. Die Schlüssel der neuen
   Version tragen das Kürzel `@2` (`assumption@2:…`). Sie kollidieren daher nie mit Schlüsseln
   der alten Version.

3. **Identitätsbildung und Ähnlichkeitssuche sind getrennt.**
   - `similarity_key` ist bewusst grob: alte Kleinschreibung, ohne Klammern, ohne
     Operator-Abstände.
   - Er erzeugt nur einen **Hinweis**: eine Note „possible duplicate of C-n … NOT merged“ beim
     Anlegen und das Feld `possible_duplicates` in `query.get`.
   - Er führt nie etwas zusammen, überträgt keinen Status und legt keinen Link an.
   - Ob zwei Einträge dieselbe Aussage sind, entscheidet ein Mensch oder ein Review. Bei echter
     Identität wird einer zurückgezogen und verlinkt.

4. **Versionierung und Bestand.**
   - Jeder neue Journal-Eintrag trägt `idv` (die Identitätsfunktion, unter der er geschrieben
     wurde) und `gen` (die Engine-Generation, hier 3).
   - Einträge ohne `idv` werden unter der alten Funktion `spl-gw-1 + l9-claim-1` abgespielt.
   - Bestehende Journale ergeben dadurch beim Rebuild exakt den Zustand, den sie erzeugt haben,
     einschließlich der damaligen Zusammenführungen. Kein Journal-Eintrag wird verändert. Das
     prüft `test_f4_existing_journal_events_replay_unchanged_under_the_legacy_function` mit
     einem handgeschriebenen Alt-Journal.
   - Das öffentliche Journal dieses Repositorys enthält 0 Operationen. Eine Migration realer
     Daten ist daher nicht nötig.

5. **SPL-Kompatibilität, dokumentierte Abbildung.**
   - `spl_compat_id(statement, subject, predicate, obj, scope)` berechnet weiterhin exakt die
     Gateway-ID (`hash_claim` von `spl-gw-1`). Der Test gegen `sha256("paris|capital_of|france|")`
     bleibt.
   - Die Abbildung ist eine Richtung: Aus einer Layer-9-`claim_id` folgt eine SPL-ID. Mehrere
     Layer-9-Claims können auf dieselbe SPL-ID fallen; genau das ist der Befund.
   - `canonicalization_lineage` nennt die Version: `l9-canon-2+l9-claim-2` für neue,
     `spl-gw-1+l9-claim-1` für alte Claims.

6. **Arbeitsschritte** von Gutachten (`work_hash`) behalten die grobe alte Kanonisierung.
   Begründung: Ein falscher Treffer vereinigt dort nur zwei Herleitungslinien, also *weniger*
   unabhängige Linien. Das ist die konservative Richtung.

## 2. F-5 Informationsleck während der Blindbegutachtung

**Ursache.**
- ADR-0002 versiegelte nur den *Inhalt der Runde*: Gutachten und Runden-Einwände.
- Alles andere zum selben Claim blieb sofort sichtbar und wirksam:
  - freie Einwände (`raise_objection` ohne Runde, `challenge` ohne `against`);
  - Antworten und Verwerfungen;
  - neue Links (Widersprüche, Belege) und Kommentare;
  - Quellenänderungen.
- Der abgeleitete Status reagierte sofort darauf. Damit sah ein Gutachter mitten in der
  Blindphase einen veränderten Informationsstand: direkt über die Sichten, indirekt über Status,
  Flags, Statistiken und Übersichten.
- Das Leck lag zwischen „Runde“ und „Claim“. Meine Tests prüften nur Runden-Inhalte.

**Korrektur: eingefrorener Informationsstand.**

### 2.1 Was beim Öffnen eingefroren wird

`open_review` erzeugt Paketversion 2 mit `information_state`:
- `claim_version` (`claim_id`) und `identity_version`;
- `status_at_opening`, `flags_at_opening`;
- `known_objections` (sichtbare Einwände mit Zustand);
- `dependent_claims`;
- `frozen_at_seq` und `journal_head` (Hash des Journals unmittelbar vor dem Öffnen).

Dazu kommen die bisherigen Bestandteile:
- Aussage, Annahmen, Definitionen, Prämissen;
- Quellen und Belege;
- Regelwerk mit Hash;
- Aufgabe.

Alles zusammen wird über `packet_hash` gehasht, den jedes Erstgutachten zitieren muss. Alle
geplanten Gutachter erhalten byte-identisch dasselbe Paket (`blind_packet_md`).

Zusätzlich speichert die Runde den abgeleiteten Zustand beim Öffnen (`rounds.frozen_json`).

### 2.2 Embargo

Solange die Runde blind ist, gilt die **Basis** des Pakets als eingefroren: Claim, Annahmen,
Definitionen, Prämissen, Quellen, Belege. Alles, was danach dazu ins Journal kommt, wird
**angenommen und journalisiert, aber gesperrt**:

| Information | Behandlung während der Blindphase |
|---|---|
| Einwände auf den Claim (frei oder nicht, von Teilnehmern oder Dritten) | unsichtbar außer für den Urheber; ohne Wirkung |
| Antworten auf und Verwerfungen von Einwänden des Claims | ohne Wirkung auf den Einwandszustand |
| Unterstützungsereignisse (Mitbehauptung, `support`) | nicht gezählt |
| Links, die einen Basisknoten berühren (Widerspruch, Beleg, Abhängigkeit) | unsichtbar, auch für die Ableitung *anderer* Claims |
| Kommentare an Basisknoten | unsichtbar außer für den Urheber |
| Provenienz-Einträge an Basisknoten | unsichtbar außer für den Urheber |
| Verzweigungen (Branches), die den Claim betreffen | nicht in `open_items` |
| Quellenänderungen an Quellen der Basis | werden erst bei Offenlegung *angewandt* (`source_amendments.applied_seq`) |
| Abgeleiteter Status, Flags, Gründe, Nachweisgrade des Claims | eingefroren auf den Stand beim Öffnen, keine Statushistorie |

Die Regel liegt zentral in `access.py`: `frozen_basis`, `claim_embargoed`, `link_visible`,
`response_effective`. `rules.derive`, `query`, `packets` und `metrics` nutzen sie. Damit kann
kein Lesepfad den neuen Stand verraten, auch nicht über Zählwerte, Listen oder Status.

Der Einreicher erhält eine Note „recorded, but embargoed …“. Nur er sieht sie.

### 2.3 Ende des Embargos

Das Embargo endet mit regulärer oder dokumentiert vorzeitiger Offenlegung (`advance_review` →
`anti_delphi`) oder mit Abbruch (`abort_review`). Dann wird Folgendes erledigt:
- aufgeschobene Quellenänderungen werden angewandt, sofern keine andere blinde Runde die Quelle
  noch enthält;
- alle Claims werden neu abgeleitet;
- die Statushistorie verzeichnet die Änderungen mit der Sequenz der Offenlegung.

### 2.4 Wesentliche Änderungen der Grundlage

Administrative Änderungen an einer eingefrorenen Basis werden abgelehnt (`basis_frozen`):
- `deprecate` eines Basisknotens;
- `unlink` eines sichtbaren Links an der Basis;
- `resolve_branch` mit einem blinden Claim.

Der vorgesehene Weg ist `abort_review` mit dokumentiertem Grund und Neueröffnung mit neuem
Paket. Neue wissenschaftliche Information (Einwand, Gegen-Claim, Quellenänderung) wird dagegen
nie abgelehnt, nur gesperrt. Ob sie wesentlich ist und einen Abbruch rechtfertigt, entscheidet
die Administration. Die Engine entscheidet das nicht.

Diese Ablehnung gilt nur für Einträge ab Generation 3 (`gen`). Alte Journale spielen
unverändert ab.

### 2.5 Parallele Runden und Grenzen der Regel

Mehrere Runden laufen unabhängig voneinander:
- Jede friert ihre eigene Basis zum eigenen Zeitpunkt ein.
- Die Offenlegung einer Runde hebt das Embargo der anderen nicht auf.
- Was vor dem Öffnen einer zweiten Runde schon sichtbar war, steht in deren
  `known_objections`.

Bewusst **nicht** gesperrt sind die folgenden Fälle. Sie sind als Grenzen dokumentiert, nicht
verdeckt:
- **Neue Knoten als solche**, zum Beispiel ein neuer Gegen-Claim. Er ist ein eigener Claim,
  auffindbar und in Übersichten gelistet (`unchecked`). Gesperrt ist nur seine Beziehung zum
  eingefrorenen Claim. Ein Gegen-Claim, dessen *Text* den Claim beim Namen nennt, verrät sich
  dadurch selbst. Diesen Text zu sperren hieße, fremde Forschung anzuhalten.
- **Einwände gegen und Status von Prämissen-Claims.** Die Prämisse ist ein eigener Claim mit
  eigenem Verfahren. Ihre Einwände global zu sperren würde fremde Runden blockieren. Der
  eingefrorene Claim selbst reagiert nicht darauf.
- **Das Journal und die SQLite-Datei** sind Klartext (wie in ADR-0002 §7). Wer sie liest, sieht
  alles. Die Regel schützt die API. Unabhängigkeit bleibt daher höchstens `declared`.
- **Der Lesername `reader`** ist bislang selbst erklärt. Die Sperre gilt deshalb für alle außer
  dem Urheber, auch für anonyme Leser. Erst die signierte Identität (Variante A) macht den
  Urheber-Zugang belastbar.

## 3. Grundsatz „Offene Forschungsinitiative“

Neu als Governance-Prinzip:

1. **Jeder Teilnehmer, ob Mensch oder KI, darf jederzeit initiativ werden.** Das gilt für
   ChatGPT, Claude, Gemini, dot, Joni und künftige lokale Modelle. Erlaubt ist:
   - Forschungsfragen formulieren;
   - Hypothesen einbringen;
   - Annahmen hinterfragen;
   - alternative Rahmenmodelle vorschlagen;
   - Lösungswege entwickeln;
   - begründete Zweifel äußern;
   - fachübergreifende Widersprüche aufzeigen;
   - geschlossene Fragen mit neuen Gründen wieder öffnen.
2. **Die Herkunft einer Idee entscheidet weder über ihre Zulässigkeit noch über ihre
   Bewertung.** Ein Beitrag wird an Begründung, Belegen und Prüfung gemessen, nicht an Absender
   oder Modellfamilie.
3. **Es gibt keine feste Rollenzuweisung.** Wer heute Gutachter ist, kann morgen Urheber,
   Kritiker oder Koordinator sein. Rollen gelten pro Aufgabe oder Runde, nicht pro Teilnehmer.
4. **Unverändert bleiben:**
   - administrative Rechte: nur menschliche Ketten, `policy.GOVERNANCE_OPS`;
   - die Anforderungen an unabhängige Prüfung: Blindphase, Anti-Delphi, Familien, Nachweisgrade;
   - die Vorgabe, dass Initiative eine Aussage nicht bestätigt.
5. **Keine Selbstprüfung erzeugt unabhängige Bestätigung.** Der Urheber eines Beitrags zählt in
   dessen Prüfung nicht als unabhängige Linie. Bei Modellen gilt das auch für dieselbe Familie,
   wenn ein Beitrag aus ihr übernommen ist. Bestehende Durchsetzung:
   - Gutachten werden nur aus der Identitätskette zugeordnet;
   - `derivation_lines` vereinigt gleiche Familie, gleichen Ursprung und gleiches
     Arbeitsprodukt;
   - Einwände kann nur der Urheber zurückziehen, nicht anerkennen.

   Neu als Pflicht für den autonomen Betrieb (ADR-0004 §3): Aufgaben schließen ihren Urheber aus
   der Begutachtung aus (`excluded_reviewers`).

**Wirkung im Code heute.**
- `PROPOSAL_OPS` (Claim, Frage, Einwand, Gegenbeispiel, Verzweigung, Versuch) stehen jeder
  registrierten Identität offen. Über eine menschliche Kette gilt das auch für LLMs.
- Vorschläge von LLMs bleiben `proposed`, bis ein Mensch sie annimmt. Das ist eine
  administrative Entscheidung, keine Bewertung.
- Die Ableitung kennt keine Herkunftsgewichtung. `reviewer_kind` wirkt nur auf beschreibende
  Merkmale (`LLM_REVIEWED`, `MULTI_FAMILY_REVIEWED`, `HUMAN_REVIEWED`), nicht auf den Status.
- Ein Wiederöffnen geschlossener Fragen läuft über neuen Einwand, `challenge` oder neue Runde.
  Die alte Runde und ihr Dissens bleiben gespeichert.

## 4. Angepasste bestehende Tests (fachlich überholt)

| Test | Alt | Neu | Grund |
|---|---|---|---|
| `test_identity::test_same_proposition_is_a_co_assertion…` | „…NO inside“ ≡ „the klein bottle has no inside“ | Variante nur mit Leerzeichen | Groß-/Kleinschreibung ist bedeutungstragend (F-4) |
| `test_identity::test_structured_claim_id_matches_spl…` | `canonical_form` ist Layer-9-Identität | `spl_compat_id`, die dokumentierte SPL-Abbildung | gleiche erwartete Gateway-ID |
| `test_identity::test_handles_are_short…` | Lineage `spl-gw-1+l9-claim-1` | `l9-canon-2+l9-claim-2` | neue Version |
| `test_review_corrections::test_f3_identical_statement…` | „F(x)“, „X > 0“ ≡ „f(x)“, „x > 0“ | „f(x)  is  positive“, „x>0“ | der alte Test schrieb F-4 fest |
| `test_review_corrections::test_f3_order_and_duplicates…` | „Q  holds“ ≡ „q holds“ | „q  holds“ | dito |

## 5. Verbleibende technische Grenzen

1. **Die Identität ist syntaktisch.** „x > 0“ und „0 < x“ sind verschiedene Claims. Die
   Ähnlichkeitssuche erkennt das nicht. Semantische Normalisierung wäre eine neue
   Identitätsversion.
2. **Die Typografie-Tabelle ist eine Auswahl.**
   - Halbgeviertstrich, Bindestrich-Abstände und Schlusspunkt werden nicht normalisiert. Das
     erzeugt eher zu viele als zu wenige Claims.
   - Das griechische μ gegenüber MICRO SIGN wird vereinheitlicht. Das Ohm- und das Kelvin-Zeichen
     erledigt NFC.
3. **Gemischte Journale.** Claims aus Alt-Einträgen behalten ihre Alt-IDs. Ein neuer,
   textgleicher Claim erhält eine neue ID und ist kein Co-Assert des alten. Der Hinweis
   `possible_duplicates` macht das sichtbar.
4. **Das Embargo schützt die API, nicht die Dateien** (§2.5).
5. **Neue Knoten und Prämissen-Claims sind nicht gesperrt** (§2.5).
6. **Die Neuableitung bei Offenlegung umfasst alle Claims** (O(Claims)). Für den Bestand ist
   das unkritisch, bei großem Bestand wäre es gezielter zu machen.

## 6. Abnahme

- Reproduktion vor der Änderung: §0.
- Regressionstests: `tests/test_review_corrections2.py`, 34 Fälle.
  - F-4: 12 Bedeutungspaare (darunter mW/MW, m/M, p/P, G/g, Co/CO, f(x)/f(y), Indizes,
    Klammern), Hinweis statt Zusammenführung, Annahmen, Definitionen und Geltungsbereich mit
    Groß-/Kleinschreibung, 6 typografische Äquivalenzklassen, SPL-Abbildung, Replay eines
    Alt-Journals.
  - F-5: Einwand eines Teilnehmers (Originalreproduktion) und eines Dritten, spätere
    Quellenänderung, neue widersprechende Claims und Links, indirekte Offenlegung über Status
    und Statistik, zwei parallele Runden, identischer Informationsstand für alle geplanten
    Gutachter, Abbruchpflicht bei Basisänderung, Rebuild-Determinismus.
- Gegen `8cb1416`: 26 Fehlschläge, 8 Kontrollen bestehen (§0).
- Vollständige Suite, ruff und Journalprüfung: [`findings/test_results_adr0003.txt`](findings/test_results_adr0003.txt).
