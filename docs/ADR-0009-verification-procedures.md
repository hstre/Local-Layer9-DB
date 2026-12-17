# ADR-0009 — Prüfverfahren nach Stärke: stärkste geeignete Prüfung statt automatischer Jury

Status: **freigegeben und umgesetzt (Fassung 2, Korrektur K1), Engine-Generation 5.** Datum: 2026-12-17.
Auftrag: „Ergänze die Architektur von Layer 9 um folgendes Grundprinzip …“ (Nutzer, 2026-12-17);
Freigabe aller fünf Schritte mit den Präzisierungen P1–P9 (Nutzer, 2026-12-17, §8).
Es gelten ADR-0001 bis ADR-0008.

Fassungen: **1** (`4533246`) Vorschlag mit Bestandsaufnahme. **2** Umsetzung nach Freigabe; was
dabei vom Entwurf in §5 abweicht, steht in §9. §1–§7 sind der Entwurf und bleiben als solcher
stehen.

**Abgrenzung.**
- Diese Entscheidung ändert **nichts** am eingefrorenen Versuchsplan ADR-0008: keine Fälle,
  Prompts, Referenzen, Konfiguration oder Auswertung. Der Wirksamkeitstest nimmt keine
  Prüfungen auf und läuft mit Statuslogik 2.
- Historische Journale werden unverändert wiedergegeben: Neue Pflichtregeln gelten ab
  Generation 5; Prüfungen gibt es nur ab Generation 5. Geprüft an 258 Journalen (alle Tests,
  synthetische Läufe, alle Experimente) über sämtliche Cache-Tabellen; dauerhaft als Test
  `tests/test_replay_history.py` mit Fingerabdrücken, die mit dem Code vor der Änderung
  (`fe9cb97`) erzeugt wurden.

## 0. Grundprinzip

> Jeder Claim wird mit dem stärksten geeigneten und wirtschaftlich vertretbaren Prüfverfahren
> untersucht. Eine LLM-Jury wird nicht automatisch einberufen, wenn eine zuverlässigere
> deterministische Prüfung möglich ist.

**Was „stärker“ heißt.**
- Es gibt keine Gesamtrangfolge aller Verfahren. Ein Beweis und eine Datenprüfung beantworten
  verschiedene Fragen.
- Die Stärke ergibt sich je Claim-Kategorie (Alexandria III.3: EMPIRICAL, MODEL, NORMATIVE,
  SPECULATIVE) aus der **Reichweite** des Ergebnisses (§2): Was zeigt die Prüfung, für welchen
  Bereich, unter welchen Voraussetzungen.
- Verfahren werden nie zu einem Gesamtwert verrechnet (Alexandria IV.6).

## 1. Rückschau: frühere Arbeiten

Nach der Arbeitsregel in `CLAUDE.md` wurde vor dem Entwurf gesucht: in diesem Repository
(`docs/`, `docs/findings/`, `tools/`) und in den verwandten Repositories. Stand der gelesenen
Quellen: DESi `6b97621`, Joni `7b3ebdc`, Kevin `bc41bc8`, Alexandria-Protokoll `45865bd`,
Alexandria-MIVP `a5b1427`, MIVP `dd149de`.

| Quelle | Fundstelle | Übernommen |
|---|---|---|
| **DESi**, Doktores | Leitregel „LLM für Sprache, Regeln für Logik“ (`Doktores/CLAUDE.md`; deterministische Claim-Extraktion in DESi) | Prüfplanung und Ergebnisse sind regelbasiert. Ein Modell darf ein Prüfskript oder eine Formalisierung *formulieren*; das Ergebnis bestimmt die Ausführung, nie das Modell (§5 E2, E7). |
| DESi | Jury-Pilot (`ab_evidence/reports/jury_pilot_report.md`): Stabilität stieg nach der Parserkorrektur von 80,0 % auf 91,8 %, das negative Urteil musste revidiert werden | Stabilität einer Jury ist keine Richtigkeit. Eine Jury prüft, sie beweist nicht (Regel 4). Ihr Ergebnis hängt an Auswertungsdetails; daher ist sie nachrangig, wo eine deterministische Prüfung möglich ist. |
| DESi | Mehrmodellversuch (`ab_evidence/reports/multimodel_sweep_report.md`): leere Antworten, weil Reasoning `max_tokens` aufbrauchte; Zeitüberschreitungen | Kosten und Ausfälle einer Jury sind real und schwanken; sie gehören in die Wirtschaftlichkeitsabwägung (§5 E7). |
| DESi | Szenario S7 „memory_trap“ (`src/desi/eval/scenarios.py`): gleicher Inhalt, andere Methode → zwei Claims; „new run must not inherit method“ | Die Methode gehört zur Herkunft einer Prüfung. Die Bewährung einer Methode geht nicht auf eine neue Version oder eine andere Claim-Klasse über (§5 E6). |
| **Joni** | Method-Sandbox (`design-notes/METHOD_SANDBOX_AUFTRAG.md`): „einmal ausführen, das gemessene Ergebnis als Artefakt capturen“; Replay liest das Artefakt | Die Engine führt nie Code aus. Prüfergebnisse werden mit Artefakt-Hashes journalisiert (§5 E2). So bleibt der SQLite-Rebuild deterministisch. |
| Joni | Procedural Skill Consolidator §2: `V_operational ≠ V_epistemic`; S4-Lebenszyklus: Bewährung nur über wiederholte echte Pässe, Beförderung bleibt beim Menschen | Die Bewährung einer Methode ist eine Zählung, kein Wahrheitswert und keine Wahrscheinlichkeit. Sie validiert nie einen Claim. Eine automatische Beförderung gibt es nicht (§5 E6). |
| Joni | `design-notes/LAYER9.md`: Ein Modell darf „not … promote a method“ | Unverändert: Modelle schlagen Methoden vor, sie geben sie nicht frei. |
| **Kevin** | `method_library.py`: inhaltsfreie Denkbewegungen zum *Erzeugen* von Ideen | **Nicht** übernommen. Kevins Methoden sind Heuristiken für Kreativität, keine Prüfverfahren. Beides bleibt getrennt. |
| **Alexandria** v2.2 | III.3 Kategorien; IV.2 „No single AI judges“; IV.6 kein Gesamtscore; V.7/V.8 Ausgänge Konvergenz, stabile Ambiguität, formale Unentscheidbarkeit; Status `FORMAL_ERROR` (`schema.py`) | Kategorien steuern die Eignung (§3). Ein Beweisprüfer ist kein „AI judge“: Sein Ergebnis ist reproduzierbar und nicht abgestimmt. „Formal unentscheidbar“ ist ein zulässiger Ausgang, kein Fehlschlag. |
| **MIVP** 2.1 | §3 Identität als Hash aus Modell, Policy und Laufzeit; §6 Identität ≠ Vertrauenswürdigkeit; §7 soft/strong | Die Identität einer Prüfung ist der Hash aus Prüfcode, Eingabe, Laufzeitangabe und Ausgabe (§5 E2). Sie belegt, *was* lief, nicht *dass* es richtig ist. Gehostete Läufe bleiben `declared`. |
| **Methodenvererbung** | ADR-0001 §0: Originaldokument nicht gefunden. Auch jetzt in DESi, Joni, Kevin, Alexandria, Budget-Review **nicht gefunden**. | Sinngemäß wie in ADR-0001 §4: Zwei Prüfungen mit demselben Prüfartefakt sind **eine** Linie (§5 E6). Falls es ein Originaldokument gibt, bitte nachreichen. |
| **eigenes Repository** | `tools/check_efficacy_references.py`: 29 von 35 Referenzen deterministisch nachgerechnet; Kommentar „search range … (evidence, not proof; proofs in the refs)“ | Regel 2 wird hier schon praktisch angewandt. Es fehlt nur ihre Abbildung in der Datenbank. |
| eigenes Repository | ADR-0001 §7 (`attempt`), ADR-0002 §5 (Nachweisstufen), ADR-0007 (Bedeutung nach Einwandart) | Grundlage der Bestandsaufnahme (§4) |

