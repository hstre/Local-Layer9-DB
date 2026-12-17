# ADR-0010 — Arbeitsvorrat aus dem Bestand: Prüfbarkeit, Methodenfindung, abgeleitete Aufgaben

Status: **umgesetzt (Fassung 1), Engine-Generation 6.** Datum: 2026-12-17.

Auftrag: „Layer 9: Vom Forschungsarchiv zum selbstständig arbeitenden Prüfverfahren“ (Nutzer,
2026-12-17). Darin ist die selbstständige Umsetzung, Dokumentation und Prüfung freigegeben.
Ergebnisse des realen Piloten gelten nur als Prüfvorschläge, nicht als fachliche Freigabe.

Es gelten ADR-0001 bis ADR-0009. Der eingefrorene Wirksamkeitstest (ADR-0008) bleibt unberührt.

## 1. Bestandsaufnahme und Reproduktion des Befunds

Grundlage ist der Kleinflaschen-Bestand in `data/` auf Stand `aadaf52`: 52 Claims, alle `MODEL`/`hypothesis`,
eingetragen über die Identität I-2 (ChatGPT, Extraktion) im Auftrag von I-1. Ich habe ihn in einer
isolierten Kopie geöffnet und den Cache neu aufgebaut.

| Befund des Gegenreviews | Reproduziert | Ursache im Code |
|---|---|---|
| 52 ungeprüfte Claims | ja: 52 × `unchecked` | richtig: Es gibt keine Prüfung. |
| 0 Aufgaben | ja: `tasks.list_tasks` liefert eine leere Liste | `tasks.derived_tasks` kennt nur fünf Auslöser: offene Blindrunde, ausstehende Revision, empirischer Claim ohne Literatur, `needs_rereview`, offener Branch. Für einen ungeprüften MODEL-Claim gibt es keine Regel. |
| Jury, obwohl mathematisch prüfbar | ja: `check_plan("C-48")` ergibt ohne Merkmale `primary`, mit `formal: true` ebenfalls `primary` (`no_method`) | (a) Die Formmerkmale werden nur vom Aufrufer übergeben und sind im Journal nirgends gespeichert. (b) Bei fehlender Methode fällt die Planung direkt auf die Jury zurück. |
| gleiches Ergebnis nach Rebuild | ja | richtig: Die Ableitung ist deterministisch. |

**Wie Methoden bisher gefunden werden.** Über `query.methods_for(kind)`, also über alle Methoden
einer Prüfart. Zwischen Claim und Methode gibt es keine Verbindung, nur `CONCERNS_METHOD` für
Aussagen *über* eine Methode.

**Was zwischen Claim, Methode und Planung fehlt.**
1. eine gespeicherte, begründete Zuordnung Claim → geeignete Prüfwege mit Reichweite;
2. eine explizite Verbindung Methode → Claim, die bisher nicht genutzt wurde (`TESTS` gibt es im
   Vokabular);
3. ein eigener Prüfgegenstand „Eignung der Methode“, der unabhängig von ihrem Autor beurteilt
   wird;
4. Regeln, die aus diesen Lücken Aufgaben machen.

**Wiederverwendet** (keine zweite Architektur):
- abgeleitete Aufgaben (ADR-0004 §3): nicht gespeichert; `task_claim` materialisiert sie, ein
  Ergebnis ist eine gewöhnliche Operation;
- `task_key` gegen Dubletten; `superseded`, sobald der Grund wegfällt;
- Ausschluss von Autoren bei prüfenden Aufgaben;
- Embargo eingefrorener Grundlagen;
- `assurance_events` für unabhängige Beurteilungen (wie `check_extraction`, `check_formalization`);
- die Methodenaussetzung aus ADR-0009 (Einwand `target: M-n`);
- `needs_rereview` bei geänderten Annahmen (gibt es schon: `rules._lifecycle_reasons`).

