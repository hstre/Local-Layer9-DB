# ADR-0002 — Korrekturen nach unabhängigem Review von e9d856c

Status: **angenommen, umgesetzt**. Datum: 2026-12-16. Ergänzt und korrigiert
[ADR-0001](ADR-0001-review-governance.md). Wo beide abweichen, gilt dieses Dokument.
Auftrag: „Korrekturen nach unabhängigem Review“ (Gegenprüfung durch ChatGPT auf Commit
`e9d856c35df4b338967fc0bc08f8e131cee42798`). Ausschließlich synthetische Daten.

> Nachtrag: §3 (Identität per SPL-Kanonisierung) und §2 (Versiegelung nur des Runden-Inhalts)
> sind durch [ADR-0003](ADR-0003-identity-blinding-open-initiative.md) korrigiert
> (Befunde F-4, F-5).

Leitgedanke: Die Datenbank unterscheidet jederzeit, ob eine Prüfung **behauptet**, **formal
abgewickelt**, **nachvollziehbar dokumentiert** oder **unabhängig reproduziert** wurde.

## 0. Reproduktion

Alle drei Befunde wurden auf `e9d856c` reproduziert, bevor der Code geändert wurde:
[`findings/repro_e9d856c.py`](findings/repro_e9d856c.py), Ausgabe in
[`findings/repro_e9d856c.out`](findings/repro_e9d856c.out). Bei F-2 zeigte sich ein zusätzliches
Leck: Schon der abgeleitete Status (`contested`) verriet während der Blindphase den
Gegenbeispiel-Einwand. Die Befunde bleiben als Entwicklungsbefunde dokumentiert
([`findings/README.md`](findings/README.md)).

## 1. F-1 Validierung ohne fachliche Begründung

**Ursache.**
- `submit_review` verlangte keine Begründung.
- `rules.derive` setzte `INDEPENDENT_DERIVATION` allein aus der Selbstauskunft
  `derivation.kind = own`.
- `derivation_lines` zählte Linien nur nach Familie und Übernahme, nicht nach einem
  Arbeitsprodukt.
- `ANTI_DELPHI_COMPLETED` prüfte nur, ob Revisionen existieren, nicht ihren Inhalt.

Das Verfahren war also formal abgewickelt, aber nicht belegt.

**Entscheidung.**
1. **Begründungspflicht für jedes Urteil.** `rationale` darf nicht leer oder nur Leerraum sein.
   Ein reines Urteilswort (`stimmt`, `ok`, `LGTM`, `support` …,
   Liste `vocab.BARE_ASSENT`) wird abgewiesen (`bare_justification`).
   **Das ist ausdrücklich keine Qualitätsprüfung.** Es gibt keine Mindestlänge. „0 = 1 folgt“ ist
   zulässig. Das Gewicht einer Begründung ergibt sich aus dem Arbeitsprodukt und aus der
   Gegenprüfung der anderen. Dieselbe Regel gilt für Einwände, Antworten, Änderungsgründe,
   Rechenschritte und Notizen der Gegenprüfung.
2. **Arbeitsprodukt statt Selbstauskunft.** Eine Herleitung gilt nur als *dokumentiert* mit
   - `derivation.steps` (Argument oder Rechenweg, Schritt für Schritt), oder
   - `derivation.artifact` `{uri, sha256}` (extern, prüfbar).

   Ohne Arbeitsprodukt bleibt `kind = own` auf Stufe *behauptet*. Gespeichert werden
   `reviews.derivation_level` und `reviews.work_hash`.
3. **Linien.** Eine Herleitungslinie zählt als unabhängig nur, wenn sie eine *dokumentierte*,
   nicht kontaminierte eigene Herleitung enthält (`Lines.independent`). Identische
   Arbeitsprodukte (gleicher `work_hash` nach Normalisierung) fallen in **eine** Linie und
   setzen `SHARED_DEPENDENCY`. Gleiches gilt wie bisher für gleiche Übernahmeherkunft.
4. **Regelwerk `rs-2`** (neuer Standard). Für die Validierung muss die eigenständige Herleitung
   bei MODEL, SPECULATIVE und NORMATIVE die Stufe `reproduced` erreichen: mindestens zwei
   unabhängige dokumentierte Linien (`min_derivation_level`). `rs-1` wurde nie mit realen Daten
   benutzt. Seine Semantik wird nicht weitergeführt.

## 2. F-2 Verletzung der Blindbegutachtung

**Ursache.**
- Der Lese-Schutz existierte nur in `packets.read_review`.
- `query.get`/`query.objections`, `open_items`, `objections_md` und `metrics` lasen die
  Tabellen ungefiltert.
- `rules.derive` bezog Einwände und Gutachten verdeckter Runden ein. Status, Flags, Gründe
  und Statushistorie leckten deshalb.
