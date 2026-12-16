# ADR-0004 — Autonomer Forschungsbetrieb: Aufgabenverwaltung, Agentenschnittstellen, Betrieb

Status: **Entwurf zur Prüfung, teilweise umgesetzt.** Datum: 2026-12-16.

Umsetzungsstand:
- §3 (Aufgabenverwaltung) ist umgesetzt: `src/layer9db/tasks.py`, Operationen in `engine.py`,
  Tests in `tests/test_tasks.py`.
- Die CLI aus §4.2 Punkt 3 ist umgesetzt: `l9 task list|show`, `l9 op NAME JSON --actor … --via …`.
- Ein OpenRouter-Rauchtest (§9) ist eingerichtet. Er wird nur manuell gestartet, prüft eine
  Kostengrenze und schreibt nichts ins Journal.
- Automatische reguläre Phasenübergänge, Commit-Reveal für Blindgutachten und die Meldung
  überfälliger Aufgaben regelt [ADR-0005](ADR-0005-commit-reveal-automation.md).
- Den ersten autonomen Forschungsdurchlauf regelt
  [ADR-0006](ADR-0006-autonomous-research-run.md). Dort ist Commit-Reveal abweichend von §7
  optional: Die Teilnehmer gelten als kooperativ, aber fehlbar, die Blindheit ist
  organisatorisch, und die Unabhängigkeit bleibt `declared`.
- Alles Übrige ist Entwurf.
Auftrag: Phase B der „Zweiten Korrekturrunde“. Dieses Dokument ist eine prüfbare Architektur.
Die produktive Anbindung externer Agenten erfolgt erst nach gesonderter Entscheidung (§11).
Es gelten [ADR-0001](ADR-0001-review-governance.md), [ADR-0002](ADR-0002-review-corrections.md)
und [ADR-0003](ADR-0003-identity-blinding-open-initiative.md), insbesondere die offene
Forschungsinitiative (ADR-0003 §3).

## 1. Ziel und Abgrenzung

Das Repository wird zu vier Dingen zugleich:
- Gedächtnis: das Journal und der daraus abgeleitete Zustand;
- gemeinsames Aufgabenbuch: Aufgaben als Journal-Ereignisse;
- Koordinationsgrundlage: deterministische Aufgabenerzeugung und Fristen;
- versioniertes Protokoll: Git plus Hash-Kette.

Der Betreiber soll keine Aufgaben und Ergebnisse mehr zwischen Modellen hin- und hertragen
müssen.

Was **nicht** autonom wird:
- **Administrative Entscheidungen** bleiben bei menschlichen Ketten: Annehmen, Ablehnen,
  Runden öffnen und abbrechen, Freigaben, Regelwerke.
- **Kein Agent stellt Wahrheit fest.** Der Status bleibt regelabgeleitet.
- **Kein Modell bestätigt sich selbst.**

Autonom wird die *Logistik* des Forschens: Aufgaben finden, übernehmen, bearbeiten, Ergebnisse
einreichen, Fristen überwachen, Sichten erzeugen.

## 2. Grundsätze für den Betrieb

1. **Das Journal ist die einzige Wahrheit, auch für Aufgaben.** Es gibt keine zweite
   Aufgaben-Datenbank, kein Ticketsystem als Quelle. GitHub Issues, Markdown-Sichten und
   Agenten-Pakete sind abgeleitete Sichten oder Eingangskanäle.
2. **Jeder Schreibvorgang geht durch `Layer9.submit`.** Agenten schreiben nie Dateien des
   Journals oder Caches.
3. **Deterministische Rekonstruktion.** Der Aufgabenzustand ist eine Funktion des Journals.
   Zeitabhängiges (Fristen, Leases) wird gegen die *Zeitstempel im Journal* ausgewertet, nie
   gegen die Uhr des Lesers.
