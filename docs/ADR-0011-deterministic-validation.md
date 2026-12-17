# ADR-0011 — Deterministischer Validierungsweg und Unabhängigkeit je Prinzipal

Status: **umgesetzt (Fassung 2), Engine-Generation 10 (Korrektur F-19/F-20: 11), Regelwerk rs-3 (`status_logic` 4).**
Datum: 2026-12-17. Fassung 1 war der Entwurf (§0–§5); die Entscheidung des Projektleiters
und die Umsetzung stehen in §7 und gehen bei Abweichungen vor.
Anlass: Auftrag „Erste Validierung der Kleinflaschen-Claims C-48 bis C-51“, Punkte 5 und 6.
Befunde: `docs/findings/kleinflasche_validierung_C48-C51.md`.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

**Gefunden:**
- **ADR-0001:** `validated` heißt „Verfahren bestanden“, nicht „wahr“.
- **ADR-0005 §1:** Vorbefassung macht Gutachten `contaminated`. Das gilt nur für Gutachten,
  Einwände, Belege und Widersprüche, nicht für Prüfungen.
- **ADR-0009:**
  - Regel 1: ein nachgeprüftes Gegenbeispiel widerlegt ohne Jury.
  - P3: FORMALLY_VERIFIED zählt als *eine* Linie, nur unter `status_logic` 3.
  - §10: „Unabhängigkeit ist erklärt.“
  - Tabelle §3, Regel 4: „kein Ort für ‚formal bewiesen‘“.
- **ADR-0010:**
  - Der Planer macht den deterministischen Weg primär.
  - REVIEW_ROUND ist nur ein Angebot.
  - F-11 bis F-15b zeigen: Regeln gehören in eine gemeinsame Funktion, nicht in einen Lesepfad.
- **DESi** (ADR-0009 §1): Die Stabilität einer Jury ist keine Richtigkeit.

**Nicht gefunden:**
- eine frühere Behandlung „mehrere Handles, ein Modell“;
- ein früherer deterministischer Weg zu `validated`.

Die beiden Claude-Identitäten I-3 und I-4 mit gleicher `cih` zeigen, dass der Fall schon real
vorliegt.

## 1. Befunde

**J · Jury-Zwang.**
- `validated` setzt eine abgeschlossene Begutachtungsrunde voraus.
- Ein formal verifizierter, reproduzierter und treu formalisierter Claim kommt ohne Runde nicht
  über `unchecked` hinaus.
- Ein nachgeprüfter Beweis validiert also nicht ohne Jury, ein nachgeprüftes Gegenbeispiel
  widerlegt aber ohne Jury.
- Für C-48 bis C-50 bietet der Planer keine Runde an. Es gibt dort keinen erreichbaren Weg zu
  `validated`.

**F-16 · Unabhängigkeit je Handle.**
- Alle Unabhängigkeitsregeln vergleichen Handles:
  - `_independent_examiner`;
  - `examine_method`;
  - die Reproduktion;
  - `claim_authors`.
- Dasselbe Modell unter neuem Handle gilt als unabhängig.
- Auf Kopien des Journals nachgewiesen:
  - Eine neue ChatGPT-Identität bestätigt die Formalisierung eines Claims, den ChatGPT (I-2)
    extrahiert hat.
  - Claude als I-4 prüft die Methode M-1, die Claude als I-3 geschrieben hat.
- Im öffentlichen Journal ist beides nicht geschehen.

**F-17 · Vorbefassung bei Prüfungen unsichtbar.**
- Eine Prüfung mit erklärter Vorbefassung steht nur als Text im Journal (`limits`,
  `description`).
- Folge 1: Der Planer zählt sie als unabhängige Linie. INDEPENDENT_DERIVATION für C-48 bis C-51
  ist nach U-9 bis U-12 verschwunden.
- Folge 2: `prior_involvement` kennt keine Prüfungen. Ein Prüfungsautor begutachtet später
  „uncontaminated“.

**F-18 · Keine Aufgabe für die Bestätigung einer Formalisierung.**
- `check_formalization` ist für FORMALLY_VERIFIED notwendig.
- Der Arbeitsvorrat leitet dafür aber keine Aufgabe ab.