## 2. Begriffe

- **Prüfverfahren (Art):** eine der acht Arten in §3.
- **Methode** (`method`, `M-n`, gibt es schon): ein wiederverwendbarer Baustein, etwa ein
  Prüfskript, eine Beweisvorlage oder ein Prüfprotokoll. Er hat eine Art, Voraussetzungen und
  Gültigkeitsgrenzen.
- **Prüfung:** eine Anwendung einer Methode auf einen Claim. Sie hat Eingabe, Ausgabe,
  Artefakte und ein Ergebnis.
- **Reichweite** des Ergebnisses:
  - `general`: gilt für die gesamte formale Aussage, unter den Voraussetzungen der Methode;
  - `bounded`: gilt bis zu einer angegebenen Schranke oder auf einem Teilbereich;
  - `instance`: gilt nur für die gerechneten Fälle;
  - `sample`: gilt für eine Stichprobe oder einen Datensatz;
  - `provenance`: betrifft Herkunft und Wiedergabe;
  - `judgement`: ist ein begründetes Urteil.
- **Formalisierung:** die formale Fassung eines Claims, auf die sich Beweis, Symbolik oder
  Enumeration beziehen. Ob sie die Aussage einschließlich Geltungsbereich und Annahmen treu
  wiedergibt, ist eine eigene Prüfung. Sie entspricht der Extraktionsprüfung in ADR-0001 §6.

## 3. Die acht Prüfverfahren

| Art | zeigt | Reichweite | Voraussetzungen | Grenzen | heute vorhanden |
|---|---|---|---|---|---|
| **formaler Beweis** (Lean, Coq, Isabelle) | die formale Aussage folgt aus Axiomen und Bibliothek | `general` | Formalisierung treu; Prüfer und Bibliotheksversion festgehalten | zeigt nur die Formalisierung; Fehler im Prüfer oder in eigenen Axiomen | nein |
| **symbolische Verifikation** (CAS, SMT) | Identität, Gleichung oder Erfüllbarkeit symbolisch entschieden | `general` innerhalb der Annahmen des Werkzeugs (Definitionsbereich, Verzweigungen) | Definitionsbereich explizit; Werkzeugversion | stille Annahmen des Werkzeugs (z. B. komplexe Wurzeln); „unknown“ bei SMT | nein |
| **vollständige Enumeration** | alle Fälle eines **endlichen** Bereichs geprüft | `general` nur, wenn die Aussage auf diesen Bereich beschränkt ist oder ihre Reduktion darauf bewiesen ist; sonst `bounded` | Endlichkeit und Vollständigkeit des Bereichs belegt | Fehler im Enumerationscode | nur als Rechnung im Gutachten (`computation`) |
| **numerische Reproduktion** | konkrete Werte nachgerechnet | `instance` (oder `bounded` bei Suche bis N) | Code, Eingabe, Genauigkeit | **kein allgemeiner Beweis** (Regel 2); Rundung | ja: `COMPUTATION_REPRODUCED` (ADR-0002 §5) |
| **empirische Datenprüfung** | Aussage gegen Daten nachgeprüft oder reanalysiert | `sample` | Datensatz, Version, Analyseplan vorab | Stichprobe, Messfehler, Analysefreiheit | teilweise: `evidence_kind = experimental/observational`, `EXPERIMENTALLY_SUPPORTED`; nur über Quellen, keine eigene Reanalyse |
| **Quellenprüfung** | Quelle existiert, ist richtig wiedergegeben, ist nicht zurückgezogen | `provenance` | Belegstelle | Peer Review der Quelle überträgt sich nicht | ja: `source`, `evidence`, `check_extraction`, `amend_source`, `PEER_REVIEWED_SOURCE` |
| **unabhängige fachliche Begutachtung** | begründetes Urteil Sachkundiger | `judgement` | Unabhängigkeit, Beleg | Autorität ≠ Beweis; Authentisierung nur `declared` | ja: `HUMAN_REVIEWED`, `EXTERNAL_EXPERT_CONFIRMED` |
| **Anti-Delphi-Verfahren** | blind entstandene, dann gegengeprüfte Urteile mit gespeichertem Dissens | `judgement` | ≥ 2 Familien, Blindphase, Begründungspflicht | **erzeugt keinen Beweis durch Abstimmung** (Regel 4); Wirksamkeit offen (ADR-0008) | ja: ADR-0001 bis ADR-0008 |

