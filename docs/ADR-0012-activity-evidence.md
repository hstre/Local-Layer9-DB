# ADR-0012 — Tätigkeitsnachweis, Abdeckung und Overclaiming-Kontrolle

Status: **Entwurf (Fassung 1), umgesetzt als Erprobung, zur Gegenprüfung.** Die Umsetzung
(§6) arbeitet nur mit synthetischen Daten. Produktive Forschungsdaten werden erst nach ausdrücklicher Freigabe
angebunden, die Website erst nach Freigabe veröffentlicht.
Datum: 2026-12-17.
Anlass: Arbeitsauftrag „Layer 9: Tätigkeitsnachweis, Overclaiming-Kontrolle und
Live-Dashboard“.

Keine Engine-Generation, keine Regeländerung. Das Haupt-Journal (`data/journal/ops.jsonl`)
und alle Ableitungen aus ihm bleiben byte-identisch.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

**Gefunden in diesem Repo:**
- **ADR-0001 §2:** Administration, Begutachtung, abgeleiteter Status und Freigabe sind
  getrennte Ebenen. Ein Tätigkeitsnachweis ist eine fünfte Ebene: Er sagt, *was getan wurde*.
  Er sagt nie, ob etwas *stimmt*.
- **ADR-0002 §5:** behauptet < dokumentiert < geprüft < reproduziert. Eine Selbstauskunft setzt
  nie ein höheres Niveau. Das gilt hier wörtlich für Tätigkeiten.
- **ADR-0002 §2 / ADR-0003 §2:** `access.py` ist der einzige Lesepfad für Gutachteninhalte.
  Blinde Runden und eingefrorene Basis sind unsichtbar, auch über Zählungen.
- **ADR-0004 §3:** Aufgaben sind Logistik, kein Wissen. Ihr Zustand folgt der Journalzeit.
- **ADR-0005 §3:** Automationsidentitäten (Werkzeug, `automation: true`) werden von einem
  Menschen registriert. Das ist das Vorbild für Beobachter.
- **ADR-0006:** Forschungsläufe schreiben jede rohe Modellantwort mit (`responses.jsonl`). Der
  Lauf-Harness sieht also genau, welcher Inhalt an ein Modell ausgeliefert wurde. Das ist der
  erste tatsächlich beobachtbare Kanal.
- **ADR-0009/0011:** `record_check` mit `reproduces` und Ausgabe-Hash ist der bestehende
  Nachweis für „ausgeführt / reproduziert“. Er wird referenziert, nicht dupliziert.
- **Kleinflasche (`research/kleinflasche/`):** Die Berichte enthalten nur erklärte
  Arbeitsnachweise. Für keine historische Sitzung gibt es Zugriffsprotokolle.

**Gefunden in verwandten Projekten:**
- **Joni** `src/joni/autonomy/layer9_view.py`:
  - eine statische, in sich geschlossene HTML-Karte mit eingebetteten Daten und Vanilla-JS;
  - Zustände in Farbe *und* Symbol *und* Wort, nie Farbe allein.
  - Das Dashboard übernimmt dieses Muster.
- **DESi:**
  - `paper_integrity` und `hype_detection` prüfen Überbehauptungen *im Text*, gegen die Belege
    eines Papiers;
  - append-only Ledger.
  - Für *geleistete Arbeit* gibt es dort nichts. Das Prinzip „Behauptung gegen Beleg, Urteil
    mit Grund, kein Gesamtwert“ wird übernommen.
- **Alexandria-MIVP:** erklärte, hash-gebundene Identitätsprofile, keine Hardware-Attestierung.
  Gehostete Chat-Modelle bleiben `declared`.

**Nicht gefunden:**
- ein Tätigkeits- oder Zugriffsprotokoll;
- eine Abdeckungsberechnung über Dokumentbereiche;
- eine Unterscheidung beobachteter und erklärter Tätigkeit.

Es entsteht also nichts doppelt.

## 1. Befunde

**T-1 · Keine Tätigkeitsebene.**
- Das Journal hält Claims, Prüfungen und Gutachten.
- Ob ein Gutachter das Dokument gelesen hat, auf das er sich beruft, steht nirgends.
- Eine Aussage wie „vollständig gelesen“ ist heute nicht prüfbar.

**T-2 · Wer würde protokollieren?**
- Ein Modell, das seine eigenen Zugriffe protokolliert, stellt sich seinen Nachweis selbst aus.
- Zulässig ist nur ein Protokoll, das eine *andere* Instanz schreibt: der Harness, der den
  Prompt baut; ein CI-Lauf, der ein Skript ausführt; ein Server, der eine Datei ausliefert.