**Rückschau auf frühere Arbeiten** (Arbeitsregel):
- ADR-0004 §3.2 sah die Typen `DERIVATION`, `NUMERICAL_TEST` und `REPRODUCTION` vor, aber keine
  Auslöser dafür;
- ADR-0009 §5 E7 vermerkt selbst, dass die Planung die Formmerkmale vom Aufrufer liest (§10);
- DESi und Doktores folgen der Leitregel „LLM für Sprache, Regeln für Logik“: Ein Modell darf die
  Zuordnung *vorschlagen*, die Aufgaben folgen aus Regeln;
- ein früherer fehlgeschlagener Ansatz zur automatischen Prüfbarkeitserkennung ist nicht
  dokumentiert. Ich habe keinen gefunden.

## 2. Entscheidung

### E1 Prüfbarkeitszuordnung (`classify_check`, Präfix `Z`)

Neue Vorschlagsoperation. Jede Identität darf sie ausführen; sie hat **keine epistemische
Wirkung**. Sie hält fest, welche Prüfwege für einen Claim sachlich in Frage kommen, mit
Begründung und Reichweite.

```json
{"target": "C-48",
 "routes": [{"route": "symbolic_derivation", "reach": "general",
             "reason": "Spur einer festen Gruppenwirkung auf endlichdimensionalen Darstellungen",
             "domain": "SO(9)-Darstellungen 44, 84, 128; ein Gruppenelement"}],
 "features": {"formal": true, "finite_domain": true},
 "formalization": "tr_{Sym^2_0 V}(R) = 28, ...",
 "unclear": null, "assumptions_incomplete": null, "scope_unclear": null}
```

**Prüfwege (`vocab.ROUTES`).** Jeder Weg ist einer Prüfart aus ADR-0009 zugeordnet. Die
Reichweite ist durch die Prüfart begrenzt (`vocab.KIND_SCOPES`).

| Weg | Prüfart | höchste Reichweite |
|---|---|---|
| `formal_proof` | formal_proof | general |
| `symbolic_derivation` | symbolic | general |
| `finite_enumeration` | enumeration | general (nur über einen erklärten endlichen Bereich) |
| `numerical_reproduction` | numerical | instance |
| `numerical_sample` | numerical | bounded, **nie** general |
| `analytic_counterexample` | symbolic | bounded (wirkt nur widerlegend, über `check_witness`) |
| `empirical_test` | empirical_data | sample |
| `source_check` | source_check | provenance |
| `expert_review` | expert_review | judgement |
| `anti_delphi` | anti_delphi | judgement |

- `unclear` (mit Begründung) statt `routes` heißt: Die Prüfbarkeit ist offen. Die
  Klassifikationsaufgabe bleibt bestehen.
- `assumptions_incomplete` und `scope_unclear` (jeweils mit Begründung) erzeugen eigene Aufgaben.
- `formalization` ist eine vorgeschlagene formale Fassung. Ihre Treue wird erst über
  `check_formalization` an einer Prüfung beurteilt.
- Ein LLM darf klassifizieren. Gezählt wird die jeweils letzte Zuordnung je Identität.
- Die Zuordnung eines Claim-Autors schließt die Klassifikationsaufgabe nicht. Dafür braucht es
  mindestens eine Zuordnung einer anderen Identität, damit der Autor die strengen Wege nicht
  selbst ausschließen kann.

### E2 Methodenfindung über `TESTS` und Methodenbewährung (`examine_method`)

- **Methode → Claim:** Eine Methode gilt für einen Claim als gefunden, wenn sie (oder eine
  neuere Fassung über `SUPERSEDES`) mit `TESTS` auf ihn verweist. Die Verbindung zu setzen ist
  das Ergebnis der Aufgabe `METHOD_DEVELOPMENT` („suchen oder entwickeln“). Der Prüfplaner nennt
  Methoden derselben Art nur als *Kandidaten*, nie als passende Methode.
