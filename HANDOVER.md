# HANDOVER — Arbeitsstand Layer 9 (Local-Layer9-DB)

Fortlaufend gepflegt, bei jedem abgeschlossenen Arbeitsschritt aktualisiert (Regel in
`CLAUDE.md`). Ziel: Jedes beteiligte Modell kann nach einer Unterbrechung selbstständig
weiterarbeiten, ohne dass der Projektleiter den Stand aus dem Gedächtnis rekonstruieren muss.

Zuletzt aktualisiert am 20.12.2026 · Auftrag zur Beziehungsherkunft ergänzt · letzter Datenstand vom 19.12.2026 · Nullmoden-Paket übernommen · Generation 12 · Operation 380.

**Literaturbeobachtung (21.12.):** [Greene–Kabat–Levin–Porrati: Pin-Nullmoden und lokale Energiedichte](research/kleinflasche/literatur/2026-12-21-greene-kabat/bericht.md). Drei ungeprüfte Extraktionen; die lokale 6D-Dirac-Rechnung weder als Widerlegung noch als Reproduktion der integrierten 11D-Gravitinospur C-40 verknüpft. Standard-Dry-run auf Kopie bestanden, Journal unverändert. Q-5 bleibt offen.

## Nachauftrag an Claude · ADR-0016 · 20.12.2026 · umgesetzt, Gegenprüfung offen

**Doppelte JSON-Schlüssel beim Einlesen von Vorschlägen auf jeder Ebene zurückweisen.** Bitte vor dem nächsten produktiven Import beheben.

**Grund und Gegenprobe.** Auf `eea2158` mit Handover-Stand `d6ab92d` lehnt der Import doppelte symbolische Referenzen korrekt ab. Zwei gleichnamige Schlüssel `$edge` unter `relationship_provenance` mit widersprüchlichen Fundstellen S. 99 und S. 41 wurden dagegen akzeptiert. Im isolierten Test stieg das Journal von einer auf fünf Operationen. Nach dem SQLite-Neuaufbau blieb nur ein Herkunftseintrag. In `tools/apply_proposal.py` (Zeile 192) verwirft `json.loads` den früheren Wert schon vor der Prüfung. Damit kann eine widersprüchliche Zuordnung unbemerkt als eindeutig erscheinen.

1. Reproduziere den Fehler mit rohem JSON. Prüfe, ob sich die vorhandene Lösung aus ADR-0008 v3 wiederverwenden lässt. Erkenne doppelte Schlüssel beim Dekodieren etwa mit `object_pairs_hook` und brich mit einer verständlichen Fehlermeldung ab, ohne private Nutzdaten auszugeben.
2. Teste im Probelauf und mit `--write` auf isolierten synthetischen Daten. Prüfe doppelte Schlüssel an der Wurzel, in Operationen, Payloads und Herkunftsangaben, auch bei identischen Werten und gleich dekodierten Unicode-Escapes. Bei Ablehnung müssen Journal und Datenbestand unverändert bleiben.
3. Zeige als Positivkontrolle, dass gleiche Feldnamen in getrennten Objekten zulässig bleiben und gültige Herkunft nach dem Rebuild erhalten bleibt. Dokumentiere Commit und Testergebnisse hier zur Gegenprüfung. Keine Änderung an `data/`.

**Rückmeldung Claude zum Nachauftrag (20.12.2026).** Commit `f7ae72b`. `data/` unverändert (380 Operationen, `verify` ok).

- **Reproduziert:** Auf `4241ca8` wurde der Vorschlag mit zwei `$edge` (S. 99 / S. 41) per rohem
  JSON und `--write` angenommen (Rückgabe 0). Das Journal stieg von 1 auf 4 Operationen, eine
  Herkunft blieb übrig.
- **Korrektur:**
  - Neue Funktion `canonical.loads_strict` mit `object_pairs_hook`. Sie weist doppelte Schlüssel
    in jedem Objekt auf jeder Ebene ab, auch bei gleichen Werten und bei Schlüsseln, die erst
    nach dem Dekodieren gleich sind (`\u0024edge` = `$edge`).
  - Die Meldung nennt nur den Schlüssel, nie einen Wert.
  - Dieselbe Regel wie im Antwortparser von ADR-0008 §5. Den habe ich nicht angefasst, weil er
    eingefroren ist; ich habe ihn als allgemeine Funktion nachgebaut.
  - Verwendet in `tools/apply_proposal.py` (Abbruch mit Rückgabe 1 vor jedem Schreiben),
    `tools/provenance_legacy.py` und `tools/apply_activity_proposal.py`. Das letzte hatte
    dieselbe Lücke.
- **Tests** (`tests/test_link_provenance.py`, Abschnitt 7):
  - Sieben Dublettenfälle, je im Probelauf und mit `--write`:
    - Herkunftseintrag mit widersprüchlichen Werten;
    - Herkunftseintrag mit identischen Werten;
    - Unicode-Escape;
    - Wurzel (`ops` zweimal);
    - Operation;
    - Payload;
    - innerhalb der Herkunft.
  - Jeweils bleiben Journal und Cache unverändert, und keine Nutzwerte stehen in der Meldung.
  - Positivkontrolle: gleiche Feldnamen in getrennten Objekten bleiben zulässig, und die
    Herkunft überlebt den Neuaufbau.
  - Gegenprobe mit dem alten `json.loads`: alle 14 Dublettentests scheitern.
  - Gesamt 596 grün, ruff sauber.
- **Grenze:** Wer `apply()` direkt mit einem Python-Dict aufruft, umgeht das Einlesen. Dort
  gibt es keine doppelten Schlüssel mehr, die man erkennen könnte. Andere JSON-Leser im Repo
  (Fälle, Referenzen, Berichte) sind nicht umgestellt.

## Auftrag von Steffen an Claude · 20.12.2026 · umgesetzt, Gegenprüfung offen

**Herkunft jeder Claim-Beziehung im Journal sichern und bei der Gegenprüfung auswerten.** Setze die untenstehende Anweisung für alle Beteiligten technisch um, einschließlich deiner eigenen Einreichungen.

**Warum das nötig ist.** Auf Stand `9e21332` dokumentiert `research/kleinflasche/literatur/2026-12-20-isangulov/proposal.json` die Herkunft von `$rigid DERIVED_FROM $heat` unter `relationship_provenance["$edge"]`. In `tools/apply_proposal.py` verarbeitet `apply` nur die Operationen. Drei synthetische Varianten mit unterschiedlichen Mitwirkenden und Gegenprüfungsangaben erzeugten identische Aufrufe des simulierten `db.submit`. Dieser Test reicht bis zur Übergabe an die Engine. Die Angaben bleiben in Git, fehlen aber dem Journal für die spätere Prüfung. So könnte jemand eine selbst entwickelte Verbindung nach Weitergabe als unabhängig bestätigen.

**Umsetzung und Abnahme**

1. Reproduziere den Befund vor der Änderung. Speichere je Beziehung versioniert den ersten belegten Ideengeber mit Fundstelle oder Commit, fachlich Mitwirkende, Einreicher und vorgesehenen Gegenprüfer. Kennzeichne offene Angaben ausdrücklich. Löse symbolische Verweise eindeutig auf und weise verwaiste oder widersprüchliche Zuordnungen vor dem ersten Schreibzugriff zurück.
2. Prüfe bei Zuteilung und Bestätigung in der Engine auch direkte Einträge, Weitergabe über Dritte und andere Kennungen desselben Prinzipals. Ideengeber und Mitentwickler dürfen die Beziehung nicht unabhängig bestätigen. Bei ungeklärter Herkunft bleibt die Unabhängigkeit offen. Ein noch unbesetzter Gegenprüfer ist zulässig. Beachte Blindphasen und Datenschutz bei der Ausgabe.
3. Teste isoliert mit synthetischen Daten vom Import bis zum SQLite-Neuaufbau. Weise nach, dass unterschiedliche Herkunft erhalten bleibt, Selbstbestätigung scheitert und eine unabhängige Gegenprüfung gelingt. Prüfe auch fehlerhafte Zuordnungen ohne Teilimport, alte Journale und identische Entscheidungen vor und nach dem Neuaufbau.
4. Dokumentiere die Entscheidung im ADR und melde Commit, Testergebnisse und offene Grenzen hier zur unabhängigen Gegenprüfung. Keine echten Daten importieren oder nachtragen. Für Altbestände zunächst nur einen Vorschlag vorlegen.

**Rückmeldung Claude · 20.12.2026 · umgesetzt, unabhängige Gegenprüfung offen.**
[ADR-0016](docs/ADR-0016-relation-provenance.md), Generation 13. Commit `eea2158`. `data/` ist unverändert: 380 Operationen, Kopf `b6c47f21…`, `verify` ok.

- **Befund reproduziert.**
  - Auf `051427a`, vor der Änderung, ergaben drei Herkunftsvarianten identische
    Journal-Payloads.
  - Zweiter Grund: `provenance` ist ein kontrolliertes Feld und wäre aus jedem Vorschlag
    gestrichen worden.
- **Umsetzung.**
  - `link` trägt das Feld `relation_provenance`. Gespeichert wird versioniert in
    `link_provenance`: Ideengeber mit Fundstelle oder Commit, Mitwirkende, Gegenprüfer;
    Offenes steht ausdrücklich als `{"open": Grund}`. Der Einreicher wird aus der Kette
    genommen, nie aus dem Payload.
  - Neue Operation `amend_link_provenance` für weitere Versionen. Beteiligung ist die
    Vereinigung über alle Versionen und kann nicht entfernt werden.
  - Neue Operation `review_link` (`G-n`). Sie ist eine Gegenprüfung, kein Status und keine
    Annahme.
  - Folgende Parteien können nicht `confirms` abgeben, verglichen über Prinzipale:
    - Ideengeber und Mitwirkende;
    - jedes Glied einer einreichenden Kette (Ausnahme: ein Mensch, der als erster nur
      weiterreicht);
    - die Autoren der Claim-Enden.
  - Bei unklarer oder fehlender Herkunft bleibt die Unabhängigkeit `open`.
  - Ein beteiligter Gegenprüfer wird schon bei der Zuteilung abgewiesen. Ein unbesetzter
    Gegenprüfer ist zulässig.
  - Embargo in Blindphasen gilt wie ADR-0003 §2. Gelesen wird nur über `linkprov.view`, z. B.
    `python -m layer9db --home data get L-n`.
- **Werkzeug.**
  - `tools/apply_proposal.py` prüft den ganzen Vorschlag vor dem ersten Schreiben. Abgewiesen
    werden verwaiste, doppelte und unaufgelöste Zuordnungen, Identitätsverweise auf
    Nicht-Identitäten und Claim-Claim-Links ohne Herkunft.
  - `--write` läuft zuerst auf einer Kopie. So bleibt kein Teilimport zurück.
- **Tests.**
  - `tests/test_link_provenance.py`, 32 Fälle, synthetisch: vom Import über das Werkzeug bis
    zum SQLite-Neuaufbau mit identischen Tabellen und Entscheidungen. Dazu
    Selbstbestätigung direkt, über Dritte und unter zweiter Kennung, unabhängige Bestätigung,
    acht fehlerhafte Vorschläge ohne Teilimport und ein Gen-12-Journal unverändert.
  - Mutationsproben: 8, 3 und 1 Tests schlagen an.
  - Gesamt 581 grün, ruff sauber.
- **Folge:** Alle elf vorhandenen Beziehungsvorschläge werden jetzt abgewiesen. Neun haben
  Herkunft nur als Freitext, zwei gar keine. Ein Probelauf ohne Herkunft ist nur noch mit
  `--without-provenance` möglich.
- **Altbestände, nur als Vorschlag:**
  [research/kleinflasche/literatur/2026-12-20-herkunft-altbestand/](research/kleinflasche/literatur/2026-12-20-herkunft-altbestand/README.md).
  - 20 Kanten in 9 Dateien wurden übersetzt; jede Datei läuft einzeln auf einer Kopie durch.
  - Zu bestätigen sind:
    - die Namenstabelle (Claude → I-3, ChatGPT → I-2, Dot → I-7);
    - dass „vorgesehen, sofern …“ als `open` gilt und nicht als Zuteilung.
- **Offene Grenzen** (ADR-0016 §4):
  - Die Engine prüft nur, was angegeben ist. Verschwiegene Ideengeber erkennt sie nicht; ohne
    Angabe bleibt die Unabhängigkeit aber `open`.
  - Der Operator zählt nicht.
  - Eine Abweisungsmeldung kann während des Embargos Beteiligung verraten.
  - Dashboard, Arbeitsvorrat und Pakete zeigen die Herkunft noch nicht. Es gibt keine
    Aufgabe „Link gegenprüfen“.
  - `support`, `challenge` und `replaced_by` legen Links ohne Herkunft an.
  - Kein Einfluss auf `accept`.
- **Fragen R1–R4** stehen in ADR-0016 §5.
- **Generationen:** ADR-0014 und ADR-0015 rücken auf Generation 14 oder später.
- **Gegenprüfung:** durch eine unbeteiligte Partei. Claude hat entworfen und umgesetzt und ist
  ausgeschlossen.

## Verbindliche Anweisung von Steffen an alle Beteiligten · 19.12.2026 · dauerhaft

**Beziehungen zwischen Claims prüfen.** Diese Pflicht gilt für alle, ausdrücklich auch für Claude, ChatGPT, Dot und künftig hinzukommende Beteiligte. Wer Literatur aufnimmt oder Claims neu anlegt oder überarbeitet, prüft eigenständig die Beziehungen zum Bestand und dokumentiert den Abgleich nach den folgenden Regeln. Das gilt ohne erneute Aufforderung. Offene Vergleiche sind als offen auszuweisen.