**T-3 · Nicht jeder Kanal ist beobachtbar.**
- Ein Gespräch in einer fremden Chat-Oberfläche hinterlässt bei uns nichts.
- Fehlen dort Protokolle, ist das kein Beleg für Unterlassung.

**T-4 · Was ist beobachtbar?**
- Ausgeliefert: welche Bereiche eines Dokuments eine Instanz übergeben hat. Beobachtbar.
- Bearbeitet: ob ein Modell den Text verarbeitet hat. Höchstens indirekt beobachtbar, über ein
  Ergebnis, das nachweislich auf genau diesen Bereichen beruht.
- „Gelesen“ ist deshalb nie mehr als „ausgeliefert“.

**T-5 · Datenschutz.**
- `data/` ist öffentlich auf GitHub.
- Ein Tätigkeitsprotokoll enthält Suchanfragen, Dateipfade, Sitzungszeiten und Zugriffe auf
  versiegelte Runden.
- Schon die Anzahl der Zugriffe auf eine blinde Runde kann ein Gutachten verraten.

## 2. Entscheidung (Vorschlag)

### 2.1 Eigenes Tätigkeitsjournal neben dem Haupt-Journal

- **Ort:** ein eigenes Verzeichnis, z. B. `<home>/activity/`, mit `events.jsonl` und dem
  Cache `.cache/activity.sqlite` darin.
- **Journal:** append-only und hash-verkettet. Es ist dieselbe `Journal`-Klasse wie beim
  Haupt-Journal.
- **Cache:** Er ist eine deterministische Funktion des Journals. Nach einem Rebuild sind alle
  Ansichten identisch (Test 12).
- **Lesen:**
  - Es *liest* Identitäten, Claims, Aufgaben und Prüfungen des Haupt-Journals.
  - Es *schreibt nie* hinein.
  - `rules.derive` kennt es nicht.
  - Kein Tätigkeitsnachweis ändert einen epistemischen Status.
- **Warum getrennt:**
  - Datenschutz: Produktive Tätigkeitsdaten liegen nicht im öffentlichen `data/`.
  - Null Replay-Risiko für das Haupt-Journal.
  - Ein anderer Lebenszyklus: Tätigkeiten sind Logistik, kein Wissen. Das entspricht
    ADR-0004 §3.
- **Speicherort produktiver Daten:** Er ist Teil der Freigabe (§5). Er liegt nicht im
  öffentlichen Repo. Die Demo liegt unter `research/activity_demo/` und ist vollständig
  synthetisch.

### 2.2 Wer was schreiben darf

Jeder Eintrag nennt `actor` (ein `I-n` des Haupt-Journals) und eine Herkunft `origin`.

**`observed`, ein technischer Nachweis:**
- Nur ein **Beobachter** darf ihn schreiben.
- Ein Beobachter ist eine Werkzeug-Identität (`kind: tool`) des Haupt-Journals.
- Ein Mensch erklärt sie im Tätigkeitsjournal per `register_observer` zum Beobachter und nennt
  dabei ihre Kanäle.
- Ein Modell (`llm`) kann nie Beobachter sein, auch nicht über `via`.
- Ein Beobachter beobachtet nie eine Sitzung, deren Teilnehmer er selbst ist. Der Vergleich
  läuft über den Prinzipal (`conflicts.principal`).
- Ein Versuch, als Teilnehmer einen technischen Nachweis einzutragen, wird abgewiesen
  (Test 14).

**`declared`, eine Selbstauskunft:**
- Jeder Teilnehmer darf sie für sich selbst schreiben: Arbeitsbehauptung, Selbstbericht,
  Korrektur.
- Sie ist sichtbar als *erklärt* gekennzeichnet.
- Sie hebt nie ein Nachweisniveau.

**Administrativ (nur Mensch):**
- Beobachter registrieren und entziehen;
- Arbeitsaufträge und ihren Umfang festlegen und ändern (§2.4).

**Grenze, ehrlich benannt:**
- Im geltenden Vertrauensmodus ist die Identität des Schreibenden *erklärt*, nicht
  kryptografisch belegt.
- Die Regel „nur Beobachter schreiben `observed`“ erzwingt die Engine.
- Dass hinter dem Beobachter-Handle wirklich der Harness steht und nicht das Modell, sichert erst
  eine Signatur. Diese ist nicht Teil dieses Auftrags („keine zusätzliche
  Authentifizierungsinfrastruktur“).
- Bis dahin ist ein Beobachternachweis so stark wie die Betriebsumgebung, die ihn schreibt.
  Für CI-Läufe ist das der GitHub-Runner, für den Forschungs-Harness der Workflow.
- Das Dashboard zeigt diese Stufe an.

### 2.3 Ereignisse und Nachweisniveaus

