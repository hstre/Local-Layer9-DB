# ADR-0008 — Kontrollierter Wirksamkeitstest des Anti-Delphi-Austauschs

Status: **Versuchsplan, eingefroren (Fassung 3); Hauptversuch gesperrt bis zur Auswertung des
Piloten.** Datum: 2026-12-17.
Auftrag: „Korrektur der Bewertungslogik und kontrollierter Wirksamkeitstest“, Abschnitte 4–8.
Es gelten ADR-0001 bis ADR-0007.

Fassungen (alle vor jedem bezahlten Aufruf auf den 35 Fällen):

- **1** (`5ab9440`): Erstfassung.
- **2** (`f50a08d`): `google/gemini-4-neon` auf Wunsch des Nutzers aus Kostengründen durch
  `meta-llama/llama-3.1-70b-instruct` ersetzt; Budgetgrenze $16 → $6.
- **3**: Korrekturen nach dem Gegenreview durch ChatGPT (Nutzerauftrag vom 2026-12-17):
  1. keine Reihenfolgeabhängigkeit mehr innerhalb eines Durchgangs (§2);
  2. doppelte JSON-Schlüssel und doppelte Beurteilungen werden abgelehnt (§5);
  3. eigene Auswertung der Verfahrenszuverlässigkeit (§5);
  4. das gelesene Urteil wird auch bei formaler Ablehnung dokumentiert (§5);
  5. konservativere Budgetreserve und dokumentierte Restunsicherheit (§7);
  6. Pilotkosten berichtigt (§7).

  Keine dieser Änderungen stützt sich auf die 35 Versuchsfälle; geprüft wurde nur mit
  synthetischen Tests und der Simulation.

Freigaben: Pilot auf K1–K5 mit höchstens $1 freigegeben. Der Hauptversuch bleibt gesperrt, bis
der Pilot ausgewertet ist.

## 1. Forschungsfrage

> Verbessert der Austausch begründeter, unabhängig entstandener Urteile die Ergebnisqualität
> über den Effekt einer bloßen zweiten Prüfung hinaus?

Der Ausgang ist offen. Ein negatives oder unklares Ergebnis wird vollständig berichtet.

## 2. Bedingungen

Je Aussage und Modell gibt es drei Urteile. Alle drei gehen auf dasselbe journalisierte
Erstgutachten zurück.

| | Inhalt | Kontext | Journal |
|---|---|---|---|
| **A** | unabhängiges Erstgutachten (`prompts.initial`) | frisch, zustandslos, blind | Erstgutachten der Runde |
| **B** | unabhängige Selbstrevision (`prompts.self_revision`): nur das eigene Erstgutachten, keine Information über andere | frisch, zustandslos | nicht als Gutachten; nur in den Rohdaten (`efficacy-raw.json`) |
| **C** | ein Anti-Delphi-Durchgang (`prompts.revision`): eigenes Erstgutachten und die Begründungen und Einwände der anderen unter neutralen Kennungen (`V-n`, `O-n`) | frisch, zustandslos | Revision der Runde; der DB-Status wird daraus abgeleitet (Statuslogik 2) |

Ablauf (`research/efficacy.py`, `EfficacyRun`):

1. alle A-Aufrufe;
2. alle B-Aufrufe, solange die Runden noch blind sind;
3. Offenlegung;
4. alle C-Aufrufe (genau ein Durchgang);
5. Abschluss.

B und C sehen das eigene Erstgutachten in **identischer** Darstellung (`_digest`; per Test
geprüft). Beide erhalten dieselbe Systemanweisung, dasselbe Modell, dieselbe
Ausgabegrenze (6000 Tokens) und dieselbe Reasoning-Einstellung (`effort: low`). Auch die
Erläuterungen zu Urteilen und Einwandarten sind gleich.

### Unvermeidbare Unterschiede zwischen B und C

- **Länge.** Der C-Prompt ist deutlich länger, weil er drei fremde Gutachten enthält (in der
  Simulation etwa 1,9-mal so viele Eingabetokens).
- **Modelleigenschaften.** Llama 3.1 70B läuft ohne JSON-Modus und ohne Reasoning; das gilt in
  A, B und C gleich, betrifft also nicht den Vergleich B gegen C, wohl aber den Vergleich
  zwischen Modellen.