- **Beschreibung einer Prüfmethode (gen ≥ 6, optional, aber geprüft, wenn angegeben):**
  - `principle` (mathematisches Prinzip);
  - `inputs`, `outputs`;
  - `routes` (geeignete Prüfwege, ⊆ `vocab.ROUTES`, passend zur Prüfart);
  - `location` {`repo`, `commit`, `path`}. Der Name `origin` ist in der Aufgabenschicht
    ein geschütztes Feld und wird entfernt, daher `location`.

  Hinzu kommen Datei und Hash im bestehenden `artifact`, Voraussetzungen und Grenzen (bereits
  Pflicht, ADR-0009 E1). Abhängigkeiten zwischen Methoden laufen über `SUPERSEDES` und über
  Claims mit `CONCERNS_METHOD`.
- **Eignung als eigener Prüfgegenstand: `examine_method`.**
  - Payload: {`method`, `verdict`: `fit` | `unfit`, `reason`, `scope`}.
  - Prüfen muss eine Identität, die nicht Autor der Methode ist.
  - `unfit` erhebt einen Einwand gegen die Methode (`target: M-n`). Damit greift die
    Methodenaussetzung aus ADR-0009 (beide Wirkungen ausgesetzt).
- **Prüfstatus einer Methode** (abgeleitet, `query.method_status`): `unexamined`, `examined`
  (mindestens ein unabhängiges `fit`, kein `unfit` offen), `disputed`, `suspended`, `withdrawn`.
- **Keine Selbstbestätigung einer Methode (gen ≥ 6):**
  - `record_check` wird abgelehnt, wenn der Ziel-Claim eine Aussage über eben diese Methode ist
    (`CONCERNS_METHOD` auf die Methode oder eine Fassung derselben Kette).
  - `examine_method` durch den Autor der Methode wird abgelehnt.
- **Ungeprüfte Methode, keine Validierung (gen ≥ 6):** `verifies` (also `FORMALLY_VERIFIED`)
  verlangt zusätzlich, dass die Methode der Prüfung `examined` ist. Die Widerlegung bleibt bei
  den Bedingungen aus P1: Dort prüft eine unabhängige Identität den Zeugen selbst
  (`check_witness`). Prüfungen der Generation 5 behalten ihre Regel; dafür wird `gen` an der
  Prüfung gespeichert.

### E3 Abgeleitete Aufgaben aus dem Zustand

Die vorhandene Ableitung in `tasks.derived_tasks` wird erweitert; nichts wird gespeichert. Jede
Aufgabe hat einen sachlichen Grund (`reason`), einen Schlüssel aus (Typ, Ziel, Version,
Eingabe) und verschwindet, sobald der Grund erledigt ist. Ist sie schon übernommen, wird sie
`superseded`. Ändert sich die Eingabe, entsteht eine neue Aufgabe.