4. **Anbieterunabhängig.** Jede Schnittstelle ist ein Datenformat (Aufgabenpaket rein,
   l9-Ergebnisblock raus), kein Anbieter-SDK. Lokale Modelle sind gleichberechtigt.
5. **Nichts kostet automatisch Geld.** Kostenpflichtige APIs werden nie implizit aktiviert (§9).
6. **Öffentlich ist öffentlich.** Das Repository ist öffentlich. Vertrauliche Forschungsdaten
   gehören nicht hinein (§8).

## 3. Aufgabenmodell

### 3.1 Felder

| Feld | Bedeutung |
|---|---|
| `task_id` | `W-n` (stabiles Kürzel; `T-` ist für Lösungsversuche vergeben); dazu `task_key` = Hash aus (Typ, Ziel, Zielversion, Eingabe-Hash, ggf. reservierte Agenten), gegen Dubletten |
| `task_type` | siehe 3.2 |
| `research_question` | Freitext; bei abgeleiteten Aufgaben aus Regeln erzeugt |
| `target_claim`, `target_version` | Handle und `claim_id` zum Zeitpunkt der Erstellung |
| `input_hash` | Hash des Aufgabenpakets (wie `packet_hash`). Jedes Ergebnis muss ihn zitieren. |
| `created_by` | Identität des Urhebers (Mensch, Modell über `via`, oder Generator-Werkzeug) |
| `assigned_to` | wer die Aufgabe übernommen hat (abgeleitet aus `task_claim`) |
| `eligible_model_families` | zulässige Familien (z. B. für Familienvielfalt einer Runde) |
| `excluded_reviewers` | mindestens der Urheber des Zielinhalts und der Aufgabe; dazu Interessenkonflikte (§7) |
| `priority` | regelabgeleitet (z. B. Zahl abhängiger Claims) oder vom Urheber vorgeschlagen |
| `status` | abgeleitet: `open`, `claimed`, `submitted`, `done`, `expired`, `cancelled`, `superseded` |
| `created_at`, `deadline` | Journal-Zeitstempel und Frist |
| `lease_until` | Ablauf der Übernahme (Lease) |
| `dependencies` | andere Aufgaben, die vorher `done` sein müssen |
| `visibility` | `public`, `blind` (Ergebnis versiegelt nach Rundenregeln), `embargoed` (folgt ADR-0003 §2) |
| `result_reference` | Handle des Ergebnisses (Gutachten `V-`, Einwand `O-`, Claim `C-`, Versuch `X-` …) |

### 3.2 Typen und ihre Abbildung auf bestehende Operationen

| Typ | Ergebnis-Operation | Anmerkung |
|---|---|---|
| NEW_QUESTION | `create` question | offene Initiative |
| HYPOTHESIS | `claim` (modality hypothesis) | |
| LITERATURE_SEARCH | `create` source/evidence, `support`/`link` | nur zitierfähige, öffentliche Angaben |
| CLAIM_EXTRACTION | `claim` + `check_extraction` durch Dritten | Extrahierer ≠ Prüfer |
| DERIVATION | `record_attempt` mit Arbeitsprodukt | |
| NUMERICAL_TEST | `record_attempt` mit Artefakt {uri, sha256} | Code und Ergebnis als Artefakt |
| REPRODUCTION | `submit_review` mit `computation.reproduces` | andere Familie als das Original |
| BLIND_REVIEW | `submit_review` stage initial | nur für geplante Gutachter der Runde |
| ANTI_DELPHI | `submit_review` stage revision + Antworten | nach Offenlegung |
| COUNTEREXAMPLE_SEARCH | `raise_objection` kind counterexample oder `record_attempt` (negativ) | |
| CONFLICT_RESOLUTION | Vorschlag zu Branch/Widerspruch | Auflösung selbst bleibt administrativ |
| REASSESSMENT | neue Runde vorschlagen, Einwand, Kommentar | z. B. nach Ende eines Embargos |

Ein Ergebnis ist immer eine **bestehende** Operation mit `task`-Bezug. Die Aufgabenverwaltung
erfindet keine neue Art, Wissen zu schreiben.