## 2. Entscheidung (Vorschlag)

### E1 Unabhängigkeit je Prinzipal (Generation 10)

Ein **Prinzipal** ist die Klasse von Identitäten, die nicht als voneinander unabhängig gelten
dürfen:
- Identitäten mit gleicher `cih`;
- Identitäten, die ein Mensch durch die neue Verwaltungsoperation `same_principal` verbindet;
  diese Operation verbindet nur und kann nie trennen.

Es gilt eine gemeinsame Funktion, `conflicts.principal(conn, identity)`. Sie gilt für:
- Ausschluss der Claim-Autoren;
- Methodenprüfung;
- Formalisierungs- und Zeugenprüfung;
- Reproduktion;
- Prüfaufgaben und Begutachtungsrunden.

Ab Generation 10 lehnt das Engine eine Operation ab, wenn der Prinzipal ausgeschlossen ist.
Ältere Journale laufen unverändert nach.

**Folgen für den heutigen Bestand:**
- I-3 und I-4 sind ein Prinzipal.
- Für I-2 und eine spätere ChatGPT-Identität mit anderer `cih` braucht es `same_principal` durch
  den Menschen. Eine erklärte Identität kann die Modellgleichheit nicht beweisen. Die
  Verbindung ist die vorsichtige Richtung.

### E2 Vorbefassung aus dem Journal, nicht aus der Erklärung

- **Herleitung aus dem Journal:** Eine Prüfung gilt als *nicht unabhängig*, wenn ihr Prinzipal
  vor ihrem Eintrag am Claim beteiligt war. Beteiligt heißt:
  - Autor des Claims;
  - Autor einer früheren Prüfung oder Methode für ihn;
  - Gutachter, Einwender, Belegsteller.
- **Erklärung nur in eine Richtung:** Ein optionales Feld `prior_exposure` (Liste von Handles)
  kann eine Prüfung zusätzlich als vorbefasst markieren. Es kann sie nie unabhängig machen.
- **Begutachtung:** `prior_involvement` nimmt Prüfungs- und Methodenautoren auf. Ihre Gutachten
  gelten dann als `contaminated` (ADR-0005).
- **Planer:** INDEPENDENT_DERIVATION bleibt bestehen, bis eine haltende Prüfung einer
  unabhängigen Prüfung (im Sinn von E2) vorliegt.
- **Wirkung heute:** Die vier Aufgaben für C-48 bis C-51 kehren zurück. I-2 ist Claim-Autor, und
  U-9 bis U-12 kamen nach U-1 bis U-8.

### E3 Aufgabe FORMALIZATION_CHECK

- **Ableitung:** je Primärprüfung mit Formalisierung und ohne `faithful`-Bestätigung.
- **Ergebnis:** RESULT_OPS ist `{check_formalization}`.
- **Ausgeschlossen:** der Prinzipal des Prüfungsautors, des Claim-Autors und des
  Formalisierungstextes. Der letzte ist bei wörtlich übernommenem Text der ursprüngliche Autor;
  das erkennt der Planer am Hash.

### E4 Deterministischer Validierungsweg (`status_logic` 4, neues Regelwerk)

Ein nicht-empirischer Claim ist **ohne Begutachtungsrunde** `validated`, wenn alle folgenden
Bedingungen erfüllt sind. Alle sind regelbasiert aus dem Journal abgeleitet.

**Grundlagen:**
1. Der Claim ist angenommen und hat mindestens eine aktive Annahme.
2. Er ist treu extrahiert: EXTRACTION_VERIFIED, durch einen Prinzipal unabhängig von den
   Claim-Autoren. Dies gilt, wenn der Claim aus einer Quelle stammt.

**Verifizierende Prüfungen:**

3. Mindestens **zwei verifizierende Prüfungen** (FORMALLY_VERIFIED nach ADR-0009/0010). Jede
   davon:
   - ist von formaler Art mit Geltungsbereich `general`;
   - ist durch einen anderen Prinzipal reproduziert;
   - hat eine Methode, deren Eignung ein anderer Prinzipal als der Methodenautor geprüft hat;
   - hat eine Formalisierung, die ein Prinzipal unabhängig von Prüfungs- und Claim-Autor als
     treu bestätigt hat.