| Situation (Auftrag §4) | Aufgabe | Auslöser (deterministisch) | Ergebnis-Operation |
|---|---|---|---|
| ungeprüfter Claim | `CHECK_CLASSIFICATION` | aktiver Claim ohne wirksame Zuordnung (keine einer Nicht-Autorin; oder alle `unclear`) | `classify_check` |
| fehlende/unvollständige Annahmen | `ASSUMPTION_REVIEW` | keine aktive Annahme, oder letzte Zuordnung meldet `assumptions_incomplete` | `create`, `link`, `claim`, `raise_objection` |
| unklarer Gültigkeitsbereich | `SCOPE_CLARIFICATION` | kein Scope, `scope_unclear` gemeldet, oder offener Einwand der Art `scope` | `claim`, `annotate`, `raise_objection` |
| fehlende Belegstelle | `EVIDENCE_LOCATION` | kein `HAS_EVIDENCE` | `create`, `link` |
| ungeprüfte Extraktion | `EXTRACTION_CHECK` | `HAS_EVIDENCE` mit `extracted_by`, ohne `check_extraction`; Extraktor ausgeschlossen | `check_extraction` |
| fehlende Formalisierung | `FORMALIZATION` | formaler Weg zugeordnet, keine Formalisierung (Zuordnung oder Prüfung) | `classify_check` |
| fehlende Prüfmethode | `METHOD_DEVELOPMENT` | deterministischer Weg zugeordnet, keine `TESTS`-Methode dieser Art | `create`, `link` |
| vorhandene, ungeprüfte Methode | `METHOD_EXAMINATION` | Methode mit Prüfart, `TESTS` auf einen Claim, Status `unexamined`; Autor ausgeschlossen | `examine_method` |
| Methode da, noch keine Prüfung | `RUN_CHECK` | `TESTS`-Methode, die nicht ausgesetzt ist, ohne Prüfung damit | `record_check` |
| ausstehende Reproduktion | `CHECK_REPRODUCTION` | Prüfung `documented`, ohne gültige Reproduktion; Prüfungs- und Claim-Autoren ausgeschlossen | `record_check` |
| fehlende unabhängige Herleitung | `INDEPENDENT_DERIVATION` | alle tragenden Prüfungen aus einer Methodenkette oder von einer Identität | `record_check`, `create`, `link` |
| widersprüchliche Ergebnisse | `CHECK_CONFLICT` | `holds` und `witness_against` am selben Claim | `raise_objection`, `check_witness`, `annotate` |
| geänderte Voraussetzungen | `REASSESSMENT` (vorhanden) | `needs_rereview`, auch durch zurückgezogene oder ersetzte Annahmen | wie bisher |
| veraltete Prüfung | `STALE_CHECK` | die Methode der Prüfung wurde zurückgezogen oder hat eine neuere Fassung | `record_check` |
| offene Forschungsfrage | `OPEN_QUESTION` | aktive Frage ohne `ANSWERS`; gescheiterte Wege im Paket | `claim`, `link`, `record_attempt`, `create` |

**Reihenfolge statt Verteilung.** Die nachgelagerten Aufgaben entstehen erst, wenn die
vorgelagerte erledigt ist: Formalisierung und Methode erst nach der Zuordnung, die Prüfung erst
mit Methode, die Reproduktion erst nach der Prüfung. Niemand verteilt. Wer eine Aufgabe übernehmen
darf, ergibt sich aus den Ausschlüssen.

**Blindheit.**
- Eingefrorene Claims erzeugen keine dieser Aufgaben.
- Das Paket einer Reproduktion enthält Methode und Eingabe, nicht das Ausgabe-Hash der
  Originalprüfung.
- Das Paket einer unabhängigen Herleitung nennt nur die zu meidende Methodenkette, keine
  Ergebnisse.
- Grenze im Vertrauensmodus: Das Journal ist öffentlich. Wer will, kann das Original-Hash lesen.
  Das ist dokumentiert, nicht technisch verhindert (§4).

### E4 Prüfplanung liest die Zuordnung

`check_plan` liest die gespeicherten Zuordnungen. Explizit übergebene Merkmale überschreiben sie
wie bisher. Neu sind drei Regeln:
- **Nicht klassifiziert →** Jury `not_planned`, nächster Schritt `CHECK_CLASSIFICATION`.
- **Deterministischer Weg ohne Methode →** Jury `not_planned`, nächster Schritt
  `METHOD_DEVELOPMENT`. Das Fehlen einer Methode ist **kein** Grund für eine Jury.
- **Jury als Hauptverfahren** nur, wenn die Zuordnung ausschließlich Urteilswege
  (`expert_review`, `anti_delphi`) enthält oder kein deterministischer Weg sachlich passt.

### E5 Arbeitsübersicht `WORK_QUEUE.md`

Erzeugt mit `python -m layer9db --home data queue --out WORK_QUEUE.md`. Es ist eine abgeleitete Ansicht; maßgeblich
bleibt das Journal. Die Übersicht nennt:
- je Aufgabe Grund, Vorarbeiten, verfügbare Methoden und Ausschlüsse;
- was vor der eigenen Blindprüfung sichtbar sein darf;
- den genauen Weg zum Einreichen;
- den Journalstand (Kopf-Hash), aus dem sie erzeugt wurde.

