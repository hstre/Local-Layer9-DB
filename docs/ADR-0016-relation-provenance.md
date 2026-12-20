# ADR-0016: Herkunft von Beziehungen im Journal, keine Selbstbestätigung (Generation 13)

**Status:**
- Umgesetzt am 20.12.2026 (Claude) auf Auftrag von Steffen vom selben Tag (HANDOVER, „Auftrag von
  Steffen an Claude · 20.12.2026“).
- Die unabhängige Gegenprüfung steht aus. Claude hat die Regel entworfen und umgesetzt und
  scheidet als Gegenprüfer aus.
- `data/` ist nicht berührt: kein Import, kein Nachtrag. Für Altbestände liegt nur ein Vorschlag
  vor (§6).

**Anlass:**
- `relationship_provenance` in Vorschlagsdateien erreichte das Journal nicht.
  `tools/apply_proposal.apply` reichte nur `ops` weiter.
- Dazu kommt ein zweiter Grund, der beim Nachbau auffiel: `provenance` ist ein kontrolliertes
  Feld (`vocab.CONTROLLED_FIELDS`). Es wäre aus jeder Vorschlagsoperation gestrichen worden,
  auch wenn man es in den Link-Payload geschrieben hätte.
- Damit war im Journal nicht feststellbar, wer eine Beziehung entwickelt hat. Eine selbst
  entwickelte Verbindung hätte nach Weitergabe als unabhängig bestätigt erscheinen können.

## 0. Rückblick

- **ADR-0005 §1 / F-6, F-8:** keine Selbstbegutachtung. Die Regel sitzt in der Engine oder in
  einer gemeinsamen Funktion, nie nur in einem Lese- oder Aufgabenpfad. Das wird übernommen:
  `linkprov.involved` wird von Engine und Lesepfad gemeinsam benutzt.
- **ADR-0011 E1:** Ein Fingerabdruck (`cih`) ist ein Prinzipal. Unabhängigkeit wird über
  Prinzipale verglichen (`conflicts.principal`). Das wird übernommen.
- **ADR-0011 E2:** Vorbefassung wird aus dem Journal abgeleitet. `prior_exposure` kann
  Unabhängigkeit nur entfernen. Analog dazu kann eine spätere Herkunftsversion Beteiligung nur
  hinzufügen.
- **ADR-0003 §2:** Embargo im Blindverfahren. Beiträge werden journalisiert, bleiben aber
  unsichtbar. Das wird übernommen.
- **ADR-0012 / F-26:** Ausgaben nummerieren nur, was sie zeigen. Hier wird nichts nummeriert.
  Die Handles `G-n` sind normale Journal-Handles wie `V-n`.
- **ADR-0015 E1a:** Hinweise statt Zusammenführung. Hier nicht berührt.
- **ADR-0014 und ADR-0015 (Entwürfe):** Beide beanspruchten Generation 13. Diese ADR ist zuerst
  umgesetzt und belegt Generation 13. Die beiden Entwürfe rücken auf 14 oder später (Frage Q1
  dort wird damit beantwortet, nicht entschieden).
- Gefunden habe ich keine frühere Arbeit zur Herkunft von Kanten. Die Herkunftsangaben in Dots
  Paketen 1–8 und im Isangulov-Vorschlag sind die unmittelbare Vorlage (Freitext).

## 1. Befund vor der Änderung (reproduziert)

- Die Reproduktion lief auf `051427a`, vor jeder Änderung. Drei synthetische Varianten von
  `relationship_provenance` wurden verwendet:
  - unterschiedliche Mitwirkende;
  - Gegenprüfer offen, benannt oder ein Freitext.
- Ergebnis: Die Payloads im Journal waren in allen drei Fällen identisch. Kein Mitwirkender stand
  im Journal.
- Das Skript ist im Wortlaut im Test `test_different_provenance_is_kept_apart_in_journal_and_cache`
  in die Gegenrichtung gedreht.
- `test_provenance_was_a_controlled_field_and_must_use_its_own_name` belegt das Streichen des
  Feldes `provenance`.

## 2. Entscheidung

### E1 Herkunft als Teil der Link-Operation, versioniert

- Ab Generation 13 trägt `link` das optionale Feld **`relation_provenance`**. Das Feld wird nicht
  in `data_json` des Links kopiert, sondern als Version 1 in der Tabelle `link_provenance`
  abgelegt, Art `submission`.