**Eignung je Kategorie** (Reihenfolge = Vorrang bei der Planung, §5 E7):

- **MODEL, formal-mathematisch:** formaler Beweis, symbolische Verifikation, vollständige
  Enumeration (endlicher Bereich), dann Begutachtung oder Anti-Delphi. Diese beiden prüfen die
  Formalisierung und vorgelegte Beweise.
  - Numerische Reproduktion ergänzt nur, etwa durch Gegenbeispielsuche oder Plausibilität.
- **MODEL, Rechen- oder Simulationsaussage:** numerische Reproduktion, dann Begutachtung.
- **EMPIRICAL:**
  1. empirische Datenprüfung;
  2. Quellenprüfung;
  3. fachliche Begutachtung;
  4. Anti-Delphi.
- **NORMATIVE, SPECULATIVE:** keine deterministische Prüfung der Aussage selbst. Hier sind
  Begutachtung und Anti-Delphi das stärkste geeignete Verfahren. Teilaussagen können getrennt
  deterministisch geprüft werden: Fakten in der Begründung, Rechnungen.

## 4. Bestandsaufnahme: die zehn Regeln

| # | Regel | heute abgedeckt | Lücke |
|---|---|---|---|
| 1 | Gültiger Gegenbeweis hat Vorrang vor jedem Mehrheitsurteil | **teilweise.** Keine Mehrheitsregel (ADR-0001 §5.4). Ein *bestätigter* `counterexample` widerlegt auch gegen einstimmige Gegenurteile (ADR-0007 §3, 2a). Der Widerspruch wird markiert. | „Bestätigt“ heißt heute: Alle anderen Gutachter **räumen ein** (`concede`). Ein einzelnes `rebut` hält einen maschinell nachprüfbaren Gegenbeweis auf Dauer im Zustand „strittig“. Die Bestätigung ist sozial, nicht durch Nachprüfung. |
| 2 | Numerische Bestätigung ist kein allgemeiner Beweis | **teilweise.** `COMPUTATION_REPRODUCED` ist ein eigenes Merkmal und ersetzt `INDEPENDENT_DERIVATION` nicht (Validierungsbedingung 7). | Die Reichweite einer Rechnung (`instance`, `bounded`, `general`) wird nicht erfasst. Eine vollständige Enumeration ist von einer Stichprobe nicht zu unterscheiden. |
| 3 | Gescheiterter Beweisversuch widerlegt nicht | **ja.** `attempt` ändert nie den Status des Ziels (ADR-0001 §7). `logical_gap` und `formal_error` widerlegen nie die Aussage (ADR-0007). | Für maschinelle Prüfungen fehlt die Unterscheidung „Beweis vom Prüfer abgelehnt“ (Herleitung gescheitert) gegen „Gegenbeispiel gefunden“. |
| 4 | Jury prüft Beweise, erzeugt durch Abstimmung keinen Beweis | **ja, im Grundsatz.** `validated` heißt „Verfahren bestanden“, nicht „wahr“ (ADR-0001). Es gibt kein Merkmal „bewiesen“. | Es gibt keinen Ort für „formal bewiesen“, der für Gutachten **unerreichbar** ist. Die Prüfung einer Formalisierung durch die Jury, also ihre zulässige Rolle, ist nicht abgebildet. |
| 5 | Methoden mit Voraussetzungen und Gültigkeitsgrenzen dokumentieren | **nein.** `method` hat nur einen Titel und freie Daten. | Pflichtfelder fehlen: Art, Voraussetzungen, Grenzen, Artefakt-Hash, Version. |
| 6 | Vorhandene Methoden vor Neuentwicklung suchen | **teilweise.** Arbeitsregel in `CLAUDE.md`. `attempt` meldet Wiederholungen dokumentierter Fehlschläge (`repeats`). | Methoden haben keinen Duplikat- oder Ähnlichkeitshinweis (Konzepte und Annahmen haben einen). Es gibt keine Abfrage „Methoden für Art und Kategorie“. |
| 7 | Verifizierte Methoden als wiederverwendbare Bausteine | **teilweise.** `method` und `USES_METHOD` gibt es. | Kein Artefakt-Hash, keine Versionierung. Kein Unterschied zwischen geprüfter und ungeprüfter Methode. |
| 8 | Herkunft und Bewährung nachvollziehbar | **teilweise.** Die Herkunft steht in `provenance` (Identitätskette). Fehlschläge stehen in `attempt`. | Die Bewährung wird nicht abgeleitet: Einsätze, reproduzierte Ergebnisse und bekannte Fehler je Methode. |
| 9 | Prüfung des Prüfskripts ≠ Prüfung des Claims | **nein.** | Die Richtigkeit eines Skripts hat keinen eigenen Prüfgegenstand. Ein fehlerhaftes Skript entwertet heute keine Prüfung, die darauf beruht. |
| 10 | Mehrere Verfahren ergänzen sich | **ja.** Prüfmerkmale sind unabhängige Bits mit Belegen. Es gibt keinen Gesamtscore. | – (die neuen Merkmale fügen sich ein) |