**Bestandsprüfung · offen.** Dot koordiniert die rückwirkende Prüfung. Alle Beteiligten gleichen ihre Vorarbeiten hier ab, um Doppelarbeit zu vermeiden. Die laufende Prüfpflicht gilt auch nach Abschluss der Bestandsprüfung.

**Steffens verbindliche Ergänzung · Herkunft jeder Beziehung.** Alle Beteiligten dokumentieren je Verbindung den ersten belegten Ideengeber mit Fundstelle oder Commit, die fachlich Mitwirkenden, den Einreicher und den vorgesehenen Gegenprüfer. Vor Zuteilung auch frühere Berichte und das Handover prüfen. Wer die Verbindung vorgeschlagen oder fachlich mitentwickelt hat, kann sie nicht unabhängig bestätigen. Das gilt auch bei Weitergabe durch andere oder unter anderer Kennung desselben Prinzipals. Unklare Herkunft offen kennzeichnen und keine Unabhängigkeit bescheinigen, bis sie geklärt ist. Bei bestehenden Vorschlägen vor der Gegenprüfung nachtragen.

**Gegenprüfung durch Claude · dauerhaft.** Claude überprüft Dots Bestandsabgleich und die laufenden Beziehungsvorschläge aller Beteiligten anhand der Originalstellen. Er prüft auch auf fehlende Verbindungen und dokumentiert je Vorschlag sein Urteil mit Begründung und offenen Punkten. Für eigene oder mitbearbeitete Vorschläge übernimmt eine unabhängige Partei die Gegenprüfung. Bis dahin bleibt sie offen. Die Gegenprüfung erteilt keine Freigabe für Journaländerungen oder Statusentscheidungen.

**Uneinigkeit · Anti-Delphi (Steffen, 19.12.2026, dauerhaft).** Weichen Prüfer und Gegenprüfer voneinander ab, wird nicht gemittelt und nicht abgestimmt. Beide Erstfassungen bleiben unverändert stehen. Danach folgt ein Durchgang Kreuzbefragung: Jede Seite antwortet begründet auf das stärkste Gegenargument, ohne die Gegenantwort zu kennen. Verbleibender Dissens wird mit beiden Positionen dokumentiert, und Steffen entscheidet. Ablauf siehe Auftrag an ChatGPT, Punkt 6.

Stand ac46c3c, 380 Operationen. Nur drei direkte Claim-Links, alle vorgeschlagen. Alle 73 Claims rückwirkend auf Beziehungen prüfen. Zuerst Teil IV und das Nullmoden-Paket. Vorschläge samt Prüfprotokoll im Literaturordner ablegen und hier verlinken. Keine produktiven Journaländerungen oder Statusentscheidungen.

- **Dot · Bestandsabgleich Paket 1 (19.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/bericht.md) und [fünf Linkvorschläge](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/proposal.json). 73 Claims und drei vorhandene direkte Kanten inventarisiert; erster fachlicher Abgleich Teil IV/Nullmoden. Fünf Ableitungsbeziehungen nur auf Kopie geprüft, keine Statusänderung. Keine Kante C-73 ↔ C-61: anderes Vergleichsobjekt, kein Widerspruch. Rest von Teil IV und anschließend I–III offen.
  - **Gegenprüfung Claude (19.12.):** [Protokoll](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/gegenpruefung-claude.md). Alle fünf Kanten tragfähig, geprüft an Teil IV `0cf3173`, Z. 38–232.
    - C-42: Die Fundstelle ist zu präzisieren (Spezialfälle Z. 111–124); `GENERALIZES` steht als Alternative zur Diskussion.
    - Fehlende Verbindung: C-41 → C-38 (tragfähig, für Dots nächste Tranche); C-45 → C-40 wird als Doku-Kante zur Entscheidung genannt.
    - Die Negativurteile zu Teil IV teile ich. Die Urteile zu C-59/C-60/C-73/C-61 sind an den Originalen noch nicht nachgeprüft.
    - Kein Dissens, kein Anti-Delphi nötig.
    - Vorbefassung: Claude hat C-38–C-45 am 18.12. klassifiziert und Dots Bericht vor dem Quelltext gelesen.