- Die Form `l9-link-provenance-1` ist eine einzige Prüffunktion (`linkprov.normalize`), die
  Engine und Werkzeug teilen:
  - **`originator`:**
    - entweder `{identity: I-n}` oder `{external: Name}`, dazu mindestens `locator` oder
      `commit` (7–40 Hex), optional `note`;
    - oder `{open: Grund}`.
  - **`contributors`:**
    - eine Liste von Einträgen `{identity | external, role}`, auch leer;
    - oder `{open: Grund}`.
  - **`counterreviewer`:** `{identity: I-n}` oder `{open: Grund}`. Ein unbesetzter Gegenprüfer
    ist zulässig.
  - **`submitter`:**
    - optional, nur zur Gegenkontrolle;
    - der Einreicher wird aus der Identitätskette genommen, nie aus dem Payload;
    - weicht die Angabe vom Prinzipal des Inhaltsautors ab, wird die Operation abgewiesen
      (`conflicting_provenance`).
- Offene Angaben sind ausdrücklich. `open` braucht einen nicht leeren Grund. Unbekannte Felder,
  doppelt genannte Mitwirkende, ein Gegenprüfer, der zugleich Ideengeber oder Mitwirkender ist,
  und nicht registrierte Identitäten werden abgewiesen. Unaufgelöste `$`-Verweise erscheinen in
  der Engine als ungültige Kennung.
- **Neue Operation `amend_link_provenance`** (Vorschlag, jede Identität), mit `target`,
  `relation_provenance` und `reason`:
  - Sie legt eine weitere Version an, Art `amendment`.
  - Der Erfasser gilt durch das Erfassen nicht als beteiligt.
- **Beteiligung ist die Vereinigung über alle Versionen.** Eine spätere Version kann einen
  Ideengeber oder Mitwirkenden hinzufügen, aber nie entfernen. Wer einmal genannt war, bleibt
  ausgeschlossen. So lässt sich Unabhängigkeit nicht durch eine Neufassung herstellen.

### E2 Gegenprüfung `review_link`, keine Selbstbestätigung

- **Neue Vorschlagsoperation `review_link`** mit `target: L-n`, `verdict: confirms|disputes` und
  `reason` (Begründungspflicht nach ADR-0002 §1). Das Handle ist `G-n`.
- Das Ergebnis ist eine aufgezeichnete Prüfung, kein Status und keine Annahme. `accept` bleibt
  Verwaltung (ADR-0001 §2) und ändert sich nicht.
- **Beteiligt** sind (`linkprov.involved`, Vergleich über Prinzipale):
  - Ideengeber und Mitwirkende jeder Version;
  - die Teilnehmer jeder Einreichung, also jeder Identitätskette, die den Link angelegt hat;
  - die Autoren beider Claim-Enden (`conflicts.claim_authors`). Das entspricht der Praxis im
    Handover: ChatGPT war an C-38 ff. als I-2 beteiligt und wurde deshalb nicht als unabhängig
    geführt.
- **Teilnehmer einer Kette** (`chain_participants`):
  - Alle Identitäten der Kette zählen, auch Werkzeuge.
  - Ausnahme: Ein Mensch, der als erster Akteur eine längere Kette nur weiterreicht (Operator
    eines Imports), zählt nicht.
  - Ein allein handelnder Mensch ist Autor und zählt.
- Damit werden alle drei Wege erfasst:
  - der direkte Eintrag;
  - die Weitergabe über Dritte: Jedes Glied der Kette zählt, auch ein bloßer Überbringer;
  - eine andere Kennung desselben Prinzipals.
- **Wirkung:**
  - `confirms` durch eine beteiligte Partei → abgewiesen (`not_independent`, mit Gründen).
  - `disputes` durch eine beteiligte Partei → aufgezeichnet mit `independence: involved`. Ein
    Widerspruch gegen den eigenen Link ist zulässig, nie unabhängig.
  - Unbeteiligte Partei:
    - `independent` nur, wenn die jüngste Version Ideengeber und Mitwirkende dokumentiert
      (`origin_state = documented`);
    - sonst `open`: bei ungeklärter oder fehlender Herkunft bleibt die Unabhängigkeit offen.
- **Zuteilung:** Ein benannter Gegenprüfer, der beteiligt ist, wird beim Anlegen und bei jeder
  Ergänzung abgewiesen, auch wenn erst die Ergänzung ihn beteiligt macht. `assigned` wird je
  Prüfung festgehalten. Andere Unbeteiligte dürfen trotzdem prüfen.
- **Rückwirkung beim Lesen:**
  - `independence_at_record` ist der Wert zum Zeitpunkt der Aufzeichnung.
  - `independence_now` wird aus dem aktuellen Journal neu abgeleitet.
  - Eine später bekannt gewordene Beteiligung macht eine frühere Bestätigung sichtbar
    `involved`, ohne die Historie umzuschreiben.