**Zusammengefasst:**
- **Abgedeckt:** Regeln 3 und 10, Regel 4 im Grundsatz.
- **Teilweise:** Regeln 1, 2, 6, 7, 8.
- **Fehlt:** Regeln 5 und 9. Außerdem fehlt die Wahl des Verfahrens nach Stärke überhaupt.
  Heute führt jeder Weg zur Prüfung über eine Begutachtungsrunde.

## 5. Minimal notwendige Erweiterungen

Jede Erweiterung nutzt Vorhandenes und fügt nur hinzu, was fehlt.
- Neue Pflichtregeln gelten erst ab einer neuen Engine-Generation (`gen`). Geänderte
  Statusableitung gilt nur in einem neuen Regelwerk (`status_logic`).
- Alte Journale werden unverändert wiedergegeben.
- Gehashte Pakete und das Regelwerk des Wirksamkeitstests (`status_logic: 2`) bleiben
  byte-gleich.

### E1 Prüfart, Reichweite und Methodenbeschreibung (Regeln 5, 6, 7)

- **Vokabular** in `vocab.py`, nur Erweiterung:
  - `CHECK_KINDS` = die acht Arten aus §3;
  - `CHECK_SCOPES` = die Reichweiten aus §2.
- **Methode** bekommt Pflichtfelder (ab neuer `gen`):
  - `check_kind`;
  - `preconditions` (Liste);
  - `limits` (Liste, Gültigkeitsgrenzen);
  - `scope` (größte erreichbare Reichweite);
  - `artifact {ref, sha256}`, wo es Code oder eine Beweisdatei gibt;
  - `tool` (Werkzeug und Version).
- **Versionen statt Änderung.** Eine Methode ist unveränderlich wie eine Prämisse
  (ADR-0003 §1). Eine Änderung ergibt eine neue Methode. Die alte geht in den Lebenszyklus
  `superseded`, wie ein Claim nach `refine`. Neu ist dafür eine Relation `SUPERSEDES`
  (Methode → Methode); `REFINES` gilt heute nur zwischen Claims.
- **Duplikate.** Gleicher Artefakt-Hash → Hinweis „Methode existiert als M-n“. Ähnlicher Titel
  → Ähnlichkeitshinweis wie bei Annahmen. Nie zusammengeführt (ADR-0003).
- **Abfrage** `methods_for(check_kind, category)`: vorhandene Methoden mit Bewährung (E6),
  damit vor einer Neuentwicklung gesucht werden kann.

### E2 Prüfergebnis als Journalereignis: `record_check` (Regeln 3, 5, 8)

**Grundsatz.** Die Engine führt **keinen** Code aus und ruft kein Modell (wie Joni: einmal
ausführen, Ergebnis festhalten). Ausgeführt wird außerhalb, in einem Workflow oder per Hand.
Journalisiert wird nur das Ergebnis mit Hashes.

**Felder:**
- `target` (Claim) und `method` (M-n);
- `formalization`, falls vorhanden, als `{text, sha256}`;
- `input {ref, sha256}`, `output {ref, sha256}`;
- `runtime` (Werkzeug, Version, Umgebung).

Die Identität einer Prüfung ist der Hash aus Methode, Eingabe, Laufzeitangabe und Ausgabe
(entsprechend MIVP §3).

**Ergebnis:**
- `holds`: die Prüfung bestätigt die Aussage in ihrer Reichweite;
- `witness_against`: konkretes Gegenbeispiel, mit `witness` als Eingabe, die die Aussage
  verletzt;
- `rejected`: Beweis vom Prüfer abgelehnt oder Herleitung gescheitert. **Widerlegt nicht**
  (Regel 3). Wird zusätzlich als `attempt` mit `failure` geführt;
- `undecided`: Zeitlimit, SMT `unknown`, formal unentscheidbar;
- `error`: technischer Fehler, kein Ergebnis (wie ADR-0007 §4).

**Reichweite.** `scope` darf höchstens die Reichweite der Methode sein. Beispiel: Eine Suche
bis N ist `bounded` mit Angabe von N und nie `general`.

**Nachweisstufen** (ADR-0002 §5, wiederverwendet):
- *behauptet:* nur beschrieben;
- *dokumentiert:* Artefakte mit Hash;
- *reproduziert:* Eine **andere** Identität meldet für dieselbe Methode und dieselbe Eingabe
  denselben Ausgabe-Hash.

Eine Wiederholung durch eine Automationsidentität (CI) zählt als Reproduktion, bleibt aber
`declared` (ehrliches MIVP). Eine Selbstauskunft setzt nie ein Bit.

### E3 Formalisierungsprüfung: `check_formalization` (Regeln 4, 9)

- **Analog zu `check_extraction`:** Eine andere Identität als der Formalisierer urteilt
  `faithful` oder `unfaithful`, mit Begründung.
- **Bei `unfaithful`** entsteht ein Einwand der Art `extraction`. Er ist prozedural und sperrt
  die Anrechnung der Prüfung, widerlegt aber nichts.
- **Rolle der Jury.** Hier ist die Jury am richtigen Platz. Sie prüft, ob der Beweis die
  richtige Aussage zeigt (Geltungsbereich, Annahmen, Definitionen). Den Beweis selbst erzeugt
  sie nicht.
- **Anrechnung.** Ohne treue Formalisierung zählt kein formaler, symbolischer oder
  enumerativer Befund für die Aussage.