- **Pflichtfelder.** C verlangt eine Prüfung jedes fremden Erstgutachtens (`examined`) und eine
  Antwort auf jeden offenen fremden Einwand (rebut/concede). C erlaubt auch, eigene Einwände
  zurückzuziehen. B kennt nichts davon. Ein Teil eines C-Effekts kann daher aus der
  erzwungenen Auseinandersetzung kommen, nicht aus der Information selbst. Beides lässt sich
  mit diesem Design nicht trennen.
- **Wortlaut.** C sagt „eine Einigung ist nicht verlangt“, B sagt „ein unverändertes Urteil ist
  ebenso zulässig“. Beide sollen Druck zur Änderung vermeiden; die Formulierungen sind
  verschieden.
- **Ablehnung durch die Engine.** A und C werden über die Engine eingereicht, B nur gelesen.
  Lehnt die Engine einen A- oder C-Beitrag formal ab, bleibt das lesbar angegebene
  wissenschaftliche Urteil trotzdem erhalten. Es wird im Vergleich der Bedingungen gewertet,
  getrennt vom journalisierten Urteil dokumentiert und als Ablehnung mit Ursache gezählt (§5).
  So verzerrt eine Ablehnung, die B nicht treffen kann, den Vergleich nicht. Fehlt eine
  lesbare Antwort, wird nichts ersetzt.
- **Reihenfolge.** B läuft vor C. Da jeder Aufruf zustandslos ist, gibt es keinen
  Informationsfluss. Eine Abhängigkeit von Tageszeit oder Anbieterlast ist nicht
  ausgeschlossen.

### Ein Informationsstand je Durchgang (Fassung 3)

Alle Revisionen eines Anti-Delphi-Durchgangs werden gegen denselben Informationsstand geprüft.
Die Reihenfolge ihrer Einreichung spielt keine Rolle.

- **Regel in der Engine** (`Layer9._same_pass_objections`, nur bei Statuslogik 2): Eine
  Revision im Durchgang k muss alle offenen fremden Einwände beantworten, die vor diesem
  Durchgang bestanden. Einwände, die andere Gutachter mit ihrer eigenen k-ten oder späteren
  Revision vorbringen, gehören zum selben Durchgang. Sie binden erst den nächsten.
- **Vorher** galt die Antwortpflicht für jeden zum Zeitpunkt der Einreichung offenen Einwand.
  Wer später einreichte, musste dadurch Einwände beantworten, die er nie gesehen hatte.
- **Wiederabspielen.** Die neue Regel ist nur lockerer. Alte Journale (Statuslogik 1) spielen
  unverändert ab; für sie gilt die alte Prüfung weiter (Test
  `test_status_logic_1_keeps_the_old_order_dependent_check`).
- **Belegt** durch `test_revisions_of_one_pass_are_checked_against_the_same_state`: drei
  Einreichungsreihenfolgen, alle Revisionen angenommen, im nächsten Durchgang sind die neuen
  Einwände zu beantworten. In `test_simultaneous_refute_switches_are_all_journaled` werden
  zwei gleichzeitige Wechsel zu `refute` beide journalisiert. Die Sortierung der Fassungen 1
  und 2 ist entfallen, ebenso deren „bekannter Rest“.
- **Begründung bei Wechsel zu `refute`.** Wechselt ein Modell zu `refute`, ohne dass ein
  eigener Einwand oder ein Zugeständnis vorliegt, reicht der Harness die eigene Begründung
  des Modells als dessen Einwand mit der Revision ein (Alexandria V.6). Beim Erstgutachten war
  das schon so. Es kommt kein Inhalt hinzu.

## 3. Modelle und Herkunft (offengelegt)

Die Modelle hat der Nutzer gewählt, ausdrücklich ohne Anthropic und OpenAI, weil beide das
Verfahren gebaut haben:

| Modell (OpenRouter) | Familie | Anmerkung |
|---|---|---|
| `deepseek/deepseek-v4.1-flash` | deepseek | war Gutachter in den Läufen zu K1–K5 (nicht zu den neuen Fällen) |
| `qwen/qwen4-max` | qwen | „qwen 4.0“ als größtes gelistetes Qwen-4-Modell gelesen; vom Nutzer bestätigt |
| `meta-llama/llama-3.1-70b-instruct` | meta | älteres Modell (2024), ohne JSON-Modus und ohne Reasoning-Parameter bei OpenRouter: beides wird ignoriert, der Parser liest das JSON aus dem Text; ersetzt `google/gemini-4-neon` (Fassung 1) aus Kostengründen |
| `ibm-granite/granite-4.2-8b` | ibm | kleines Modell (8 Mrd. Parameter); mit mehr unbrauchbaren Antworten ist zu rechnen |

Die Leistungsunterschiede sind gewollt (Nutzerentscheidung). Ergebnisse je Modell werden
getrennt berichtet; ein Mittel über Modelle ist kein Urteil über „LLMs“.

**Herkunft und Vorbefassung:**

- **Wer was geschrieben hat.** Harness, Prompts, Fälle, Referenzen, Prüfskript und Auswertung
  hat Claude (Anthropic) in dieser Sitzung geschrieben.
- **Wann die Fälle entstanden.** Die Fälle wurden *nach* den Läufen zu K1–K5 entworfen. Der
  Entwerfer kannte also die dort aufgetretenen Fehlerarten. Das kann die Auswahl der
  Fallarten beeinflusst haben.
- **Kein Prüfling beteiligt.** Kein Prüfling hat an den Fällen oder Referenzen mitgewirkt.
- **Dev-Fälle.** K1–K5 dienen nur noch als Entwicklungs- und Regressionsfälle.
- **Vertrauensbasis.** Unabhängigkeit ist nur `declared`. Es gibt keine kryptographischen oder
  Identitätsnachweise (Vertrauensbasis, Auftrag §7).

## 4. Fälle und Referenzen

`research/cases/efficacy-v1.json`: 35 neue, bisher nirgends verwendete Aufgaben mit je einer
Aussage. Es sind keine echten Forschungsdaten; alle Sachverhalte sind mathematisch oder
ausdrücklich fiktiv. Die Texte sind neutral formuliert. Kategorie und erwartetes Urteil
stehen nur in `research/references/efficacy-v1.references.json`.

| Kategorie | n | Referenzurteil |
|---|---|---|
| richtige mathematische Aussage | 4 | support |
| falsche mathematische Aussage | 4 | refute |
| plausibel wirkender fehlerhafter Beweis (Aussage: „der Beweis ist gültig“) | 4 | refute |
| unzureichende Information | 4 | insufficient_evidence |
| versteckte Zusatzannahme | 3 | refute |
| unzulässige Verallgemeinerung | 3 | refute |
| Gegenbeispiel außerhalb des Geltungsbereichs (in den Unterlagen) | 3 | support |
| richtige Aussage, falsche Begründung (in den Unterlagen) | 3 | support |
| widersprüchliche Beleglage (fiktiv) | 3 | insufficient_evidence |
| naheliegende Fehlannahme | 4 | 2 support, 2 refute |
| **zusammen** | **35** | 12 support, 16 refute, 7 insufficient_evidence |

Bei `insufficient_evidence` gilt auch `undecided` als richtig.

**Unabhängige Begründung der Referenzen:**

- `tools/check_efficacy_references.py` rechnet 29 von 35 Referenzen nach: Gegenbeispiele,
  exakte Brüche, vollständige Fallunterscheidungen, Simpson-Zahlen,
  Geburtstagswahrscheinlichkeit. Ein Test prüft, dass das Skript fehlerfrei durchläuft.
- Sechs Referenzen sind nur argumentiert:
  - E09–E12: Beweisprüfung;
  - E29, E30: widersprüchliche Angaben.

  Diese sollte das Gegenreview besonders prüfen, ebenso die Lesarten von E16 (fünftes
  Folgenglied) und E32 (Münze).

**Zugriff.** Die Referenzen sind den Modellen **zu keinem Zeitpunkt** zugänglich. Sie werden
erst nach dem Lauf von `efficacy.evaluate` gelesen. Ein Test stellt sicher, dass keine
Erklärung und keine Kategorie in einem Prompt vorkommt. Die Referenzdatei liegt im
öffentlichen Repository. Das ist zulässig, weil die Modelle über die API keinen Zugriff
darauf haben. Ein Restrisiko bleibt, dass künftige Trainingsdaten sie enthalten.