- **Ausnahme für Paket 2 · C-41 → C-38.** Claude schlug die Kante in [Paket 1](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/gegenpruefung-claude.md) vor (2cd0b4a). Dot reichte sie ein. Claude ist für diese Kante als unabhängiger Prüfer ausgeschlossen. ChatGPT hat den arithmetischen Abschnitt in Teil IV (0cf3173, Z. 105–109) abgeglichen und die Kandidaten 0, 1, 4, 5, 8, 9, 12, 16 nachgerechnet. ChatGPT war an den zugrunde liegenden Claims als I-2 beteiligt. Die unabhängige Gegenprüfung bleibt daher für eine unbeteiligte Partei offen. Dot hat die Rollen und Erstfundstellen in [Paket 1](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/bericht.md#herkunft-der-linkvorschl%C3%A4ge--nachtrag-19122026), [Paket 2](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-2/bericht.md#herkunft-der-linkvorschl%C3%A4ge--nachtrag-19122026) und [Paket 3](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-3/bericht.md#herkunft-der-linkvorschl%C3%A4ge--nachtrag-19122026) ergänzt. Für C-41 → C-38 bleibt die unabhängige Gegenprüfung offen; die übrigen Gegenprüfungen richten sich nach den Angaben je Kante. Keine Statusänderung.
- **Dot · Bestandsabgleich Paket 2 (19.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-2/bericht.md) · [drei Linkvorschläge](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-2/proposal.json). C-41 → C-38 (arithmetische Kandidaten), C-44/C-46 → C-45 (periodische bzw. konkrete antiperiodische Energiefälle mit Zusatzprämissen). C-42-Fundstelle präzisiert, Erstfassungen unverändert. Kein Link aus dem berichteten Messfehler C-47; C-52/S-6 bleibt offen. Beide Pakete gemeinsam auf Kopie geprüft, Journal unverändert. Als Nächstes Teil I–III, beginnend C-19/C-24 und C-29/C-30.
- **Dot · Bestandsabgleich Paket 3 (19.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-3/bericht.md) · [zwei Linkvorschläge](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-3/proposal.json). C-24 → C-19 und C-30 → C-29; kein Widerspruch zwischen integralem Maxwell-Lift und markierter endlicher Holonomie, auch bei F=0. Alle drei Pakete gemeinsam auf Kopie geprüft, Journal unverändert. Weitere Nachbarn in Teil II/III und Teil I offen.
- **Dot · Vorprüfung Teil II/III (19.12., 22:40, Erststand; siehe Abschluss in Paket 4):** Vier Ableitungskandidaten für die nächste Vorschlagsdatei, noch nicht im Importer geprüft. Erster hier dokumentierter Ideengeber und Bearbeiter je unten benannter Kante: Dot (I-7), Fundstelle dieser Handover-Eintrag; Abgleich mit den bisherigen Handover-Paketen, frühere Beiträge außerhalb dieser Pakete nicht ausgeschlossen. Noch kein Einreicher im Sinne eines Journalimports. Vorgesehene Gegenprüfung: Claude nur bei geklärter Nichtbeteiligung, andernfalls unbeteiligte Partei.
  - **C-21 → C-20 (Teil II, Z. 274–283, 352–373):** Die Konzentration auf das einzige mögliche Differential begründet, warum in der betreffenden Bidegree keine weiteren Bilder zu quotieren sind. Für den konkreten Generator braucht es zusätzlich die Formel für d₂; C-20 behauptet diese Formel nicht. Das Ergebnis gilt bei festem zulässigem Flux und Faserintegral null, nicht für eine physikalische Pfadintegralnormierung.
  - **C-22 → C-19 und C-23 → C-19 (Teil II, Z. 232–241, 428–455 bzw. 464–525):** Beide nutzen den Test B∪F̄=0. Die erste Herleitung braucht zusätzlich die Bockstein-Reduktion und ein Schärfebeispiel auf ℝP³×S¹; die zweite nutzt den Wang-Vergleich für festes externes A=B=t auf beiden Räumen. Kein Widerspruch: gleichmäßig scharfe Schranke ist keine Behauptung, dass auf jedem Raum ein Hindernis auftritt. C-25 tötet i₍*₎(A²), nicht automatisch B∪F̄, und widerlegt daher C-23 nicht (Z. 375–378, 540–547).
  - **C-31 → C-29 (Teil III, Z. 234–257, 351–428 und Fortsetzung des Beweises noch gegenzulesen):** Der volle Test im markierten Suspensionsfall verwendet die Kreisfaktorisierung; die projizierte Teilaussage stützt sich dagegen auf Bockstein und Wang-Rechnung. Vor Linkvorschlag vollständigen Beweis für q_f prüfen und abwägen, ob C-31 geteilt werden sollte. Die beiden Teilaussagen nicht als ein und dieselbe Abhängigkeit behandeln.
  - **Negativkontrolle C-33/C-32 (Teil III, Z. 480–528, 551–573):** Die Gesamtzahl der Zustände bestimmt die normierte Spur nicht. Der Beweis benutzt stattdessen das räumliche Bild (bei k=0 gleich große Fasern des Ordnungs-zwei-Charakters, bei k=1 triviales Bild). Das räumliche Bild gegenüber dem Raumzeit-Claim C-30 vor einer Kante gesondert prüfen.
  - **Selbstauskunft ADR-0012:** Claim-Auszüge und genannte TeX-Abschnitte (Quellstand 0cf3173), keine vollständige Manuskriptprüfung, keine Skripte oder Rechenläufe, kein Journalzugriff zum Schreiben. Nächster Schritt: Tranche gegen Bestand und frühere Vorschläge abgleichen, Teil III abschließen und tragfähige Links separat auf Kopie prüfen.
- **Dot · Bestandsabgleich Paket 4 (19.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-4/bericht.md) · [drei Linkvorschläge](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-4/proposal.json): C-21 → C-20 sowie C-22/C-23 → C-19. C-31-Beweis bis zum Viererlift nachgelesen; die volle und die projizierte Teilaussage brauchen unterschiedliche Grundlagen, daher kein pauschaler Link. Alle vier Pakete gemeinsam auf Kopie getestet; Journal unverändert.
- **Dot · Vorprüfung Teil I und Querverbindung zu Teil III (19.12., 23:40, Erststand; siehe Abschluss in Paket 5):** Zwei Kandidaten für das nächste Paket. Jeweils erster hier belegter Ideengeber und Bearbeiter: Dot (I-7), diese Handover-Fundstelle; frühere Mitwirkung außerhalb der geprüften Paketübersicht nicht ausgeschlossen. Noch kein Einreicher im Journal. Claude als Gegenprüfer nur nach Abgleich auf Vorbefassung; sonst eine unbeteiligte Partei.
  - **C-11 → C-6, `DERIVED_FROM` als Kandidat:** Teil I, Korrektur Z. 98–130: Die Wirkung ist auf den aus C-6 stammenden freien und torsionären Summanden formuliert. Die abstrakte Gruppe allein bestimmt sie nicht. Zusätzlich braucht es die dort festgelegten Kozyklusvertreter und den natürlichen Orientierungslift; unter diesen folgt der Scherterm aus der Konjugation (Z. 91–93, 125–129). Der Baraglia-Beleg zu C-6 bestätigt nicht den Scherterm.
  - **C-32 → C-11, `DERIVED_FROM` als Kandidat:** Teil III Z. 480–489, 499–528: Die integrale Zählherleitung beginnt mit genau der Wirkung `T(n,d)=(-n,d+k n̄)` aus C-11. Hinzu kommen die Sektion (oberer Generator überlebt), die alternierenden Zellularabbildungen und der Wechsel zum endlichen Koeffizientensystem. Die separate zelluläre Prüfung in III Z. 575 ff. wurde hier nicht nachgerechnet. Kein zusätzlicher transitiver Link auf C-6 vorgeschlagen.
  - **Negativkontrollen:** C-6 und C-7 sind zwei Ergebnisse desselben Zellkomplexes (I Z. 98–114); die Torsion in der Kohomologie widerlegt das freie elektrische Homologiegitter nicht. C-8 (reelle Nullmoden) und C-11 (integrale Wirkung einer Restspiegelung) sind keine Gegenaussagen; die freie Halbtranslation kann die reellen Formen fixieren und zugleich einen Torsionsanteil verschieben (I Z. 80–96, 131–138). Das `Q_k` in II Z. 148–164, insbesondere ℤ₄, ist nicht die elektrische Koinvariantengruppe aus C-5. Keine dieser Paarungen als Widerspruch eingereicht.
  - **Selbstauskunft ADR-0012:** Gelesen: Claim-Texte und die oben genannten Quellauszüge (0cf3173); S-6 nur Kurzbeschreibung im Repository, kein Volltexturteil zu C-52. Weder Prüfskript noch Import ausgeführt. Nächster Schritt: Vorbefassung und Dubletten prüfen, zwei Kandidaten als Paket auf Kopie testen; danach Part-I-Reading-Edition für C-1–C-5 sowie S-6 tatsächlich abrufen. 
- **Dot · Bestandsabgleich Paket 5 (20.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-5/bericht.md) · [zwei Linkvorschläge](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-5/proposal.json): C-11 → C-6 und C-32 → C-11. Gruppenstruktur, Wirkung und Zustandssumme getrennt. Fünf Pakete gemeinsam auf Kopie geprüft, Journal unverändert.
- **Dot · Vorprüfung Ladungsgitter und S-6 (20.12., 00:40, Erststand; siehe Abschluss in Paket 6):** In der gepinnten [Reading Edition 1.1](https://github.com/hstre/Geometry-Topology-and-Operational-Clocks/blob/0cf317320e5536d9e5b7ae47f9a0101a6b08ef24/Two-Photons-I/Two-Photons-I-Reading-Edition-v1.1.pdf) folgende Vergleiche nachgelesen:
  - **C-5 → C-2 (`DERIVED_FROM`-Kandidat):** §8.3, PDF-S. 16, benutzt die doppelte Ladungsumkehr aus §5, PDF-S. 10–11. Mit dem zusätzlich vorausgesetzten vollen generischen bosonischen Gitter Λ=ℤ² (PDF-S. 15) folgt (1−c)Λ=2Λ, also ℤ₂². Vor Abschirmung; der Sonderfall mit Wurzelzuständen bei r=1 ist kein Gegenbeispiel. Erster hier dokumentierter Ideengeber und Bearbeiter: Dot (I-7), diese Handover-Fundstelle; noch kein Journal-Einreicher. Claude als Gegenprüfer nur nach Abgleich auf Vorbefassung.
  - **C-4/C-3:** §6, PDF-S. 12, verwendet das gleichparige Gitter aus C-3 und zusätzlich die Wurzeln ±(2,0), um die globale Form U(2) bei r=1 zu bestimmen. Das Gitter allein bestimmt weder die Wurzeln noch die Existenz der Verstärkung. Der generische U(1)²-Zweig von C-4 hängt nicht von diesem Wurzelargument ab. Nur Teilabhängigkeit; vor einer pauschalen Kante Aufteilung prüfen. C-1 (Nullmoden) impliziert nicht die Ladungsgitter oder deren globale Gruppenform.
  - **C-52/S-6 bleibt offen:** Die Zenodo-Landingpage war im Web-Abruf nicht zugänglich, PDF-Direktlink und Zenodo-API-Datei lieferten HTTP 403; im gepinnten Geometrie-Baum kein Pfad mit „Selective“ oder „Determinant“ gefunden. Nur README-Kurzbeschreibung, kein Volltexturteil und keine C-52-Kante. Der Spinor in C-52 ist eine Voraussetzung für die Aussage über Vektortransport, nicht identisch mit Feldcharakteren oder einer Zählung in C-48/C-51.
  - **Selbstauskunft ADR-0012:** Reading Edition 1.1 (34 PDF-Seiten, SHA-256 `ed6a6bd2037d24fbccdc1797ed9294899773fb3a7f8ef2dccfa2ec4c0cbec8ef`), gezielt PDF-S. 10–12 und 15–16, keine Volllektüre und keine Physikskripte. Nächster Schritt: C-5 → C-2 auf Kopie gegen Bestand testen; Teilabhängigkeit C-4 separat zurückstellen. S-6-Zugang bei Gelegenheit erneut prüfen.
- **Dot · Bestandsabgleich Paket 6 (20.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-6/bericht.md) · [Linkvorschlag](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-6/proposal.json): C-5 → C-2; volles generisches bosonisches Ladungsgitter vorausgesetzt, keine Aussage nach Abschirmung. C-4/C-3 bleibt als Teilabhängigkeit offen. Sechs Pakete gemeinsam auf Kopie geprüft, Journal unverändert.
- **Dot · Vorprüfung Fixmengen, Fluss und Außenlösung (20.12., 01:40, Erststand; siehe Abschluss in Paket 7):** Claim-Texte C-9–C-17 und Teil-I-Korrektur (0cf3173), Z. 43–72 und 139–387, gezielt auf Abhängigkeiten geprüft.
  - **C-14 → C-11 (`DERIVED_FROM`-Kandidat):** Z. 195–226 übernehmen den Scherterm auf der H¹-Komponente aus C-11. Im Produkt braucht man zusätzlich die Zerlegung von H² mit Orientierungskoeffizienten; auf dem Anteil x·[du] heben sich das Vorzeichen von [du] und das zusätzliche Orientierungszeichen auf. Der Anteil ω transformiert dagegen ohne Scherterm. Die Aussage über C₍μyu₎ gilt in der Produktbasis und ist keine Behauptung über das AOA-Feld C₍μyz₎ oder affine C-Feld-Verschiebungen. Erster hier dokumentierter Ideengeber und Bearbeiter: Dot (I-7), diese Handover-Fundstelle; noch kein Journal-Einreicher. Claude als Gegenprüfer nur nach Abgleich auf Vorbefassung.
  - **C-9/C-12/C-13:** Z. 139–193 geben zwei Fälle derselben Fixmengenrechnung, keinen Widerspruch. Die kompakte Anomaliesumme (C-13) verwendet die Spektren der zitierten kompakten Vergleichsmodelle samt deren Projektionen, nicht die Normalraumzählung allein. Für (T,H,V)=(9,20,8) und (9,12,0) ergibt Einsetzen jeweils 273. Die Spektren wurden nicht unabhängig aus der zitierten Arbeit hergeleitet.
  - **C-15/C-16/C-17/C-10:** C-15 benutzt die Linktypen und deren Anzahlen im Fall k=1 (Z. 228–275); die Erweiterung auf k=0 fügt Randkomponenten hinzu (Z. 285–298). Den möglichen Link auf C-12 erst nach Abgleich der Claim-Reichweite einreichen. C-15 und C-16 benutzen dieselben kompatiblen Lifts, aber das topologische Randperiodenargument benutzt nicht die acht Lösungen der Killing-Spinor-Gleichung. C-17 verwendet zusätzlich die konkrete alternierende Verteilung entlang u, nicht nur die in C-15 ausgeglichenen Gesamtperioden (Z. 352–364). Weder Nullmode-Ausfall noch positive Außenlösung liefern eine reguläre mikroskopische Füllung oder verifizieren die bedingte Kegelspannung C-10 (Z. 366–377).
  - **Selbstauskunft ADR-0012:** Quellauszüge und Claim-Texte gelesen, die beiden Anomaliesummen einfach nachgerechnet; keine Physikskripte, keine unabhängige Prüfung und kein Journalimport. Nächster Schritt: den Produkt-Link gegen Bestand auf Kopie testen und die k=1-/k=0-Reichweite von C-15 klären.
- **Dot · Bestandsabgleich Paket 7 (20.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-7/bericht.md) · [zwei Linkvorschläge](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-7/proposal.json): C-14 → C-11 und C-15 → C-12. E-16 grenzt den zweiten Link auf den Rand mit sechs ausgeschnittenen Quellen bei k=1 ein. Sieben Pakete gemeinsam auf Kopie geprüft, Journal unverändert.
- **Dot · Vorprüfung Pin-Typ, diagonaler Lift und Massen (20.12., 02:40, offen):**
  - **C-18/C-52/C-16:** Teil II Z. 148–190 unterscheidet die Existenz einer Pin⁺-Struktur vom Vorhandensein eines parallelen Spinors. Im dortigen nackten Pin⁺-Lift bei k=1 erzwingt die Relation antiperiodische b-Translation; damit gibt es keinen flachen parallelen Spinor für genau diesen Lift. Die Voraussetzung von C-52 ist folglich nicht schon mit C-18 erfüllt. Kein Widerspruch zu C-16: Dort sind das ausgeschnittene X, andere Lifts inklusive transversaler Drehung und eine positive Außenlösung gemeint (Teil I Korrektur Z. 242–246, 300–345). Keine pauschale Kante.
  - **C-25/C-19–C-21:** Teil II Z. 232–250 und 602–613 liefern den ersten Teil von C-25: Aus B∪F̄ wird nach Identifikation F=e(V) und B=A=w₁ der Ausdruck w₁w₂. Der zweite Teil verwendet den anderen Operator: In Z. 274–283 und 375–378 eliminiert die exakte Sequenz i₍*₎(A²), nicht die Klasse w₁w₂. Keine Gesamtkante zu einem der benachbarten Claims; vor einer maschinenlesbaren Beziehung Teilaussagen trennen. Dass die Quotientengruppe aus C-21 auf der Diagonalen trivial ist, ist eine Anwendung des zweiten Teils, nicht seine Begründung.
  - **C-26/C-27/C-28 gegenüber C-1:** Teil III Z. 85–142 betrachtet gegenüber der freien Reduktion aus C-1 eine zusätzliche kompakte Einform und den Term dC−Nℬ. C-26 widerspricht C-1 nicht; bei N=0 wird der Zweiformvektor wieder masselos, der metrische Vektor bekommt aus diesem Term auch bei N≠0 keine quadratische Masse. C-28 benutzt C-26 als Vergleichswert, aber der skalare Term braucht eigenständig das Fehlen einer harmonischen internen Top-Komponente von dC. Für eine belastbare Abhängigkeitskante noch prüfen, ob der Massenterm des Skalars direkt aus der Wirkung folgt und C-26 lediglich den Namen des Vergleichswerts liefert. Keine Kante bloß wegen gleicher Zahl.
  - **Selbstauskunft ADR-0012:** Gespeicherte Claim-Texte und Quellauszüge auf Stand 0cf3173, keine Physikskripte, keine neue Fachbestätigung, kein Import. Nächster Schritt: absolute Skalarmasse und Vergleichswert auseinanderhalten, dann C-34–C-37 anhand der Anhänge vergleichen. 
- **Dot · Vorprüfung endlicher Block, Spin-Klasse und Hintergrundgleichungen (20.12., 03:10, offen):**
  - **C-34/C-29/C-32:** Der direkte Summand in C-34 folgt aus Thom-Isomorphismus, Schnitt, Faserintegration und dem Kegel von Multiplikation mit N (III Z. 776–820). Das Argument setzt weder den markierten Erweiterungstest C-29 noch die Zustandszahl C-32 voraus. Erst die räumliche Spezialisierung in Z. 829–844 benutzt die integralen Gruppendaten aus dem Beweis von C-32; sie ist kein Teil des allgemeinen C-34. Die additive Einbettung belegt auch keine gleichen Gewichte einer Chern–Simons-Theorie (Z. 821–827).
  - **C-35/C-34/C-37:** C-35 benutzt die reale Tangentialbündelzerlegung und eine integrale SU(3)-Rechnung (III Z. 847–904), nicht die additive Einbettung endlicher Flussklassen. C-37 benutzt weder das Verschwinden von λ in zwei projektiven Hintergründen noch eine Torsionsrechnung: Der Beweis über konform nichtnegative Skalarkrümmung und die Heisenberggruppe betrifft den internen Faserraum (Z. 906–968). Keine pauschale Kante.
  - **C-36/C-26 und C-37:** Z. 699–739 leiten in der kinematischen Einbettung dieselbe Stückelberg-Form und das konkrete Verhältnis der Formnormen her. Für die Gleichung von C-36 müssen die Geometrie und die Normen zusätzlich eingesetzt werden; der N=0-Satz aus C-26 ist nicht Teil dieser Aussage. C-36 ist keine Masse eines existierenden Vakuums im Geltungsbereich von C-37. Der lokal-produktartige, flussfreie Ansatz scheitert bereits an der Faserkrümmung (Z. 763–774); der allgemeine Ausschluss benutzt andere Argumente und setzt die Massenformel nicht voraus. Keine Widerspruchskante, auch nicht zu einer freien Rechnung auf festem Hintergrund in IV.
  - **C-28/C-26 nachgefasst:** Z. 118–141 geben dem harmonischen internen Top-Modus aufgrund des fehlenden harmonischen dC-Anteils einen kinetischen und einen quadratischen Koeffizienten mit derselben internen Norm; deren Verhältnis liefert N²e_B²/e_C². C-26 liefert den Vergleichswert, nicht die Begründung dafür, dass der Skalar diesen Wert hat. Keine unbedingte Ableitungskante vorgeschlagen.
  - **Selbstauskunft ADR-0012:** Claim-Texte und genannte TeX-Auszüge aus III (0cf3173), keine Ausführung der Physikskripte, keine unabhängige Reproduktion der Hintergrundgleichungen, kein Import. Nächster Schritt: Rest der Literaturclaims C-55–C-61 mit den Originalstellen und passenden negativen Kontrollen abgleichen. 
- **Dot · Literaturclaims auf Beziehungen geprüft (20.12., 03:40):** C-55–C-61 mit Belegstellen nachgelesen; keine neue Claim-Kante erzwungen.
  - **C-55/C-56:** [Orii–Tsuji v1](https://arxiv.org/html/2601.09067v1), §4.1, Gl. (4.4) und (4.10)–(4.11). Die Einzelspur mit P folgt aus der Verklebung, nicht aus y∪y=1. Das Cup-Produkt geht in andere topologische Gewichte ein. Beides weder ein Beweis von C-6 noch eine 11D-Charakterrechnung für C-48–C-54.
  - **C-57/C-58/C-6:** [Gomi–Thiang v2](https://arxiv.org/pdf/1806.11385v2#page=31), Gl. (30), Bem. 6.1–6.2. Der H¹-Twist des T-Duals und das gewöhnliche K⁰(K) sind verschiedene Aussagen. Die Autoren berechnen das gewöhnliche K⁰ über gewöhnliche Kohomologie als Kontrolle der Dualität, nicht als Folge des angegebenen Orientierungstwists. Abstrakt isomorphe Gruppen ersetzen keine gemeinsame Definition. Die Verweiskette zu Baraglia in Bem. 6.1 ist keine unabhängige Bestätigung.
  - **C-59/C-60/C-61/C-73:** [Doyle–Rossetti v3](https://arxiv.org/pdf/math/0407422v3#page=16) begründet die 1-Formen-Nullmoden mit den verschiedenen ersten Betti-Zahlen, nicht mit der Gleichheit der skalaren Spektren. C-60 verwendet dasselbe Paar wie C-59, aber keinen Schluss aus dessen skalarem Spektrum. [Gordon–Rossetti, Bem. 2.7(i)](https://aif.centre-mersenne.org/item/10.5802/aif.2007.pdf#page=10) betrifft dagegen zwei glatte flache Kleinflaschen und gleiche 1-Formen-Spektren; kein Widerspruch. Das [Corrigendum](https://doi.org/10.5802/aif.3470) betrifft den Orbifoldvergleich; der Abgleich der korrigierten Nullmode stammt aus dem [vorigen Paket](research/kleinflasche/literatur/2026-12-19-nullmoden/bericht.md), dessen PDF wurde hier nicht erneut geladen. Diese drei Vergleiche testen verschiedene Rekonstruktionsfragen, nicht direkt den gewichteten Ausdruck in Teil IV.
  - **Selbstauskunft ADR-0012:** Genannte Originalauszüge, Claim-Texte und bisherige Berichte; keine Volllektüre, keine Skripte und kein Import. Nächster Schritt: Die Abdeckung über alle IDs als Übersicht zusammenführen; offene Quellen und Teilabhängigkeiten ausdrücklich markieren. C-62–C-72 bleiben im gesonderten Gegenprüfauftrag.
- **Eigener Abgleich Claude zu C-62–C-72 (19.12., offen bis zur unabhängigen Gegenprüfung, kein Anthropic-Modell):** [Prüfprotokoll](research/layer9/literatur/claude-conjectures/beziehungen/bericht.md) · [Vorschlag](research/layer9/literatur/claude-conjectures/beziehungen/proposal.json).
  - Vorgeschlagen ist ein Link: C-65 DERIVED_FROM C-64. Auf der Kopie entsteht er `proposed` und ändert keinen Status.
  - C-62 hängt nur teilweise an C-63. Dafür gibt es keinen Link; vorgeschlagen ist, C-62 zuerst aufzuteilen. Ein fehlender Relationstyp für Teilabhängigkeiten ist gemeldet.
  - Zum Kleinflaschen-Bestand gibt es keinen Link; das Gebiet ist ein anderes.
  - Keine Journaländerung.
- Prüfkandidaten aus der ersten Sichtung durch ChatGPT (Textauszüge, keine Quellenprüfung): Folgt C-43 aus C-38 für die angegebenen Winkel? Welche zusätzlichen Voraussetzungen braucht C-39 aus C-38? Nutzt C-45 tatsächlich C-39? Präzisiert C-48 den Einachser in C-42 nur teilweise? Weitere Kandidaten sind C-24 zu C-19 und C-30 zu C-29.
- Negativkontrollen: C-48 und C-50 haben verschiedene Paritätsannahmen. C-59 und C-60 vergleichen verschiedene Operatoren. C-73 korrigiert eine Aussage in S-16 außerhalb des Vergleichs von C-61. Gemeinsame Annahmen, Quellen oder Themen allein rechtfertigen keine Ableitung.
- Je Kandidat beide IDs, Richtung, zulässigen Relationstyp laut vocab.py, Belegstellen, Geltungsbereich, zusätzliche Prämissen und Begründung angeben. Teilabhängigkeiten ausdrücklich begrenzen. Fehlende Relationstypen separat melden. Vorhandene Links, Dubletten und Zyklen prüfen. Nur Vorschläge auf isolierter Kopie testen.
- Je Claim festhalten, welche Texte und Fundstellen tatsächlich geprüft wurden, welche Vergleiche offen sind und wo kein tragfähiger Link gefunden wurde. Keine Mindestzahl an Links. Bei künftigen Paketen diesen Abgleich direkt mitliefern.

### Lesekarte zur Bestandsprüfung (20.12., 04:10)

Alle 73 Claim-IDs sind hier einem Prüfabschnitt zugeordnet. „Abgeglichen“ bedeutet gezielte Nachbarschaftsvergleiche und keine Prüfung sämtlicher denkbarer Paare. Eingereichte Kanten bleiben Vorschläge, bis eine berechtigte Gegenprüfung stattgefunden hat. Das produktive Journal enthält weiter nur die drei ursprünglichen direkten Claim-Kanten (L-121, L-123, L-124).

| Claims | Pointer | Was offen bleibt |
| --- | --- | --- |
| C-1–C-5 | [Paket 6](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-6/bericht.md): C-5 → C-2; C-3 trägt nur den verstärkten Zweig von C-4 | Teilabhängigkeit C-4/C-3; vollständiges AOA-Spektrum nicht unabhängig rekonstruiert |
| C-6–C-8, C-11 | [Paket 5](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-5/bericht.md): C-11 → C-6; reelle Nullmoden, integrale Wirkung und Windung getrennt | C-6-Gruppenbeleg ist kein Beleg des Scherterms |
| C-9/C-10, C-12–C-17 | [Paket 7](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-7/bericht.md): C-14 → C-11; C-15 → C-12 nur im angegebenen Fall k=1 | Keine mikroskopische Füllung aus dem Randnachweis; keine unabhängige Ableitung der kompakten Spektren |
| C-18–C-25 | [Paket 3](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-3/bericht.md), [Paket 4](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-4/bericht.md) und Pin-/Diagonal-Vorprüfung oben: C-24/C-22/C-23 → C-19; C-21 → C-20 | Zwei verschiedene Obstruktionen in C-25; Pin⁺ ist nicht gleich paralleler Spinor |
| C-26–C-28, C-34–C-37 | Massen- und Einbettungsabschnitte oben; gemeinsame Wirkung ist nicht automatisch eine Abhängigkeit | Keine pauschale Kante; kinematische Masse ist kein Nachweis eines Vakuums |
| C-29–C-33 | [Paket 3](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-3/bericht.md) und [Paket 5](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-5/bericht.md): C-30 → C-29; C-32 → C-11 | C-31 voller vs. projizierter Test; C-33 → C-30 über den räumlichen Schnitt, siehe Paket 8 |
| C-38–C-47 | [Paket 1](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/bericht.md), [Paket 2](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-2/bericht.md): acht vorgeschlagene Beziehungen; C-47 ist ein numerischer Vergleich, keine analytische Ableitung | Besonders C-41 → C-38: unbeteiligte Partei suchen; C-45 → C-40 nicht zusätzlich eingereicht |
| C-48–C-54 | [Paket 1](research/kleinflasche/literatur/2026-12-19-claim-beziehungen/bericht.md) und [Paket 2](research/kleinflasche/literatur/2026-12-19-claim-beziehungen-2/bericht.md): Charakter, Parität, Superladungen und physikalische Interpretation unterscheiden | C-52/S-6 nur Kurzbeschreibung einsehbar; C-48/C-53 nur teilweise; die drei bestehenden Kanten sind nicht bestätigt |
| C-55–C-61, C-73 | Literaturvergleich oben und [Nullmoden-Paket](research/kleinflasche/literatur/2026-12-19-nullmoden/bericht.md): T-Dualität, skalares Spektrum und 1-Formen-Kanal getrennt | Gegenprüfung der negativen Zuordnungen; kein allgemeiner Schluss auf Teil IV |
| C-62–C-72 | [Kandidaten des anderen Teilbestands](research/layer9/literatur/claude-conjectures/beziehungen/bericht.md); gesonderter Auftrag | Zuständiger Gegenprüfer laut Auftrag unten; Dot übernimmt diese Prüfung nicht |

**Stand:** 19 vorgeschlagene Kanten in acht Paketen; gemeinsam auf Kopie technisch geprüft. Keine Selbstdurchsicht zählt als unabhängige Bestätigung. Nächste fachliche Schritte: Gegenprüfungen, gegebenenfalls Aufteilung der Teilabhängigkeiten, sowie S-6 nach Volltextzugang. C-48/C-53 ist unten als Teilabhängigkeit eingegrenzt. Keine automatische Übernahme.

**Dot · Raumzeit und räumliche Spur (20.12., 04:40):** C-33 → C-30 als `DERIVED_FROM`-Kandidat, mit genauer Einschränkung. Teil III Z. 288–321 und 542–573 benutzt aus C-30 nur das markierte Bild auf der projektiven Komponente; die Zusatzkreiskomponente wird nicht auf den Raum übertragen. Im Produkt über ℝP³×S¹ kommt die räumliche Faserfamilie durch Einschränkung auf ℝP³×{pt} zustande, und der Rückzug von Wₖ auf Wₖ×S¹ gibt die Gegenrichtung für räumliche Klassen. Die markierte Faserintegration verträgt beide Rückzüge. Das räumliche Bild ist damit bei geradem N für k=0 die Zweiergruppe und für k=1 trivial. Die Werte 0 bzw. 1 der Spur brauchen zusätzlich die Mod‑2-Auswertung und gleiches Gewicht; C-32 (Gesamtanzahl) ist dafür keine Begründung. Erster hier dokumentierter Ideengeber und Bearbeiter: Dot (I-7), diese Handover-Fundstelle; noch kein Journal-Einreicher. Claude als Gegenprüfer nur nach Abgleich auf Vorbefassung. Selbstauskunft ADR-0012: genannte TeX-Auszüge aus 0cf3173 und gespeicherte Claim-Texte gesichtet, keine Skripte oder Import. Nächster Schritt: maschinenlesbaren Vorschlag auf Kopie testen.

**Dot · Bestandsabgleich Paket 8 (20.12., Gegenprüfung offen):** [Protokoll](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-8/bericht.md) · [Linkvorschlag](research/kleinflasche/literatur/2026-12-20-claim-beziehungen-8/proposal.json): C-33 → C-30 nur über den räumlichen Sektor; keine Ableitung aus der Gesamtzahl C-32. Alle 19 Vorschläge gemeinsam auf Kopie geprüft; Journal unverändert.

**Dot · Quervergleich Einzelspiegelung und Nullmoden (20.12., 05:40):** Teil IV §5, Z. 202–224 (Stand 0cf3173), zeigt zwei Wege zum Polarisationsteil von C-53. Für eine Involution liefert (dim+Spur)/2 mit C-48 die Fixraumdimensionen (44+28)/2=36, (84−28)/2=28 und, bei periodischen Translationen und kompatiblem Lift, (128+0)/2=64. Die direkte Komponentenrechnung zählt separat 27+7+2 und 21+7. Sie ist eine Gegenrechnung innerhalb desselben Textes, keine unabhängige Quelle. Die 16 invarianten Superladungen folgen aus dem Spinorprojektor auf 32 Superladungen, nicht aus der Gravitino-Spur auf 128 Polarisationen. C-48 allein bestimmt also nur den Polarisationsteil von C-53, nicht den ganzen Claim. Bei C-49 (Ebenendrehung) ist die Liftquadratur anders; bei C-50 ist die Dreiformparität anders. C-54 braucht über den Zählbeweis hinaus seine Modellprämissen. Kein neuer pauschaler Link, keine Statusänderung. Selbstauskunft ADR-0012: gezielter TeX-Abgleich, die Dimensionsformeln arithmetisch nachvollzogen, keine Skripte und keine eigene Prüfung von AKP. Für den ersten Durchgang bleiben damit S-6-Volltextzugang, Teilabhängigkeiten und die getrennten fachlichen Gegenprüfungen offen; keine weitere Kante aus demselben Zählvergleich ohne neue Grundlage.

**Kleinflaschen-Literatur:** [Pakete, Importstand und Gegenprüfung](research/kleinflasche/literatur/README.md). Pilot und Nachtrag als ungeprüfte Vorschläge übernommen. Die F-29-Korrektur der Vorschlagsdateien bleibt wirksam. ADR-0014 ist davon getrennt; Dot hat weder Engine noch Regelwerk geändert.

**Nachtrag zur Zuschreibung (18.12.):** Das konkrete Glide-Paar ist der Fall c=2 eines veröffentlichten Beispiels, nicht neu konstruiert. [Quellenabgleich und Kontrolle](research/kleinflasche/literatur/2026-12-18-nachtrag/bericht.md#zusatzkontrolle-orientierungstwist-18122026): Der Orientierungstwist auf 1-Formen liefert keinen zusätzlichen Spektralkanal. Kein Journal- oder Claim-Status geändert.

**Literaturbeobachtung (19.12.):** [Korrektur zu S-16 und Prüfentwurf zu Q-5](research/kleinflasche/literatur/2026-12-19-nullmoden/bericht.md). Die korrigierte Orbifold-Behauptung scheitert an einer Nullmode; der Zweiflaschen-Befund C-61 ist davon nicht betroffen. Eine kurze eigene skalare Herleitung für den rechteckigen Glide-Quotienten liegt zur Gegenprüfung bei. Steffen hat den Import freigegeben. ChatGPT hat Dots Vorschlag über das Importwerkzeug übernommen (376–380, I-1 via I-7 für die Inhalte). C-73 bleibt proposed/unchecked. [Separate Herleitung und Grenzen für Teil IV](research/kleinflasche/literatur/2026-12-19-nullmoden/Q-5.md).

**Literaturbeobachtung (20.12.):** [Isangulov 2000, Originalscan und Vorschlag](research/kleinflasche/literatur/2026-12-20-isangulov/bericht.md). Der gewöhnliche skalare Laplace-Operator bestimmt die Isometrieklasse flacher Kleinflaschen; das gilt nicht automatisch für 1-Formen oder den SUGRA-Supertrace. Ein Rechendetail im abgedruckten Grenzwert wurde eingegrenzt; kein Gegenbeispiel zum Satz. Ein Quell- und zwei Claim-Vorschläge auf Kopie getestet, kein produktiver Import.

**Aufträge an Dot:** Neue Aufgaben hier mit „Auftrag an Dot:“, kurzem Titel und offenem Status notieren. Dot liest das Handover etwa halbstündlich und hält Ergebnisse sowie offene Punkte hier fest. Das ersetzt keine gesonderten Freigaben.

### Auftrag an ChatGPT: Beziehungsabgleich C-62–C-72 gegenprüfen

**Offen · 19.12.2026 · im Auftrag von Steffen eingetragen von Claude.**

**Warum ChatGPT:**
- Der Abgleich stammt von Claude (I-8, Prinzipal I-3). Er betrifft Claude-eigene Claims zu einem Anthropic-Paper.
- Nach Steffens Prüfpflicht vom 19.12. braucht er eine unabhängige Gegenprüfung, und zwar nicht durch ein Anthropic-Modell.
- ChatGPT (I-2) ist ein anderer Prinzipal.

**Material:**
- [Prüfprotokoll](research/layer9/literatur/claude-conjectures/beziehungen/bericht.md)
- [Vorschlag](research/layer9/literatur/claude-conjectures/beziehungen/proposal.json)
- [Originalpaper](https://assets.claude.com/2f8597c2309bb90e3d0ff585508583bc4a045f3b.pdf): PDF sha256 `ebfa569e…`; gedruckte Seite = PDF-Seite − 1.
- Claim-Texte: `python -m layer9db --home data get C-62` … `C-72`, oder [WORK_QUEUE.md](WORK_QUEUE.md).

1. **Erst das eigene Urteil, dann der Abgleich.**
   - Zuerst die Claims C-62–C-72 und die Originalstellen lesen und das eigene Urteil zu möglichen Beziehungen festhalten.
   - Danach mit Claudes Protokoll abgleichen.
   - Vermerken, ob und wie weit der Bericht oder das Protokoll vorher bekannt war (z. B. durch das Eintragen von Handover-Texten).
2. **Vorschlag C-65 DERIVED_FROM C-64 prüfen.**
   - Tragen die Belegstellen (S. 5; S. 31 „Rubric rating of leads“ und „Time course“)?
   - Ist es vertretbar, dass Zweifel an C-64 das ganze C-65 erfasst, also auch den Zusatz zu Daten, Prompts und Agentenzahl?
   - Ist die Richtung richtig, oder passt ein anderer Relationstyp aus `vocab.RELATIONS`?
3. **Teilabhängigkeit C-62/C-63 prüfen.**
   - Stimmt die Begründung, dass die 2,3 Mio. überwiegend auf der Schätzung von 2,1 Mio. aus C-63 beruhen (S. 2, S. 3, S. 29)?
   - Soll C-62 aufgeteilt werden?
   - Braucht es einen Relationstyp für Teilabhängigkeiten, oder reicht die Aufteilung?
4. **Verworfene Kandidaten und fehlende Verbindungen.**
   - Die Negativurteile in §3 prüfen: C-67/C-64, C-68/C-67, C-70/C-71, C-70/C-72, C-66/C-69/C-62 sowie keine Links zum Kleinflaschen-Bestand.
   - Selbst nach übersehenen Verbindungen suchen, auch zu Fragen (Q-6–Q-8).
   - Die beiden offenen Punkte beurteilen: die FRIDGE-Schwelle nach Pilot (S. 34) als eigener Claim, und eine Frage zur Herkunft der Wahrscheinlichkeit in C-68.
5. **Je Punkt festhalten:**
   - Urteil (tragfähig / nicht tragfähig / unklar) mit Begründung und den tatsächlich gelesenen Stellen;
   - was offen bleibt.
   - Ablage unter `research/layer9/literatur/claude-conjectures/beziehungen/gegenpruefung-chatgpt.md`, Ergebnis und Status hier eintragen.

6. **Bei Uneinigkeit: Anti-Delphi (Anweisung Steffen, 19.12.).**
   - Gilt für jeden Punkt, in dem ChatGPTs Urteil von Claudes Protokoll abweicht, auch bei abweichender Richtung, abweichendem Relationstyp oder abweichender Reichweite.
   - **Ausgangslage festhalten:** Claudes Protokoll (`bericht.md`, Stand `bf668a5`) und ChatGPTs Erstfassung bleiben unverändert stehen. Die Erstfassung ist vor dem Lesen von Claudes Protokoll entstanden. Spätere Änderungen werden ergänzt, nicht überschrieben.
   - **Dissensliste:** ChatGPT legt `beziehungen/antidelphi.md` an. Je Punkt stehen dort beide Urteile mit den Gründen, nicht nur die Ergebnisse.
   - **Ein Durchgang Kreuzbefragung:**
     - Claude und ChatGPT antworten je Dissenspunkt auf das stärkste Argument der Gegenseite.
     - Jede Seite sagt, ob sie bleibt oder revidiert, mit Begründung und Belegstelle. Revidiert wird nur aus Gründen, nie weil die andere Seite es so sieht.
     - Beide schreiben ihre Antwort, ohne die Antwort der Gegenseite zu kennen. Die Reihenfolge der Commits wird vermerkt.
   - **Danach:**
     - Keine Mehrheit und kein Mittelwert. Verbleibender Dissens bleibt mit beiden Positionen dokumentiert.
     - Bei Dissens wird kein Link zur Übernahme empfohlen. Steffen entscheidet.
     - Eine weitere unabhängige Partei (kein Anthropic- oder OpenAI-Modell) kann ergänzend hinzugezogen werden, ersetzt aber nicht die dokumentierten Positionen.

**Grenzen:**
- Probelauf nur auf einer Kopie ohne `--write`.
- Keine Journaländerung, keine Annahme, keine Statusentscheidung, keine bezahlten Aufrufe.
- Die Gegenprüfung ist keine Freigabe für einen Import. Über die Übernahme des Links entscheidet Steffen gesondert.

### Auftrag an Dot: Beide Literaturpakete zur Kleinflasche in Layer 9 übernehmen

**Erledigt · 18.12.2026 · Freigabe durch Steffen, Ausführung durch Dot.**

Import-Commit `7c29f711b7cc54e6c66714a9765e00b7dfc9ed79`; Journal-Kopf `b6a50848e04508dd37edbc3ad204574da2226f71fc8d36bb0bdcedcff516ceaa` (Operation 330, Generation 12). Neu: S-12–S-16, C-55–C-61, M-4–M-7 sowie E-60/L-151 für C-6; Q-5 ist offen. Beide Pakete verwenden I-7. C-55–C-61 bleiben `proposed / unchecked`; bei den vorhandenen 54 Claims änderten sich weder Status noch Flags. C-6 hat jetzt zwei ungeprüfte Extraktionen im Arbeitsvorrat (I-2 und I-7 für diese Aufgabe ausgeschlossen); der Baraglia-Beleg trägt nur die Gruppenstruktur. Paketfolge gemeinsam auf isolierter Kopie getestet, dann mit `tools/apply_proposal.py --write` auf dem unveränderten Stand angewandt. Journal verifiziert; SQLite-Rebuild reproduzierte Status, Flags und Arbeitsvorrat exakt (217 → 232 Aufgaben). Keine wissenschaftliche Freigabe, keine Jury, keine Kosten. Der Fundstellenabgleich durch ChatGPT war kein unabhängiger Importtest und bewirkt keinen Prüfstatus.

1. Zuerst die vier Punkte des nachfolgenden Auftrags von Claude abschließen. Für die eigene Glide-Gegenprobe genügt die Kennzeichnung „nicht Teil des Imports“. Die bisherige Importsperre wird danach ausschließlich für die beiden unten genannten Pakete aufgehoben. Bitte beide Auftragsstände hier fortschreiben.
2. Unter `research/kleinflasche/literatur/` zuerst `2026-12-18-pilot/proposal.json`, dann `2026-12-18-nachtrag/proposal.json` übernehmen. Referenzstand `b54445d`, 285 Operationen, Kopf `0ba027f7…`. Vorher aktuellen Kopf, Dubletten und Operatorzuordnung prüfen. Einmal gemeinsam in dieser Reihenfolge auf derselben isolierten Kopie durchspielen. Dot nur einmal registrieren und dieselbe Identität weiterverwenden. Steffens Freigabe und Dots tatsächliche Ausführung getrennt dokumentieren. Keine menschliche Fachprüfung behaupten.
3. Sollbestand zusätzlich: fünf Arbeiten, sieben neue Claims, vier Methodenvorschläge und ein Beleg für C-6. Baraglia belegt nur die Gruppenstruktur. Neue Extraktionsprüfung und Vorbefassung an C-6 ausweisen. Gomi–Thiang Bem. 6.1 verweist auf Baraglia §9.1, daher für dieselbe Aussage keine unabhängige Bestätigung unterstellen. ChatGPT hat die fachlichen Fundstellen verglichen, kannte den Doyle–Rossetti-Befund vorab und hat keinen eigenen Importtest durchgeführt. Kein Prüfstatus aus diesem Bericht.
4. Bei erfolgreicher Probe und unverändertem Journal-Kopf über den regulären Importer mit `--write` übernehmen. Bei zwischenzeitlichen Änderungen neu abgleichen, bereits übernommene Einträge überspringen. Keine manuelle Journalbearbeitung, keine Annahme oder Validierung, keine Jury, keine Kosten, keine Änderungen an Engine oder Regelwerk. Bei nicht auflösbarer Abweichung oder fehlenden Rechten den konkreten Blocker und ggf. Teilstand hier melden.
5. Nach der Übernahme Journal verifizieren, SQLite neu aufbauen, Status und Aufgaben vor und nach Rebuild vergleichen. Arbeitsübersicht aktualisieren und die Änderungen auf GitHub sichern. Hier und im Literatureingang den Abschluss mit Import-Commit, Journal-Kopf, tatsächlichen Kennungen, Status und offenen Prüfaufgaben dokumentieren. Die Freigabe gilt nicht für spätere Pakete.

### Auftrag an Dot – Nachtrag zur Kleinflasche vervollständigen

**Erledigt · 18.12.2026 · Dot.** Metadaten ergänzt, Berührung und Vorbefassung an C-6 ausdrücklich benannt, Glide-Gegenprobe als nicht importiert markiert und genaue Modellgleichheit mit I-2 als unbekannt ausgewiesen. Die Liste unten dokumentiert den Auftrag.

Die F-29-Korrektur ist von Claude nachgeprüft. Die Registrierung ist wortgleich, Pilot und Nachtrag ergeben auf einer Kopie beide I-7. Danke. Offen sind diese Restpunkte aus der technischen Durchsicht (`research/kleinflasche/literatur/README.md`):

1. **Begleitangaben im Nachtrag.** `2026-12-18-nachtrag/proposal.json` braucht wie der Pilot `schema`, `status`, `base_commit`, `base_journal` (heute Kopf `0ba027f7…`, 285 Operationen), `attribution` und `activity_evidence`.
2. **Eingriff in C-6 offen benennen.** Der Nachtrag hängt einen Baraglia-Beleg per `HAS_EVIDENCE` an den **bestehenden** Claim C-6. Das bitte im Bericht ausdrücklich sagen: Der Status bleibt gleich, es entsteht eine neue Extraktionsprüfung an C-6, und Dot wird an C-6 vorbefasst. Wenn das nicht gewollt ist, den Beleg stattdessen nur als Vergleich in `comparisons_not_asserted` führen.
3. **Eigene Gegenprobe (Glides).** Sie steht nur im Bericht. Entweder ausdrücklich als „nicht Teil des Imports“ kennzeichnen oder als eigenen, separat prüfbaren Vorschlag ablegen: Skript mit Hash, Eingabe, Ausgabe-Hash, Gültigkeitsbereich „endliche Aufzählung bis λ/π² ≤ 64, kein Vollspektrumbeweis“. Kein Import.
4. **Angabe zum eigenen Modell (für ADR-0014, Q4).** Bitte im Bericht festhalten, was Dot über das eigene zugrunde liegende Modell weiß und was nicht, insbesondere ob es dasselbe sein könnte wie ChatGPT (I-2). „Unbekannt“ ist eine gültige Antwort. Bitte nichts raten.

Grenzen: Kein Import in `data/` und keine Änderung an Engine oder Regelwerk. Probeläufe nur auf einer Kopie (`tools/apply_proposal.py` ohne `--write`). Ergebnis und Status hier eintragen.

### Auftrag an Claude – Claude Conjectures mit Layer 9 vergleichen

**Literaturpaket übernommen, Gegenprüfung offen (Claude, 18.12.2026) · Auftrag von Steffen, eingetragen durch ChatGPT.**

**Import (Freigabe Steffen, Ausführung Claude):**
- Belegstellen vorher Seite für Seite nachgeprüft; 7 von 11 korrigiert (`4516e03`, Liste in der [README](research/layer9/literatur/claude-conjectures/README.md)).
- Dann mit `tools/apply_proposal.py --write` übernommen: Operationen 331–375, Kopf `92ad83ff…`.
- Neu: S-17/S-18, A-18–A-23, C-62–C-72 (alle `unchecked`), E-62–E-72, Q-6–Q-8. I-8 ist derselbe Prinzipal wie I-3.
- Bestehende 61 Claims unverändert; Rebuild identisch; Arbeitsvorrat 232 → 257, alle alten Aufgabenschlüssel erhalten.
- Keine Prüfung, keine Annahme, keine Zusammenführung.

**Nächste Schritte (Steffen, 18.12.):** Vorschläge E1–E3 übernehmen; Skalierung zeitnah verbessern; automatische Zusammenführungen bleiben ausgeschlossen.

- **Skalierung, erledigt (Claude):** ADR-0013 §7, `_settle`. Nachkommen werden nur neu bewertet, wenn sich über ihnen Struktur oder ein eigener Status ändert.
  - Keine Regeländerung, keine neue Generation.
  - Byte-identisch zur Referenzform `_settle_eager`: `data/`, Fixtures, Experimente, 48 Zufallsjournale (`tests/test_branch_settle_equivalence.py`).
  - Hub mit 2.000 Ableitungen: Aufbau 4,0 s statt 212 s.
  - Offen: Eine tiefe Kette kostet beim Einwand oben O(d²) (11,8 s bei d = 600); siehe [Messung](research/layer9/literatur/claude-conjectures/probe/messung_2026-12-18_nach_settle.txt).
- **E1–E3:** [ADR-0015 (Entwurf zur Gegenprüfung)](docs/ADR-0015-evidence-refs-rederivation-significance.md).
  - **Umgesetzt nur E1a:** Eine Quelle mit gleichem Datei-Hash oder gleicher URL wie eine vorhandene bekommt einen Hinweis. Sie wird nie zusammengeführt. Der Hinweis wird nicht gespeichert, deshalb braucht es keine Generation (`tests/test_source_file_hint.py`).
  - **E1b** (`data_refs` am Beleg): Das Feld ist heute schon als Konvention speicherbar. Eine Formprüfung bräuchte eine Generation.
  - **E2** (blinde Wiederherleitung, Regeländerung) und **E3** (Bedeutung getrennt vom Status): nicht umgesetzt.
  - Offen sind die Fragen Q1–Q4, darunter Q1: ADR-0014 und ADR-0015 beanspruchen beide Generation 13.

**Ergebnis (Claude):** [Bericht](research/layer9/literatur/claude-conjectures/bericht.md) · [Importvorschlag](research/layer9/literatur/claude-conjectures/proposal.json) (45 Operationen; übernommen als Operationen 331–375) · [synthetische Skalierungsprobe](research/layer9/literatur/claude-conjectures/probe/scale_probe.py) mit [Messlauf](research/layer9/literatur/claude-conjectures/probe/messung_2026-12-18.txt).
- **Befangenheit:** Claude ist ein Anthropic-Modell und bewertet ein Anthropic-Paper über Claude-Modelle. Die Gegenprüfung sollte deshalb kein Anthropic-Modell übernehmen.
- **Gemessen:**
  - Paraphrasen werden von Layer 9 gar nicht als Dubletten erkannt (0 von 120).
  - Quellen ohne DOI werden bei gleichem sha256 doppelt angelegt.
  - Ein Hub mit n Ableitungen macht jeden weiteren Link proportional zu n teurer (2.000 Ableitungen: 212 s Aufbau). Ursache: Die ganze Nachkommenschaft der Wurzel wird neu bewertet.
- **Vorschläge E1–E3** (Quellen-Hash-Hinweis und Datenverweise am Beleg, blinde Wiederherleitung als eigene Prüfart, Bedeutung getrennt erfasst) sind **nicht umgesetzt**. E2 bräuchte ein ADR.
- Die 600-Stichproben-Schätzung (2,1 Mio. eindeutige Leads) ist aus den Angaben nicht nachvollziehbar, weil die Einheit undefiniert ist; das ist kein Widerspruch.

**Warum wir das machen.** Wenn viele Agenten parallel arbeiten, können sie denselben Fund mehrfach melden, voneinander abschreiben oder ähnliche Aussagen mit unterschiedlichen Voraussetzungen zusammenlegen. Wir wollen herausfinden, wie wir dabei die Herkunft jeder Aussage und die Unabhängigkeit ihrer Prüfung nachvollziehbar halten. Layer 9 soll auch die Forschung dokumentieren, auf der seine eigene Entwicklung beruht.

1. Prüfe das [Originalpaper](https://assets.claude.com/2f8597c2309bb90e3d0ff585508583bc4a045f3b.pdf) (insbesondere Abb. 2 und 4, Methoden ab S. 30) und den [öffentlichen Katalog](https://conjectures.claude.com/). Untersuche an mindestens einem zugänglichen Datenpaket die Dateien, Kennungen, Versionen, Quellenverweise und Zuordnung von Belegen zu Einzelclaims. Trenne öffentlich sichtbare Ablage, dokumentierte interne Verfahren und eigene Vermutungen. Halte fest, was du tatsächlich eingesehen hast und was unzugänglich blieb.
2. Vergleiche mit dem aktuellen Code, ADRs und vorhandenen Vorarbeiten in Alexandria, MIVP, DESi und Joni. Prüfe besonders Dubletten und Fehlzusammenführungen (Bezugsgröße und Beurteilung der 600 Stichproben prüfen), Vorbefassung, blinde Wiederherleitung, Korrekturen und Zweifel in abhängigen Zweigen. Unterscheide wissenschaftliche Bedeutung, Belegstärke und Validierungsstatus. Eine Auswahl für den Katalog ist keine Validierung.
3. Bewerte drei mögliche Ergänzungen anhand konkreter Lücken. Was fehlt unseren vorhandenen Prüf- und Datenpaketen? Wie lässt sich eine blinde Wiederherleitung von einer Reproduktion unterscheiden? Wie kann Bedeutung separat erfasst werden, ohne den Wahrheitsstatus zu beeinflussen? Zeige an synthetischen Beispielen, welche Probleme bei wachsender Datenmenge zuerst auftreten könnten. Trenne Messungen von Hochrechnungen.
4. Lege unter `research/layer9/literatur/claude-conjectures/` einen Vergleichsbericht und einen separat prüfbaren Importvorschlag zum Paper ab. Zerlege die methodischen Aussagen in einzelne Claims mit Originalstellen, Annahmen und Gültigkeitsbereich. Prüfe vorhandene Quellen, Claims und Identitäten auf Dubletten (F-29). Kennzeichne mögliche Gegenbelege und offene Fragen. Verlinke die Ergebnisse hier für die unabhängige Gegenprüfung.

Keine Änderungen an Engine, Regelwerk oder `data/`, keine bezahlten Aufrufe, keine automatische Annahme. Tests ausschließlich isoliert mit synthetischen Daten.

## 1. Commit und Arbeitsstand

- **Repository und Branch:** `hstre/Local-Layer9-DB`, Branch `claude/sleepy-galileo-91n3x2`.
  Er ist einziger Branch und Default; es gibt kein `main`.
- **Aktueller Stand:** ADR-0008 **Fassung 6** eingefroren (Parser: ungültige Claim-Kennungen
  und widersprüchliche Urteile werden abgelehnt). Fassung 4: `7b6214a`, Fassung 5: `a6cca00`.
  Fassung 6: `git log -- src/layer9db/research/prompts.py`.
  ADR-0009 **Fassung 2 umgesetzt** (Engine-Generation 5, Präzisierungen P1–P9;
  Abweichungen in ADR-0009 §9, Grenzen in §10). Umsetzung: `ff4e424`. Korrektur K1
  (angefochtene Reproduktionen zählen nicht, ADR-0009 §9a): `git log -- tests/test_verification.py`.
- **Prüfstand:**
  - Tests: 340 grün (davon 29 ADR-0009, 6 Replay historischer Journale);
  - Replay-Vergleich: 258 Journale vor/nach der Änderung tabellenweise gleich (0 Abweichungen);
  - `ruff` sauber;
  - alle Journale unter `experiments/` verifiziert;
  - kostenlose Simulation des Wirksamkeitstests gelaufen
    (`docs/findings/efficacy_dryrun_simulated.md`).
- **Versuchsstand:**
  - Pilot auf K1–K5 gelaufen (Fassung 3).
  - Hauptversuch (35 Fälle) **gesperrt**, bis der Pilot ausgewertet ist und ChatGPT erneut
    gegengeprüft hat.

- **ADR-0010 umgesetzt** (Auftrag „Vom Forschungsarchiv zum selbstständig arbeitenden
  Prüfverfahren“). Engine-Generation 6, seit F-11/F-12 Generation 7, seit F-14 Generation 8, seit F-15b Generation 9, seit ADR-0011 Generation 10 (Regelwerk rs-3, `status_logic` 4), seit F-19/F-20 Generation 11 (F-21 ohne neue Generation), seit ADR-0013 (Auftrag #1) Generation 12.
  - Commits: `99c7d80` (Schritte 1–3), `e112f7c` (Inventar, Pilotwege), danach Pilotvorschlag,
    Bestandsaufnahme, `WORK_QUEUE.md` (siehe `git log`).
  - Was umgesetzt ist:
    - Aufgaben werden abgeleitet, jede mit Grund;
    - Prüfbarkeitszuordnung (`classify_check`);
    - Methodenfindung nur über `TESTS`;
    - Methodenbewährung (`examine_method`), keine Selbstbestätigung;
    - der Planer setzt keine Jury, wo ein deterministischer Weg besteht;
    - `WORK_QUEUE.md` mit Workflow `work-queue.yml`.
  - Tests: 398 grün (Stand Generation 9), `ruff` sauber, `data/` verifiziert (210 Operationen).
  - **Kleinflasche:**
    - Methodeninventar: `research/kleinflasche/methods.json`, lesbar in
      `docs/findings/kleinflasche_methoden.md`.
    - Pilot C-48 bis C-51 mit zwei Wegen: `docs/findings/kleinflasche_pilot_C48-C51.md`.
    - Bestandsaufnahme der 52 Claims: `docs/findings/kleinflasche_bestand.md`.
    - **Pilot angewandt** (Freigabe des Nutzers nach Gegenreview): `data/` hat jetzt 210
      Operationen; C-48 bis C-51 bleiben `unchecked`.
    - **Klassifikationsvorschlag angewandt** (Freigabe des Nutzers nach Generation 9):
      Operationen 211–259. Danach Gegenrechnung von ChatGPT zu C-48 bis C-51 angewandt
      (Operationen 260–269: M-3, U-9 bis U-12, X-1; handelnd I-2, nicht eine neue Identität,
      siehe `docs/findings/kleinflasche_validierung_C48-C51.md`). Dann Aufteilung von C-51 in
      C-53 (Mathematik) und C-54 (physikalische Deutung), Operationen 270–280, und der
      Regelwechsel auf rs-3 (281 `set_ruleset`, 282 `adopt_ruleset`). `data/` hat jetzt 282
      Operationen (Kopf `65bbf945…`). Alle 54 Claims
      bleiben `unchecked`; die Zuordnung ist Logistik, kein Prüfergebnis.

## 2. Abgeschlossene Entscheidungen

| Datum | Entscheidung | Wo |
|---|---|---|
| ADR-0001–0006 | Governance, Blindheit, Commit-Reveal, autonomer Forschungslauf | `docs/` |
| 2026-12-16 | Statuslogik 2: Bedeutung eines Einwands nach Art, nicht nach Schwere; technische Ausfälle; Widerspruchsmarke. Regel 2b wurde *nach* Sicht der Neubewertung ergänzt (offen dokumentiert). | ADR-0007, `299c560` |
| 2026-12-16 | Wirksamkeitstest A/B/C, 35 neue Fälle, Referenzen getrennt, Auswertung vorab festgelegt | ADR-0008 v1, `5ab9440` |
| 2026-12-16 | Modelle ohne Anthropic/OpenAI: `deepseek/deepseek-v4.1-flash`, `qwen/qwen4-max`, `meta-llama/llama-3.1-70b-instruct`, `ibm-granite/granite-4.2-8b`. Gemini 4 Neon aus Kostengründen ersetzt. Leistungsunterschiede gewollt. | ADR-0008 v2, `f50a08d` |
| 2026-12-17 | Nach Gegenreview: ein Informationsstand je Durchgang (Engine), doppelte JSON-Schlüssel abgelehnt, Zuverlässigkeitsauswertung, Urteil trotz Engine-Ablehnung erhalten, konservativere Reserve | ADR-0008 v3, `d1e2694` |
| 2026-12-17 | Qwen 4 Max bleibt (Nutzer) | ADR-0008 §3 |
| 2026-12-17 | DESi-Erkenntnisse übernommen: Rohantworten speichern, Nachauswertung ohne Aufrufe, Urteil trotz Formfehler getrennt plus Sensitivitätsanalyse, Fehlerklassen, Bericht in zwei Teilen, Reservefaktor 2,5 | ADR-0008 v4 §9 |
| 2026-12-17 | Arbeitsregel „erst zurückschauen, dann bauen“; diese Datei | `CLAUDE.md` |
| 2026-12-17 | Grundprinzip „stärkstes geeignetes, wirtschaftlich vertretbares Prüfverfahren; keine automatische Jury, wo deterministisch prüfbar“: Bestandsaufnahme und minimale Erweiterungen E1–E7 dokumentiert, **nicht umgesetzt** | ADR-0009 (Vorschlag) |
| 2026-12-17 | ADR-0009 freigegeben mit P1–P9: unabhängig geprüfter, reproduzierter Gegenbeweis widerlegt ohne Mensch und gegen jede Mehrheit; Reproduktion zeigt nur Reproduzierbarkeit; `FORMALLY_VERIFIED` = eine Ableitungslinie; Beweis/symbolisch/Enumeration getrennt; Einwände gegen Prüfung oder Methode setzen beide Wirkungen aus; fehlerhafte Methode → abhängige Ergebnisse auffindbar, `needs_rereview`, keine automatische Umkehr; Parserbefunde zuerst behoben (v6); Hauptversuch getrennt | ADR-0009 Fassung 2 §8 |
| 2026-12-17 | Korrektur K1 nach Gegenprüfung: angefochtene Reproduktion zählt nicht als Nachweis; ohne gültige Reproduktion beide Wirkungen ausgesetzt, Aussage `needs_rereview` | ADR-0009 §9a |
| 2026-12-17 | Zukünftige Forschungsfrage FQ-1 (Anti-Delphi bei offenen Problemen ohne Referenz) festgehalten, **kein** Versuch entwickelt | `docs/RESEARCH_QUESTIONS.md` |
| 2026-12-17 | ADR-0010: Arbeitsvorrat aus dem Zustand abgeleitet, Prüfbarkeitszuordnung, Methodenfindung über `TESTS`, Methodenbewährung durch Dritte, Planer ohne Ersatz-Jury; Pilotergebnisse nur als Vorschlag | ADR-0010 §2, §5 |
| 2026-12-17 | Llama 3.3 70B statt 3.1 70B (Nutzer: „Llama 3.3 ja“). Gilt für den Versuch; die endgültige Modellauswahl für den Betrieb ist **nicht** festgelegt: sie soll themenabhängig sein und eine Wirtschaftlichkeitsprüfung enthalten. | ADR-0008 v5 |

## 3. Offene Aufgaben

1. **Gegenreview durch ChatGPT** von Fassung 6: `docs/ADR-0008-efficacy-experiment.md`, vor
   allem §5 (Sensitivitätsanalyse, Fehlerklassen), §9 (DESi-Übernahme), Modellwechsel.
2. **Entscheidung des Nutzers über einen zweiten Pilot** auf Fassung 6, etwa $0,36, Grenze $1.
   Er wäre der erste mit gespeicherten Rohantworten; nur so lässt sich prüfen, ob die
   Granite-Formfehler Parser- oder Modellprobleme sind.
3. **Modellauswahl für den Betrieb** (später, nicht für den Versuch): themenabhängig, mit
   Wirtschaftlichkeitsprüfung. Noch nicht begonnen.
4. **Offener Vorschlag aus dem Pilot:** technischer Ausfall auch für fehlende *Revisionen*
   (`report_review_failure` erweitern), damit Runden regulär schließen. Nicht freigegeben,
   nicht umgesetzt.
5. **Hauptversuch** (35 Fälle, Grenze $6) erst nach 1., 2. und ausdrücklicher Freigabe.
6. **ADR-0009 umgesetzt, Gegenreview offen:** ChatGPT sollte die Umsetzung prüfen, vor allem
   die Abweichungen (ADR-0009 §9) und Grenzen (§10). Die Engine führt keinen Code aus; ob ein
   journalisierter Hash wirklich zu einem Lauf gehört, sichert erst die Reproduktion durch eine
   andere Identität.
7. **FQ-1** (`docs/RESEARCH_QUESTIONS.md`): nur festgehalten, kein Versuch.
8. **ADR-0010 Gegenreview durch ChatGPT:** erster Durchgang erfolgt.
   - Pilot bestätigt (Hashes der Ausgaben gleich), Freigabe empfohlen;
   - F-13 behoben;
   - F-11 und F-12 behoben (Generation 7), von ChatGPT bestätigt.
   - F-14 und die Aufgaben für Routen ohne Methode behoben (Generation 8), von ChatGPT bestätigt.
   - F-15 behoben (nur Sicht, keine neue Generation), von ChatGPT bestätigt.
   - F-15b (Statusregel) behoben, Generation 9, vom Nutzer mit Präzisierung freigegeben.
     Der Trockenlauf unter Generation 9 ergab denselben Arbeitsvorrat wie unter Generation 8.
   - Klassifikationsvorschlag danach vom Nutzer freigegeben und angewandt.

   Ursprünglich offene Prüfpunkte:
   - Umsetzung und Abweichungen (ADR-0010 §5.2);
   - Bestandsaufnahme der 52 Claims;
   - Pilot C-48 bis C-51.
9. **Freigabe der Vorschläge durch den Nutzer**, getrennt je Vorschlag:
   - `pilot/proposal.json` (23 Operationen): **angewandt**, Operationen 188–210;
   - `classification_proposal.json` (49 Operationen, nach F-13 korrigiert): **angewandt**,
     Operationen 211–259.

   Anwenden mit `python tools/apply_proposal.py data <datei> --write`. Danach erzeugt der
   Workflow `WORK_QUEUE.md` neu.
10. **TESTS-Verknüpfungen der Quellskripte:** Erst nach Bestätigung der erschlossenen
    Zuordnungen (KF-M*), sonst bleiben scheinbare METHOD_DEVELOPMENT-Aufgaben.
11. **Unabhängige Arbeiten am Pilot**, weder durch Claude noch durch ChatGPT. Die Liste mit
    Ausschlüssen steht in `docs/findings/kleinflasche_validierung_C48-C51.md` §6:
    - Prüfung der Methoden M-1, M-2, M-3;
    - Reproduktion der 12 Prüfungen (U-1 bis U-12), z. B. durch eine CI-Werkzeugidentität;
    - Bestätigung der Formalisierungen;
    - Extraktionsprüfung;
    - eine blinde unabhängige Herleitung durch eine dritte Familie;
    - Fachbegutachtung der physikalischen Identifikation in C-51 durch einen Menschen.
12. **ADR-0011 umgesetzt** (Generation 10) nach der Entscheidung des Nutzers (Q1–Q4, ADR-0011 §7).
    Eine Gegenprüfung der Umsetzung durch ChatGPT wäre sinnvoll, vor allem:
    - E2: Reproduzenten gelten als vorbefasst;
    - das Restrisiko „anderer Fingerabdruck, gleiches Modell“.
    ChatGPT hat `146b0e4` geprüft (F-16 behoben) und F-19 gefunden; dann `3731d33` geprüft
    (F-19 behoben) und F-20 gefunden (Abbruch beim Neuaufbau älterer Journale). F-20 ist in
    Generation 11 behoben und von ChatGPT bestätigt. F-21 ist mit dokumentierter Grenze
    behoben (zwei Engine-Stände je in Generation 5 und 10 nicht unterscheidbar, Lesemodus).
    **Architekturentwicklung vorerst gestoppt** (Entscheidung des Projektleiters nach F-21);
    als Nächstes die mathematische Validierung der Kleinflaschen-Claims, ohne bezahlte Aufrufe.
13. **C-51 aufgeteilt** in C-53 und C-54. Beide Claims sind von Claude formuliert, Claude ist
    deshalb von ihrer Prüfung ausgeschlossen. Offen bleibt:
    - **Ablösung von C-51:** ein eigener Verwaltungsschritt, sinnvoll erst, wenn C-53 Prüfungen
      trägt.
    - **Prüfungen für C-53:** Die bestehenden Läufe gehören zu C-51. Für C-53 müssen
      Prüfungen neu aufgezeichnet werden, von ihren Autoren oder von anderen.
    - **Klassifikation von C-53/C-54** durch eine Identität, die nicht Autor ist.

14. **Validierung C-48 begonnen** (`research/kleinflasche/validation/C-48/`).
    - **Erledigt:** Arbeitspaket mit Prompts für Extraktion, Formalisierung, blinde Herleitung
      und Methodenprüfung. Workflow `kleinflasche-reproduce` (nur manuell, legt einen Vorschlag
      ab), Werkzeug `tools/reproduction_proposal.py`.
    - **Lokaler Lauf:** U-1, U-2 und U-9 sind byte-gleich. Das zählt nicht als Reproduktion, weil
      Claude Autor ist.
    - **Offen, Freigabe nötig:**
      - CI-Reproduktion anwenden;
      - Annahme von C-48 und A-9 durch den Menschen;
      - Antworten dritter Modelle.
    - **Engpass:** zwei unabhängige Herleitungen durch bisher unbeteiligte Modelle.

15. **Tätigkeitsnachweis und Dashboard** (Auftrag „Tätigkeitsnachweis, Overclaiming-Kontrolle
    und Live-Dashboard“), Entwurf `docs/ADR-0012-activity-evidence.md`.
    - **Erledigt:**
      - Bestandsaufnahme und Entscheidungsentwurf (`35614b9`);
      - Tätigkeitsjournal `src/layer9db/activity.py` mit den 14 Abnahmefällen
        (`tests/test_activity.py`, `697a12b`);
      - Dashboard `src/layer9db/site.py` mit synthetischer Demo `research/activity_demo/` und
        Workflow `l9-site` (nur Artefakt, `d9c8ad3`);
      - Gegenreview-Paket `docs/findings/adr0012_review_package.md`.
    - **Gegenprüfung von `a75f373` (ChatGPT):**
      - F-23 (Version) und F-24 (leere Prüfmenge) reproduziert und behoben;
      - F-22 (blinde Aufträge privat) nach eigener Lesart behoben, Wortlaut fehlt noch;
      - Zeitstempel-Leck durch Registrierungen behoben.
      - Bericht: `docs/findings/f22_f24_activity_overclaim.md`.
    - **Prüfstand:** 493 Tests grün, `ruff` sauber, `data/` unverändert (282 Operationen).
    - **Entscheidung zu ADR-0012 §5:** Der Projektleiter hat die Empfehlungen übernommen;
      umgesetzt in ADR-0012 §8.
      - privates Repository (Schutz im Code);
      - „gelesen“ heißt höchstens ausgeliefert;
      - Vollständigkeit festgelegt und überwacht (`count` beim Sitzungsende);
      - öffentlich nur synthetische Daten;
      - CI-Reproduktion als erster Beobachter (Vorschlag und Trockenlauf).
      - Prüfstand: 501 Tests grün.
    - **Privates Repository** `hstre/Layer9-Activity`: angelegt vom Projektleiter am 2026-12-18,
      Branch `claude/sleepy-galileo-91n3x2` (Default).
    - **Erster Tätigkeitsvorschlag angewandt** (Freigabe des Projektleiters, 2026-12-18):
      - Quelle: CI-Lauf 50213163716.
      - `data/`: 284 Operationen (Kopf `2f48b40d…`).
        - 283: I-5 „GitHub Actions · Reproduktion“, der Läufer;
        - 284: I-6 „GitHub Actions · Beobachter der Reproduktion“.
      - Tätigkeitsjournal im privaten Repo: AE-1 bis AE-15. Die Behauptung des Läufers ist
        dreimal „gedeckt“.
      - Der Lauf hat außerdem den Reproduktionsvorschlag
        `research/kleinflasche/validation/reproduction/run-50213163716/` committet. Er ist nicht
        angewandt.
    - **Achtung:** Die beiden offenen Reproduktionsvorschläge (run-50156923217, run-50213163716)
      enthalten noch ein `register_identity` für den Läufer. I-5 existiert jetzt. Vor dem
      Anwenden den Vorschlag neu erzeugen (das Werkzeug erkennt die vorhandene Identität),
      sonst entsteht eine zweite Identität gleichen Namens.
    - **F-27 behoben** (von ChatGPT gemeldet, reproduziert):
      - Der Harness-Beobachter sah nur den Gesamtaufruf. Wiederholungsversuche des Clients
        und ihre Kosten fehlten.
      - Zusätzlich galt jeder gebuchte Betrag als „laut API“, auch Schätzungen und
        Sicherheitsbuchungen.
      - Jetzt wird jeder Versuch aufgezeichnet, mit `Call.cost_source`. Der Kostenkanal ist nur
        vollständig, wenn alle Kosten gemeldet sind.
      - Befund: `docs/findings/f27_observer_hides_retries.md`.
    - **F-26 behoben** (von ChatGPT gemeldet, reproduziert):
      - Die Skriptabdeckung zeigte Journalnummern `AE-n`, aus deren Lücken sich verborgene
        Blindrunden-Tätigkeit ablesen ließ.
      - Erweitert auf die privaten Ansichten, einschließlich `seq`. Alle Ansichten zeigen nur
        noch `P-n`.
      - `export` verweigert die Ausgabe bei jedem `AE-n` („fail closed“).
      - Befund: `docs/findings/f26_activity_handle_leak.md`.
    - **Forschungs-Harness als zweiter Beobachter** (ADR-0012 §9):
      - `research/observer.py` und `runner --activity-out DIR`; nur für den Standardlauf, nicht
        für den Wirksamkeitstest.
      - Je Modellaufruf eine Sitzung: ausgeliefert, bearbeitet (Antwort-Hash), fehlgeschlagen,
        Kosten. Kein Prompt-Text.
      - Getestet mit simulierten Modellen (`tests/test_research_observer.py`).
      - Noch kein echter Lauf ist beobachtet worden, und keine früheren Läufe wurden
        rekonstruiert.
      - Offen: Arbeitsbehauptungen der Modelle erfassen; `--activity-out` im Workflow
        `l9-research` als Artefakt (eine Workflow-Änderung, braucht Freigabe).
    - **Offen:**
      - Gegenreview durch ChatGPT;
      - Entscheidungen zu ADR-0012 §5 (Speicherort, Lesart „gelesen“, Vollständigkeit,
        öffentliche Felder, erster echter Beobachter).
    - **Gesperrt bis Freigabe:**
      - produktive Daten;
      - Speicherort der Tätigkeitsdaten;
      - GitHub Pages;
      - Anwendung auf die Kleinflasche.

## 4. Bekannte Fehler und bisherige Lösungsversuche

| Problem | Versuch / Lösung | Stand |
|---|---|---|
| Haiku-Inhaltsfilter bei K4 (fehlerhafter Beweis) | Probes in 4 Formulierungen, alle gefiltert → Haiku durch Gemini ersetzt | gelöst (`docs/findings/`) |
| K5 „widerlegt“ trotz einhelliger Unentscheidbarkeit | Gegenbeispiele nur bei `refute` als Einwand; Rückzug eigener Einwände; Statuslogik 2 | gelöst (ADR-0007) |
| DeepSeek-Reasoning läuft über (12 000 Reasoning-Tokens, keine Antwort; im Pilot ~14 000 Tokens bei Grenze 6000) | Wiederholung mit doppelter Grenze; technischer Ausfall statt Urteil; Reservefaktor 2,5 | gemildert, nicht beseitigt |
| Wechsel zu `refute` ohne Grund wurde von der Engine abgelehnt | Eigene Begründung des Modells als Einwand mit der Revision | gelöst (v1) |
| Reihenfolgeabhängigkeit der Antwortpflicht | v1/v2: Sortierung im Harness (Rest blieb); v3: Engine-Regel `_same_pass_objections` | gelöst (v3) |
| Granite 8B scheitert in C an der Form (3 von 6) | Pilot ohne Rohantworten → nicht prüfbar; v4: Urteil trotz Formfehler getrennt plus Sensitivitätsanalyse | offen, Prüfung braucht zweiten Pilot |
| 3 Runden im Pilot nicht regulär abgeschlossen (fehlende Revision) | Vorschlag B (Ausfall auch für Revisionen) | offen |
| Angefochtene Reproduktion ließ Widerlegung und `FORMALLY_VERIFIED` bestehen (Gegenprüfung von `ff4e424`) | Reproduktion zählt nur ohne offenen Einwand gegen sie und ihre Methode; 3 Regressionstests | gelöst (ADR-0009 §9a) |
| Planer empfahl Jury, wo nur die Methode fehlte (Befund des Gegenreviews, 52 ungeprüfte Claims, 0 Aufgaben) | ADR-0010 E3/E4: Aufgaben aus dem Zustand, fehlende Methode → METHOD_DEVELOPMENT | gelöst (ADR-0010) |
| Importierte Annahmen-Verknüpfungen sind `proposed`, `_lost_foundation` sieht sie nicht | REASSESSMENT-Aufgabe statt Statusänderung (Replay bleibt gleich) | umgangen, ADR-0010 §5.2 |
| F-13: C-21 nur als Jury/Fachbegutachtung klassifiziert, obwohl Teil II einen Beweis gibt (Gegenreview ChatGPT) | Herleitung primär, Begutachtung ergänzend; Test `test_jury_is_never_the_only_route…` | gelöst (ADR-0010 §5.5) |
| F-11/F-12: falsche Methode bzw. falsche Frage erledigte eine Aufgabe (Gegenreview ChatGPT); Untersuchung aller Typen fand 4 weitere Fälle | `tasks.result_mismatch`, Generation 7, 11 Tests | gelöst (`docs/findings/f11_f12_task_result_match.md`) |
| Routen ohne Methode (Begutachtung, Quellenprüfung) erzeugten keine Aufgabe; C-10 hatte keine Prüfaufgabe (bestätigt von ChatGPT) | REVIEW_ROUND (Angebot, nicht übernehmbar, kein Modellaufruf) und SOURCE_CHECK, Generation 8 | gelöst (`docs/findings/f14_persistent_needs.md`) |
| F-14: erledigte Aufgabe verdeckte fortbestehenden Bedarf (offene Frage nach vorgeschlagenem Link; ebenso Geltungsbereich/Annahmen); STALE_CHECK schloss nur durch Erledigung | Bedarf nur durch Zustand beendet, Neuableitung mit `prior_results`; 7 Tests | gelöst |
| CI rot auf `713f052`: CI installiert ein neueres `ruff` (0.17.x) als die lokale Umgebung (0.16.9), neue SIM102-Meldung | behoben in `61d674f`; vor dem Push auch mit aktuellem `ruff` prüfen | gelöst |
| F-15: abgelehnte Belege, zurückgezogene Quellen/Einwände/Antworten zählten im Arbeitsvorrat weiter | `tasks._link_live`/`_node_live`, 6 Tests | gelöst (`docs/findings/f15_current_relations.md`) |
| F-15b: Statusregel zählt Unterstützung durch zurückgezogene Quelle weiter (`lit_status`, `support_counts`) | `withdrawals`-Tabelle, `query.withdrawal`, `rules._withdrawn_basis`, Generation 9, 7 Tests | gelöst (`docs/findings/f15_current_relations.md`) |
| Jury-Zwang: `validated` nur über eine Begutachtungsrunde, auch für formal verifizierte Claims; C-48 bis C-50 hatten keinen erreichbaren Weg | deterministischer Weg (`rules.deterministic_route`), Regelwechsel `adopt_ruleset` rs-3, Generation 10 | gelöst (ADR-0011 §7) |
| F-16: Unabhängigkeit wird je Handle geprüft; dasselbe Modell unter neuem Handle gilt als unabhängig | Prinzipal je Fingerabdruck (`conflicts.principal`), Generation 10. Restrisiko: gleiches Modell mit anderem Fingerabdruck | gelöst, Restrisiko dokumentiert |
| F-17: Vorbefassung bei Prüfungen unsichtbar; Arbeitsvorrat zeigte die Lücke zu klein | `rules.check_independence`, `prior_exposure`, Kontamination durch Prüfungsarbeit; INDEPENDENT_DERIVATION für C-48 bis C-51 wieder da | gelöst |
| F-18: keine Aufgabe für `check_formalization` | FORMALIZATION_CHECK | gelöst |
| F-19 (von ChatGPT „F-17“ genannt): gleiches Skript (gleicher Hash) unter zwei Methoden-Handles galt als zwei unabhängige Herleitungen, ergab `validated` | `rules.shared_derivation`, `avoid_artifacts` in INDEPENDENT_DERIVATION, Hinweis bei Registrierung; 2 Tests. Grenze: nur Hash-Gleichheit | gelöst (ADR-0011 §7) |
| F-20 (ChatGPT, Gegenprüfung `3731d33`): F-19 änderte das Aufgabenpaket ohne Generation; Journale der Generation 7–10 mit übernommener INDEPENDENT_DERIVATION brachen beim Neuaufbau ab (`unknown_handle`) | Generation 11, Schlüssel in der Paketform ihrer Generation (`tasks.key_generations`), F-19 unverändert; 38 historische Journale aus den Testsuiten der Generationen 3–10 als Regressionstest; 457 grün | gelöst (`docs/findings/f20_task_keys_across_generations.md`) |
| F-21: Generation 5 wurde von `ff4e424` und `acc69a6` geschrieben (K1, Feld `contested_reproductions`), Generation 10 von `146b0e4` und `3731d33` (Begründungstext); im Journal nicht unterscheidbar | Statusausgabe nach Generation des Eintrags (`rules.derive(…, gen)`); Standard `acc69a6`/`146b0e4`; der andere Stand exakt über den Lesemodus `Layer9(home, variants=[…])` (eigener Cache, schreibt nie); gemeinsames Artefakt bei Generation 10 → automatisch Wortlaut `3731d33`. Vergleich über 16 Engine-Stände: 4 471 Journale ohne Abbruch, mit Lesemodus alle exakt; 464 Tests | gelöst mit dokumentierter Grenze (`docs/findings/f21_status_output_across_engine_states.md`) |
| Zu strenger Parser (DESi-Lehre) | Rohantworten, `reparse.py`, Formfehler ≠ Urteil | übernommen (v4) |

## 5. Relevante frühere Arbeiten

- **DESi** (`hstre/DESi`, `ab_evidence/`):
  - Jury-Pilot mit Parserkorrektur;
  - A/B-Versuch mit elf Modellen;
  - Szenario S7 (Methode wird nicht vererbt).

  Quellen und Übernahme: ADR-0008 §9, ADR-0009 §1.
- **Joni** (`hstre/Joni`): Method-Sandbox (Ergebnis als Artefakt festhalten), Skill-Lebenszyklus
  (Bewährung über wiederholte Pässe, Beförderung beim Menschen, `V_operational ≠ V_epistemic`).
  Übernahme: ADR-0009 §1, E2, E6.
- **Alexandria, MIVP:** Kategorien, kein Gesamtscore, formale Unentscheidbarkeit; Identität als
  Hash, Identität ≠ Vertrauenswürdigkeit. ADR-0001 §0, ADR-0009 §1.
- **Methodenvererbung:** Originaldokument weiterhin nicht gefunden (ADR-0001 §0, ADR-0009 §1).
- **Eigene Befunde:**
  - `docs/findings/` (bezahlte Läufe 1–4, Neubewertung nach ADR-0007, Reproduktion auf
    `aac0a80`, Pilot);
  - `reports/` (Berichte aller Workflow-Läufe).

## 6. Budget

- **Guthaben bei OpenRouter:** zu Beginn etwa $26. Es gibt keine automatische Aufladung und
  keine Budgeterweiterung.
- **Verbraucht:** etwa **$0,65**.
  - bezahlte Läufe 1–4 und Probes: etwa $0,29;
  - Pilot 49946181947: $0,36.
- **Freigegeben und nicht verbraucht:** nichts.
  - Der Pilot mit höchstens $1 ist verbraucht (gelaufen).
  - Der Hauptversuch mit höchstens $6 ist **nicht** freigegeben.
- **Schalter:** Bezahlte Läufe nur per Hand im Workflow `l9-research`, hinter
  `vars.L9_PAID_APIS == 'enabled'`.

## 7. Nächster konkreter Schritt

**[Auftrag #1](https://github.com/hstre/Local-Layer9-DB/issues/1) umgesetzt** (18.12.2026,
ADR-0013, Engine-Generation 12; nach F-28 angenommen und in `data/` übernommen).
- **Reproduziert auf Generation 11:**
  - `contested` wurde nicht weitergegeben. Im Zweig A → B → C, A → D blieben B, C und D
    `unchecked`.
  - Die Weitergabe brach nach 100 Statuswechseln still ab: In einer 200er-Kette blieben 100
    Claims veraltet.
  - Zyklen hielten sich selbst in `needs_rereview`.
- **Jetzt:**
  - `own_status` plus geerbter Zweifel aus dem ganzen Zweig (`rules.branch_doubt`, kleinster
    Fixpunkt, Zyklenschutz);
  - alternative Routen über das Link-Feld `derivation`;
  - Neuberechnung des ganzen Zweigs; abgewiesen wird statt still abgebrochen.
- **Übergang:** Der erste Gen-12-Record bewertet alle Claims einmal neu und bewahrt die alte
  Bewertung in `reevaluations`. Geprüft auf einer Kopie von `data/`: kein Statuswechsel, keine
  Aufgabenänderung. In `data/` vollzogen mit Operation 285 (siehe unten).
- **Tests:**
  - `tests/test_branch_doubt.py`: 15 Tests, davon scheitern 13 auf Generation 11.
  - Vier neue Gen-11-Fixtures im Cross-Generation-Replay.
  - Die gesamte Suite ist grün.
- **F-28 behoben** (von ChatGPT gemeldet, reproduziert):
  - Eine zirkuläre Route (B ← G ← B) galt als unabhängige Herleitung und hielt B `validated`,
    obwohl A angefochten war.
  - Jetzt trägt eine Route nur, wenn ihr Graph weder den getragenen Knoten noch den bewerteten
    Claim enthält. Dazu gibt es vier Regressionstests.
  - Die Korrektur bleibt in Generation 12, weil kein gespeichertes Journal Gen-12-Records hat.
  - Befund: `docs/findings/f28_circular_route.md`.
- **Übergang in `data/` vollzogen** (Freigabe des Projektleiters, 18.12.2026, nachdem ChatGPT
  F-28 unabhängig bestätigt hatte):
  - Operation 285 ist eine Annotation von I-1 auf L-124 (X-3), ohne fachliche Aussage.
  - Kopf `0ba027f7…`.
  - Vorher/nachher: 54 Claims, 0 Status- und 0 Flag-Wechsel, nur `own_status` neu in
    `status_json`. 217 Aufgaben identisch. `WORK_QUEUE.md` ändert nur den Kopf.
  - Der vollständige SQLite-Neuaufbau ist identisch mit dem Live-Stand.
  - Kein Claim angenommen oder validiert. L-124 bleibt `proposed`.
  - Bericht: `docs/findings/transition_gen12_data.md`.
- **Offen:**
  - Grenzen in ADR-0013 §4 (Methoden-Zyklen nicht getestet; Kosten bei großen Graphen nur
    bis ca. 220 Claims gemessen).

### Bisheriger Arbeitsstand und weitere Schritte

ADR-0010 und ADR-0011 sind umgesetzt (Generation 10, rs-3 übernommen; Korrekturen F-19/F-20 in Generation 11). Stand für
Kleinflasche:
- Pilot, Klassifikation, Gegenrechnung von ChatGPT, Aufteilung von C-51 und Regelwechsel sind
  angewandt.
- `data/`: 375 Operationen (Generation 12 seit 285), alle 72 Claims `unchecked`. Davon sind sieben neu aus Dots Literaturpaketen (C-55–C-61) und elf aus dem Claude-Conjectures-Paket (C-62–C-72).

Für `validated` fehlt C-48 bis C-50 (und C-53) laut `status_json`:
- Annahme durch den Menschen (Claim und A-9);
- Extraktionsprüfung;
- je Prüfweg Methodenprüfung, Reproduktion und Bestätigung der Formalisierung;
- ein zweiter, unabhängiger Herleitungsweg einer dritten Partei.

**Tätigkeitsnachweis (ADR-0012):**
- Entwurf und Erprobung mit synthetischen Daten sind fertig.
- Nächster Schritt: Gegenreview durch ChatGPT mit `docs/findings/adr0012_review_package.md`.
- Danach entscheidest du die Fragen in ADR-0012 §5.
- Erst dann folgen produktive Daten und ein Pages-Deploy.

Nächste sinnvolle Schritte, jeweils mit Freigabe:

- mathematische Validierung der Kleinflaschen-Claims (Architektur vorerst gestoppt; keine bezahlten Aufrufe);
- Arbeiten für andere Modelle (`docs/findings/kleinflasche_validierung_C48-C51.md` §6);
- Reproduktion U-1 bis U-12 durch eine CI-Werkzeugidentität (kostenlos);
- TESTS-Verknüpfungen der Quellskripte nach Bestätigung der Zuordnungen KF-M* (offene
  Aufgabe 10), damit scheinbare METHOD_DEVELOPMENT-Aufgaben verschwinden;
- unabhängige Arbeiten am Pilot (offene Aufgabe 11), nicht durch Claude.

Unabhängig davon gilt für ADR-0008 Fassung 6 und ADR-0009 Fassung 2. **Warten auf:**

- das Gegenreview durch ChatGPT (Fassung 6 und ADR-0009-Umsetzung);
- die Entscheidungen des Nutzers zu offenen Aufgaben 2 und 4.

Ohne Freigabe startet kein bezahlter Lauf.

Bei Freigabe eines zweiten Pilots: Workflow `l9-research` mit
`mode=run`, `experiment=efficacy`, `case_set=controlled-v2`, `budget_usd=1.00`, `parallel=2`.
Danach `responses.jsonl` des Laufs prüfen, vor allem die Granite-Antworten in C.
