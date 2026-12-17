# ADR-0008 — Kontrollierter Wirksamkeitstest des Anti-Delphi-Austauschs

Status: **Versuchsplan, eingefroren (Fassung 6); Hauptversuch gesperrt bis zur Auswertung des
Piloten und dem erneuten Gegenreview durch ChatGPT.** Datum: 2026-12-17.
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
- **3 → Pilot** (`07b4155`, Lauf 49946181947): Pilot auf K1–K5, $0,36
  (`docs/findings/pilot_efficacy_k1_k5.md`).
- **4**: Übernahme der Erkenntnisse aus den früheren DESi-Versuchen (§9) und Befunde des
  Piloten (Nutzerauftrag vom 2026-12-17, zweiter Teil):
  1. jede Modellantwort wird roh mit Prompt und Parser-Angaben gespeichert
     (`responses.jsonl`); spätere Parserkorrekturen brauchen keinen neuen Aufruf
     (`research/reparse.py`);
  2. ein in einer formal unvollständigen Antwort eindeutig angegebenes Urteil wird getrennt
     dokumentiert (`*_stated`) und in einer vorab festgelegten Sensitivitätsanalyse
     ausgewertet (§5);
  3. Ausfälle werden in Klassen getrennt: technisch, Format, Engine, Folgeausfall (§5);
  4. Bericht in zwei Teile getrennt: Verfahrenszuverlässigkeit und Erkenntnisqualität;
  5. Protokoll jedes einzelnen Aufrufs in den Rohdaten;
  6. Reservefaktor 1,5 → 2,5 nach dem Pilotbefund zu DeepSeek (§7).

  Auch diese Änderungen stützen sich nicht auf die 35 Versuchsfälle. Die Modellkonfiguration
  ist unverändert.
- **5**: `meta-llama/llama-3.1-70b-instruct` auf Entscheidung des Nutzers vom 2026-12-17 durch
  `meta-llama/llama-3.3-70b-instruct` ersetzt (Vergleich in §3). Weil Llama 3.3 bei mehreren
  Anbietern mit unterschiedlicher Quantisierung läuft, wird je Aufruf der von OpenRouter
  gemeldete Anbieter protokolliert (`provider` im Aufrufprotokoll; fehlt die Angabe, bleibt
  das Feld leer). Sonst keine Änderung. Die Entscheidung gilt für diesen Versuch; die
  endgültige Modellauswahl für den Betrieb (themenabhängig, mit Wirtschaftlichkeitsprüfung)
  ist damit nicht getroffen.
- **6**: zwei Parserbefunde aus dem Gegenreview zu `4533246` (Nutzerauftrag vom 2026-12-17,
  dritter Teil) behoben, vor jedem weiteren bezahlten Aufruf:
  1. **ungültige Claim-Kennungen:** Ein Eintrag mit einer Kennung, die keine Zeichenkette oder
     keine Kennung des Prompts ist (`C-9`, `c-1`, `C1`, Zahl, Liste, fehlend), sowie ein
     Eintrag, der kein Objekt ist, machen die Antwort unbrauchbar. Bisher wurden solche
     Einträge stillschweigend übergangen; eine nicht hashbare Kennung brach den Lauf ab.
     Nichts wird auf die nächstliegende Kennung abgebildet; nur umgebende Leerzeichen werden
     entfernt.
  2. **widersprüchliche Urteile:** Enthält eine Antwort `assessments` und `revisions` zugleich
     und urteilt sie in beiden Listen über denselben Claim verschieden, ist sie unbrauchbar.
     Bisher gewann stillschweigend eine der Listen. Gleiche Urteile in beiden Listen sind kein
     Widerspruch.

  Beides gilt auch für die getrennt dokumentierten Urteile trotz Formfehler (`*_stated`): Aus
  einer solchen Antwort wird kein Urteil gelesen. Die Änderung stützt sich nicht auf die 35
  Versuchsfälle; die Simulation ist unverändert, und alle 420 gespeicherten Simulationsantworten
  werden weiterhin gelesen.