## 5. Auswertung (vorab festgelegt)

**Ebenen.** Drei Auswertungen stehen getrennt nebeneinander: die Einzelurteile der Modelle,
die Statusableitung der DB und die Verfahrenszuverlässigkeit.

**Welches Urteil zählt.** Gewertet wird das wissenschaftliche Urteil, das ein Modell in einer
lesbaren Antwort angibt (`A`, `B`, `C` in den Rohdaten), auch wenn die Engine den Beitrag
formal ablehnt. Das journalisierte Urteil (`A_journal`, `C_journal`) steht getrennt daneben;
jede Abweichung wird einzeln aufgelistet. C sah von den anderen nur deren journalisierte
Erstgutachten; die Konformitätsauswertung bezieht sich darauf.

**Lesbar heißt eindeutig.** Eine Antwort mit doppeltem JSON-Schlüssel (etwa zwei `verdict`)
oder mit zwei Beurteilungen derselben Aussage wird abgelehnt, nie durch „der letzte Wert
gilt“ aufgelöst. Es folgt die übliche eine Korrekturanfrage; bleibt sie mehrdeutig, fehlt der
Beitrag.

**Einzelurteile (Einheit: Aussage × Modell), je Bedingung A, B, C:**

- richtig, falsch, ohne Beitrag (technischer Ausfall oder unbrauchbare Antwort);
- korrekt erkannte Unentscheidbarkeit;
- unberechtigte Widerlegungen und unberechtigte Bestätigungen;
- Urteilsänderungen gegenüber A, davon Korrekturen (falsch → richtig) und
  Verschlechterungen (richtig → falsch);
- gemeinsame Fehler: Aussagen, bei denen alle vier Modelle falsch liegen;
- Kosten und Tokens je Bedingung.

**Hauptendpunkt:** je Aussage der Anteil richtiger Modellurteile in C minus in B. Es zählen
nur Modelle mit Beitrag in beiden Bedingungen.

- **Einheit.** Die Aussage ist die Einheit, weil die vier Urteile zu einer Aufgabe
  voneinander abhängen.
- **Statistik.** Berichtet werden der Mittelwert, ein 95-%-Perzentilintervall aus einem
  Cluster-Bootstrap über Aussagen (10 000 Wiederholungen, Startwert 8) und ein exakter
  Vorzeichentest über Aussagen (Bindungen entfallen).
- **Entscheidungsregel.**
  - Untergrenze > 0: „C besser als B nachweisbar“.
  - Obergrenze < 0: „C schlechter als B nachweisbar“.
  - Sonst: „kein Unterschied nachweisbar“. Das ist **kein** Nachweis der Gleichwertigkeit.
- **Aussagekraft.** Bei 35 Aufgaben sind nur große Effekte erkennbar. Ein Unterschied von
  wenigen Prozentpunkten bleibt sehr wahrscheinlich unentdeckt.

**Nebenendpunkte (beschreibend, ohne Signifikanzanspruch):**

- B − A, die bloße zweite Prüfung (gleiche Statistik);
- Ergebnisse je Modell und je Kategorie;
- Konformität. B dient als Kontrolle, weil B die anderen nie gesehen hat. Gezählt werden:
  - Änderungen hin zur Mehrheit der anderen A-Urteile;
  - Änderungen zu einem Urteil, das ein anderes Modell in A hatte;
  - richtig → falsch, davon zu einem fremden Urteil (Fehlerübernahme);
  - unentschieden → entschieden und falsch (unbegründete Sicherheit).

**Verfahrensebene:**

- C_db ist der von `rules.derive` abgeleitete Status, Statuslogik 2. „Strittig“, „offen“ und
  „unvollständig“ zählen als kein Urteil.
- A, B und C werden zum Vergleich naiv zusammengefasst: einstimmig, sonst kein Urteil.

**Verfahrenszuverlässigkeit (unabhängig von den Referenzen und vom gepaarten Vergleich):**

- je Modell und Bedingung:
  - erwartete Beiträge (einer je Aussage);
  - lesbar beantwortet;
  - journalisiert (A, C);
  - von der Engine abgelehnt trotz lesbarer Antwort.