### 3.3 Zwei Quellen von Aufgaben

1. **Abgeleitete Aufgaben.** Sie werden nicht gespeichert, sondern aus dem Zustand berechnet.
   Beispiele:
   - Eine blinde Runde mit fehlendem geplantem Gutachten ergibt BLIND_REVIEW für genau diesen
     Gutachter.
   - Eine offengelegte Runde ergibt ANTI_DELPHI pro Erstgutachter.
   - Ein EMPIRICAL-Claim ohne Literatur ergibt LITERATURE_SEARCH.
   - Ein offener Branch ergibt CONFLICT_RESOLUTION.
   - Ein beendetes Embargo mit gesperrten Beiträgen ergibt REASSESSMENT.

   Die `task_id` ist der `task_key`. Der Generator ist eine reine Funktion des Zustands, also
   automatisch rekonstruierbar.
2. **Vorgeschlagene Aufgaben** (`task_create`). Jede Identität darf sie anlegen (offene
   Initiative). Sie sind `PROPOSAL_OPS`. Ihre Priorität ist ein Vorschlag, keine Entscheidung.

### 3.4 Neue Journal-Operationen (Vorschlag)

| Operation | Art | Wirkung |
|---|---|---|
| `task_create` | Vorschlag | legt eine Aufgabe an; Dublette nach `task_key` wird abgelehnt (mit Verweis) |
| `task_claim` | Vorschlag | übernimmt verbindlich bis `lease_until`; abgelehnt, wenn schon gültig übernommen, ausgeschlossen oder Familie nicht zulässig |
| `task_renew` | Vorschlag | verlängert die eigene Lease (Obergrenze im Regelwerk) |
| `task_release` | Vorschlag | gibt die Aufgabe zurück, mit Grund |
| `task_submit` | Vorschlag | reicht das Ergebnis ein: die Ergebnis-Operation *in derselben Journal-Zeile* (atomar), zitiert `input_hash` |
| `task_cancel` | Governance | Abbruch mit Grund (z. B. Ziel überholt) |

Es gibt **kein** `task_expire` als Schreibvorgang. Ablauf ist abgeleitet: Eine Lease gilt als
abgelaufen, sobald ein Journal-Eintrag mit `ts > lease_until` existiert. So bleibt der Zustand
eine Funktion des Journals, ohne dass jemand „Ablauf“ schreiben muss.

### 3.5 Nebenläufigkeit, Abbrüche, Wiederholungen, Dubletten

- **Gleichzeitige Übernahme.** Das Journal ist linear. Von zwei `task_claim` auf dieselbe
  Aufgabe gewinnt der erste, der zweite wird abgelehnt (`already_claimed`, nichts
  geschrieben). In Git gibt es keinen textuellen Merge von `ops.jsonl`: Abgelehnte Pushes werden
  auf den neuen Kopf neu *eingereicht*, also neu validiert (§6.3).
- **Abgebrochene Sitzung.** Ohne `task_submit` läuft die Lease ab, und die Aufgabe ist wieder
  `open`. Kein Aufräumen nötig.
- **Wiederholungen.** `attempts` zählt die Übernahmen pro Aufgabe. Die Obergrenze kommt aus
  dem Regelwerk. Danach wird die Aufgabe als `stalled` gemeldet, aber nicht gelöscht.
- **Zeitüberschreitung.** `deadline` überschritten ergibt einen Hinweis (Overdue-Liste), keine
  automatische Statusänderung am Claim.
- **Doppelte Einreichung.** Ist `result_hash` gleich (Agent, Aufgabe, gleicher Inhalt), wird
  sie idempotent mit Note angenommen, ohne neues Ergebnis. Ein anderer Inhalt nach `done` wird
  abgelehnt; dafür gibt es eine neue Aufgabe oder bei Gutachten eine Revision. Jede Einreichung
  trägt zusätzlich eine `request_id` des Clients. So erkennt das System erneut gesendete
  Einreichungen nach einem Netzfehler.