Die Niveaus sind **keine aufsteigende Skala**. Jedes beantwortet eine eigene Frage und wird
einzeln ausgewiesen:

| Niveau | Ereignis (`observed`) | Frage |
|---|---|---|
| Angefordert | `requested` | Hat der Teilnehmer den Bereich verlangt? |
| Abgerufen | `fetched` | Hat die Instanz die Quelle beschafft (Version, sha256)? |
| Ausgeliefert | `delivered` | Welche Bereiche erhielt der Teilnehmer, gekürzt oder nicht? |
| Bearbeitet | `processed` | Gibt es ein Ergebnis (Hash), das nachweislich diese Bereiche als Eingabe hatte? |
| Ausgeführt | `executed` | Lief Skript X (sha256, Version, Interpreter) mit Exit-Code und Ausgabe-Hash? |
| Reproduziert | Verweis auf `record_check` mit `reproduces` im Haupt-Journal | — |
| Verifiziert | Verweis auf eine verifizierende Prüfung im Haupt-Journal | — |

Weitere `observed`-Ereignisse:
- `session_open` / `session_close`;
- `aborted` (mit Grund);
- `failed` (Schritt, Fehler);
- `search` (Anfrage nur als Hash, außer ausdrücklich öffentlich);
- `reused` (ein Ergebnis wurde aus einer früheren Sitzung übernommen, mit Quelle);
- `cost` (nur tatsächliche Kosten aus einer Abrechnung oder API-Antwort, nie geschätzt).

**Unbeobachtbar** ist alles, wofür kein Beobachter einen Kanal angemeldet hat. Das Ergebnis
lautet dann **unbekannt**, nie „nicht erfolgt“.

### 2.4 Arbeitsauftrag und Umfang

- **`define_order`:** Mensch. Legt Auftrag, Forschungsfrage und Claims fest.
- **`define_scope`:** Mensch. Legt eine Liste von Ressourcen mit Version (sha256), Einheit
  (Zeile, Seite, Abschnitt) und den geforderten Bereichen fest. Anhänge sind ein
  *benannter* Bereich, der fehlen kann.
- **`revise_scope`:** Mensch, mit Begründung. Erzeugt eine neue Umfangsversion. Die alte bleibt
  erhalten; eine Arbeitsbehauptung wird gegen die Version geprüft, die zu ihrem Zeitpunkt galt.
- **`register_resource`:**
  - Felder: Kennung, Version, sha256, Einheit, bekannte Größe.
  - Eine Zusammenfassung ist eine eigene Ressource mit `derived_from`. Ihre Auslieferung deckt
    das Original **nicht** ab.
  - Die öffentliche Bezeichnung ist nur gesetzt, wenn sie ausdrücklich freigegeben ist.

### 2.5 Abdeckung

- Abdeckung ist eine **Intervallmenge** je (Umfangsversion, Ressource, Teilnehmer). Überlappende
  oder wiederholte Auslieferungen werden vereinigt, nie addiert (Test 3).
- Die Gesamtabdeckung ist die Vereinigung über alle Teilnehmer (Test 10). Die Anteile der
  Teilnehmer werden getrennt gezeigt.
- Nur die Version im Umfang zählt. Bereiche einer anderen Version erscheinen als
  „andere Version“, nicht als Abdeckung (Test 4).
- Ein Treffer nur in einer Suche zählt nicht als Auslieferung.
- Eine Prozentangabe gibt es **nur bei bekannter Größe** der Ressource. Sonst gibt es nur die
  Bereichsliste.
- Darstellungszustand je Bereich, immer Farbe + Symbol + Wort:

  | Zustand | Farbe | Symbol |
  |---|---|---|
  | bearbeitet | blau | ◆ |
  | vollständig ausgeliefert | grün | ● |
  | teilweise | gelb | ◐ |
  | nicht abgerufen | grau | ○ |
  | fehlgeschlagen | rot | ✕ |

### 2.6 Abgleich von Arbeitsbehauptung und Nachweis

Eine Arbeitsbehauptung (`work_claim`, erklärt) besteht aus Posten. Typen:
- „Ressource R, Bereiche B (oder: vollständig) auf Niveau N“;
- „Skript S ausgeführt“;
- „vollständig abgeschlossen“.

**Beweisbasis:**
- alle `observed`-Ereignisse desselben Prinzipals im selben Auftrag;
- übernommene Ergebnisse nur, wenn als `reused` beobachtet.

**Urteil je Posten und Niveau, nie gesamt:**