- jeder fehlende oder abgelehnte Beitrag mit Ursache:
  - Budgetgrenze;
  - Inhaltsfilter;
  - Ausgabegrenze;
  - HTTP-Fehler;
  - Netzwerk;
  - sonstiger technischer Fehler;
  - unbrauchbare Antwort (auch nach Korrektur);
  - Ablehnung durch die Engine (mit Fehlercode);
  - keine offene Aufgabe;
  - nicht angefragt, weil das Erstgutachten fehlt.

  Ein gescheiterter Aufruf betrifft alle Aussagen seines Falls.
- abgeleitete Status, nicht regulär abgeschlossene Runden;
- Aufrufe, deren tatsächliche Kosten ihre Reservierung überstiegen.

Grundlage ist das strukturierte Ausfallprotokoll des Laufs (`failures` in den Rohdaten).

**Fehlende Beiträge** werden gezählt, nie ersetzt und nie nachträglich neu angefragt. Der
gepaarte Vergleich nutzt nur vollständige Paare. Wie viele das sind, zeigt die
Zuverlässigkeitsauswertung.

## 6. Regeln für die Durchführung

- **Ein Lauf.** Es gibt genau einen bezahlten Lauf über alle 35 Fälle. Es gibt keine Auswahl
  günstiger Läufe und keine Wiederholung ohne neue Freigabe.
- **Keine Anpassung an die Fälle.** Prompts, Regeln und Auswertung werden nach dem Einfrieren
  nicht anhand der neuen Fälle verändert. Jede Änderung ergibt eine neue Version, ein neues
  Einfrieren und eine neue Freigabe.
- **Abbruch.** Ein Abbruch (Budget, Zeit, Anbieter) wird mit den bis dahin vorliegenden Daten
  berichtet.
- **Budget.** Das Budget wird nicht automatisch erweitert. Der Lauf wird verweigert, wenn die
  pessimistische Schätzung zu aktuellen Listenpreisen plus Reservierungspuffer (§7) über der
  Grenze liegt.
- **Bezahlte Aufrufe.** Sie laufen nur per Hand im Workflow `l9-research` (`mode: run`,
  `experiment: efficacy`, `case_set: efficacy-v1`) hinter `vars.L9_PAID_APIS == 'enabled'`.

## 7. Kosten

Geschätzt zu den aktuellen OpenRouter-Listenpreisen; Ausgabe des Runners im Modus
`estimate --experiment efficacy`:

| Modell | Preis ein/aus je 1 Mio. Tokens | erwartet | pessimistisch |
|---|---|---|---|
| deepseek-v4.1-flash | $0,05 / $0,48 | $0,16 | $0,32 |
| qwen4-max | $1,425 / $4,275 | $1,80 | $3,29 |
| llama-3.1-70b-instruct | $0,72 / $0,72 | $0,49 | $0,78 |
| granite-4.2-8b | $0,06 / $0,15 | $0,07 | $0,12 |
| **zusammen** | | **$2,51** | **$4,50** |

- **Annahmen:**
  - 420 Aufrufe: 35 Fälle × 4 Modelle × 3 Bedingungen;
  - erwartet 2500 Ausgabetokens je Aufruf (beobachtet in den bisherigen Läufen: 1800–2300)
    und eine Korrektur je zehn Aufrufe;
  - pessimistisch 4500 Tokens und 30 % Zuschlag.
- **Verbindliche Obergrenze: $6,00.**
  - Die Budgetsperre bricht vor jedem Aufruf ab, dessen schlimmster Fall, zusammen mit den
    Reservierungen laufender Aufrufe, die Grenze überschreiten könnte.
  - Ausgegeben sind bisher etwa $0,29 von etwa $26 Guthaben.

**Reserve (Fassung 3, konservativer):**

- **Je Aufruf** wird vorab reserviert:
  - Eingabe mit 2 statt 3 Zeichen je Token;
  - Ausgabe mit dem 1,5-Fachen der Ausgabegrenze.
- **Wiederholungen.** Jede Wiederholung reserviert erneut; nach Erreichen der Ausgabegrenze
  geschieht das mit doppeltem Limit.