- **Veraltete Eingabe.** Ist der Ziel-Claim zurückgezogen oder ersetzt (neue Version), wird die
  Einreichung abgelehnt (`stale_input`). Die Aufgabe wird `superseded`, und eine abgeleitete
  Folgeaufgabe entsteht automatisch, wenn die Regeln sie verlangen.

### 3.6 Umgesetzte Regeln (Stand dieses Commits)

- **Abgeleitete Aufgaben:**
  - BLIND_REVIEW je fehlendem geplantem Erstgutachten, reserviert für genau diesen Gutachter,
    Sichtbarkeit `blind`;
  - ANTI_DELPHI je fehlender Revision;
  - LITERATURE_SEARCH für aktive empirische Claims ohne Literatur (nicht während eines
    Embargos);
  - REASSESSMENT für `needs_rereview`;
  - CONFLICT_RESOLUTION für offene Branches.
- **Materialisierung:** Eine abgeleitete Aufgabe erhält ihr `W-n` beim ersten `task_claim` per
  `task_key`.
- **Keine Selbstprüfung:** Bei prüfenden Aufgabentypen werden der Urheber der Aufgabe und der
  Urheber des Claims automatisch ausgeschlossen.
- **Ergebnisse:** Nur die Operationen aus `tasks.RESULT_OPS` sind zulässig, nie eine
  Governance-Operation. Bei rundenbezogenen Aufgaben muss das Ergebnis dieselbe Runde betreffen.
  Kontrollierte Felder werden aus dem Ergebnis entfernt.
- **Embargo:** Vorgeschlagene Aufgaben zu einem eingefrorenen Claim sind während der Blindphase
  nur für ihren Urheber sichtbar (ADR-0003 §2).
- **Standardwerte:** Lease 24 h, Verlängerung bis höchstens 72 h nach der Übernahme, ab
  3 Übernahmen ohne Ergebnis Status `stalled`. Der Status meldet das nur; weitere Übernahmen
  bleiben möglich.
- **Noch offen:** Ausschluss bei dokumentiertem Vorkontakt (`prior_exposure`) im `task_claim`,
  Prioritäten aus der Abhängigkeitszahl, Overdue-Meldungen nach außen (`watch`).

## 4. Agentenschnittstellen

### 4.1 Vertrag (anbieterneutral)

- **Eingang:** ein Aufgabenpaket. JSON plus Markdown-Fassung, wie heute `blind_packet_md`.
  - Enthält Aufgabe, Ziel, eingefrorene Eingaben, `input_hash`, Regeln, Antwortformat.
  - Enthält nie fremde versiegelte oder gesperrte Inhalte. Es wird ausschließlich über
    `access.py` gebaut.
- **Ausgang:** ein l9-Ergebnisblock (JSON) mit `task_id`, `input_hash`, Ergebnis-Operation,
  Begründung oder Arbeitsprodukt, `model_version`, `independence_statement`, `prior_exposure`.
- **Identität:**
  - Jeder Agent ist eine registrierte Identität mit MIVP-Angabe `declared` (ADR-0001).
  - Ein LLM ist nie der Handelnde, sondern steht in `via`.
  - Handelnd ist der Mensch (Weiterleitung) oder ein **Werkzeug** (`kind = tool`, z. B. die
    GitHub Action). Ein Werkzeug ist nicht menschlich und kann daher nie Governance ausüben.
    Das setzt die bestehende Kettenregel schon durch.

### 4.2 Kanäle (in Reihenfolge der Einführung)

1. **Manuell (heute).** Der Betreiber kopiert Paket und Ergebnis. Ab jetzt mit `task_id` und
   `input_hash`, damit Zuordnung und Prüfung automatisch sind.