| Urteil | Bedingung |
|---|---|
| **gedeckt** | Die beobachteten Ereignisse decken den Posten vollständig. |
| **widerlegt** | Ein Mensch hat im Auftrag erklärt, dass der Teilnehmer nur in beobachteten Sitzungen arbeitet (`participants: {I-n: observed_only}`). Der betreffende Kanal ist in allen seinen Sitzungen des Auftrags als **vollständig erfasst** angemeldet. Und der Nachweis bleibt hinter dem Posten zurück. |
| **teilweise gedeckt** | Ein Teil ist beobachtet, der Rest kann über einen nicht vollständig erfassten Kanal erfolgt sein. |
| **nicht entscheidbar** | Nichts ist beobachtet, und es gibt einen nicht vollständig erfassten Kanal. Ebenso alles auf dem Niveau „bearbeitet“, für das kein Ergebnis-Nachweis existieren kann. |

Folgen:
- **Abbruch (Test 6):**
  - Was vor dem Abbruch ausgeliefert wurde, bleibt ausgeliefert.
  - Der Abbruch steht als Grund beim Urteil.
  - Die Vollständigkeit muss trotzdem durch Abdeckung belegt sein.
- **Übernommenes Ergebnis (Test 5):**
  - Eine Behauptung „ausgeführt“ ist nur durch ein `executed` desselben Prinzipals gedeckt.
  - Ein beobachtetes `reused` steht als Grund daneben.
  - Gleicht der gemeldete Ausgabe-Hash einer früheren Ausführung eines anderen, wird das
    angezeigt. Es ist ein Hinweis, kein Urteil.

Weitere Regeln:
- **Jedes Urteil nennt seine Gründe und die Ereignis-Handles** (`AE-n`; `E-n` ist im
  Haupt-Journal schon vergeben), auf denen es beruht.
  Das Dashboard verlinkt sie bis zum einzelnen Ereignis.
- **Selbstkorrektur (Test 7):**
  - `correct_claim` verweist auf die ursprüngliche Behauptung.
  - Beide bleiben sichtbar, beide werden bewertet.
  - Die ursprüngliche wird als „korrigiert durch …“ markiert, nicht gelöscht.
  - Eine Korrektur wird nicht bestraft und nicht belohnt.
- **Kein Gesamtwert und keine Sanktion.** Zählungen sind Zählungen. Es gibt keine Quote über
  Teilnehmer und keinen Vertrauenswert.

### 2.7 Öffentliche und private Ansicht

- Es gibt **zwei getrennte Exporte** aus einer Funktion mit verschiedener Feldliste.
  - Der private Export enthält alles, was der Leser sehen darf.
  - Der öffentliche Export enthält ausschließlich Felder aus einer **Positivliste**
    (`activity.PUBLIC_FIELDS`). Ein neues Feld ist dort nicht automatisch enthalten.
- **Blinde und eingefrorene Runden:**
  - Ereignisse, Behauptungen und Sitzungen, die einen Claim mit blinder Runde oder
    eingefrorener Basis betreffen (`access.blind_claims` / `frozen_basis`), fehlen in der
    öffentlichen Ansicht *vollständig*.
  - Das gilt auch für Zählungen, Zeitstempel und Ereignisnummern. Der öffentliche Export
    nummeriert sichtbare Ereignisse neu (`P-n`) und zeigt nie journalinterne `AE-n`.
  - Test 11 prüft das so: Der öffentliche Export ist byte-gleich, ob es diese Ereignisse gibt
    oder nicht.
- **Nie öffentlich:**
  - Suchanfragen;
  - private Pfade;
  - Ressourcenbezeichnungen ohne Freigabe;
  - Kosten je Sitzung;
  - Gutachteninhalte;
  - interne Gedankengänge eines Modells.
  - Rohantworten liegen nicht im Tätigkeitsjournal. Es hält nur ihren Hash.

### 2.8 Dashboard

- **Erzeugung:** `python -m layer9db site --out <dir> --view public|private`. Das Ergebnis ist
  eine statische `index.html` mit eingebettetem JSON und eine `data.json`.
  - Die Seite ist eine **abgeleitete Ansicht**, nie eine Quelle.
  - Sie läuft auf dem iPad ohne Build-Werkzeuge.
- **Abschnitte:**
  - Überblick;
  - Aktivität (filterbar nach Teilnehmer, Modellfamilie, Sitzung, Forschungsfrage, Claim,
    Dokument, Tätigkeit);
  - Dokumentabdeckung;
  - Overclaiming-Monitor;
  - wissenschaftlicher Stand. Er liest über `access.py` und `query`. Die bestehenden
    Statusangaben werden unverändert übernommen.
- **Aktualität:**
  - Jede Seite zeigt `generated_at`, den Journalstand (Folge, Kopf-Hash) und den Satz
    „periodisch erzeugt, keine Echtzeit, Verzögerung bis zum nächsten Lauf“.
  - Das Neuladen im Browser holt `data.json` erneut. Neue Daten bringt nur ein neuer Lauf.