### E4 Vorrang des nachgeprüften Gegenbeweises (Regel 1) — Statuslogik 3

**Wann eine Prüfung widerlegt.** Eine Prüfung mit `witness_against` widerlegt die Aussage
**durch Regel**, ohne Zustimmung der Gutachter, wenn alle vier Bedingungen gelten:
1. Sie ist *reproduziert* (E2).
2. Die Formalisierung ist als `faithful` geprüft (E3). Bei einem direkt in der Sprache der
   Aussage nachrechenbaren Gegenbeispiel genügt die Prüfung, dass die Eingabe im
   Geltungsbereich liegt.
3. Ihre Methode ist nicht widerlegt oder strittig (E6).
4. Gegen die Prüfung selbst ist kein Einwand offen (siehe unten).

**Was dagegen zählt:**
- Gegenurteile von Gutachtern ändern das nicht, gleich wie viele. Der Widerspruch wird mit
  `VERDICT_OBJECTION_CONFLICT` sichtbar gemacht.
- Angreifbar ist die **Prüfung**, nicht das Abstimmungsergebnis. Zulässig ist ein Einwand
  gegen den Prüfungs-Handle:
  - `formal_error`: Fehler im Skript;
  - `extraction`: Formalisierung untreu;
  - `scope`: Eingabe außerhalb des Geltungsbereichs.
- Solange ein solcher Einwand offen ist, wirkt die Prüfung nicht. Dann gilt der Status aus den
  übrigen Regeln.

**Umgekehrt:** Ein `holds` ist kein Gegenstück zur Widerlegung.
- Es setzt höchstens ein Merkmal (E5) und validiert allein nie.
- Validierung bleibt ein Verfahrensbegriff (ADR-0001 §5.4).

**Einordnung.** Statuslogik 3 ist ein Parameter eines **neuen** Regelwerks. Regelwerke mit
Logik 1 oder 2, darunter das des Wirksamkeitstests, bleiben unverändert. Eine Runde bindet das
beim Öffnen gültige Regelwerk.

### E5 Prüfstärke getrennt vom Status (Regeln 2, 4, 10)

- **Neues Merkmal `FORMALLY_VERIFIED`** (Bit 14, nur angehängt). Es wird gesetzt bei einer
  Prüfung mit allen folgenden Eigenschaften:
  - Ergebnis `holds`;
  - Art formaler Beweis, symbolische Verifikation oder vollständige Enumeration;
  - Reichweite `general`;
  - Stufe *reproduziert*;
  - Formalisierung `faithful`;
  - Methode nicht widerlegt.
- **Wer es nicht setzen kann:**
  - Kein Gutachten, kein Jury-Urteil und keine Mehrheit setzt es (Regel 4).
  - Eine numerische Reproduktion setzt es nie (Regel 2). Sie bleibt `COMPUTATION_REPRODUCED`
    mit ihrer Reichweite.
- **Übersicht der Prüfungen** im Validierungsbericht: Art, Stufe, Reichweite und Ergebnis je
  Prüfung, nebeneinander und ohne Verrechnung (Regel 10, Alexandria IV.6).
- **Offene Frage (Nutzer):** Soll `FORMALLY_VERIFIED` in einem neuen Regelwerk Bedingung 7
  für MODEL-Aussagen (unabhängige Herleitung) erfüllen? Vorschlag: ja, als eine Linie. Die
  übrigen Bedingungen (Blindphase, Familien) bleiben, solange eine Runde verlangt wird.
  - Der Vorschlag ist nicht entschieden und nicht Standard.

### E6 Methode als eigener Prüfgegenstand und ihre Bewährung (Regeln 7, 8, 9)

**Methodenaussage.** Die Richtigkeit einer Methode ist ein **eigener Claim**, etwa: „M-n
entscheidet Aussagen der Klasse K unter den Voraussetzungen V korrekt“. Er hängt über eine neue
Relation `CONCERNS_METHOD` (Claim → Methode) an der Methode. Er wird mit allen Verfahren
geprüft, auch begutachtet, und hat seinen eigenen Status. Die Prüfung des Skripts bleibt so von
der Prüfung des damit untersuchten Claims getrennt (Regel 9).

**Rückwirkung.**
- Wird die Methodenaussage widerlegt oder strittig, zählen Prüfungen mit dieser Methode nicht
  mehr.
- Claims, deren Status darauf beruhte, werden `needs_rereview`. Das nutzt den vorhandenen
  Mechanismus „Grundlage verloren“ (ADR-0001 §5.2).

**Bewährung (abgeleitet, nur Zählung):**
- Einsätze;
- reproduzierte Ergebnisse;
- Ergebnisse, die später durch eine andere Art bestätigt oder widerlegt wurden;
- bekannte Fehler: Einwände gegen Prüfungen und Fehlschläge in `attempt`.

Es gibt keine Zuverlässigkeitsquote als Wahrscheinlichkeit. Wo keine unabhängige Referenz
existiert, wird keine Fehlerquote berechnet. Die Bewährung gilt für genau diese Version und
Klasse (DESi S7: keine Vererbung auf neue Versionen oder fremde Klassen).

**Methodenvererbung.** Prüfungen mit demselben Artefakt-Hash, oder mit Methoden derselben
`SUPERSEDES`-Kette ohne geänderte Logik, bilden **eine** Herleitungslinie (Erweiterung der
Union-Find in `rules.derivation_lines`). Drei Läufe desselben Skripts sind eine Prüfung,
nicht drei.

**Freigabe.** Eine automatische Beförderung gibt es nicht (Joni S4). Ob eine Methode für die
automatische Prüfplanung (E7) in Frage kommt, liest die Planung aus Status und Bewährung ab.
Ein eigener Freigabestatus ist nicht nötig.

