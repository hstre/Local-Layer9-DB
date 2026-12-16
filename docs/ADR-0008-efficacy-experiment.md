# ADR-0008 — Kontrollierter Wirksamkeitstest des Anti-Delphi-Austauschs

Status: **Versuchsplan, eingefroren (Fassung 2); nicht durchgeführt.** Datum: 2026-12-16.
Fassung 2 (vor jedem bezahlten Aufruf): `google/gemini-4-neon` auf Wunsch des Nutzers aus
Kostengründen durch `meta-llama/llama-3.1-70b-instruct` ersetzt; Budgetgrenze $16 → $6.
Auftrag: „Korrektur der Bewertungslogik und kontrollierter Wirksamkeitstest“, Abschnitte 4–8.
Es gelten ADR-0001 bis ADR-0007. Der kostenpflichtige Versuch beginnt erst nach Freigabe durch
den Nutzer **und** nach dem unabhängigen Gegenreview durch ChatGPT.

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
- **Ablehnung durch die Engine.** C wird über die Engine eingereicht. Sie lehnt Revisionen ab,
  die ihre Regeln verletzen, etwa fehlende Antworten. Ein abgelehnter C-Beitrag fehlt, während
  B nur geparst wird. Fehlende Beiträge werden gezählt und aus Paarvergleichen ausgeschlossen,
  nie ersetzt.
- **Reihenfolge.** B läuft vor C. Da jeder Aufruf zustandslos ist, gibt es keinen
  Informationsfluss. Eine Abhängigkeit von Tageszeit oder Anbieterlast ist nicht
  ausgeschlossen.

### Harness-Änderungen in diesem Schritt (gelten auch für Standardläufe)

- Wechselt ein Modell in der Revision zu `refute`, ohne dass ein eigener Einwand oder ein
  Zugeständnis vorliegt, reicht der Harness die eigene Begründung des Modells als dessen
  Einwand mit der Revision ein. Sonst lehnt die Engine die Revision ab (Alexandria V.6).
  Beim Erstgutachten war das schon so. Es kommt kein Inhalt hinzu.
- **Reihenfolge der Einreichung.** Revisionen mit neuem Einwand werden zuletzt eingereicht.
  Ein Einwand bindet jede später eingereichte Revision, und die anderen Modelle haben ihn nie
  gesehen.
- **Bekannter Rest.** Wechseln zwei Modelle bei derselben Aussage ohne vorhandenen Grund zu
  `refute`, scheitert das zweite und fehlt. Das ist per Test belegt und wird berichtet.

## 3. Modelle und Herkunft (offengelegt)

Die Modelle hat der Nutzer gewählt, ausdrücklich ohne Anthropic und OpenAI, weil beide das
Verfahren gebaut haben:

| Modell (OpenRouter) | Familie | Anmerkung |
|---|---|---|
| `deepseek/deepseek-v4.1-flash` | deepseek | war Gutachter in den Läufen zu K1–K5 (nicht zu den neuen Fällen) |
| `qwen/qwen4-max` | qwen | „qwen 4.0“ ist mehrdeutig; gewählt ist das größte gelistete Qwen-4-Modell. Alternative: `qwen/qwen4-35b-a3b` (deutlich billiger, kleiner). **Bitte bestätigen.** |
| `meta-llama/llama-3.1-70b-instruct` | meta | älteres Modell (2024), ohne JSON-Modus und ohne Reasoning-Parameter bei OpenRouter: beides wird ignoriert, der Parser liest das JSON aus dem Text; ersetzt `google/gemini-4-neon` (Fassung 1) aus Kostengründen |
| `ibm-granite/granite-4.2-8b` | ibm | kleines Modell (8 Mrd. Parameter); mit mehr unbrauchbaren Antworten ist zu rechnen |

Die Größenunterschiede sind erheblich. Ergebnisse je Modell werden getrennt berichtet; ein
Mittel über Modelle ist kein Urteil über „LLMs“.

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

**Ebenen.** Die Einzelurteile der Modelle und die Statusableitung der DB werden getrennt
ausgewertet.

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

**Fehlende Beiträge** werden gezählt, nie ersetzt und nie nachträglich neu angefragt.

## 6. Regeln für die Durchführung

- **Ein Lauf.** Es gibt genau einen bezahlten Lauf über alle 35 Fälle. Es gibt keine Auswahl
  günstiger Läufe und keine Wiederholung ohne neue Freigabe.
- **Keine Anpassung an die Fälle.** Prompts, Regeln und Auswertung werden nach dem Einfrieren
  nicht anhand der neuen Fälle verändert. Jede Änderung ergibt eine neue Version, ein neues
  Einfrieren und eine neue Freigabe.
- **Abbruch.** Ein Abbruch (Budget, Zeit, Anbieter) wird mit den bis dahin vorliegenden Daten
  berichtet.
- **Budget.** Das Budget wird nicht automatisch erweitert. Der Lauf wird verweigert, wenn die
  pessimistische Schätzung zu aktuellen Listenpreisen über der Grenze liegt.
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
  - Die Budgetsperre bricht vor jedem Aufruf ab, dessen schlimmster Fall die Grenze
    überschreiten könnte.
  - Der Lauf startet nicht, wenn die pessimistische Schätzung über $6 liegt.
  - Ausgegeben sind bisher etwa $0,29 von etwa $26 Guthaben. Die Grenze lässt also Reserve.

**Optionaler Pilot auf den Dev-Fällen K1–K5** (empfohlen, eigene Freigabe):

- **Kosten.** Dieselben vier Modelle, dieselben Bedingungen. Erwartet etwa $1,08,
  pessimistisch $2,05; Grenze $2,50.
- **Zweck.** Formattreue (vor allem Granite 8B und Llama 3.1 ohne JSON-Modus), Inhaltsfilter und tatsächlicher
  Tokenverbrauch, bevor bis zu $6 ausgegeben werden.
- **Bezug zur Auswertung.** Der Pilot ist nicht Teil der Auswertung. Ändert er etwas, etwa
  wegen eines technischen Fehlers, wird das dokumentiert, neu eingefroren und erneut
  vorgelegt.

## 8. Eingefroren

Mit dem Commit dieses ADR sind eingefroren:

- Fälle: `research/cases/efficacy-v1.json`;
- Referenzen: `research/references/efficacy-v1.references.json` und
  `tools/check_efficacy_references.py`;
- Prompts: `src/layer9db/research/prompts.py`;
- Ablauf: `orchestrator.py` und `efficacy.py`;
- Modellwahl und Grenzen: `research/efficacy/config.json`;
- Statusregeln: `rules.py`, Statuslogik 2;
- Auswertungskriterien: dieses ADR §5 und `efficacy.evaluate`.

Ein simulierter Probelauf liegt in `docs/findings/efficacy_dryrun_simulated.md`. Er beweist nur,
dass Ablauf und Auswertung funktionieren, und sagt nichts über Modelle oder Wirksamkeit.