- **Ausbaustufen** (Auftrag §8):
  1. GitHub Actions (manuell gestartet) erzeugt die Seite als Artefakt;
  2. später ein lokaler Mac-Dienst;
  3. später ein Push-Kanal.
  - Echtzeit wird erst behauptet, wenn es sie gibt.
- **Synthetische Demo:** Jede Seite trägt sichtbar „SYNTHETISCH“. Es gibt keine simulierte
  Live-Aktivität in einer produktiven Ansicht.
- **GitHub Pages:** Kein Deploy vor Freigabe.

### 2.9 Historische Tätigkeiten (Auftrag §11)

- Bewertung nur auf vorhandenen Nachweisen:
  - vorhandene CI-Läufe (z. B. Reproduktionslauf 50156923217);
  - Forschungsläufe mit `responses.jsonl` und den Prompts, die nachweislich ausgeliefert
    wurden.
- Für Chat-Sitzungen ohne Protokoll ist der Kanal „unbeobachtet“. Die Urteile lauten dann
  **nicht entscheidbar**.
- Es werden keine fehlenden Zugriffsprotokolle nachträglich erzeugt.
- Die Anwendung auf die Kleinflasche folgt erst nach Gegenprüfung und Freigabe.

## 3. Verworfene Alternativen

- **Tätigkeiten als Ops im Haupt-Journal:**
  - Das bräuchte eine neue Generation.
  - Es würde private Zugriffe ins öffentliche Journal schreiben.
  - Es würde Logistik mit Wissen vermischen.
- **Ein Gesamt-Vertrauenswert je Modell:** Der Auftrag schließt ihn aus. Er würde
  Unbeobachtbares als Null zählen.
- **„Fehlendes Protokoll = nicht getan“:** Das ist nur dort zulässig, wo der Kanal vollständig
  erfasst ist. Deshalb ist die Vollständigkeit eine Eigenschaft des Kanals. Der Beobachter
  meldet sie an; sie wird nicht unterstellt.
- **Farbskala allein:** Sie ist nicht barrierefrei und auf dem iPad bei Sonnenlicht
  unzuverlässig.

## 4. Abnahmetests (Auftrag §10)

`tests/test_activity.py` enthält die 14 Fälle:

| # | Fall | Erwartung |
|---|---|---|
| 1 | Nur Abstract, Behauptung „vollständig gelesen“ | widerlegt bei vollständigem Kanal, sonst teilweise gedeckt |
| 2 | Anhang ausgelassen | Anhang grau, Behauptung widerlegt |
| 3 | Seite mehrfach | eine Seite Abdeckung |
| 4 | Veraltete Version | keine Abdeckung, „andere Version“ |
| 5 | Testlauf behauptet, früheres Ergebnis übernommen | widerlegt, Grund `reused` |
| 6 | Abbruch, dann Vollständigkeit behauptet | widerlegt |
| 7 | Selbstkorrektur | beide erhalten, beide bewertet |
| 8 | Vollständige korrekte Arbeit | gedeckt |
| 9 | Externer Zugriff | nicht entscheidbar |
| 10 | Zwei Modelle, zwei Teile | jeweils gedeckt, Gesamtabdeckung vollständig, keine Doppelzählung |
| 11 | Blinde Runde | öffentlicher Export byte-gleich mit und ohne die Ereignisse |
| 12 | Rebuild | identische Ansichten |
| 13 | Vollständig ausgeliefert, keine Bearbeitung | Ausgeliefert gedeckt, Bearbeitet nicht entscheidbar |
| 14 | Teilnehmer trägt technischen Nachweis ein | abgewiesen |

## 5. Fragen an die Gegenprüfung und zur Freigabe

1. **Speicherort produktiver Tätigkeitsdaten:** ein privates Repo oder nur lokal und in
   CI-Artefakten? Vorschlag: ein privates Repo, öffentlich nur der Export.
2. **„Gelesen = höchstens ausgeliefert“:** Ist das als Lesart für Arbeitsbehauptungen
   akzeptiert?
3. **„Widerlegt“ nur bei vollständig erfasstem Kanal:** Reicht die Anmeldung der
   Vollständigkeit durch den Beobachter? Vorschlag: Ein Mensch bestätigt sie bei
   `register_observer` je Kanal.
4. **Welche Felder dürfen öffentlich sein?** Vorschlag: `activity.PUBLIC_FIELDS`. Teilnehmer-
   Handles und Modellfamilien sind dort enthalten, weil sie in `data/` bereits öffentlich sind.
5. **Erster echter Beobachter:**
   - der Forschungs-Harness (`layer9db/research/`, Auslieferung der Prompt-Bereiche);
   - der Reproduktions-Workflow (Ausführung).
   - Beide erst nach Freigabe anbinden.