4. Die beiden Prüfungen stammen aus **verschiedenen Methodenlinien** und von **verschiedenen
   Prinzipalen**. Mindestens eine ist im Sinn von E2 unabhängig.

**Was „numerische Übereinstimmung allein“ ausschließt** (aus deinem Auftrag):

5. Numerische Prüfungen, Prüfungen mit `bounded` Geltungsbereich, Jurys und Gutachten zählen
   nicht. Was zählt, ist die Kette:
   - Quelle → treue Extraktion → treue Formalisierung;
   - → Methode, die als geeignet *für die allgemeine Aussage* geprüft ist (nicht nur für die
     gedruckten Werte);
   - → reproduzierter Lauf.

   Fest gesetzte Konstanten, wie die Gravitino-Spur in `count.py`, zählen nur, wenn das
   analytische Argument zum geprüften Artefakt gehört. Die Methodenprüfung muss es ausdrücklich
   abdecken.

**Ausschlussgründe:**

6. Kein offener Einwand über `minor` und kein bestätigter Einwand gegen Claim, Prüfung oder
   Methode.
7. Kein CHECK_CONFLICT.
8. Keine laufende Runde.

**Wirkung:**
- **Status:** `validated` mit dem Grund „deterministischer Weg (ADR-0011): U-x, U-y“.
  `validated` behält die Bedeutung „Verfahren bestanden“.
- **Jury:** bleibt möglich, als Ergänzung.
- **Vorrang:**
  - Eine spätere Runde mit begründetem `refute` ohne Gegenbeispiel ergibt `contested`. Der
    Dissens bleibt gespeichert.
  - Ein bestätigtes Gegenbeispiel ergibt `refuted`.
  - Wird eine tragende Prüfung ausgesetzt, ergibt das `needs_rereview` (Regel 6), nie eine
    Umkehr.

**Menschliche Rolle:** nur Verwaltung (Annahme, Regelwerk). Eine menschliche Fachprüfung ist auf
diesem Weg nicht nötig und wird nicht unterstellt.

### E5 Regelwerk ohne Runde

Heute bestimmt das Regelwerk der *letzten Runde* die Logik. Claims ohne Runde laufen deshalb
immer mit Logik 1.

**Vorschlag:**
- Die neue Verwaltungsoperation `adopt_ruleset` (nur Mensch) legt ab ihrer Journalstelle das
  Regelwerk für Claims ohne Runde fest.
- Ohne `adopt_ruleset` bleibt alles wie bisher. Historische Journale laufen byte-gleich nach.

## 3. Verworfene Alternativen

- **FORMALLY_VERIFIED zählt als zwei Linien.** Die Runde bliebe trotzdem Pflicht.
- **Jury nur noch für die Formalisierungsfrage.** Das ist im Kern E3/E4: Die Treue der
  Formalisierung darf eine Jury prüfen, das ist ihre zulässige Rolle nach ADR-0009 §3. Die
  Validierung entsteht aber aus der Kette, nicht aus einem Urteil.
- **Neues Statuswort, etwa `verified`.** Möglich (Frage Q1). Dagegen spricht, dass dann zwei
  Wörter für „Verfahren bestanden“ existieren.

## 4. Was das für C-48 bis C-51 hieße

Für C-48 bis C-50 müsste zusätzlich zur Verwaltung geschehen:
- Extraktionsprüfung durch eine dritte Familie;
- Prüfung der Methoden M-1/M-2 bzw. M-3 durch Prinzipale außer Claude bzw. ChatGPT;
- Reproduktion, z. B. durch eine CI-Werkzeugidentität;
- Bestätigung der Formalisierung durch eine dritte Familie;
- eine **unabhängige** zweite Methodenlinie, z. B. von einer dritten Familie blind erstellt. Die
  Prüfungen von Claude und ChatGPT sind untereinander nicht unabhängig: Sie stehen in derselben
  Konventionskette, und ChatGPT war vorbefasst.