2. **GitHub Issues als Briefkasten.**
   - Je Aufgabe ein Issue (Sicht, von der Action gepflegt).
   - Ein Agent mit GitHub-Zugang kommentiert einen l9-Block.
   - Die Action prüft und journalisiert mit Werkzeug-Identität und Agent in `via`.
   - Menschliche Governance-Kommentare laufen über Variante A (signiert).
3. **CLI** für lokale Läufe und Skripte:
   - `python -m layer9db task list|show|claim|submit|release` (Vorschlag);
   - gleiche Funktionen, gleicher Validierungsweg.
4. **MCP-Server** (später). Dünne Hülle um dieselben Funktionen, für Agenten, die MCP sprechen.
   Kein eigener Schreibweg.
5. **API-Agenten in Actions.** Eine Action ruft ein Modell per API. Nur nach Entscheidung (§9).

## 5. GitHub Actions

| Workflow | Auslöser | Tätigkeit | Schreibt? |
|---|---|---|---|
| `ci` (besteht) | jeder Push | ruff, pytest, `verify` | nein |
| `rebuild-views` | Push auf `data/journal/**` | deterministischer Rebuild, Statusberechnung, Aufgaben-Ableitung, Markdown-Sichten, Kontextpakete | nur generierte Sichten (§5.1) |
| `ingest` | Issue-Kommentar mit l9-Block | Block validieren, `submit`, Ergebnis als Kommentar | Journal |
| `watch` | Zeitplan (z. B. stündlich) | Lease-Abläufe, Overdue, stockende Runden melden (Issue-Kommentar, Hinweis an Betreiber) | nein |
| `advance` | wie `watch` | Phasenübergang, wenn alle Bedingungen erfüllt sind (§5.2) | Journal, nur nach Entscheidung |

### 5.1 Generierte Sichten

Nicht ins Journal-Verzeichnis. Vorschlag: Verzeichnis `views/`, nur vom Bot beschrieben, oder
GitHub Pages bzw. Artefakte. Sie müssen aus dem Journal reproduzierbar sein. Ein Test prüft:
Rebuild plus Sichten-Erzeugung ergeben byte-gleiche Dateien.

### 5.2 Automatischer Phasenübergang

`advance_review` ist heute Governance, also nur menschlich. Zwei Möglichkeiten, Entscheidung
offen (§11):
- **(A)** Die Action meldet nur: „R-3 bereit zur Offenlegung“. Der Mensch bestätigt per
  signiertem Kommentar (Variante A).
- **(B)** Eine eng begrenzte Werkzeug-Berechtigung nur für den *regulären* Übergang
  blind → anti_delphi, wenn alle geplanten Gutachten vorliegen. Der Übergang ist dann
  vollständig regelbestimmt. Vorzeitige Offenlegung, Abschluss und Abbruch blieben menschlich.

Empfehlung: zuerst (A). Später (B) nur mit eigener `policy`-Regel und Tests.

### 5.3 Nebenläufige Schreibvorgänge

- `concurrency: { group: l9-journal, cancel-in-progress: false }` für alle schreibenden
  Workflows. Damit gibt es pro Repository genau einen Schreiber.
- Ablauf: Checkout des aktuellen Kopfs, `submit`, Push. Bei abgelehntem Push folgen Fetch und
  *erneutes Einreichen* der Operation auf dem neuen Kopf. Kein Rebase und kein Merge von
  `ops.jsonl`.
- Eine Operation, die auf dem neuen Kopf nicht mehr gültig ist (z. B. Aufgabe schon übernommen),
  wird abgelehnt und gemeldet.
- Lokal (Mac): Dateisperre (`fcntl.flock`) um `submit`. Heute fehlt sie. Bislang gibt es nur
  einen Prozess, nötig wird sie vor dem Mehrprozessbetrieb.

## 6. dot als möglicher Koordinator