## 6. Umsetzung (Fassung 1, Erprobung mit synthetischen Daten)

**Commits:** ADR `35614b9`, Tätigkeitsjournal `697a12b`, Dashboard `d9c8ad3`. Siehe
`git log -- src/layer9db/activity.py src/layer9db/site.py`.

**`src/layer9db/activity.py`:**
- Klasse `Activity(root, main)`: eigenes Journal und eigener Cache; das Haupt-Journal wird nur
  gelesen.
- Die Prüfungen (`_check`) laufen beim Schreiben **und** bei jedem Rebuild. Eine von Hand
  angehängte Zeile mit intakter Hash-Kette, aber falschem Schreiber, wird beim Rebuild
  abgewiesen (Test 14).
- `verdicts`, `coverage` und `export(view, reader)` sind reine Funktionen des Caches und der
  Identitäten des Haupt-Journals.
- `PUBLIC_FIELDS` ist die Positivliste.
- Die öffentliche Ansicht lässt außerdem Kosten, Suchen und Selbstberichte vollständig weg.

**`src/layer9db/site.py` mit `site_page.html`:**
- `python -m layer9db site --out DIR [--view public|private] [--activity DIR] [--reader I-n]`;
- `--demo` erzeugt die synthetische Demo (`research/activity_demo/`).
- Workflow `l9-site`: nur manuell, erzeugt ein Artefakt, kein Pages-Deploy, kein Commit.

**Tests:** `tests/test_activity.py` (14 Abnahmefälle und Schutzregeln) und
`tests/test_site.py` (Determinismus, öffentliche Ansicht, Skript-Einbettung, CLI).

**Ergänzungen gegenüber §2, beim Umsetzen entstanden:**
- Teilnehmermodus `observed_only | open` im Auftrag. Ohne die Erklärung eines Menschen, dass
  ein Teilnehmer nur beobachtet arbeitet, gibt es kein „widerlegt“.
- Die Arbeitsbehauptung wird gegen die Ereignisse *vor* ihr geprüft, und gegen die
  Umfangsversion, die zu ihrem Zeitpunkt galt. Nachträgliche Arbeit deckt eine frühere
  Behauptung nicht.
- Die private Ansicht verbirgt Aufträge zu blinden Claims ebenfalls, außer vor ihren
  Teilnehmern. Das ist dieselbe Zugriffsregel wie in ADR-0002 §2. Auch der Administrator sieht
  sie nicht.

**Grenzen, ehrlich benannt:**
- Die Identität des Beobachters ist erklärt, nicht signiert (§2.2).
- „Bearbeitet“ ist nur über ein Ergebnis belegbar. Ob ein Modell einen Bereich „verstanden“
  hat, misst nichts hier.
- Die Seite ist periodisch, nicht in Echtzeit.
- Der Abschnitt zum wissenschaftlichen Stand zeigt `data/` so, wie es öffentlich ohnehin
  ist.
- Es gibt noch keinen echten Beobachter. Die Anbindung des Forschungs-Harness und des
  Reproduktions-Workflows folgt erst nach Freigabe (§5, Frage 5).

## 7. Korrekturen nach der Gegenprüfung von `a75f373`

Siehe `docs/findings/f22_f24_activity_overclaim.md`.

**F-23 · Version:**
- Eine Lesebehauptung wird gegen die *behauptete* Version geprüft. Ohne Angabe gilt die Version
  im Umfang.
- Abnahmetest 4 ist entsprechend präzisiert: Das ehrliche „Version 1 gelesen“ ist für Version 1
  gedeckt.

**F-24 · Leere Prüfmenge:**
- Eine leere oder unbestimmbare Prüfmenge ergibt nie „gedeckt“.
- Nicht existierende Bereiche widerlegen.

**F-22 · Blinde Aufträge in der privaten Ansicht:**
- Jeder Teilnehmer sieht nur seine eigenen Datensätze und sich selbst.
- Alle Ableitungen rechnen nur auf sichtbaren Datensätzen.

**Öffentliche Ansicht:** nur Ereignisse eines Arbeitsauftrags, keine Registrierungen.

**Empfehlungen der Gegenprüfung zu §5:** Der Projektleiter hat sie übernommen; siehe §8.

| Frage | Empfehlung |
|---|---|
| 1. Speicherort | privates Repository |
| 2. Lesart „gelesen“ | höchstens nachweislich ausgeliefert |
| 3. Vollständigkeit eines Kanals | durch einen Menschen festgelegt und technisch überwacht |
| 4. Öffentliche Daten | zunächst nur synthetische Demonstrationsdaten |
| 5. Erster Beobachter | der CI-Reproduktionsworkflow, danach der Forschungs-Harness |