- `advance_review` verlangte nur ≥ 1 Erstgutachten. Es gab keine verbindliche
  Rundenkonfiguration.

**Entscheidung.**
1. **Eine zentrale Zugriffsregel:** `layer9db/access.py`. Eine Runde ist *versiegelt*, bis sie
   regulär oder dokumentiert vorzeitig offengelegt ist (`blind_closed_seq`). Bis dahin sieht
   jeder Beteiligte nur seine eigenen Gutachten und Einwände. Die Regel verwenden:
   - `rules.derive`: versiegelte Inhalte existieren für die Ableitung nicht. Der Status bleibt
     `in_review`, Flags, Gründe und Historie ändern sich nicht;
   - `query.get(reader=)`, `query.objections`, `open_items`;
   - alle Pakete und Markdown-Ansichten in `packets`;
   - `metrics`;
   - CLI (`--reader`).

   Spätere API- und MCP-Zugänge müssen über dieselben Funktionen lesen (CLAUDE.md).
   Die Volltextsuche indiziert keine Gutachten- und Einwandtexte. Eine abgebrochene Runde,
   die nie offengelegt wurde, bleibt versiegelt.
2. **Verbindliche Rundenkonfiguration** bei `open_review` (`rounds.config_json`):
   - `reviewers` (Pflicht) mit ihren Familien;
   - `required_families` (müssen abgedeckt sein);
   - `min_reviews`;
   - Regelwerksversion und -hash;
   - `packet_hash` des Eingangsdatenbestands;
   - `dropout_rule` (`abort` | `premature_disclosure`).

   Nur geplante Gutachter dürfen ein Erstgutachten einreichen.
3. **Offenlegung:**
   - Regulär nur, wenn **alle** geplanten Erstgutachten vorliegen (`blind_complete = 1`).
   - Vorzeitig nur, wenn die Konfiguration es erlaubt, mindestens `min_reviews` vorliegen und
     ein Grund angegeben wird. Das wird dokumentiert (`premature_reason`) und zählt **nicht**
     als vollständige Blindbegutachtung (Stufe *behauptet*).
   - `abort_review` bricht eine Runde dokumentiert ab.
4. **Unabhängigkeit:**
   - `declared`: mit Erklärung `independence_statement` oder über ein registriertes
     Harness-Werkzeug;
   - `contaminated`: `prior_exposure`;
   - `unknown`: ohne Angabe;
   - `enforced`: verlangt eine attestierte technische Zugriffstrennung und ist derzeit **nicht
     erreichbar**.

   Die bloße Registrierung eines Harness ist eine organisatorische Zusage, keine technische
   Durchsetzung. Der Test aus ADR-0001, der das Gegenteil prüfte, wurde ersetzt.
   Revisionen übernehmen die Unabhängigkeitsstufe ihres Erstgutachtens.

**Technische Grenze (bleibt).** Journal und SQLite-Cache sind unverschlüsselte Dateien im
öffentlichen Repository. Wer sie direkt liest, sieht alles. Die Zugriffsregel schützt die
regulären Zugänge, sie verblindet nicht technisch. Deshalb gibt es heute höchstens `declared`.

**Commit-Reveal für die GitHub-Architektur (geprüft, nicht umgesetzt).**
1. In der Blindphase reicht jede Gutachterin nur eine Festlegung ein:
   `commitment = SHA256(nonce ‖ canonical(gutachten))`, wobei `nonce` 256 Bit Zufall ist. Das
   Journal enthält nur diese Festlegung.
2. Der Gutachtentext liegt bis zur Offenlegung **außerhalb** des öffentlichen Repos:
   verschlüsselt an den Schlüssel der GitHub Action (z. B. `age`) als Action-Artefakt, oder
   in einem privaten Repository.
3. Wenn alle geplanten Festlegungen vorliegen, entschlüsselt die Action und journalisiert
   `reveal` (Text + Nonce). Die Engine prüft den Hash gegen die Festlegung.

Das liefert **Bindung** (keine nachträgliche Änderung) und **Verbergen** gegenüber
Journal-Lesern. Es beweist nicht, dass ein LLM-Chat keinen fremden Kontext hatte. Für
`enforced` wären zusätzlich isolierte, attestierte Ausführungsumgebungen nötig.
Voraussetzungen: signierte Action (Variante A) und Schlüsselverwaltung. Bis dahin gilt die
Blindheit als `declared`.

## 3. F-3 Claim-Identität bei unterschiedlichen Annahmen

**Ursache.**
- `claim_id = SHA256(canonical_form(statement, s, p, o, scope))` enthielt keine Annahmen.
- Bei gleicher ID buchte `_create_claim` eine Mitbehauptung. Die übergebenen Annahmen wurden
  verworfen, ohne sie auch nur aufzulösen.