Freigaben: Der Pilot auf K1–K5 mit höchstens $1 war freigegeben und ist auf Fassung 3 gelaufen.
Ein zweiter Pilot auf Fassung 6 ist nicht freigegeben. Der Hauptversuch bleibt gesperrt bis zur
Auswertung des Piloten und dem erneuten Gegenreview durch ChatGPT.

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
- **Modelleigenschaften.** Llama 3.3 70B läuft ohne Reasoning, Granite 8B ist klein; das gilt in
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
| `meta-llama/llama-3.3-70b-instruct` | meta | ab Fassung 5; JSON-Modus bei 6 von 7 Anbietern, kein Reasoning-Parameter; mehrere Anbieter, meist fp8-quantisiert, der bedienende Anbieter wird je Aufruf protokolliert. Fassung 2–4: `llama-3.1-70b-instruct`, das `google/gemini-4-neon` (Fassung 1) aus Kostengründen ersetzt hatte |
| `ibm-granite/granite-4.2-8b` | ibm | kleines Modell (8 Mrd. Parameter); mit mehr unbrauchbaren Antworten ist zu rechnen |

**Llama 3.3 70B statt Llama 3.1 70B** (geprüft am 2026-12-17; vom Nutzer am selben Tag
entschieden, übernommen in Fassung 5):

| | Llama 3.1 70B (bis Fassung 4) | Llama 3.3 70B (ab Fassung 5) |
|---|---|---|
| Listenpreis ein/aus je 1 Mio. Tokens | $0,72 / $0,72 | $0,59 / $0,79 |
| Anbieter bei OpenRouter | 1 (Amazon Bedrock) | 7 (u. a. DeepInfra $0,10/$0,32, Groq, CoreWeave, Bedrock) |
| JSON-Modus / strukturierte Ausgabe | nein / nein | ja / ja (6 von 7 Anbietern) |
| frühere Erfahrung | Pilot: 18 von 18 Beiträgen lesbar | DESi-Mehrmodellversuch: gültige Antworten in beiden Varianten |

- **Bewertung:** Llama 3.3 70B wäre die sinnvollere Wahl. Es hat vergleichbare Kosten,
  unterstützt den JSON-Modus und hängt nicht an einem einzigen Anbieter. Fällt bei 3.1 der
  einzige Anbieter aus, fehlt das Modell ganz.
- **Nachteil:** Verschiedene Anbieter quantisieren unterschiedlich (meist fp8) und haben
  verschiedene Preise; die Antworten können je nach Anbieter leicht variieren. Abgerechnet
  wird der gemeldete Betrag.
- **Kosten:** Ein Wechsel würde die Kostenschätzung kaum verändern.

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

**Klassen der Ausfälle** (Fassung 4), getrennt berichtet:

- **technisch:** Budget, Inhaltsfilter, Ausgabegrenze, HTTP, Netzwerk, sonstiges;
- **Format:** Antwort auch nach der Korrekturanfrage unbrauchbar; davon gesondert gezählt, ob
  das Urteil trotzdem eindeutig lesbar war;
- **Engine:** formale Ablehnung, keine offene Aufgabe;
- **Folgeausfall:** nicht angefragt, weil das Erstgutachten fehlt.

Ein wissenschaftliches Urteil ist keine dieser Klassen. Es wird geführt, wann immer es lesbar
ist.

**Angegebenes Urteil trotz Formfehler** (Fassung 4):

- Erfüllt eine Antwort die Form nicht (fehlende Prüfungen fremder Gutachten, leere
  Pflichtlisten), enthält aber gültiges, eindeutiges JSON mit einem gültigen Urteil zur
  Aussage, wird dieses Urteil als `A_stated` / `B_stated` / `C_stated` dokumentiert.
