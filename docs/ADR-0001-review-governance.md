# ADR-0001 — Epistemische Governance: Begutachtung, Anti-Delphi, Prüfmerkmale

Status: **angenommen, umgesetzt** (siehe §9 Testmatrix). Datum: 2026-12-16.
**Korrigiert durch [ADR-0002](ADR-0002-review-corrections.md)** (Befunde F-1 bis F-3 aus
unabhängigem Review): Begründungspflicht, Nachweisstufen, zentrale Zugriffsregel für die
Blindphase, Rundenkonfiguration, zweistufige Claim-Identität. Wo beide abweichen, gilt ADR-0002.
Auftrag: „Erweiterung der epistemischen Governance von Local-Layer9-DB“ (Punkte 1–12).

Markierungen: **[ORIG]** = aus einem vorhandenen Originaldokument übernommen,
**[ZUSATZ]** = zusätzliche Architekturentscheidung ohne Originalvorlage.

---

## 0. Abgleich mit Originaldokumenten

| Dokument | Verfügbar | Was übernommen wird |
|---|---|---|
| Alexandria Protocol v2.2 | ja (Repo `Alexandria-Protokoll`, PDF) | IV.2 „No single AI judges“; IV.6 kein Gesamtscore, keine Rangfolge; V.4 isolierte Parallelbewertung; V.5 Abweichungen nebeneinanderstellen, nicht verschmelzen; V.6 Cross-Reconstruction: „Unexplained dissent is inadmissible“; V.7/V.8 Ausgänge Konvergenz / stabile Ambiguität / formale Unentscheidbarkeit; Annahmen-Pflicht; Status-Mapping. |
| MIVP 2.1 | ja (PDF, `Alexandria-MIVP`) | Identität ≠ Vertrauenswürdigkeit (§6: „does not guarantee …“); Soft/Strong-Unterscheidung (§7) → hier: erklärte vs. technisch gewährleistete Eigenschaften. |
| Layer-9-Paper (SSRN 6694758) | ja (Upload) | §10.12 evidenzielle vs. soziale Stützung; §10.18 Diversitätsbedingung über Modellfamilien; §9 „LLMs are interfaces, not epistemic authorities“. |
| Anti-Delphi | **nur als Implementierung** (`Budget-Review`: `anti_delphi.py`, `docs/architecture.md` §6) | Unabhängige Arme sehen sich nicht; Befunde müssen auf Claim-IDs verweisen; kein Mehrheitsurteil; Arme gleicher Modellfamilie sind „Perspektivtrennung, keine behauptete Modellvielfalt“. |
| Methodenvererbung / epistemische Inzucht | **nicht gefunden.** In DESi v3.8–v3.11 gibt es nur *Kontext*-Vererbung („Vererbung ist ein Bestätigungs-, kein Substitutionsmechanismus“). | Das Prinzip ist sinngemäß übertragen (§4). Die konkrete Linienrechnung ist **[ZUSATZ]**. Falls es ein Originaldokument gibt, bitte nachreichen. |

## 1. Widersprüche zu bisherigen Entscheidungen