**Entscheidung: zweistufige Identität.**
- `proposition_id = SHA256(proposition_form)`: der reine Aussageinhalt. Bei strukturierten
  Claims ist das SPL `hash_claim` mit leerem Scope.
- `claim_id = SHA256(canonical JSON {v: "l9-claim-1", proposition, scope, assumptions,
  definitions, conditions})`:
  - **Annahmen** gehen als sortierte Menge ihrer kanonischen Texte ein. Damit spielen
    Reihenfolge und Dubletten keine Rolle, und `{new: "X > 0"}` ist gleich einem bestehenden
    `A-n` „x > 0“.
  - **Definitionen** sind über `definitions: [K-n]` verknüpfte Begriffe mit ihrer
    Definition.
  - **Modell- und Näherungsbedingungen** stehen in `conditions: {model, approximation, …}`.
- Gleiche `claim_id` ergibt eine Mitbehauptung. Gleiche `proposition_id` mit anderer `claim_id`
  ergibt einen **eigenen Claim**: er wird über `same_proposition` verbunden, und es werden
  keine Prüfergebnisse übertragen.
- **Tragende Voraussetzungen sind Teil der Identität und unveränderlich:**
  - `link … DEPENDS_ON` auf einen bestehenden Claim, `unlink` und `reject` eines
    `DEPENDS_ON`-Links werden abgewiesen (`premise_change`);
  - geänderte Voraussetzungen werden als neue Version angelegt (`refine`/`fork`) und
    starten `unchecked`;
  - das Verwerfen einer Annahme löst wie bisher `needs_rereview` aus;
  - frühere Validierungen werden nie übernommen.
- **Journal.**
  - Die Identitätsfunktion ist versioniert: `canonicalization_lineage` trägt
    `spl-gw-1+l9-claim-1`.
  - Das öffentliche Journal enthält 0 Operationen, also ist keine Migration nötig.
  - Jede künftige Änderung der Identitätsfunktion braucht eine neue Versionsmarke, damit
    bestehende Journale reproduzierbar bleiben.
  - Der Cache wird neu gebaut, sobald Schema oder Standardregelwerk sich ändern
    (Schema-Fingerabdruck in `meta`).

## 4. Anti-Delphi inhaltlich

Jede Revision muss eine Gegenprüfung `cross_examination` enthalten:

| Feld | Pflicht |
|---|---|
| `examined` | jedes fremde Erstgutachten der Runde mit `finding` (`holds`/`fails`/`unclear`) und Notiz |
| `weaknesses_sought` | ≥ 1 Eintrag: welche Schwachstellen gesucht wurden |
| `counterarguments_considered` | ≥ 1: welche Gegenargumente oder Gegenbeispiele untersucht wurden |
| `common_failure_modes` | ≥ 1: welche gemeinsamen Fehlerquellen betrachtet wurden |
| `remaining_objections` | Liste, darf leer sein |
| `verdict_reason` | warum das Urteil beibehalten oder geändert wird |

- Auch hier gilt die Begründungsregel aus §1. „Kein Fehler gefunden“ ist zulässig, aber nur
  mit dokumentierter Prüfung. Eine bloße Wiederholung des Ersturteils wird abgewiesen
  (`cross_examination_required`).
- Alle Erstgutachten und Revisionen bleiben unveränderlich (`body_hash`).
- `ANTI_DELPHI_COMPLETED` erreicht *dokumentiert* nur, wenn jeder Erstgutachter eine solche
  Revision abgegeben hat.

## 5. Nachweisstufen

`behauptet (claimed) < dokumentiert (documented) < verifiziert (verified) < reproduziert
(reproduced)`.
- Je Merkmal werden die erreichte Stufe und die Belege gespeichert
  (`status_json.levels`, `query.get(...)["evidence_levels"]`).
- Ein Bit der Maske wird erst ab der Mindeststufe in `vocab.FLAG_MIN_LEVEL` gesetzt.
- Aus einer Selbstauskunft entsteht nie mehr als *behauptet*, und *behauptet* setzt kein Bit.