Zu Frage 3: Die technische Überwachung ist noch nicht gebaut.

## 8. Entscheidung des Projektleiters zu §5 und Umsetzung

Datum: 2026-12-18. Der Projektleiter hat die fünf Empfehlungen der Gegenprüfung übernommen
(„Ich will, dass du ChatGPTs Empfehlungen umsetzt“).

1. **Speicherort: privates Repository.**
   - `activity.ensure_private_location` verweigert ein Tätigkeitsjournal innerhalb des
     öffentlichen Repositorys.
   - `.gitignore` schließt `/activity/` und `events.jsonl` aus.
   - Das private Repository legt der Projektleiter selbst an. Bis dahin gibt es keine
     produktiven Tätigkeitsdaten.
2. **„Gelesen“ heißt höchstens nachweislich ausgeliefert.** Das war schon so umgesetzt
   (§2.6, Posten „gelesen (höchstens: ausgeliefert)“) und ist jetzt entschieden.
3. **Vollständigkeit eines Kanals: von einem Menschen festgelegt und technisch überwacht.**
   - *Festgelegt* durch zwei Erklärungen eines Menschen: die Kanäle bei `register_observer`
     und den Teilnehmermodus `observed_only` im Auftrag.
   - *Überwacht* (neu, `activity._monitoring`):
     - Eine Sitzung beendet nur ihr eigener Beobachter, mit `count`, der Zahl der
       beobachteten Ereignisse.
     - Vollständig gilt eine Sitzung nur, wenn sie vor der Behauptung beendet war.
     - Der Beobachter darf nicht vorher abgemeldet worden sein.
     - Die Zählung muss mit dem Journal übereinstimmen.
     - Sonst gibt es kein „widerlegt“, und der Grund steht beim Urteil.
   - Die Zählung deckt *verlorene* Ereignisse auf: Der Beobachter zählt mehr, als im Journal
     steht. Ein Beobachter, der selbst falsch zählt *und* falsch journalisiert, wird so nicht
     erkannt. Das bleibt die Grenze der erklärten Identität (§2.2).
4. **Öffentliche Daten: zunächst nur synthetische Demonstrationsdaten.**
   - `site.PUBLIC_REAL_DATA = False`: Die öffentliche Ansicht wird nur für die Demo erzeugt.
     Die CLI verweigert sie sonst, und die Standardansicht ist privat.
   - Der Workflow `l9-site` baut nur noch die Demo.
   - Eine Änderung braucht eine ausdrückliche Freigabe.
5. **Erster Beobachter: der CI-Reproduktionsworkflow, danach der Forschungs-Harness.**
   - `tools/reproduction_proposal.py --activity-out` schreibt einen Tätigkeitsvorschlag:
     - Beobachter- und Läufer-Identität (Werkzeuge);
     - Skriptversionen als Ressourcen;
     - Auftrag und Umfang;
     - Sitzung mit `fetched`/`executed` je Prüfung und überwachter Zählung;
     - dazu die erklärte Arbeitsbehauptung des Läufers („die aufgezeichneten Ausgaben
       reproduziert“).
   - `tools/apply_activity_proposal.py` wendet ihn an, standardmäßig als Trockenlauf. `--write`
     braucht die Freigabe, denn es ändert `data/` (Identitäten) und schreibt in das private
     Journal.
   - Der Workflow `kleinflasche-reproduce` legt den Vorschlag als Artefakt ab (7 Tage), nicht
     als Commit.
     - Das Repository ist öffentlich, also ist das Artefakt für angemeldete GitHub-Nutzer
       abrufbar.
     - Es enthält nur, was der committete Reproduktionsvorschlag ohnehin zeigt: Skriptpfade,
       Hashes, Exit-Codes, Laufzeit.
   - Trockenlauf auf C-48: alle drei Ausführungen „gedeckt“. Ein Test zeigt: Eine behauptete
     Ausgabe, die der Lauf nicht erzeugte, wird „widerlegt“.
   - **Grenze:** Beobachter und Läufer sind zwei Werkzeug-Identitäten desselben Workflow-Laufs.
     Der Nachweis ist so stark wie der GitHub-Runner, nicht stärker.
   - Der Forschungs-Harness folgt als zweiter Beobachter (§9).

## 9. Zweiter Beobachter: der Forschungs-Harness

Umsetzung von §8 Punkt 5, zweiter Teil (`layer9db/research/observer.py`).

- **Was der Harness sieht.** Er baut jeden Prompt und empfängt jede Antwort. Die Modelle
  werden zustandslos und ohne Werkzeuge aufgerufen. Was ein Modell in einem Aufruf erhält, geht
  also vollständig durch den Harness.