| # | Bisher (Phase 1 / CLAUDE.md / ARCHITECTURE.md) | Jetzt | Bewertung |
|---|---|---|---|
| W1 | `validate`/`seal` setzt nur ein Mensch. CLAUDE.md: „Do not add a path by which an LLM … validates“. | Den epistemischen Status **setzt niemand**. Er wird aus registrierten Prüfereignissen nach einem versionierten Regelwerk **abgeleitet**. LLM-Gutachten sind Eingaben. Der Mensch behält die administrative Hoheit (Zulassung, Verfahren öffnen/schließen, Freigabe, Verwerfen). | Bewusster Bruch. Die alte Regel vermischte Entscheidungshoheit und Fachprüfung. Die Grenze „LLM entscheidet nicht“ bleibt, verschiebt sich aber: Statt eines Menschen entscheidet ein deterministisches Regelwerk über dokumentierte Verfahren. CLAUDE.md wird angepasst. |
| W2 | Eine Achse `policy_state` (pending/validated/flagged/contested/sealed). | Vier getrennte Achsen: Lebenszyklus (`state`), epistemischer Status (abgeleitet), Prüfmerkmale (Bitmaske, abgeleitet), Freigabe (`release_state`, administrativ). | `policy_state`, `validate`, `seal`, `flag`, `unflag` entfallen. Das Journal enthält noch keine echten Daten, daher gibt es keine Migration. |
| W3 | Alexandria `SEALED` als Ziel. | Wird nicht verwendet. In Alexandria ist SEAL ein struktureller Gate-Entscheid (D.1–D.6), hier entspricht dem `validated` nach Regelwerk. Die *Freigabe* zur Verwendung oder Veröffentlichung ist ein eigener Verwaltungsakt. | Mapping in §5.3. |
| W4 | Diversitätsregel zählt jede LLM-Beteiligung, auch soziale Stützung. | Es zählen nur Gutachten, Modellfamilien einmal je Familie, Herleitungslinien statt Köpfe (§4). | Ersetzt. |
| W5 | „Alles LLM-Vermittelte ist `proposed`.“ | Gilt weiter für **Graphinhalt** (Claims, Links, Quellen). **Gutachten und Einwände** sind keine Graphinhalte, sondern Prüfereignisse und wirken sofort. | Ohne diese Ausnahme wäre reine LLM-Validierung (Auftrag 1, 6) unmöglich. Missbrauchsschutz: Einwände kann die Verwaltung mit Begründung als unzulässig abweisen (`dismiss_objection`, sichtbar); fachlich überstimmen kann sie nicht. |
| W6 | Budget-Review: „Anti-Delphi“ = Arme ohne gegenseitige Offenlegung. | Auftrag 3: Nach der Blindphase werden die Gutachten **offengelegt**, dann folgt gegenseitige Widerlegung. | Spannung: Offenlegung ist genau der Mechanismus, über den Delphi Konvergenz erzeugt (Herding). Gegenmaßnahmen: Erstgutachten bleiben eingefroren und sind die Basis jeder Unabhängigkeitsrechnung. Jede Änderung braucht eine Begründung. Der Auftrag lautet ausdrücklich Widerlegung, nicht Annäherung. Einstimmigkeit nach der Diskussion zählt für die Validierung nicht mehr als vorher. Kennzahlen machen Meinungswechsel ohne neues Argument sichtbar (§8). |
| W7 | Journal öffentlich in Git (Entscheidung des Nutzers). | Verblindung verlangt, dass Gutachter fremde Gutachten nicht sehen. | Solange Gutachtentexte im öffentlichen Journal stehen, ist Blindheit gegenüber einem LLM mit Webzugriff **nicht technisch gewährleistet**. Sie wird deshalb höchstens als `declared` geführt, außer ein Prüf-Harness mit isolierten Kontexten reicht das Gutachten ein (`enforced`). Commit-Reveal (nur Hash während der Blindphase) ist als spätere Option vorgesehen, nicht umgesetzt. |
| W8 | Variante A: menschliche Freigabe über GitHub-Issue-Kommentar. | Die Engine kann eine GitHub-Anmeldung nicht selbst prüfen. Jeder, der das Journal schreibt, könnte „actor = Mensch“ eintragen. | Jede Operation trägt `auth`. Ohne kryptographischen Nachweis ist der Wert `declared`. Erst die GitHub Action (eigener Schritt) signiert und liefert `verified`. Bis dahin sind alle menschlichen Akte als *erklärt* gekennzeichnet. Das Regelwerk kann `verified` verlangen (Parameter, derzeit aus). |
| W9 | Abgeleitete Werte nur bei der Abfrage. | Status und Merkmale werden nach jeder Operation in SQLite materialisiert, mit Übergangshistorie. | Bleibt deterministisch, weil Teil von `_apply`. Neu berechnet werden nur betroffene Claims, sodass der Aufwand nicht quadratisch wächst. |
| W10 | Offene Einwände als Annotation `X-n`. | Einwände sind eigene Objekte `O-n` mit Art, Schwere, Antworten und abgeleitetem Zustand. | Ersetzt. |

## 2. Trennung der vier Ebenen (Auftrag 1)

| Ebene | Wer | Wie | Gespeichert als |
|---|---|---|---|
| Administrative Entscheidungshoheit | Mensch (Kette nur aus Menschen) | `accept`, `reject`, `deprecate`, `open_review`, `advance_review`, `release`, `amend_source`, `set_ruleset`, `dismiss_objection`, `record_external_confirmation` | Journal-Operationen mit `auth` |
| Wissenschaftliche Begutachtung | LLMs **und/oder** Menschen als Gutachter | `submit_review`, `raise_objection`, `respond_objection`, `check_extraction` | `reviews`, `objections`, `assurance_events` |
| Epistemischer Status | niemand direkt | abgeleitet nach Regelwerk `rs-N` | `nodes.epistemic_status` + Gründe |
| Freigabe | Mensch | `release` (`internal` / `publication`) | `nodes.release_state` + Freigabeakt |