**C-51:**
- Der mathematische Teil (C-51-M) wie C-48.
- Der physikalische Teil (C-51-P) ist nicht deterministisch validierbar. Er braucht eine
  Fachbegutachtung (Mensch) und einen Quellenabgleich.

## 5. Fragen an die Gegenprüfung

- **Q1:** Status `validated` mit Grund, oder ein eigenes Statuswort?
- **Q2:** Reicht `cih` plus `same_principal`, oder soll für Bestätigungen (Formalisierung,
  Methode) schon die gleiche *Modellfamilie* ausschließen? Das wäre strenger und machte mehr
  Familien nötig.
- **Q3:** Mindestens zwei verifizierende Prüfungen, davon eine unabhängige: zu streng oder zu
  schwach? Eine einzige Prüfung mit Beweisassistent (Lean, Coq) könnte genügen, weil dort der
  Prüfkern die Herleitung trägt. Dann müsste die Formalisierung umso strenger geprüft werden.
- **Q4:** Soll `adopt_ruleset` (E5) bestehende Claims ohne Runde sofort neu bewerten? Der
  Vorschlag sagt ja, ab seiner Journalstelle; frühere Ableitungen bleiben im Statusverlauf.

## 6. Umsetzung (Fassung 1, Plan)

Siehe §7.

## 7. Entscheidung des Projektleiters und Umsetzung (Fassung 2)

**Entscheidung (2026-12-17), beantwortet Q1–Q4:**
1. **Status:** `validated` bleibt. Der Validierungsweg wird verpflichtend ausgewiesen (Q1).
2. **Identität:** Gleiche Fingerabdrücke werden zusammengefasst. Modellfamilien werden zusätzlich
   dokumentiert, aber nicht pauschal ausgeschlossen (Q2).
3. **Mathematik:**
   - Regelfall: zwei unabhängige Herleitungswege.
   - Ausnahme: ein maschinell geprüfter formaler Beweis mit unabhängig geprüfter Formalisierung
     (Q3).
4. **Regelwechsel:** Bestehende Claims werden ab dem dokumentierten Regelwechsel neu bewertet.
   Historische Bewertungen bleiben erhalten (Q4).

**Umsetzung:**