- Es wird nicht bei der Engine eingereicht.
- Freitext wird nie nach Urteilswörtern durchsucht.
- Doppelte Schlüssel oder zwei Einträge für eine Aussage ergeben kein Urteil.

**Hauptendpunkt und Sensitivität.** Der Hauptendpunkt bleibt bei formgerechten Antworten
(`A`/`B`/`C`). Vorab festgelegt wird zusätzlich eine **Sensitivitätsanalyse**: C − B mit
`*_stated`, gleiche Statistik. Weichen beide deutlich voneinander ab, tragen Formfehler das
Ergebnis, und das wird so berichtet. Grund ist der Pilot: Granite 8B scheiterte in C dreimal
an der Form, nicht nachweislich am Urteil. In DESi hätte ein zu strenger Parser beinahe ein
falsches Gesamturteil erzeugt (§9).

**Rohantworten.** Jede Antwort wird gespeichert, auch die Korrekturantworten und die
unbrauchbaren, mit Prompt, Zweck, Versuch, Parser-Angaben und Parserfehler, in
`experiments/<lauf>/responses.jsonl`.

- **Ohne neue Aufrufe:** Eine spätere Parserkorrektur liest sie mit `research/reparse.py` neu.
- **Prüfpflicht:** Eine solche Korrektur ist eine neue Version der Auswertung und wird neben
  der ursprünglichen berichtet, nie an ihrer Stelle.
- **Datenschutz:** Die Dateien enthalten nur synthetische oder fiktive Fallunterlagen und
  Modellantworten, keine personenbezogenen Daten und nie den API-Schlüssel. Ein Test prüft,
  dass weder `Authorization` noch `Bearer` vorkommt.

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
| llama-3.3-70b-instruct | $0,59 / $0,79 | $0,46 | $0,76 |
| granite-4.2-8b | $0,06 / $0,15 | $0,07 | $0,12 |
| **zusammen** | | **$2,48** | **$4,49** |

- **Annahmen:**
  - 420 Aufrufe: 35 Fälle × 4 Modelle × 3 Bedingungen;
  - erwartet 2500 Ausgabetokens je Aufruf (beobachtet in den bisherigen Läufen: 1800–2300)
    und eine Korrektur je zehn Aufrufe;
  - pessimistisch 4500 Tokens und 30 % Zuschlag.
- **Verbindliche Obergrenze: $6,00.**
  - Die Budgetsperre bricht vor jedem Aufruf ab, dessen schlimmster Fall, zusammen mit den
    Reservierungen laufender Aufrufe, die Grenze überschreiten könnte.
  - Ausgegeben sind bisher etwa $0,65 von etwa $26 Guthaben (Stand Fassung 5).

**Reserve (Fassung 3, konservativer):**

- **Je Aufruf** wird vorab reserviert:
  - Eingabe mit 2 statt 3 Zeichen je Token;
  - Ausgabe mit dem **2,5-Fachen** der Ausgabegrenze. In Fassung 3 war es das 1,5-Fache.
    Im Pilot kostete ein DeepSeek-Aufruf das 1,43-Fache seiner Reservierung (etwa 14 000
    Ausgabetokens bei einer Grenze von 6000).
- **Wiederholungen.** Jede Wiederholung reserviert erneut; nach Erreichen der Ausgabegrenze
  geschieht das mit doppeltem Limit.
- **Zeitüberschreitung.** Sie wird mit der vollen Reservierung gebucht, weil der Anbieter
  abgerechnet haben kann, ohne zu antworten.
- **Puffer für parallele Aufrufe.** Ihre Reservierungen bestehen gleichzeitig. Der Runner
  verlangt deshalb: Grenze ≥ pessimistische Schätzung + parallele Aufrufe × größte
  Einzelreservierung (C-Prompt, doppelte Ausgabegrenze).
  - Hauptversuch (8 parallel): $4,49 + $1,15 = **$5,63 ≤ $6** (Fassung 4 mit Llama 3.1: $5,65).
  - Pilot (2 parallel): $0,65 + $0,28 = **$0,93 ≤ $1**.