Der Workflow `work-queue.yml` erzeugt sie bei jedem Push, der `data/journal` ändert, neu und
committet sie. Das kostet nichts und ruft kein Modell auf.

## 3. Was ausdrücklich nicht gebaut wird

- keine Zuteilung an bestimmte Modelle, keine festen Rollen;
- kein Gesamtvertrauenswert, keine Rangfolge der Claims nach „Wahrheit“;
- keine automatische Klassifikation durch ein Modell in der Engine: Modelle klassifizieren als
  Teilnehmer;
- keine zusätzliche Authentifizierung: Vertrauensmodus wie bisher, Identitäten `declared`;
- kein bezahlter Modellaufruf; kein Versand von Forschungsdaten an Anbieter.

## 4. Grenzen

- Der Grund „unvollständige Annahmen“ ist nur erkennbar, wenn ihn jemand meldet (Zuordnung oder
  Einwand) oder wenn gar keine Annahme vorhanden ist. Eine Regel kann Vollständigkeit nicht
  feststellen.
- Ob eine `TESTS`-Verbindung sachlich passt, beurteilt `examine_method` und gegebenenfalls ein
  Einwand, nicht die Engine.
- Der Blindschutz bei Reproduktionen ist organisatorisch (Paketinhalt), nicht kryptographisch.
- Zwei Implementierungen desselben Verfahrens zählen nicht als unabhängige Herleitungen. Die
  Engine erkennt das nur über Methodenkette und Methoden-Hash. Zwei *verschiedene* Methoden mit
  denselben Modellannahmen sind ebenfalls nicht unabhängig im strengen Sinn; das muss in den
  Voraussetzungen der Methoden stehen.

## 5. Umsetzung und Prüfung

### 5.1 Umsetzung

| Teil | Wo |
|---|---|
| E1 Prüfbarkeitszuordnung | `engine._op_classify_check`, Tabelle `classifications`, `query.checkability`, `access.visible_classifications` |
| E2 Methoden, Bewährung, Selbstbestätigung | `engine._op_examine_method`, `_check_method_description` (Feld `location`), `rules.method_lineage` / `method_examination`, `query.methods_testing` |
| E3 Aufgaben | `tasks.research_tasks` (aus `derived_tasks`), jede Aufgabe mit `reason` |
| E4 Prüfplanung | `research/check_plan.py` |
| E5 Arbeitsübersicht | `work_queue.py`, `python -m layer9db --home data queue`, `.github/workflows/work-queue.yml`, `WORK_QUEUE.md` |
| Generation | `ENGINE_GENERATION = 6`; `checks.gen`. Ab 6 gilt: Prüfung refused, wenn der Claim die eigene Methode betrifft; `verifies` nur mit geprüfter Methode. Ältere Journale laufen unverändert ab. |

### 5.2 Abweichungen vom Entwurf

1. **REASSESSMENT bei vorgeschlagenen Annahmen-Verknüpfungen.**
   - Befund: `_lost_foundation` folgt nur aktiven `DEPENDS_ON`-Verknüpfungen. Die importierten
     Verknüpfungen sind `proposed`.
   - Folge: Eine veraltete Annahme hätte keinen Claim markiert.
   - Lösung: `research_tasks` erzeugt in diesem Fall eine REASSESSMENT-Aufgabe.
   - Die Ableitungsregel bleibt unverändert, damit alte Journale gleich ablaufen. Der Status
     wird also nicht `needs_rereview`, nur die Aufgabe entsteht.
2. **INDEPENDENT_DERIVATION** entsteht, wenn alle tragenden Prüfungen aus *einer Methodenkette
   oder von einer Identität* stammen.
   - Anlass: Der Pilot hat zwei Prinzipien, aber denselben Autor.