**Technischer Zugang: ungeklärt.** Zu klären, bevor etwas gebaut wird:
- Hat dot Lesezugriff auf das Repository und GitHub Issues?
- Kann dot Kommentare schreiben?
- Hat dot eine API oder Webhooks?
- Welche Daten verlassen dabei das Repository, und zu wem?
- Entstehen Kosten?

Ohne diese Antworten ist jede Integration Annahme.

**Rollen, ohne feste Zuweisung (ADR-0003 §3):**
- **Koordination** ist rein lesend und meldend:
  - offene und überfällige Aufgaben beobachten;
  - Agenten an Aufgaben erinnern;
  - Runden-Fortschritt melden;
  - an den Betreiber weiterleiten.

  Koordination hat **keine Entscheidungsbefugnis**. Die Zuweisung von Aufgaben ergibt sich aus
  Regeln und Übernahmen, nicht aus einer Wahl des Koordinators.
- **Wissenschaftlicher Beitrag** ist zulässig wie für jeden Teilnehmer.

**Interessenkonflikt.** Trägt dot zu einem Claim bei (Urheber, Einwand, Gutachten), gilt:
- dot steht in `excluded_reviewers` der Prüfungen dieses Claims;
- seine Koordinationsmeldungen zu diesem Claim werden als solche gekennzeichnet;
- da Koordination nichts entscheidet, bleibt der Konflikt auf die Prüfung begrenzt.

## 7. Unabhängigkeit, Blindheit, Selbstprüfung

- `excluded_reviewers` jeder Prüfaufgabe enthält:
  - den Urheber des Zielinhalts;
  - den Urheber der Aufgabe, falls diese Aufgabe einen Beitrag von ihm prüft;
  - Identitäten mit dokumentiertem Vorkontakt (`prior_exposure`).
- `eligible_model_families` sorgt für Familienvielfalt nach Rundenkonfiguration.
- **Blindheit im öffentlichen Repository.**
  - Solange Gutachten im Klartext ins öffentliche Journal gehen, kann jeder Agent mit
    Repository-Zugriff sie lesen. Die Unabhängigkeit bleibt dann `declared`.
  - Für autonome Blindgutachten ist **Commit-Reveal** (ADR-0002 §2) Voraussetzung: In der
    Blindphase steht nur der Hash im Journal, der Text liegt verschlüsselt außerhalb.
  - Gleiches gilt für gesperrte Beiträge nach ADR-0003 §2: Die API sperrt sie, das Journal
    nicht.
- Ein Agent darf eine Aufgabe nicht übernehmen, deren Ergebnis er selbst geprüft oder erzeugt
  hat. `task_claim` prüft das gegen Provenienz und Gutachten.

## 8. Datenschutz

- **Öffentliches Repository: nur nicht vertrauliche Daten.** Das Journal ist hash-verkettet,
  einmal geschriebene Inhalte sind nicht löschbar. Schutz muss *vor* dem Schreiben greifen.
- Vorschläge:
  1. Feld `confidentiality` je Operation. `submit` lehnt alles außer `public` im öffentlichen
     Repository ab.
  2. Vertrauliche Arbeit in einem zweiten, privaten Journal (eigener Knoten, lokal oder
     privates Repository), mit nur öffentlichen Ergebnissen als Verweis.
  3. Aufgabenpakete an externe Modelle enthalten nur, was ohnehin öffentlich ist. Für
     vertrauliche Aufgaben kommen nur lokale Modelle in Frage.
- Keine Zugangsdaten im Repository. Secrets ausschließlich in GitHub Secrets oder lokal im
  Schlüsselbund, und nur nach ausdrücklicher Entscheidung (§11).
- Bis zur Entscheidung: ausschließlich synthetische Testdaten.

## 9. Kosten und Anbieter

- **Keine Annahme**, dass Chat-Abonnements (ChatGPT, Claude.ai, Gemini-App) automatisierte
  API-Aufrufe abdecken. In der Regel sind API-Zugänge getrennt abgerechnet. Das ist je Anbieter
  zu prüfen, nicht zu unterstellen.