**Eine menschliche Freigabe ist nie eine Fachprüfung.** `HUMAN_REVIEWED` entsteht ausschließlich
aus einem *Gutachten* mit menschlichem Gutachter. Eine Veröffentlichungsfreigabe ohne Status
`validated` erfordert eine schriftliche Begründung (`override_reason`) und bleibt als
„ohne Validierung freigegeben“ sichtbar.

## 3. Verfahren: Blindphase → Offenlegung → Anti-Delphi → Abschluss (Auftrag 2, 3)

```
open_review (Mensch)            Paket wird deterministisch gebaut, gehasht, eingefroren
   │  phase = blind
   ├─ submit_review stage=initial   je Gutachter-Identität genau eins; muss packet_hash nennen
   │     • Rückgriff auf andere Gutachten-IDs → abgelehnt (blind_violation)
   │     • prior_exposure angegeben → independence = contaminated (zählt nicht als blind)
   │     • Lesezugriff auf fremde Gutachten-Inhalte → BlindViolation (Lese-API und Ansichten)
advance_review → anti_delphi (Mensch)   Offenlegung; kein neues Erstgutachten mehr
   ├─ submit_review stage=revision  revises = eigenes letztes Gutachten
   │     • muss auf JEDEN offenen Einwand anderer antworten (rebut | concede, mit Grund)
   │     • Urteils- oder Begründungsänderung ⇒ change_reason Pflicht; Frühere bleiben erhalten
   │     • neue Einwände erlaubt (stage = anti_delphi, für Kennzahlen getrennt gezählt)
advance_review → closed (Mensch)        Ergebnis: abgeleitet, kein Konsenszwang
```

- Das Paket **[ORIG Auftrag]** enthält Claim, Claim-ID, Annahmen, Scope, Definitionen (über
  `ABOUT` verknüpfte Konzepte), Quellen und Belegstellen inklusive Publikationsstatus,
  Eingangsdaten, Prüfauftrag und Regelwerksversion. `packet_hash = SHA256(kanonisches JSON)`.
- Ein Erstgutachten enthält: Urteil, Begründung, Methode, Herleitung
  (`own` | `adopted` + Herkunft | `none`), Schwachstellen, Gegenbeispiele, Unsicherheiten,
  Quellen bzw. Basis, Modellversion und Vorbefassung (`prior_exposure`). Es wird mit
  `body_hash` registriert und nie verändert.
- Urteile: `support`, `refute`, `undecided`, `insufficient_evidence`. `refute` verlangt mindestens
  einen Einwand oder ein Gegenbeispiel **[ORIG Alexandria V.6: kein unbegründeter Dissens]**.
- **Unabhängigkeitsstufen [ZUSATZ, angelehnt an MIVP Soft/Strong]:**
  `enforced` (eingereicht von einem registrierten Harness-Werkzeug mit isolierten Kontexten),
  `declared` (vom Menschen erklärt, z. B. „frischer Chat, nur das Paket“) und `contaminated`.
  Mehr als `declared` ist im iPad-Ablauf nicht erreichbar, und das wird so angezeigt.
- `BLIND_REVIEW_COMPLETED`: Blindphase beendet mit ≥ `min_blind_reviews` nicht kontaminierten
  Erstgutachten. `ANTI_DELPHI_COMPLETED`: Runde geschlossen, und **jeder** Erstgutachter hat in
  der Anti-Delphi-Phase revidiert. Die Phase findet auch bei Einstimmigkeit statt.

## 4. Modellfamilien und Herleitungslinien (Auftrag 4)

- Familien: `openai` (ChatGPT), `anthropic` (Claude, Claude Code), `google` (Gemini), erweiterbar
  (lokale Modelle, Joni). Menschliche Gutachter zählen als Familie `human`.
  Mehrere Instanzen einer Familie zählen einmal **[ORIG Layer-9 §10.18, Budget-Review]**.
  Die Familienzugehörigkeit gehosteter Modelle ist nur *erklärt* (MIVP `declared`).