| Merkmal | behauptet | dokumentiert | verifiziert | reproduziert | Bit ab |
|---|---|---|---|---|---|
| INDEPENDENT_DERIVATION | `kind = own` | + Arbeitsprodukt, nicht kontaminiert | + andere Identität prüft es in der Gegenprüfung mit `holds`, kein `fails` | ≥ 2 unabhängige dokumentierte Linien in einer geschlossenen Runde | dokumentiert |
| COMPUTATION_REPRODUCED | `matches: true` | + eigenes Rechenprotokoll `work` | — | + Original hat dokumentierte Rechnung, andere Familie | reproduziert |
| BLIND_REVIEW_COMPLETED | offengelegt (auch vorzeitig) | regulär vollständig, ≥ min `declared` und unkontaminiert | alle `enforced` (derzeit unerreichbar) | — | dokumentiert |
| ANTI_DELPHI_COMPLETED | Phase gehalten | jeder Erstgutachter mit Gegenprüfung | — | — | dokumentiert |
| HUMAN_REVIEWED | menschlicher Autor | + Arbeitsprodukt (Herleitung, Rechnung oder Gegenprüfung) | verifizierte Authentisierung (Variante A, fehlt) | — | dokumentiert |
| EXTERNAL_EXPERT_CONFIRMED | Beleg als Text | Beleg `{ref, sha256}` | zweite Prüfung des Belegs (fehlt) | — | dokumentiert |

- Kennzahlen: Als unabhängige Referenz für Fehlerquoten gelten nur *dokumentierte* externe
  Urteile.
- „Menschliche Fachprüfung“ bleibt *declared* authentisiert, solange Variante A fehlt.

## 6. Angepasste bestehende Tests (fachlich überholt)

| Test | Änderung | Grund |
|---|---|---|
| `test_review.py::test_harness_tool_enforces_independence` | ersetzt durch `…_registration_does_not_fake_enforcement` (`declared`) | §2.4: Registrierung ist keine technische Durchsetzung |
| `test_review.py::test_adopted_derivation…` | erste Runde mit geplanten Gutachtern; `not_planned` statt `blind phase` | §2.2 Rundenkonfiguration |
| `test_review.py::test_counterexample_conceded_refutes` | `contested` erst nach Offenlegung | §2.1: versiegelte Einwände wirken nicht vor der Offenlegung |
| `test_review.py::test_rule_set_is_versioned…` | Versionen `rs-3`/`rs-4` | `rs-2` ist jetzt Standard |
| `test_review.py::test_revision_requires_change_reason…` | Fehlercode `missing_justification` | einheitliche Begründungsregel |
| `test_identity.py::test_handles_are_short…` | Lineage `spl-gw-1+l9-claim-1` | §3 neue Identitätsfunktion |
| `test_metrics.py` | dokumentierter Referenzbeleg, Begründungstexte | §5, §1 |
| `conftest.py` | Helfer erzeugen vollständige Gutachten (Schritte, Unabhängigkeitserklärung, Gegenprüfung) und Runden mit Konfiguration | neue Pflichten |

## 7. Verbleibende technische Grenzen

1. **Keine technische Verblindung.** Journal und Cache sind öffentlich lesbar (§2). Commit-Reveal
   ist entworfen, nicht gebaut.
2. **Authentisierung `declared`.** Die Engine kann nicht unterscheiden, ob I-1 selbst oder eine
   Claude-Code-Sitzung in seinem Namen handelt. Ein so eingereichtes Gutachten würde als
   menschlich gelten. Abhilfe bringt erst die signierte Action (Variante A).
3. **Familien gehosteter Modelle** sind erklärt, nicht nachgewiesen (MIVP `declared`).
4. **Begründungsfilter.** Er erkennt nur reine Urteilswörter. Inhaltlich leere, aber
   wortreiche Begründungen und triviale Schrittfolgen fängt er nicht ab. Das ist bewusst so.
   Dafür sind die Gegenprüfung durch andere (`fails`/`unclear`), die Stufen und die
   Begutachtung durch Menschen da.
5. **`work_hash` erkennt nur wörtlich gleiche Arbeitsprodukte** (nach Normalisierung von
   Groß-/Kleinschreibung und Leerraum). Umformulierte Kopien erkennt er nicht. Abhilfe wäre
   ein späterer Ähnlichkeitsabgleich als *Hinweis*, nie als Entscheidung.
6. **Einwände außerhalb von Runden** werden weiterhin mit einem einzigen `concede` ohne
   Widerspruch `sustained` (offene Frage aus ADR-0001, nicht Teil dieses Auftrags).

## 8. Abnahme

- Reproduktion: `findings/repro_e9d856c.out`.
- Neue Regressionstests in `tests/test_review_corrections.py`, auf dem alten Engine-Stand
  ausgeführt: 26 schlagen fehl, 4 bestehen. Die 4 sind Positivkontrollen oder Fälle, die
  `e9d856c` bereits richtig behandelte (Begründung in `findings/regression_on_e9d856c.out`).
- Auf dem neuen Stand bestehen alle Tests: `findings/test_results.txt`.
- Deterministischer Rebuild einschließlich Nachweisstufen, versiegelter und abgebrochener
  Runden: `test_rebuild_reproduces_levels_sealed_and_aborted_rounds`.