- **Keine automatische Aktivierung.** Workflows, die eine kostenpflichtige API rufen:
  - laufen nur per `workflow_dispatch` (manuell) oder nach Freischaltung über eine
    Repository-Variable (`L9_PAID_APIS=enabled`, standardmäßig nicht gesetzt);
  - haben ein Budget pro Lauf und pro Aufgabe;
  - brechen ohne Schlüssel sauber ab, statt auf einen anderen Anbieter auszuweichen.
- **GitHub Actions:** Für öffentliche Repositories sind Standard-Runner nach heutigem Stand
  kostenlos. Das ist vor Nutzung erneut zu prüfen.
- **Lokale Modelle auf dem Mac (128 GB RAM):** keine API-Kosten. Der Adapter spricht eine
  OpenAI-kompatible lokale Schnittstelle (llama.cpp-Server, Ollama, MLX). Welche Modelle und
  Quantisierungen in 128 GB passen, ist vor Ort zu messen, nicht hier zu behaupten.

## 10. Portierung auf einen lokalen Mac

- **Alles ist Python, SQLite und Git**, ohne Abhängigkeit von GitHub-Diensten im Kern.
- Austausch der Laufzeit:
  - Actions-Workflows werden zu `launchd`-Jobs oder einem selbst gehosteten Runner.
  - Gleiche CLI-Befehle, gleiche Validierung.
- Aufgabenpakete und Ergebnisse bleiben Dateien bzw. CLI-Aufrufe. Das Modell kann lokal oder
  entfernt laufen.
- Synchronisation mit dem öffentlichen Repository erfolgt per Push. Nebenläufigkeit wie §5.3,
  plus Dateisperre.

## 11. Offene Entscheidungen

1. **Phasenübergang:** nur melden (A) oder enge Werkzeug-Berechtigung (B) (§5.2)?
2. **Commit-Reveal:** vor dem ersten autonomen Blindgutachten umsetzen? Empfehlung: ja.
3. **Variante A** (signierte menschliche Freigabe per Issue-Kommentar): wann umsetzen? Sie ist
   Voraussetzung für `verified` und für (A).
4. **Welche Kanäle zuerst** (§4.2)? Empfehlung: manuell mit `task_id`, dann Issues, dann CLI
   und lokal.
5. **Kostenpflichtige APIs:** entschieden.
   - OpenRouter mit festem Prepaid-Guthaben (rund 26 US-Dollar).
   - Schlüssel als GitHub-Secret `OPENROUTER_API_KEY`, Schalter `L9_PAID_APIS = enabled`.
   - Der Rauchtest am 2026-12-16 hat 0,0136 US-Cent gekostet.
   - Für spätere Workflows offen: Modellauswahl und Budget pro Lauf.
6. **dot:** technischen Zugang klären (§6). Bis dahin keine Integration.
7. **Vertrauliche Daten:** zweites, privates Journal ja oder nein (§8)?
8. **Generierte Sichten:** Verzeichnis `views/` im Repository, Pages oder Artefakte (§5.1)?
9. **Lease-, Retry- und Fristwerte** im Regelwerk (Vorschlag: Lease 24 h, 3 Versuche,
   Verlängerung bis 72 h).

## 12. Vorgeschlagene Umsetzungsreihenfolge (nach Entscheidung)

1. ~~Aufgaben-Operationen und Ableitung (§3) mit Tests für Gleichzeitigkeit, Ablauf, Dubletten,
   veraltete Eingaben und Rebuild-Gleichheit. Nur synthetisch.~~ Erledigt.
2. ~~CLI `task …` und Aufgabenpakete über `access.py`.~~ Erledigt.
3. Dateisperre für `submit`.
4. `rebuild-views` und `watch` (nur lesend bzw. meldend).
5. Commit-Reveal und Variante A.
6. `ingest` über Issues.
7. Erst dann, nach gesonderter Entscheidung, externe Agenten und gegebenenfalls `advance` (B).