- **Herleitungslinien [ZUSATZ]:** Die unterstützenden Endgutachten der Runde werden zu Linien
  zusammengefasst (Union-Find). Zwei Gutachten fallen in **eine** Linie, wenn
  1. sie zur selben Modellfamilie gehören, oder
  2. eines die Herleitung des anderen übernommen hat (`derivation.kind = adopted`,
     `from = V-n`), oder beide dieselbe fremde Herleitung übernehmen (gleiches `from`), oder
  3. keines selbst hergeleitet hat (`kind ≠ own`) und beide dieselbe Basis zitieren.
- **`SHARED_DEPENDENCY` [ZUSATZ]:** Es gibt eine Quelle oder Belegstelle, die in der Basis
  *aller* unterstützenden Gutachten vorkommt (≥ 2), oder Linien wurden über Übernahme bzw.
  Basis zusammengelegt. Eine gemeinsame Einzelquelle **blockiert** die Validierung, bis ein
  Gutachten vorliegt, das ohne diese Quelle auskommt. Drei Modelle, die derselben Quelle folgen,
  sind eine Herleitung.

## 5. Status und Prüfmerkmale (Auftrag 5, 6)

### 5.1 Prüfmerkmale (Bitmaske, abgeleitet, je Bit mit Belegliste)

| Bit | Merkmal | Art | Abgeleitet aus |
|---|---|---|---|
| 0 | LLM_REVIEWED | Verfahren | ≥ 1 Gutachten mit LLM-Gutachter |
| 1 | MULTI_FAMILY_REVIEWED | Verfahren | Gutachten aus ≥ 2 LLM-Familien |
| 2 | BLIND_REVIEW_COMPLETED | Verfahren | §3 |
| 3 | ANTI_DELPHI_COMPLETED | Verfahren | §3 |
| 4 | INDEPENDENT_DERIVATION | Ergebnis | nicht kontaminiertes Gutachten mit `derivation.kind = own` |
| 5 | COMPUTATION_REPRODUCED | Ergebnis | Gutachten mit `computation.reproduces = V-n`, `matches = true`, anderer Gutachter |
| 6 | HUMAN_REVIEWED | Verfahren | Gutachten, dessen Gutachter ein Mensch ist (Kette nur aus Menschen) |
| 7 | PEER_REVIEWED_SOURCE | Ergebnis (Quelle) | aktiver Belegpfad zu Quelle mit `publication_status = peer_reviewed` |
| 8 | EXTERNAL_EXPERT_CONFIRMED | Ergebnis | `record_external_confirmation verdict=confirm` (nur Mensch, mit Beleg) |
| 9 | EXPERIMENTALLY_SUPPORTED | Ergebnis | aktiver Beleg mit `evidence_kind = experimental` aus nicht zurückgezogener Quelle |
| 10 | OPEN_OBJECTION | Ergebnis | Einwand im Zustand `open` |
| 11 | SHARED_DEPENDENCY | Ergebnis | §4 |
| 12 | EXTRACTION_VERIFIED **[ZUSATZ]** | Verfahren | `check_extraction faithful` durch eine andere Identität als den Extraktor |

„Verfahren abgeschlossen“ und „Ergebnis positiv“ sind getrennt: Bits 0–3, 6 und 12 sagen nur,
dass geprüft wurde. Das Urteil steht in den Gutachten und im Status. Kein Bit lässt sich direkt
setzen. Steuerfelder wie `human_reviewed` oder `reviewer_kind` in LLM-Eingaben werden entfernt und
protokolliert.

### 5.2 Epistemischer Status (abgeleitet, Vorrang von oben nach unten)