3. **`location` statt `origin`.** `origin` ist ein kontrolliertes Feld und würde entfernt.
4. **Planer-Tests umgeschrieben.**
   - Alte Semantik: ohne Methode Jury primär.
   - Neue Semantik (E4): ohne Zuordnung oder verknüpfte Methode `not_planned` mit nächstem
     Schritt. Bewusste Änderung, nicht stillschweigend.
5. **Kein Grund „Beleg fehlt“ für die 52 Claims.** Alle importierten Claims haben einen
   Belegort. Die Aufgabe EVIDENCE_LOCATION ist synthetisch getestet.

### 5.3 Prüfung

- `tests/test_work_queue.py` (17 Tests). Er deckt die Abnahmekriterien §11 ab:
  - 52 Claims ergeben einen begründeten Vorrat ohne Duplikate;
  - der Vorrat ist nach einem Rebuild identisch;
  - eine fehlende Methode ergibt eine Entwicklungsaufgabe;
  - eine geänderte Annahme ergibt eine Neubewertung;
  - eine Stichprobe erreicht nie den allgemeinen Status;
  - eine ungeprüfte Methode verifiziert nicht;
  - keine Selbstbestätigung einer Methode;
  - erledigte Aufgaben schließen;
  - Blindphasen bleiben geschützt;
  - `WORK_QUEUE.md` ist deterministisch und blendet blinde Claims aus.
- `tests/test_kleinflasche_pilot.py` (5) und `tests/test_kleinflasche_survey.py` (3) rechnen
  die Pilotwege nach. Sie wenden die Vorschläge auf eine Kopie von `data/` an und prüfen, dass
  kein Status sich ändert und `data/` unberührt bleibt.
- Gesamt: 365 Tests grün, `ruff` sauber, `data/` verifiziert (187 Operationen).

### 5.4 Ergebnis auf den echten Daten (Kopie, nichts angewandt)

| Stand | Aufgaben |
|---|---|
| vorher | 0 |
| mit Gen 6, unverändertes Journal | 108: CHECK_CLASSIFICATION 52, EXTRACTION_CHECK 52, OPEN_QUESTION 4 |
| nach Pilotvorschlag | zusätzlich CHECK_REPRODUCTION 8, INDEPENDENT_DERIVATION 4, METHOD_EXAMINATION 2; CHECK_CLASSIFICATION 48 |
| nach Klassifikationsvorschlag für die übrigen 48 (nach Korrektur F-13) | CHECK_CLASSIFICATION 4, METHOD_DEVELOPMENT 66, FORMALIZATION 45, SCOPE_CLARIFICATION 7 |

Die 66 Entwicklungsaufgaben sind zum Teil scheinbar: Für viele Claims gibt es Skripte der
Quelle (`docs/findings/kleinflasche_methoden.md`). Sie sind aber nicht per `TESTS` verknüpft,
weil die Zuordnung meist nur erschlossen ist. Sie zu verknüpfen wäre ein eigener Vorschlag.

### 5.5 Korrektur nach Gegenreview (F-13)

- **Befund (ChatGPT):** C-21 war nur als Zählkonvention mit Fachbegutachtung klassifiziert.
- **Quelle:** In Teil II folgt die Division durch ⟨i_*(B²)⟩ aber aus dem Differential d₂ der
  Leray–Serre-Folge (Satz `trans`, Korollar `cor`, mit Beweis); die Formel
  N_E = N_L/|⟨i_*(B²)⟩| steht im Text.
- **Korrektur:**
  - `symbolic_derivation` (general) ist jetzt der primäre Weg;
  - `expert_review` bleibt nur ergänzend für die Frage, ob N_E die physikalisch gemeinte Zählung
    ist. Teil II legt die Pfadintegral-Normierung ausdrücklich nicht fest.