### E7 Prüfplanung: stärkstes geeignetes, wirtschaftlich vertretbares Verfahren

**Ort.** Außerhalb der Engine, im Forschungsclient (`layer9db/research/`, Journal-Client wie
ADR-0006). Regelbasiert, ohne Modellaufruf.

**Funktion `check_plan(claim)`.** Aus Kategorie, Formmerkmalen und vorhandenen Methoden
(`methods_for`, E1) entsteht eine geordnete Liste von Prüfungen nach §3. Formmerkmale sind:
- liegt eine Formalisierung vor;
- ist der Bereich endlich;
- gibt es einen Datensatz oder eine Quelle.

Zu jeder Prüfung gibt die Liste an:
- die Kostenschätzung (deterministische Läufe in CI kosten kein API-Geld, Jury-Läufe nach den
  Schätzern aus ADR-0006 und ADR-0008);
- die erreichbare Reichweite.

**Regel gegen die automatische Jury.**
- Eine Jury (Anti-Delphi-Runde mit Modellen) wird automatisch nur geplant, wenn keine
  deterministische Prüfung geeignet und verfügbar ist, oder als Ergänzung: für Formalisierung,
  Beweisprüfung, Deutung.
- Jede übergangene stärkere Prüfung wird mit Grund festgehalten: `not_applicable`,
  `no_method`, `cost` mit Schätzung, `tool_unavailable`. Das Übergehen ist so prüfbar.
- Eine Kennzahl zählt Jury-Runden, für die eine geeignete reproduzierte Methode vorhanden war.

**Wirtschaftlichkeit.**
- Bezahlte Läufe bleiben an den Workflow-Schalter und die Budgetgrenze gebunden.
- Die Planung schlägt vor; die Freigabe bezahlter Prüfungen bleibt beim Menschen.
- Die Modellauswahl je Thema und ihre Wirtschaftlichkeitsprüfung (offen, HANDOVER) sind Eingaben
  dieser Planung, nicht Teil dieses ADR.

## 6. Was ausdrücklich nicht gebaut wird

- keine Codeausführung und kein Modellaufruf in der Engine;
- keine fest eingebaute Abhängigkeit von einem bestimmten Beweisassistenten. Lean, Coq, Z3 und
  SymPy sind austauschbare Werkzeuge einer Methode (Regel „keine zwingende Abhängigkeit von
  einem Anbieter“ sinngemäß);
- kein Gesamtscore über Verfahren und keine Zuverlässigkeitsquote als Wahrscheinlichkeit;
- keine automatische Beförderung von Methoden;
- keine neue Infrastruktur für die Suche vor der Neuentwicklung, außer der Abfrage
  `methods_for` (Regel 6 bleibt Arbeitsregel);
- keine Änderung an ADR-0008.

## 7. Verhältnis zum Wirksamkeitstest (ADR-0008)

Der Versuchsplan bleibt unverändert.

**Folge für die spätere Deutung** (hier festgehalten, nicht in ADR-0008 eingefügt, um den
eingefrorenen Plan nicht zu berühren):
- 29 der 35 Referenzen werden deterministisch nachgerechnet
  (`tools/check_efficacy_references.py`). Allgemeine Aussagen prüft das Skript nur durch Suche
  bis N = 2000, also mit Reichweite `bounded`. Die allgemeinen Beweise stehen in den
  Referenzen.
- Im Betrieb nach diesem ADR würden solche Claims zuerst deterministisch geprüft.
- Der Versuch misst den Anti-Delphi-Austausch also gerade an Aussagen, für die es eine stärkere
  Prüfung gibt. Das ist für die Messung nötig, weil es eine Referenz braucht.
- Sein Ergebnis gilt für die Rolle der Jury dort, wo keine deterministische Prüfung möglich ist
  (NORMATIVE, SPECULATIVE, Deutung, Formalisierung), nur **übertragen**. Das ist eine
  Gültigkeitsgrenze, die im Abschlussbericht des Versuchs zu nennen ist.

## 8. Freigabe, Präzisierungen und Umsetzung

**Präzisierungen der Freigabe** (Nutzer, 2026-12-17) und wo sie umgesetzt und geprüft sind
(`tests/test_verification.py`):

| | Präzisierung | Umsetzung |
|---|---|---|
| P1 | Ein gültiger, unabhängig überprüfter Gegenbeweis widerlegt ohne menschliche Beteiligung und unabhängig von Mehrheitsurteilen. | `rules.check_states` → `refutes`; Status `refuted` vor jeder Runde, auch gegen einstimmiges `support` (dann `VERDICT_OBJECTION_CONFLICT`). Test: alle Prüfschritte durch Werkzeug- und LLM-Identitäten. |
| P2 | Reproduktion desselben Skripts mit gleichem Ausgabe-Hash belegt Reproduzierbarkeit, keine Richtigkeit. Gegenbeispiele werden unabhängig auf Voraussetzungen und Widerlegungswirkung geprüft. | Stufe `reproduced` allein bewirkt nichts. `check_witness` verlangt beide Aussagen (`preconditions_met`, `refutes`) mit Begründung, von einer Identität, die weder die Prüfung erfasst noch den Claim aufgestellt hat. Abweichende Reproduktion → Einwand gegen die Prüfung. |
| P3 | `FORMALLY_VERIFIED` zählt als eine Herleitungslinie; Wiederholungen erzeugen keine Unabhängigkeit. | Unter `status_logic: 3` genau +1 Linie, gleich wie viele Prüfungen. |
| P4 | Beweis, symbolische Verifikation und Enumeration bleiben unterscheidbar. | Sammelbit `FORMALLY_VERIFIED` plus je Art ein eigenes Bit (`FORMAL_PROOF_CHECKED`, `SYMBOLICALLY_VERIFIED`, `EXHAUSTIVELY_ENUMERATED`, Bits 14–17); die Art steht unveränderlich in der Prüfung. |
| P5 | Offene begründete Einwände gegen eine Prüfung oder ihre Methode setzen Widerlegungs- und Verifikationswirkung aus. | Einwand mit `against: U-n` oder `target: M-n`; offen oder bestätigt → `suspended`. Zurückziehen hebt die Aussetzung auf. |
| P6 | Fehlerhafte Methode: abhängige Ergebnisse identifizierbar, nötigenfalls zur Neuprüfung vorgemerkt; keine automatische Umkehrung. | `query.dependents_of_method`, `query.method_record`. Eine Prüfung, die entscheiden oder verifizieren würde, aber ausgesetzt ist, setzt den Claim auf `needs_rereview` — nie auf das Gegenteil. |
| P7 | Schrittweise, mit Regressionstests, unverändertem Replay, aktuellem `HANDOVER.md`. | 26 Tests in `test_verification.py`, 6 in `test_replay_history.py`; Replay-Vergleich siehe Abgrenzung. |
| P8 | Vorher die beiden Parserbefunde zu `4533246` beheben. | ADR-0008 Fassung 6 (`fe9cb97`), vor der Umsetzung. |
| P9 | Wirksamkeitstest getrennt; keine bezahlten Aufrufe. | Keine Änderung an ADR-0008 durch diese Umsetzung; kein Modellaufruf. |