| Status | Deutsch | Bedingung (Regelwerk rs-1) |
|---|---|---|
| `superseded` | überholt | Lebenszyklus `superseded` |
| `withdrawn` **[ZUSATZ]** | zurückgezogen | Lebenszyklus `deprecated` ohne Nachfolger (abgelehnter Vorschlag ≠ überholt) |
| `refuted` | widerlegt | ein Einwand der Schwere `critical` ist `sustained` |
| `needs_rereview` **[ZUSATZ]** | Neuprüfung nötig | Grundlage verloren: Annahme verworfen, `DERIVED_FROM`-Prämisse widerlegt oder überholt, Quelle der Basis nach Rundenschluss korrigiert oder zurückgezogen |
| `contested` | umstritten | offener Einwand ≥ `major`, aktiver `CONTRADICTS`/`CONTRADICTED_BY`, oder begründeter Dissens am Rundenende (Endurteil `refute`, Einwand offen) |
| `in_review` | in Prüfung | Runde in Phase `blind` oder `anti_delphi` |
| `validated` | nach Verfahren validiert | letzte geschlossene Runde erfüllt **alle** Bedingungen von §5.4 |
| `open_insufficient_evidence` | mangels Evidenz offen | Endurteile überwiegend `insufficient_evidence`, oder Einwand der Art `evidence_gap` sustained |
| `cross_model_checked` | modellübergreifend geprüft | ≥ 2 Familien mit unterstützendem Endurteil, Validierung aber nicht erreicht |
| `provisionally_supported` | vorläufig gestützt | ≥ 1 unterstützendes Gutachten oder Literatur-Stützung |
| `unchecked` | ungeprüft | sonst |

Die Gründe (welche Bedingung fehlt) werden mitgespeichert und bilden den **Validierungsbericht**.

### 5.3 Mapping auf Alexandria-Statusklassen

`validated` → VALIDATED; `contested` → STABLE_AMBIGUITY; `refuted`, `superseded`, `withdrawn` →
DEPRECATED; alle übrigen → UNVALIDATED. SEALED wird nicht vergeben (W3).

### 5.4 Validierungsbedingungen rs-1 (versioniert, als Parameter konfigurierbar)

1. Mindestens eine aktive Annahme (Alexandria X.4).
2. Blindphase abgeschlossen (≥ `min_blind_reviews` = 2) **und** Anti-Delphi abgeschlossen.
3. Alle Endurteile der Runde sind `support`. Ein einziges `refute`, `undecided` oder
   `insufficient_evidence` verhindert die Validierung. Mehrheit zählt nicht.
4. ≥ `min_families` = 2 Familien und ≥ `min_independent_lines` = 2 Herleitungslinien.
5. Keine gemeinsame Einzelquelle aller unterstützenden Gutachten (§4).
6. Kein offener Einwand ≥ `major` (minor bleibt als OPEN_OBJECTION sichtbar).
7. Evidenzbasis je Kategorie: EMPIRICAL braucht Literatur-Stützung (`lit_status = supported`)
   oder EXPERIMENTALLY_SUPPORTED. MODEL, SPECULATIVE und NORMATIVE brauchen
   INDEPENDENT_DERIVATION.
8. Optional `require_verified_human_auth` (für Variante A, derzeit aus).

Eine Runde bindet beim Öffnen die dann gültige Regelwerksversion. Neue Versionen
(`set_ruleset`) gelten nur für neue Runden.

### 5.5 Einwände

- Art: `counterexample`, `logical_gap`, `evidence_gap`, `scope`, `formal_error`, `extraction`,
  `shared_dependency`, `external_rejection`, `other`. Schwere: `minor`, `major`, `critical`
  (Gegenbeispiel standardmäßig `critical`).
- Zustand (abgeleitet): `withdrawn` (der Erheber zieht ihn zurück); `sustained`, wenn **alle**
  übrigen Gutachter der Runde zuletzt `concede` geantwortet haben (außerhalb einer Runde: alle, die
  geantwortet haben, mindestens einer); `dismissed` (administrativ unzulässig, mit Grund);
  sonst `open`. Gegen eine Widerlegung gibt es keinen Mehrheitsentscheid. Wird ein Einwand
  bestritten und nicht zurückgezogen, bleibt er offen. Das ist der dauerhaft gespeicherte Dissens.

## 6. Quellen und Extraktion (Auftrag 7)

- `source`: bibliografische Identität (Titel, Autoren, Jahr, Venue), `publication_status`
  (`peer_reviewed`, `preprint`, `published`, `retracted`, `unknown`), `version`, `doi`, `arxiv`.
- `evidence`: Belegstelle (`locator`, `page`), Originalaussage (`quote`), `evidence_kind`
  (`textual`, `experimental`, `computational`, `observational`).
- Ein extrahierter Claim ist mit `HAS_EVIDENCE` an die Belegstelle gebunden. Der Link merkt sich,
  wer extrahiert hat. Die Prüfung der Extraktion (`check_extraction`) muss von einer anderen
  Identität kommen. Ist sie `unfaithful`, entsteht ein Einwand der Art `extraction`.