| Teil | Wo | Inhalt |
|---|---|---|
| E1 Prinzipal | `conflicts.principal`, `same_principal`, `principal_members`; Engine `_same`, `_is_claim_author` | Gleiche `cih` = ein Prinzipal, kanonisch die zuerst registrierte Identität. Ab Generation 10 gilt das für Claim-Autoren (Runde planen, Gutachten, Commit), Formalisierungs- und Zeugenprüfung, Methodenprüfung, Reproduktion, Extraktionsprüfung und das Übernehmen von Aufgaben. **Keine** Operation `same_principal`: Nach der Entscheidung zählt nur der Fingerabdruck. Die Modellfamilie schließt niemanden aus. |
| E2 Vorbefassung | `conflicts.check_involvement`, `rules.check_independence`, Feld `prior_exposure` in `record_check` | Aus dem Journal abgeleitet: Claim-Autor; frühere Prüfungen *einschließlich Reproduktionen*; Methoden zum Claim außer der eigenen Linie; Prüfungen von Formalisierung, Zeuge oder Extraktion; Gutachten, Einwände, Belege. `prior_exposure` kann eine Prüfung nur als vorbefasst markieren. Ab Generation 10 macht Prüfungsarbeit auch Gutachter `contaminated`. |
| E3 Aufgabe | `tasks`: FORMALIZATION_CHECK | Eine Aufgabe je Primärprüfung mit Formalisierung ohne unabhängige Bestätigung. Ausgeschlossen sind die Prinzipale von Prüfungsautor, Claim-Autoren und Autor des Formalisierungstextes. Ergebnis nur `check_formalization` mit genau dieser Prüfung (`result_mismatch`). |
| Planer | `tasks`: INDEPENDENT_DERIVATION | Die Aufgabe bleibt bestehen, bis zwei haltende Prüfungen aus verschiedenen Linien, von verschiedenen Prinzipalen und beide unabhängig im Sinn von E2 vorliegen, oder ein haltender formaler Beweis. Ausgeschlossen sind alle Vorbefassten mit allen Handles ihres Prinzipals. |
| E4 Weg | `rules.deterministic_route`, `_verified_chain`; `_status_v2` | Wie §2 E4. Jede Bedingung wird auf Prinzipalebene erneut geprüft: Reproduktion, Methodenprüfung, Formalisierung. Die Extraktion gilt für jeden vorgeschlagenen oder aktiven Beleg-Link. Ohne Erfolg stehen die fehlenden Glieder als `not validated (deterministic route): …` in den Gründen. |
| Ausweis | `Derived.validation` → `status_json.validation` | Bei jedem `validated` unter Logik 4: `route` (`deterministic` oder `review_round`), Modus, Prüfungen, vollständige Kette mit Identitäten und Familien, Regelwerk. Fehlt bei allen älteren Statussätzen, die deshalb byte-gleich bleiben. |
| E5 Regelwechsel | Operation `adopt_ruleset` (Verwaltung, nur Mensch, Begründung Pflicht); Tabellen `ruleset_adoptions`, `reevaluations` | Ab der Journalstelle gilt das Regelwerk für alle Claims, auch ohne Runde (`logic = max(Runde, übernommen)`). Alle Claims werden neu bewertet. Ihr Stand unmittelbar davor wird vollständig gesichert (Status, Flags, Statussatz). Statuswechsel stehen im Statusverlauf mit dieser Sequenznummer. |
| Vorrang | `_status_v2` | Eine Runde mit begründetem `refute` ohne bestätigtes Gegenbeispiel ergibt `contested`, auch nach deterministischer Validierung. Ein bestätigtes Gegenbeispiel ergibt `refuted`. Eine ausgesetzte tragende Prüfung ergibt `needs_rereview`. |

**Bewusste Folge von E2:** Wer eine Prüfung reproduziert, kennt deren Ergebnis über den gleichen
Ausgabe-Hash. Seine eigene spätere Herleitung ist deshalb kein unabhängiger Weg. Ein bestehender
Test (`test_work_queue`) wurde darauf umgestellt; eine dritte Identität liefert dort den zweiten
Weg.

**Restrisiko (Folge der Entscheidung zu Q2):**
- Dasselbe Modell, mit anderer Angabe registriert (andere `declared_model`-Zeichenkette, also
  anderer Fingerabdruck), gilt weiter als eigener Prinzipal. Erklärte Identitäten können
  Modellgleichheit nicht beweisen (ehrliches MIVP).
- Was dagegen wirkt:
  - die Vorbefassung aus dem Journal (E2), die an der Arbeit und nicht am Namen hängt;
  - die Sorgfalt bei der Registrierung, die nur ein Mensch vornimmt.

**Prüfung:**
- `tests/test_deterministic_validation.py` (16 Tests), jeweils auch nach Neuaufbau:
  - Regelfall;
  - ein Weg reicht nicht;
  - ein Reproduzent als zweiter Weg zählt nicht;
  - ein Prinzipal unter zwei Handles;
  - numerische Übereinstimmung;
  - Beweis als Ausnahme;
  - Formalisierung nur durch die Autorenseite;
  - Prinzipal-Ablehnungen und gleiche Familie erlaubt;
  - Generation 9 unverändert;
  - Regelwechsel: Verwaltung, Begründung, gesicherter Vorzustand;
  - Ausweis bei Runden;
  - `refute` nach Validierung;
  - FORMALIZATION_CHECK;
  - `prior_exposure`;
  - Vorbefassung macht Gutachter `contaminated`;
  - Extraktion.
- Gesamtsuite: 414 Tests grün, einschließlich Replay der historischen Journale.
- `data/` vor dem Regelwechsel beim Neuaufbau byte-gleich.