**Umgesetzt:**

| Schritt | Inhalt | Code |
|---|---|---|
| 1 | Vokabular (`CHECK_KINDS`, `CHECK_SCOPES`, `KIND_SCOPES`, `CHECK_RESULTS`); Methodenfelder ab Generation 5 (Art, Voraussetzungen, Grenzen, Reichweite, Artefakt); Hinweise auf gleiche Artefakte und ähnliche Titel; `record_check` mit Hashes; Nachweisstufen; `methods_for` | `vocab.py`, `engine._check_method_fields`, `engine._op_record_check`, Tabelle `checks`, `query.methods_for` |
| 2 | `check_formalization`, `check_witness`; Merkmale (P4); Prüfübersicht im Statusdatensatz (`checks`, nur wenn vorhanden) | `engine`, `rules.check_states`, `rules.Derived` |
| 3 | Widerlegung durch nachgeprüftes Gegenbeispiel (P1, P2); Aussetzung (P5); Neuprüfung statt Umkehr (P6); `status_logic: 3` für P3 | `rules.derive` |
| 4 | `CONCERNS_METHOD`, `SUPERSEDES`; Einwände gegen Methoden; Weitergabe an abhängige Claims; Bewährung als Zählung | `engine._claims_affected_by`, `engine._recompute`, `rules.method_suspension`, `query.method_record`, `query.method_versions`, `query.dependents_of_method` |
| 5 | Prüfplanung; Kennzahl „Jury trotz entscheidender Prüfung“ | `research/check_plan.py`, `metrics.jury_despite_check` |

## 9. Abweichungen vom Entwurf (§5) und Gründe

1. **Widerlegung nicht an Statuslogik 3 gebunden (E4).** Prüfungen gibt es erst ab
   Generation 5, also ändern sie keine historische Wiedergabe. Eine Widerlegung muss auch ohne
   Begutachtungsrunde wirken; ein Regelwerk wird aber erst beim Öffnen einer Runde gebunden.
   Deshalb wirkt das nachgeprüfte Gegenbeispiel unabhängig vom Regelwerk. `status_logic: 3`
   regelt nur, ob `FORMALLY_VERIFIED` als Herleitungslinie zählt (P3).
2. **Gegenbeispiel: Zeugenprüfung statt Formalisierungsprüfung.** Für die Widerlegung prüft
   `check_witness` das Gegenbeispiel unmittelbar an der Aussage, wie sie formuliert ist
   (Voraussetzungen und Widerlegungswirkung, P2). Eine Formalisierungsprüfung ist dafür nicht
   nötig; für die positive Verifikation bleibt sie Pflicht.
3. **Vier Bits statt einem** (P4).
4. **Keine Linienzusammenlegung über Methodenketten.** Da `FORMALLY_VERIFIED` genau eine Linie
   ist (P3), braucht es keine Union über Artefakt-Hashes. Übernimmt ein Gutachten die Herleitung
   einer Prüfung, gibt es `derivation.kind = adopted` an; das ist ohnehin keine eigene Linie.
5. **Einwände gegen eine Prüfung wirken nur auf die Prüfung.** Sie gehen nicht in die
   Vorrangordnung des Claims ein (ein `scope`-Einwand gegen ein Gegenbeispiel macht den Claim
   nicht „strittig“) und setzen nicht das Merkmal `OPEN_OBJECTION`; sie stehen in der
   Prüfübersicht unter `suspended`.
6. **Gescheiterte Prüfungen** (`rejected`, `undecided`, `error`) erscheinen in `dead_ends`
   statt als zusätzliche `attempt`-Knoten.
7. **Vorgeschlagene Methodenaussagen zählen.** Ein `CONCERNS_METHOD`-Link wirkt auch im Zustand
   `proposed`. Begründung: Einwände gegen Methoden darf ohnehin jede Identität erheben (P5);
   sonst könnte ein Modell eine Methode direkt anfechten, aber nicht über eine Methodenaussage.
8. **Keine Beispielmethode aus `tools/check_efficacy_references.py`.** Die Nachrechnungen
   gehören zu den Referenzlösungen des Wirksamkeitstests; sie dürfen keinem Modell zugänglich
   werden und bleiben deshalb außerhalb jedes Wissensspeichers.

## 9a. Korrektur K1 nach Gegenprüfung von `ff4e424`