### E3 Blindphasen und Ausgabe

- `linkprov.view` ist der einzige Lesepfad (ADR-0002 §2). Die CLI zeigt ihn mit
  `python -m layer9db --home data get L-n`.
- Versionen und Prüfungen, die aufgezeichnet wurden, während ein Ende im eingefrorenen Bestand
  einer blinden Runde liegt, sind für andere unsichtbar. Sichtbar sind sie nur für ihren Autor
  (Prinzipal). Die Engine gibt dazu den Embargo-Hinweis aus.
- `involved`, `origin` und `counterreviewer` werden in der Ausgabe nur aus den sichtbaren
  Versionen berechnet.
- Die Durchsetzung in der Engine nutzt dagegen alle Versionen. Das schließt höchstens mehr aus,
  nie weniger.

### E4 Werkzeug `tools/apply_proposal.py`

- `relationship_provenance[$ref]` wird als `relation_provenance` in den Payload der
  Link-Operation gesetzt.
- Vor dem ersten Schreibzugriff wird der ganze Vorschlag geprüft (`validate`). Abgewiesen werden:
  - Verweise, die vor ihrer Definition benutzt oder doppelt definiert werden;
  - verwaiste Einträge (kein Link mit dieser `ref`);
  - Herkunft, die zugleich im Payload und in der Tabelle steht;
  - Identitätsverweise auf Operationen, die keine Identität registrieren;
  - nicht registrierte `I-n`;
  - ungültige Datensätze;
  - Claim-Claim-Links ohne Herkunft.
- `--without-provenance` lässt Claim-Claim-Links ohne Herkunft durch, aber nur im Probelauf.
- `--write` lässt den Vorschlag zuerst vollständig auf einer Kopie laufen. Erst danach schreibt
  es in den Knoten. Eine Abweisung in der Engine, etwa wegen eines beteiligten Gegenprüfers,
  hinterlässt so keinen Teilimport.

- Nachtrag 20.12. (Gegenprüfung auf `eea2158`): Vorschläge werden mit
  `canonical.loads_strict` eingelesen. Ein doppelter JSON-Schlüssel auf beliebiger Ebene führt
  zur Abweisung vor dem ersten Schreiben. Vorher überschrieb `json.loads` einen widersprüchlichen
  Herkunftseintrag stillschweigend.

### E5 Generation 13

- `ENGINE_GENERATION = 13`.
- Vor Generation 13:
  - Ein Feld `relation_provenance` bleibt wie bisher unverändert in `data_json`.
  - `review_link` und `amend_link_provenance` werden abgewiesen (`unsupported`).
- In keinem vorhandenen Journal kommt eines davon vor. Geprüft wurden `data/`, `experiments/`
  und die Fixtures.
- Die Statusableitung, die Aufgabenschlüssel und der Arbeitsvorrat bleiben unverändert. Die neuen
  Tabellen sind reine Aufzeichnung und für Altjournale leer.
- Der Schema-Fingerabdruck ändert sich, ein vorhandener Cache wird neu aufgebaut. Die Tabellen
  werden in `test_replay_history` wie `withdrawals` als „später eingeführt“ übersprungen.

## 3. Nachweise

- `tests/test_link_provenance.py`, 32 Fälle, synthetisch:
  - Herkunft getrennt in Journal und Cache.
  - Selbstbestätigung scheitert für Ideengeber, Mitwirkenden, Einreicher und Claim-Autor.
  - Ebenso über einen Dritten in beiden Richtungen und unter zweiter Kennung desselben
    Prinzipals.
  - Unabhängige Bestätigung gelingt. Widerspruch ist möglich.
  - Ungeklärte oder fehlende Herkunft ergibt `open`.
  - Zuteilung eines Beteiligten scheitert, auch durch Ergänzung.
  - Versionierung und Rückwirkung.
  - Sechs fehlerhafte Datensätze ohne Schreibzugriff.
  - Acht fehlerhafte Vorschläge ohne Teilimport (Journal byteidentisch). Darunter ist einer,
    der die Vorprüfung besteht und erst an der Engine scheitert.
  - Import über das Werkzeug → Prüfungen → Cache löschen → Neuaufbau: identische Tabellen und
    identische Ausgabe.
  - Generation-12-Journal mit dem Feld: unverändert beim Neuaufbau unter Generation 13.
  - Embargo in der Blindphase.