**Korrektur F-19 (innerhalb von Generation 10, Gegenprüfung durch ChatGPT auf `146b0e4`):**
- Befund (dort „F-17“ genannt; umbenannt, weil F-17 schon die Vorbefassung bei Prüfungen
  bezeichnet): Dieselbe Methode, zweimal registriert mit gleichem Skript-Hash, gleicher Eingabe
  und gleichem Ergebnis, unter verschiedenen Methoden-Handles und Autoren, ergab `validated`,
  auch nach Neuaufbau. Ursache: Der Paarvergleich in `rules.deterministic_route` verglich nur
  Methodenlinien und Prinzipale.
- Regel: Zwei Läufe desselben Artefakts (gleicher `artifact.sha256`, irgendwo in der Linie einer
  der beiden Methoden) sind eine Herleitung. Mehrere Läufe belegen Reproduzierbarkeit, keinen
  zweiten unabhängigen Weg.
- Umsetzung: eine Funktion `rules.shared_derivation` (gleiche Linie oder gemeinsames Artefakt),
  genutzt vom Statusweg und vom Planer. Die Aufgabe INDEPENDENT_DERIVATION nennt die zu
  meidenden Artefakte (`avoid_artifacts`); `tasks.result_mismatch` weist ein Ergebnis zurück, das
  eines davon ausführt. Die Engine vermerkt bei der Registrierung eine Methode, deren Artefakt
  schon registriert ist (Hinweis, keine Ablehnung: Mehrfachregistrierung kann legitim sein).
- Zuerst ohne neuen Generationsschritt umgesetzt (`3731d33`). Das war ein Fehler (F-20): Das
  zusätzliche Feld `avoid_artifacts` änderte den Aufgabenschlüssel, und ältere Journale mit
  übernommener INDEPENDENT_DERIVATION ließen sich nicht mehr neu aufbauen. Korrigiert in
  Generation 11: Das Feld steht erst ab Generation 11 im Paket, Schlüssel werden in der
  Paketform ihrer Generation rekonstruiert, ab Generation 11 prüft `result_mismatch` das Artefakt
  auch bei älteren Paketen. Der Gründe-Text von `146b0e4` bleibt Wort für Wort erhalten; ein
  gemeinsames Artefakt fügt nur einen eigenen Zusatz an. Einzelheiten:
  `docs/findings/f20_task_keys_across_generations.md`.
- F-21: Der Wortlaut von `3731d33` ist für Einträge der Generation 10 mit gemeinsamem Artefakt
  exakt rekonstruiert (nur `3731d33` kann dort „nicht validiert“ geschrieben haben); sonst gilt
  der Wortlaut von `146b0e4`, und `3731d33` ist über den Lesemodus erreichbar
  (`docs/findings/f21_status_output_across_engine_states.md`).
- Die Statusregel gilt für alle Generationen. Vor der Korrektur gab es nur in synthetischen
  Testjournalen eine deterministische Validierung; `data/` ergibt beim Neuaufbau denselben Stand
  (M-1, M-2, M-3 haben verschiedene Artefakte).
- Grenze: Erkannt wird Gleichheit des Hashes. Ein inhaltlich gleiches Skript mit geänderter
  Formatierung hat einen anderen Hash und wird nicht erkannt. Dagegen wirken die Methodenprüfung
  (`examine_method`) und die Vorbefassung (E2), nicht eine Ähnlichkeitsheuristik.
- Tests: 2 neue (gleiches Artefakt unter zwei Handles; gemeinsames Artefakt mit einer früheren
  Version), mit F-20 ein dritter (Generationswechsel) und der generationsübergreifende
  Neuaufbau (`tests/test_cross_generation_replay.py`). Gesamtsuite 457 Tests grün.

**Angewandt auf `data/`** (Freigabe im selben Auftrag):
- Operationen 270–280: Aufteilung von C-51 in C-53 (Mathematik) und C-54 (Deutung).
  Vorschlag: `research/kleinflasche/c51_split/proposal.json`.
- 281: `set_ruleset rs-3`.
- 282: `adopt_ruleset rs-3` (`research/governance/adopt_rs-3.json`).

Alle 54 Claims sind danach weiter `unchecked`. Ihr Stand vor dem Wechsel ist in `reevaluations`
(seq 282) gesichert.