- **Kontrolle.** Übersteigt ein Aufruf seine Reservierung, wird das protokolliert und
  berichtet.

**Verbleibende Unsicherheit** (nicht wegzurechnen, nur zu begrenzen):

- **Listenpreise** können sich zwischen Schätzung und Lauf ändern. Die Preise werden beim
  Start neu abgerufen; die Vorabprüfung nutzt die dann gültigen.
- **Anbieterwahl.** OpenRouter kann zu einem Anbieter mit abweichendem Preis leiten.
  Abgerechnet wird der gemeldete Betrag (`usage.cost`); fehlt er, wird nach Listenpreis
  gebucht. Das könnte zu niedrig sein.
- **Verdecktes Reasoning** wird als Ausgabe berechnet. Ob ein Anbieter es auf `max_tokens`
  anrechnet, ist nicht garantiert; im Pilot tat es ein Anbieter nicht. Darum gilt der Faktor
  2,5. Auch er ist keine Garantie.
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
  $0,93 (Fassung 4); Grenze $1,00.
- **Tatsächlich** (Fassung 3, Lauf 49946181947): **$0,36**, 70 Aufrufe, 15 Minuten.
  Befunde in `docs/findings/pilot_efficacy_k1_k5.md`. Die Rohantworten dieses Piloten wurden
  noch nicht gespeichert; die drei Granite-Formfehler lassen sich deshalb nicht nachträglich
  prüfen.
- **Zweck.**
  - Formattreue, vor allem Granite 8B (im ersten Pilot: Llama 3.1 ohne JSON-Modus);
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
- Ablauf: `orchestrator.py`, `efficacy.py`, `runner.py`, `reparse.py`, `models.py`
  (Budget) und die Durchgangsregel in `engine.py`;
- Modellwahl und Grenzen: `research/efficacy/config.json`;
- Statusregeln: `rules.py`, Statuslogik 2;
- Auswertungskriterien: dieses ADR §5 und `efficacy.evaluate`.

Ein simulierter Probelauf liegt in `docs/findings/efficacy_dryrun_simulated.md`. Er beweist nur,
dass Ablauf und Auswertung funktionieren, und sagt nichts über Modelle oder Wirksamkeit.

## 9. Übernommene Erkenntnisse aus früheren Arbeiten (DESi)

Quellen (Repository `hstre/DESi`, Stand `6b97621d6097`, Dateien seit `b2b968f` unverändert):

- `ab_evidence/reports/jury_pilot_report.md` — DESi-Jury-Pilot mit Korrektur während der
  Auswertung;
- `ab_evidence/DESI_JURY_PREREGISTRATION.md` — Präregistrierung dazu;
- `ab_evidence/jury_prompts.py` (`parse_review`) — korrigierter, formattoleranter Parser;
- `ab_evidence/results/jury_pilot/items/*.json` — gespeicherte Rohantworten;
- `ab_evidence/reports/multimodel_sweep_report.md` — A/B-Versuch mit elf Modellen;
- `ab_evidence/results/multimodel_sweep.json` — maschinenlesbare Ergebnisse.