- Gegenprobe durch Mutation:
  - Ohne die Sperre in `review_link` scheitern 8 Tests.
  - Zählt nur das letzte Glied einer Kette (keine Weitergabe-Prüfung), scheitern 3 Tests.
  - Wird auch ein allein handelnder Mensch als bloßer Überbringer behandelt, scheitert 1 Test.
- Gesamte Suite: 581 grün, ruff sauber. `data/` `verify`: ok, 380 Operationen, Kopf unverändert.

## 4. Grenzen (offen, zur Gegenprüfung)

1. **Die Engine prüft nur, was angegeben ist.** Verschweigt ein Vorschlag den wahren
   Ideengeber, kann die Engine das nicht erkennen. Gegen falsche Angaben schützt nur die
   Gegenprüfung der Texte. Ohne Angabe bleibt die Unabhängigkeit `open`, nie `independent`.
2. **Externe Personen sind keine Prinzipale.** Ein externer Ideengeber verhindert keine
   Bestätigung durch Systemidentitäten. Er kann im System selbst nicht prüfen.
3. **Der Operator zählt nicht.** Wer als Mensch nur weiterreicht, gilt nicht als beteiligt.
   Hat er fachlich mitgearbeitet, muss er als Mitwirkender genannt werden. Sonst gilt Grenze 1.
4. **Namen ohne Kennung.** Ältere Freitexte nennen „Claude“ ohne Handle. Die Zuordnung zu I-3,
   dem Prinzipal von I-3/I-4/I-8, ist im Altbestandsvorschlag eine ausdrückliche Tabelle, die
   ein Mensch bestätigen muss.
5. **Fehlermeldungen und Embargo.** Die Engine nutzt auch embargoierte Versionen. Eine
   abgewiesene Bestätigung nennt die Gründe und kann so während der Blindphase eine
   Beteiligung verraten, die erst nach der Offenlegung sichtbar wäre. Das ist selten und nur
   für den Abgewiesenen sichtbar, aber eine Lücke.
6. **Der Lesepfad ist nur die CLI und `linkprov.view`.** Dashboard, Paket- und Arbeitsvorrat
   zeigen Herkunft und Gegenprüfungen noch nicht. Es gibt keine abgeleitete Aufgabe
   „Link gegenprüfen“. Eine solche Aufgabe würde die Aufgabenschlüssel ändern und braucht eine
   eigene Generation (F-20).
7. **Andere Linkwege.** `support`, `challenge` und `deprecate … replaced_by` legen Links ohne
   Herkunftsfeld an. Für sie gilt `absent`, also `open`.
8. **Der Teilimport wird nur über das Werkzeug verhindert.** Wer `Layer9.submit` direkt
   aufruft, schreibt weiter Operation für Operation. Es gibt keine Transaktion über mehrere
   Operationen.
9. **Kein Einfluss auf Status oder Annahme.** Eine unabhängige Bestätigung ist eine
   Aufzeichnung. Ob `accept` eine unabhängige Gegenprüfung voraussetzen soll, ist eine eigene
   Regelfrage für Steffen.

## 5. Fragen zur Gegenprüfung

- **R1:** Sollen die Autoren der Claim-Enden wie hier ausgeschlossen sein, oder nur als
  `involved` markiert?
- **R2:** Ist die Operator-Ausnahme richtig gezogen (nur der erste Mensch einer längeren Kette)?
- **R3:** Reicht `note` am Ideengeber für Vorbehalte wie „frühere Quelle nicht festgestellt“?
  Oder soll ein solcher Vorbehalt `origin_state` auf `open` setzen?
- **R4:** Grenze 5: Soll eine abgewiesene Bestätigung während des Embargos nur einen
  allgemeinen Grund nennen?

## 6. Altbestände: nur Vorschlag

- `tools/provenance_legacy.py` übersetzt die Freitextangaben aller vorhandenen Vorschläge nach
  festen, konservativen Regeln in die neue Form. Ein bedingt vorgesehener Gegenprüfer wird
  immer `open`.
- Ergebnis: `research/kleinflasche/literatur/2026-12-20-herkunft-altbestand/`. Es betrifft
  20 Kanten in 9 Dateien.
- Jede übersetzte Datei läuft einzeln auf einer Kopie von `data/` durch.
- Die Vorschlagsdateien selbst sind unverändert. Bis zur Entscheidung weist das Werkzeug sie
  ohne `--without-provenance` ab.
- Ohne jede Herkunftsangabe sind `research/kleinflasche/c51_split` und Claudes eigener
  C-65-Vorschlag (`claude-conjectures/beziehungen`).