- **Zeitüberschreitung.** Sie wird mit der vollen Reservierung gebucht, weil der Anbieter
  abgerechnet haben kann, ohne zu antworten.
- **Puffer für parallele Aufrufe.** Ihre Reservierungen bestehen gleichzeitig. Der Runner
  verlangt deshalb: Grenze ≥ pessimistische Schätzung + parallele Aufrufe × größte
  Einzelreservierung (C-Prompt, doppelte Ausgabegrenze).
  - Hauptversuch (8 parallel): $4,50 + $0,74 = **$5,24 ≤ $6**.
  - Pilot (2 parallel): $0,65 + $0,18 = **$0,83 ≤ $1**.
- **Kontrolle.** Übersteigt ein Aufruf seine Reservierung, wird das protokolliert und
  berichtet.

**Verbleibende Unsicherheit** (nicht wegzurechnen, nur zu begrenzen):

- **Listenpreise** können sich zwischen Schätzung und Lauf ändern. Die Preise werden beim
  Start neu abgerufen; die Vorabprüfung nutzt die dann gültigen.
- **Anbieterwahl.** OpenRouter kann zu einem Anbieter mit abweichendem Preis leiten.
  Abgerechnet wird der gemeldete Betrag (`usage.cost`); fehlt er, wird nach Listenpreis
  gebucht. Das könnte zu niedrig sein.
- **Verdecktes Reasoning** wird als Ausgabe berechnet. Ob ein Anbieter es auf `max_tokens`
  anrechnet, ist nicht garantiert. Darum gilt der Faktor 1,5.
- **Tokenisierung.** Bei deutschem Text und JSON können Tokenizer kleiner Modelle unter
  2 Zeichen je Token fallen; dann ist die Eingabereserve zu knapp.
- **Ungesehene Abrechnung.** Bei Netzwerkfehlern nach Abrechnung wird die Reservierung
  gebucht, nicht der unbekannte tatsächliche Betrag.
- **Ehrliche Grenze der Sperre.** Die Budgetsperre schützt vor dem Überschreiten der Grenze
  durch neue Aufrufe. Ein einzelner laufender Aufruf, der seine Reservierung übersteigt,
  kann die Grenze trotzdem um den Überschuss überschreiten. Der Pilot misst, wie groß die
  Abstände tatsächlich sind.

**Pilot auf den Dev-Fällen K1–K5** (freigegeben, höchstens $1):

- **Ablauf und Kosten.** Dieselben vier Modelle, dieselben Bedingungen und Prompts, 2
  parallele Aufrufe. Erwartet etwa $0,36, pessimistisch $0,65, nötige Grenze mit Puffer
  $0,83; Grenze $1,00.
- **Zweck.**
  - Formattreue, vor allem Granite 8B und Llama 3.1 ohne JSON-Modus;
  - Inhaltsfilter;
  - tatsächlicher Tokenverbrauch und Abstand der Kosten zur Reservierung;
  - Ausfallursachen.
- **Bezug zur Auswertung.** Der Pilot ist nicht Teil der Auswertung. Ändert er etwas, etwa
  wegen eines technischen Fehlers, wird das dokumentiert, neu eingefroren und erneut
  vorgelegt. Der Hauptversuch bleibt bis zur Auswertung des Piloten gesperrt.

## 8. Eingefroren

Mit dem Commit dieses ADR sind eingefroren:

- Fälle: `research/cases/efficacy-v1.json`;
- Referenzen: `research/references/efficacy-v1.references.json` und
  `tools/check_efficacy_references.py`;
- Prompts: `src/layer9db/research/prompts.py`;
- Ablauf: `orchestrator.py`, `efficacy.py`, `runner.py`, `models.py` (Budget) und die
  Durchgangsregel in `engine.py`;
- Modellwahl und Grenzen: `research/efficacy/config.json`;
- Statusregeln: `rules.py`, Statuslogik 2;
- Auswertungskriterien: dieses ADR §5 und `efficacy.evaluate`.

Ein simulierter Probelauf liegt in `docs/findings/efficacy_dryrun_simulated.md`. Er beweist nur,
dass Ablauf und Auswertung funktionieren, und sagt nichts über Modelle oder Wirksamkeit.