- `amend_source` (Mensch): `erratum`, `correction`, `retraction`, `new_version`. Betroffene Claims
  werden neu abgeleitet. Ein bereits validierter Claim mit dieser Quelle in der Basis wird
  `needs_rereview`.
- Peer Review überträgt sich **nicht** auf extrahierte Claims. PEER_REVIEWED_SOURCE ist ein
  Herkunftsmerkmal, kein Prüfmerkmal des Claims. Ein widerlegter Claim behält seine Quelle und
  dieses Bit.

## 7. Hypothese vs. Lösungsweg (Auftrag 8) **[Struktur ZUSATZ]**

Neuer Knotentyp `attempt` (`T-n`) mit Ziel (Hypothese oder Frage), Methode, Annahmen, Ergebnis
(`success`, `failure`, `partial`, `inconclusive`), Ursache des Scheiterns, Reichweite des
negativen Ergebnisses und verbleibenden Alternativen. **Kein** Versuch ändert den Status seines
Ziels. Ein neuer Versuch mit gleichem Ziel und gleicher Methode wie ein dokumentierter
Fehlschlag bekommt den Hinweis `repeats: [T-…]` und wird für Kennzahlen gezählt. Die Abfrage
`dead_ends(target)` liefert die Sackgassen für Kontextpakete.

## 8. Forschungskennzahlen (Auftrag 11)

`metrics.py` wertet aus: Urteilsänderungen (mit Begründung, getrennt nach Familie), in der
Anti-Delphi-Phase entdeckte und später sustained Einwände, Reproduktionen, menschliche und
maschinelle Beiträge, externe Bestätigungen und wiederholte Fehlversuche. **Fehlerquoten** und
**Fehlerkorrelationen** werden nur gegen eine unabhängige Referenz berechnet. Als Referenz gilt
derzeit nur `record_external_confirmation`. Ohne Referenz liefert die Funktion `None` mit
Begründung, keine scheinbar objektive Zahl. Ergebnisse des eigenen Verfahrens (z. B. `refuted`)
sind keine unabhängige Referenz.

## 9. Journalereignisse und Testmatrix

Neue Operationen. Verwaltung (nur Mensch): `open_review`, `advance_review`, `release`,
`amend_source`, `set_ruleset`, `dismiss_objection`, `record_external_confirmation`.
Prüfereignisse (alle Identitäten): `submit_review`, `raise_objection`, `respond_objection`,
`check_extraction`, `record_attempt`. Entfallen: `validate`, `seal`, `flag`, `unflag`.

| Auftrag 10 | Test |
|---|---|
| 1 drei LLMs, gemeinsame Quelle | `test_review.py::test_shared_source_blocks_validation` |
| 2 Gegenbeispiel | `…::test_counterexample_conceded_refutes` / `…::test_counterexample_rebutted_stays_contested` |
| 3 Blick in fremdes Gutachten | `…::test_blind_phase_read_and_write_guards` |
| 4 Begründungsänderung | `…::test_revision_requires_change_reason_and_keeps_history` |
| 5 Freigabe ohne Prüfung | `…::test_release_is_not_a_review` |
| 6 Peer-Review-Fehler | `test_sources.py::test_peer_reviewed_source_can_still_be_wrong` |
| 7 Korrigierte Quelle | `…::test_correction_triggers_rereview` |
| 8 gleiche Aussage, anderer Scope | `…::test_same_statement_different_scope` |
| 9 Lösungsweg scheitert | `test_attempts.py::test_failed_attempt_leaves_hypothesis_open` |
| 10 LLM deklariert Menschenprüfung | `test_review.py::test_llm_cannot_declare_human_or_external_review` |
| 11 Voraussetzung verloren | `…::test_lost_assumption_triggers_rereview` |
| 12 deterministischer Rebuild | `test_journal.py::test_rebuild_reproduces_flags_and_status` |

## 10. Offen

- Originaldokumente zu Anti-Delphi und Methodenvererbung, falls vorhanden.
- Variante A konkret: GitHub Action mit Signaturschlüssel, Abbildung GitHub-Login → `I-n`.
- Commit-Reveal für echte Blindheit trotz öffentlichem Journal (W7).
- iPad-Ansichten und Pakete als Markdown (Blind-, Anti-Delphi-Paket, Einwände, Abhängigkeiten,
  Validierungsbericht). Die Bausteine liegen in `packets.py`, Generierung per Action folgt.