- **Folge für die Tabelle:** Die Jury-Spalte unterscheidet jetzt „ja“ (kein deterministischer
  Weg) und „ergänzend“. Einziger reiner Urteilsfall ist C-10. Ein Regressionstest hält das fest.
- **Lehre:** Die Entscheidung, ob eine Aussage eine Jury braucht, ist selbst eine prüfbare
  Leistung eines Modells. Hier war sie falsch, weil ich die Klassifikation aus dem Claim-Text
  abgeleitet habe statt aus der Quelle.

### 5.6 Korrektur F-11 / F-12 (Generation 7)

- **Befund (Gegenreview):** Aufgabenergebnisse wurden nur am Ziel-Claim abgeglichen. Eine andere
  Methode, eine andere Prüfung oder eine andere Frage konnte eine Aufgabe erledigen.
- **Korrektur:**
  - `tasks.result_mismatch` gleicht vor dem Journaleintrag ab, was die Aufgabe nennt.
  - `tasks.result_ops` ist generationsabhängig: OPEN_QUESTION nur noch `link` und
    `record_attempt`, INDEPENDENT_DERIVATION nur noch `record_check`.
- **Details und Tests:** `docs/findings/f11_f12_task_result_match.md`.
- **Klassifikationsvorschlag nach der Korrektur** (isolierte Kopie des Journals mit 210
  Operationen, nicht angewandt):
  - Alle 52 Claims bleiben `unchecked`.
  - Keine CHECK_CLASSIFICATION mehr.
  - Neu: FORMALIZATION 45, METHOD_DEVELOPMENT 66, SCOPE_CLARIFICATION 7 (C-1, C-4, C-9, C-13,
    C-35, C-37, C-52).
  - Unverändert: CHECK_REPRODUCTION 8, INDEPENDENT_DERIVATION 4, METHOD_EXAMINATION 2,
    EXTRACTION_CHECK 52, OPEN_QUESTION 4.

### 5.7 Korrektur F-14 und Aufgaben für Routen ohne Methode (Generation 8)

- **Grundsatz:** Ein Bedarf verschwindet nur durch den Zustand, nie durch die Erledigung einer
  Aufgabe.
  - Ein fortbestehender Bedarf erscheint mit den früheren Ergebnissen als Vorarbeit erneut.
  - Vorgeschlagene Antworten halten eine Frage offen, bis sie angenommen sind.
  - STALE_CHECK schließt über den Zustand.
- **Neue Aufgaben:**
  - REVIEW_ROUND ist ein nicht übernehmbares Angebot an die Verwaltung. Ergänzend zu einem
    deterministischen Weg hat es niedrigere Priorität. Es löst keinen Modellaufruf aus.
  - SOURCE_CHECK schließt durch unabhängige belegende Unterstützung oder einen Einwand.
- **Details:** `docs/findings/f14_persistent_needs.md`.

### 5.8 Korrektur F-15 (gegenwärtig gültige Beziehungen)

- **Grundsatz:** Der Arbeitsvorrat liest nur gegenwärtig gültige Beziehungen
  (`tasks._link_live`, `_node_live`). Abgelehnte Links, zurückgezogene Quellen, Belegstellen und
  Claims sowie zurückgezogene oder verworfene Einwände zählen nicht mehr.
- **F-15b (Generation 9, vom Nutzer freigegeben):** Dieselbe Lücke in der Statusregel ist
  behoben.
  - Ab Generation 9 zählen zurückgezogene Quellen und Belegstellen nicht mehr
    (`query.lit_status`, `support_counts`).
  - Verbleibende gültige Belege werden nach den bestehenden Regeln bewertet.
  - Entfällt die tragende Grundlage, erhält der Claim `needs_rereview` (`rules._withdrawn_basis`
    in `_lost_foundation`).
  - Der Verlust eines Belegs widerlegt nie.
  - Zurückziehungen aus älteren Generationen werden nicht erfasst, historische Journale laufen
    unverändert nach.
- **Details:** `docs/findings/f15_current_relations.md`.