| Erkenntnis aus DESi | Übernahme hier |
|---|---|
| Ein zu strenger Parser (nur Zeilen mit `Q1:`) verwarf 337 von 800 Antworten eines Gutachters. Unentschiedene Jury-Urteile: 43 % statt 1 %; Stabilität 80,0 % statt 91,8 %. Das negative Urteil über die Jury musste zurückgenommen werden. | Formfehler werden als eigene Klasse gezählt, getrennt vom Urteil. Ein trotz Formfehler eindeutig lesbares Urteil wird dokumentiert und in einer Sensitivitätsanalyse ausgewertet (§5). |
| Korrigiert werden konnte nur, weil alle Rohantworten gespeichert waren; die Neuauswertung kam ohne neue API-Aufrufe aus. | Alle Rohantworten mit Prompt und Parser-Angaben in `responses.jsonl`; Nachauswertung mit `research/reparse.py` ohne Aufrufe (§5). |
| Der Fehler fiel in fünf Minuten auf, weil man prüfte, *welcher* Gutachter die unbrauchbaren Antworten lieferte (nur Gemini). | Die Zuverlässigkeit wird je Modell, Bedingung und Ursache berichtet. Häufen sich Ausfälle bei einem Modell, werden dessen Rohantworten vor jeder inhaltlichen Schlussfolgerung angesehen. Im Pilot betraf das Granite in C; mangels Rohantworten war es dort nicht möglich. |
| Der ursprüngliche und der korrigierte Bericht wurden beide aufbewahrt, damit die Korrektur nachvollziehbar bleibt. | Eine Parserkorrektur nach dem Lauf ist eine neue Version der Auswertung, neben der ursprünglichen berichtet (§5). |
| Der Parser war nicht formattolerant, aber *eindeutig*. Die DESi-Korrektur nahm Werte auch ohne Präfix an. | Hier bleibt Eindeutigkeit Pflicht: doppelte Schlüssel und doppelte Einträge werden abgelehnt, Freitext wird nicht nach Urteilswörtern durchsucht. Toleranz nur bei der *Form* (fehlende Pflichtteile), nie beim *Urteil*. |
| Selbstübereinstimmung bei Wiederholung: Single-Judge 95,2 %, Jury 92,9 %. Auch ohne inhaltlichen Grund ändern Modelle bei erneutem Aufruf ihr Urteil. | Erklärt, warum B die Kontrolle für C ist: Ein Teil jeder Änderung in B und C ist Zufall. Nur der Unterschied C − B misst den Austausch. Eine eigene Wiederholungsmessung ist nicht vorgesehen (Kosten); das ist eine Grenze des Designs. |
| Die Jury kostete das 5,4-Fache des Single-Judge bei kleinem Zusatznutzen. | Die Kosten je Bedingung werden berichtet. C ist teurer als B (längere Prompts); ein Vorteil von C muss sich daran messen lassen. |
| GPT-5 lieferte leere Antworten, weil Reasoning-Tokens das Ausgabebudget aufbrauchten. Gemini 2.5 Pro lief in eine Zeitüberschreitung. Beides wurde als Backend-Problem berichtet, nicht als Befund über das Verfahren. | Leere Antworten nach Erreichen der Ausgabegrenze werden einmal mit doppelter Grenze wiederholt. Technische Ausfälle sind eine eigene Klasse und gehen nie als Urteil in die Erkenntnisqualität ein. |
| Präregistrierung vor jedem Aufruf; Schwellen und Aggregation danach nicht geändert. | Einfrieren per Commit vor jedem bezahlten Lauf; jede Änderung ist eine neue Fassung (§6, §8). |
| Llama 3.3 70B lieferte im Mehrmodellversuch gültige Antworten. | Geprüft als Alternative zu Llama 3.1 70B (§3); ab Fassung 5 übernommen. |

**Entwicklungsregel** (seit Fassung 4, in `CLAUDE.md`): Vor der Planung neuer Experimente und
der Implementierung neuer methodischer Komponenten wird nach vergleichbaren früheren Arbeiten,
dokumentierten Fehlern, gescheiterten Lösungswegen und bereits entwickelten Korrekturen gesucht.
Anlass: Die DESi-Lehre zum Parser lag vor, wurde bei der Planung dieses Versuchs aber nicht
herangezogen. Erst der Projektleiter stellte die Verbindung her, nachdem der Pilot ohne
gespeicherte Rohantworten gelaufen war.