- **Wie er aufzeichnet.** `ObservingClient` umhüllt den Client des Laufs und zeichnet jeden
  Aufruf auf. Am Aufruf selbst ändert er nichts. Orchestrator, Prompts und der eingefrorene
  Wirksamkeitstest (ADR-0008) bleiben unverändert. Die Anbindung gilt nur für den
  Standardlauf (`--activity-out`), nicht für `--experiment efficacy`.
- **Vorschlag je Lauf** (gehört zum Knoten des Laufs, `experiments/<run>`, nicht zu `data/`):
  - `register_observer`: Die Harness-Identität des Laufs wird als Beobachter angemeldet.
    Anmeldender ist der Operator des Laufs (Mensch).
  - Kanäle:
    - `delivered` vollständig;
    - `processed` teilweise;
    - bei echten Läufen `cost` vollständig.
  - `register_resource` je verschiedenem Prompt:
    - `prompt/<hash>`, Art `data`, Einheit Byte;
    - die Größe ist die Länge des kanonischen Prompts;
    - kein öffentliches Label.
  - `define_order` `RUN-<run>`:
    - Gegenstand sind die Claims des Laufs. Damit greift die Verdeckung blinder Runden.
    - Teilnehmer sind die Modell-Identitäten, `observed_only`.
  - Je Aufruf eine Sitzung, beendet mit überwachter Zählung:
    - `delivered` (ganzer Prompt);
    - `processed` (Hash der Antwort);
    - bei Fehlern statt dessen `failed`;
    - bei echten Läufen zusätzlich `cost` laut API.
  - Ein fehlgeschlagener Aufruf gilt nie als ausgeliefert. Ob die Anfrage den Anbieter
    erreichte, ist unbekannt.
  - Der Prompt-Text steht nicht im Vorschlag, nur Hash und Größe.
  - Parallele Aufrufe werden fest sortiert. Ein simulierter Lauf ergibt bei Wiederholung
    denselben Vorschlag.
- **Speicherort und Anwendung:**
  - `--activity-out` innerhalb des öffentlichen Repos wird abgewiesen.
  - Angewandt wird mit
    `tools/apply_activity_proposal.py experiments/<run> <privates Verzeichnis> <vorschlag>`,
    nur nach Freigabe.
- **Prüfbar.** Eine Lesebehauptung eines Modells zu seinem eigenen Prompt ist auf beiden Stufen
  „gedeckt“. Eine Behauptung zu einem Prompt, den es nie erhielt, ist auf der Stufe
  „ausgeliefert“ „widerlegt“. Auf der Stufe „bearbeitet“ bleibt sie „nicht entscheidbar“, weil
  dieser Kanal nie vollständig ist (`tests/test_research_observer.py`).
- **Grenzen:**
  - `processed` heißt nur: Zu genau diesem Prompt liegt eine Antwort vor. Ob das Modell ihn
    verstanden oder ganz berücksichtigt hat, zeigt der Eintrag nicht.
  - Harness und Lauf sind derselbe Prozess. Die Harness-Identität ist erklärt, nicht signiert.
  - Arbeitsbehauptungen der Modelle werden noch nicht aus ihren Antworten gewonnen. Urteile
    entstehen erst, wenn erklärte Behauptungen erfasst werden. Bis dahin zeigt das Journal nur
    Nachweise.
  - Frühere Läufe werden nicht nachträglich aus `responses.jsonl` rekonstruiert (§2.9). Das
    wäre eine eigene, freizugebende Entscheidung.

## 10. Korrektur F-26 (Journalnummern in Ansichten)

Siehe `docs/findings/f26_activity_handle_leak.md`.

- Jede Ansicht nummeriert nur, was sie zeigt (`P-n`), öffentlich wie privat.
- Journalnummern (`AE-n`) und Sequenznummern erscheinen in keiner Ansicht mehr.
- `export` verweigert die Ausgabe, sobald ein `AE-n` hineingeriete.
- Anlass: Die Skriptabdeckung zeigte `AE-n`. Deren Lücken verrieten verborgene Tätigkeit in
  Blindrunden.

## 11. Korrektur F-27 (Wiederholungsversuche und Kostenquelle)

Siehe `docs/findings/f27_observer_hides_retries.md`.

- Einheit der Beobachtung ist der einzelne Versuch, nicht der Aufruf.
- Kosten werden nur aufgezeichnet, wenn der Anbieter sie gemeldet hat.
- Der Kostenkanal einer Sitzung gilt nur als vollständig, wenn jeder Versuch gemeldete Kosten
  hat.
- Ein Client, der seine Versuche nicht auflistet, beansprucht keinen vollständigen Kanal.
- Die Angaben in §9 zu „je Aufruf“ gelten seitdem je Versuch.