**Befund (Gegenprüfung, synthetisch, reproduzierbar).** Ein kritischer Einwand gegen die
*einzige Reproduktion* einer Prüfung ließ die Aussage `refuted`. Ebenso blieb
`FORMALLY_VERIFIED` trotz angefochtener Reproduktion gesetzt. Ein Einwand gegen die ursprüngliche
Prüfung wirkte dagegen richtig (`needs_rereview`).

**Ursache.** `rules.check_states` berücksichtigte Einwände nur gegen die ursprüngliche Prüfung und
ihre Methode. Jede passende Reproduktion zählte als Nachweis, auch eine angefochtene. Das
verletzte P2 und P5.

**Korrektur.**
- Eine Reproduktion zählt für die Nachweisstufe nur, solange gegen sie selbst kein offener oder
  aufrechterhaltener Einwand vorliegt. Läuft sie über eine andere Methode, darf auch diese nicht
  ausgesetzt sein.
- Bleibt keine gültige Reproduktion übrig, sinkt die Stufe auf `documented`, und die Prüfung gilt
  als **ausgesetzt**. Damit entfallen Widerlegungswirkung und formale Verifikation, und die
  Aussage wird `needs_rereview`, genau wie bei einem Einwand gegen die Prüfung selbst (P6). Eine
  angefochtene Reproduktion lässt die Wirkung also nicht stillschweigend verschwinden.
- Fällt der Einwand weg (zurückgezogen, verworfen), wirkt die Reproduktion wieder.
- Angefochtene Reproduktionen werden als `contested_reproductions` ausgewiesen.

**Tests.** Drei Regressionstests in `tests/test_verification.py`:
- einzige Reproduktion angefochten (Widerlegung);
- einzige Reproduktion angefochten (formale Verifikation);
- mehrere Reproduktionen, nur eine angefochten: die Wirkung bleibt; erst wenn alle angefochten
  sind, wird sie ausgesetzt.

Alle drei scheitern auf `ff4e424` und bestehen nach der Korrektur.

**Replay.** Prüfungen gibt es erst ab Generation 5. Kein historisches Journal enthält eine, die
Replay-Tests bleiben unverändert grün.

**Nicht geändert.** Das ältere Merkmal `COMPUTATION_REPRODUCED` (ADR-0002, Rechnungen in Reviews)
ist ein reines Nachweismerkmal ohne Widerlegungs- oder Verifikationswirkung. Es ist nicht
Gegenstand dieser Korrektur. Eine Änderung dort würde die Wiedergabe historischer Journale
berühren und bräuchte ein Gen-Gate.

## 10. Grenzen

- **Ausführung außerhalb.** Die Engine prüft Hashes und Regeln, nicht, ob ein Skript
  tatsächlich lief oder richtig ist. Dafür gibt es die Reproduktion durch eine andere Identität,
  die unabhängige Prüfung von Formalisierung und Gegenbeispiel und Einwände gegen Methoden.
- **Unabhängigkeit ist erklärt.** Zwei Werkzeugidentitäten können auf derselben Maschine laufen;
  Identitäten registriert nur ein Mensch, ihre Unabhängigkeit bleibt `declared` (ehrliches
  MIVP).
- **Planung schlägt vor.** `check_plan` liest die vom Aufrufer erklärten Formmerkmale; es
  erkennt nicht selbst, ob eine Aussage formalisierbar ist. Bezahlte Prüfungen bleiben an
  Freigabe, Workflow-Schalter und Budgetgrenze gebunden.
- **Bewährung ist eine Zählung.** `method_record` zählt Einsätze, Reproduktionen, Aussetzungen
  und Übereinstimmung mit Prüfungen anderer Art; daraus wird keine Zuverlässigkeitsquote.

## 11. Entwurf der Umsetzung (Fassung 1, überholt durch §8)

Die drei offenen Entscheidungen unten sind beantwortet: alle Schritte freigegeben; `FORMALLY_VERIFIED` zählt als eine Linie (P3); ein unabhängig überprüfter Gegenbeweis widerlegt ohne menschliche Beteiligung (P1).

| Schritt | Inhalt | Generation / Regelwerk | Kosten |
|---|---|---|---|
| 1 | E1 + E2: Vokabular, Methodenfelder, `record_check`, Nachweisstufen, Duplikathinweise, `methods_for` | neue `gen` | keine API-Kosten |
| 2 | E3 + E5: `check_formalization`, Merkmal `FORMALLY_VERIFIED`, Prüfübersicht | neue `gen` | keine |
| 3 | E4: Statuslogik 3, mit Regressionstests (Gegenbeweis gegen einstimmige Gegenurteile; Einwand gegen die Prüfung setzt sie aus; Logik 2 unverändert) | neues Regelwerk | keine |
| 4 | E6: `CONCERNS_METHOD`, Rückwirkung, Bewährung, Linien | neue `gen` | keine |
| 5 | E7: `check_plan` im Forschungsclient; erste Methode als Beispiel, etwa die Nachrechnungen aus `tools/check_efficacy_references.py` als `numerical` bzw. `enumeration` mit Reichweite `bounded` | – | keine; Werkzeuge in CI frei |

**Jeder Schritt:**
- Tests für die Regeln dieses ADR;
- Replay alter Journale unverändert;
- `HANDOVER.md` nachgeführt.

**Offene Entscheidungen des Nutzers:**
1. Freigabe der Schritte.
2. Frage in E5: Erfüllt `FORMALLY_VERIFIED` die Validierungsbedingung 7?
3. Ob ein reproduzierter Gegenbeweis ohne menschliche Beteiligung widerlegen soll. Regel 1
   spricht dafür. Die Rückkehr bleibt über einen Einwand gegen die Prüfung offen.
