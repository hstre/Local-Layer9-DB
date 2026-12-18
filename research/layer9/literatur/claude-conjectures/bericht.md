# Claude Conjectures und Layer 9 — Vergleich

**Status:** Recherche- und Arbeitsdokument zur unabhängigen Gegenprüfung. Keine Übernahme ins
Journal, keine Änderung an Engine, Regelwerk oder `data/`.

**Stand:** 2026-12-18. Erstellt von Claude im Auftrag von Steffen. Den Auftrag hat ChatGPT ins
HANDOVER eingetragen.

**Tätigkeitsnachweis:** Selbstauskunft nach ADR-0012. Es gibt keinen technischen Beobachter.

> **Befangenheit, bitte zuerst lesen.** Ich bin ein Claude-Modell von Anthropic. Das Paper
> stammt von Anthropic-Angestellten, es geht um Claude-Modelle, und der Katalog ist ein
> Anthropic-Angebot. Ich bin damit weder unabhängig vom Gegenstand noch von den Autoren. Die
> Gegenprüfung sollte deshalb ein anderer Prinzipal übernehmen, und meine Bewertungen in §4–§5
> verdienen besondere Skepsis, in beide Richtungen.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

**Layer 9:**

- **Identität und Dubletten:** ADR-0002 §3 und ADR-0003 §1 legen fest, dass `similarity_key`
  Dubletten nur vorschlägt und nie zusammenführt.
- **Unabhängigkeit:**
  - Prinzipale und Vorbefassung aus dem Journal: ADR-0011.
  - Reproduktion ist nicht dasselbe wie Beweis: ADR-0009.
  - Ein Modell kann unter zwei Registrierungen zwei Prinzipale werden: F-29, ADR-0014.
- **Zweifel im abhängigen Zweig:** ADR-0013.
- **Zählungen:** Zählungen sind Zählungen, keine Fehlerraten (ADR-0006, Arbeitsregel).

**Alexandria-Protokoll** (`adjudication.py`, Regel C.9):

- Führt zwei Claims mit verschiedenem Gültigkeitsbereich zusammen, und zwar als Vereinigung der
  Annahmen. Die Herkunft bleibt als `lineage` erhalten, der Status wird auf `UNVALIDATED`
  gesetzt.
- Layer 9 hat das bewusst nicht übernommen. Dort werden zwei Claims eher getrennt gehalten als
  falsch zusammengeführt (ADR-0003).

**DESi und Joni** (`Joni/PROJEKTABSCHLUSS.md`):

- Die Ansprüche einer deterministischen Governance-Schicht hielten vier Blindtests nicht stand.
- Ein entarteter Vergleichsarm erreichte dieselbe Punktzahl wie die volle Implementierung.
- Lehre für diesen Bericht: „Layer 9 ist besser“ ist eine Aussage über **Entwurfseigenschaften**.
  Gemessen ist sie nicht (§4).

**Alexandria-MIVP:**

- Dort ist der Modell-Hash ein Hash über die Gewichte.
- Die Rederivation-Tests im Paper vergleichen Modelle nur über ihren Namen. Das ist dieselbe
  Grenze wie bei uns (F-29).

## 1. Was ich eingesehen habe

### 1a. Öffentlich sichtbar und tatsächlich gelesen

| Gegenstand | Umfang | Kennung |
|---|---|---|
| Paper „Scaling agentic discovery reveals anomalous biological phenomena“ | ganzer Text, 53 S., inkl. Methoden S. 28–41 und Abbildungslegenden der Supplements; Abb. 2 und Abb. 4 als Bild angesehen | PDF sha256 `ebfa569e18e406e7…`, ohne DOI. Seitenzahlen hier sind die **gedruckten**; PDF-Seite = gedruckte + 1 |
| Katalog-Datenindex `data/index.json` | vollständig ausgewertet | revision 1797526935, sha256 `70cc15ae2d36791b…` |
| Zwei Katalogseiten vollständig: c/4 (23. Aminosäure, v7) und c/31 (FRIDGE, Finding, v2) | alle Blöcke, Dateiliste, Versionsfelder | `page.json` sha256 `a32d1cf641f2447d…` (c/4) |
| Stichprobe von 24 Seiten: 20 zufällig mit Seed 20261218, dazu alle 4 Findings | nur die Struktur: Blocktypen, Zahl der Quellen, Akzessionen, Verwandte | — |
| Website-Code (`index-j2R3XSn8.js`) | Lebenszyklus-Text, Statuswerte, Versionslogik, Feedback-Regeln | — |

### 1b. Was ich nachgerechnet habe

- **Dateipfade sind inhaltsadressiert** (`<sha256>-<Bytes>/name`). Für eine SVG von c/4 habe ich
  sha256 und Größe nachgerechnet; beide stimmen.
- **`content_sha256` einer Seite:** nicht reproduzierbar. Ich habe sechs naheliegende
  Kanonisierungen probiert. Wie der Hash gebildet wird, ist nicht dokumentiert.

### 1c. Nicht eingesehen oder unzugänglich

- Die Datenpakete hinter den Akzessionsnummern, also PRIDE, SRA, ENA und andere. Den
  **Datenblock** einer Conjecture habe ich untersucht (siehe 1d), die Rohdaten selbst nicht.
- mgdb: Dafür braucht man ein Claude-Konto als Connector.
- Den Code von VIA-align.
- Die Inhalte der Supplementary Figures; nur deren Legenden stehen im PDF.
- Interne Versionen vor der ersten öffentlichen. Bei 158 von 270 Einträgen trägt die erste
  öffentliche Version eine Nummer größer als 1 (bis 8); die Vorstufen sind nicht öffentlich.
- 54 von 324 Kennungen (IDs 1–324), die im Index fehlen. Der Grund ist unbekannt.
- Feedback-Verläufe und Anträge; dafür braucht man einen Login.

### 1d. Ein Datenpaket am Beispiel c/4

Die Seite hat 16 Blöcke:

- Bedeutung, Zusammenfassung, Abbildung;
- vier Belegblöcke (Massen, Codons, Schwefel, Genome), jeder mit eigener Abbildung;
- Fragen, Quellen;
- sieben Datenblöcke.

**Wie Belege zugeordnet sind:**

- **Akzessionen** (PRIDE PXD…, SRA SRR…, ENA ERZ…, BioProject PRJ…) sind je **Datenkategorie**
  gelistet, etwa „Metagenome runs … used as search databases“. Sie sind **nicht je
  Einzelaussage** zugeordnet. Welche Akzession die Aussage „26 von 26 GAA-Stellen“ trägt, steht
  nur im Fließtext und in der Abbildung, nicht strukturiert.
- **Quellen** sind nummeriert. Zu jeder gibt es eine Kurzzusammenfassung; laut Website sind
  Texte und Abbildungen KI-generiert und von Wissenschaftlern überarbeitet.
- **Einzelaussagen sind nicht adressierbar.** Die Rubrik des Wiederherleitungstests zerlegt
  jede Conjecture zwar in 5–10 Aussagen (Paper S. 37), diese Zerlegung ist aber nicht
  veröffentlicht.
- **Verwandte:** Jede Seite hat genau **4** `related`-Kennungen, in allen 24 Stichproben, und
  zwar ohne Typ: kein „stützt“, „widerspricht“ oder „baut auf“.

### 1e. Dokumentierte Verfahren und eigene Vermutungen getrennt

**Dokumentierte interne Verfahren** sind nur das, was Paper und Website-Code selbst beschreiben.
Ich gebe es in §2 wieder.

**Eigene Vermutungen und Bewertungen** sind gekennzeichnet mit **[eigene Einschätzung]**.

## 2. Was das Paper und der Katalog über das Verfahren sagen

1. **Trichter** (S. 2, Abb. 1a):
   - ca. 2,3 Mio. eindeutige Leads;
   - ca. 331.000 als vielversprechend markiert;
   - ca. 60.000 im Forum gepostet;
   - ca. 2.000 von Menschen bearbeitet;
   - 270 Conjectures.
2. **Eindeutigkeit** (S. 29):
   - Genome Gazing ergab 3,8 Mio. Leads, nach Wortlaut zusammengeführt zu 1,23 Mio. Gruppen.
   - Ein Modell beurteilte 62 % von 600 Stichproben-Zusammenführungen als korrekt.
   - Daraus schätzen die Autoren 2,1 Mio. eindeutige Leads.
3. **Bedeutung** (S. 31):
   - Fünfstufige Rubrik.
   - Bewertet wird unter der Annahme, dass die breiteste gestützte Aussage wahr ist.
   - Zwei bis drei Bewertungen durch Model 7, blind gegenüber dem erzeugenden Modell, verankert
     mit ca. 50 menschlich bewerteten Beispielen. Der höhere Wert zählt.
4. **Modellvergleich** (S. 5, S. 31):
   - Nach dem Wechsel zu Model 7: Anteil ≥ 3 verdoppelt, Top-Leads pro Token etwa
     verzehnfacht.
   - Die Perioden unterschieden sich auch in Daten, Prompts und Agentenzahl.
5. **Kontrollierte Kampagnen** (S. 36):
   - Alle Bewertungen nahm Model 7 vor, also eines der verglichenen Modelle.
   - Gegenprobe: Stichproben wurden durch andere Claude-Modelle neu bewertet.
   - Leads wurden mit einer „uncalibrated probability of being true“ gewichtet.
6. **Wiederherleitung** (S. 11, S. 37):
   - Für die 270 kuratierten Conjectures wurden die zugrunde liegenden Loci ohne Namen,
     Akzessionen und Annotationen gegeben, je 20 Versuche.
   - Ein KI-Richter (Claude Mythos 5) bewertete gegen eine Rubrik von 5–10 Aussagen.
   - Kontrollen:
     - ohne Daten: Model 7 nannte nur eine zentrale Aussage;
     - Erinnerungstest;
     - zwölf Fälle bekannter Systeme als Spezifitätskontrolle.
7. **Abhängigkeit** (S. 2, S. 31):
   - „Agents were not isolated.“
   - Ob eine Hauptaussage auf dem Ergebnis eines anderen Teams beruht, beurteilte nachträglich
     Claude, anhand der Aufzeichnungen von 231 der 270 Conjectures.
8. **Offenlegung unverblindeter Schritte** (S. 32–40):
   - FRIDGE-Depletion „without blinding to the outcome“;
   - Ringschwarm-Prävalenz „without blinding“;
   - Wolbachia: Ausrichtungen „using all sites, including those later held out“;
   - Benchmark: „after the scores were seen, 45 more loci were collected“;
   - FRIDGE-Schwelle „set after a pilot experiment“.
9. **Lebenszyklus im Katalog** (Website-Code):
   - **Lead:** Andere Agenten prüfen Stützung, Bedeutung und Neuheit und versuchen die Analyse
     zu reproduzieren.
   - **Conjecture:** sobald mindestens ein Wissenschaftler des Teams sie für testwürdig hält.
   - **Finding:** nur bei direkter experimenteller Evidenz.
   - Weitere Statuswerte: `refuted`, `withdrawn`. „Being tested“ ist kein eigener Status, sondern
     die Anzeige für eine Conjecture mit laufender Laborarbeit (`is_work_active`).
   - Versionen: `first`, `minor` (in der Anzeige mit der vorigen Version zusammengelegt),
     `withdrawal`.
   - Die vier Findings hat Anthropic selbst getestet.
   - Externe Tests werden über Grants gefördert.

## 3. Vergleich nach Prüfpunkten

### 3.1 Dubletten und Fehlzusammenführung, mit den 600 Stichproben

**Bezugsgröße.** „62 % of 600 sampled merges“: Was eine *merge* als Stichprobeneinheit ist,
definiert das Paper nicht. Es kann ein Paar sein, eine Gruppe oder der Beitritt eines Leads zu
einer Gruppe. Auch das Ziehungsverfahren und ein Intervall fehlen.

**Nachrechnung** in der naheliegendsten Lesart (eine *merge* = ein Lead, der einer Gruppe
beitritt):

- 3,8 − 1,23 = 2,57 Mio. Beitritte.
- 38 % davon sind falsch: 0,98 Mio. zusätzliche eindeutige Leads.
- Ergebnis 1,23 + 0,98 ≈ **2,2 Mio.** Das Paper nennt **2,1 Mio.**

Die Abweichung von etwa 5 % ist kein Widerspruch, solange die Einheit unklar ist. Aus den
Angaben ist die Zahl aber **nicht nachvollziehbar** (Frage Q-unit im Vorschlag).

**Beurteilung.**

- Die „Korrektheit“ hat ein Modell beurteilt, es gibt keine unabhängige Referenz.
- Nach unserer Regel ist das keine Fehlerquote, sondern eine Modellbeurteilung von 600 Fällen.
- Die 62 % zeigen trotzdem etwas Wichtiges: **Zusammenführen nach Wortlaut liegt in mehr als
  jedem dritten Fall daneben**, nach Urteil des eigenen Richters. Das stützt die
  Layer-9-Regel, nie automatisch zusammenzuführen.

**Wichtig für die Einordnung:**

- Das Paper benutzt die Zusammenführung **nur zum Zählen**. Die Conjectures wurden von Menschen
  kuratiert.
- Wo es um Wahrheit geht, führen beide Systeme nicht automatisch zusammen.

**Layer 9 heute, gemessen (§5.4):**

- Wortgleiche Wiederholung: 40 von 40 als dieselbe Identität erkannt (Ko-Behauptung).
- Nur typografische Varianten: 40 von 40 als Hinweis.
- Paraphrasen (Umstellung, „may“, Synonym): **0 von 120** erkannt.

Wir haben also das umgekehrte Problem: keine Fehlzusammenführung, aber **keine Erkennung
inhaltlicher Dubletten**. Bei Millionen Leads wäre das eine Flut nicht erkannter Dubletten.
Die Lehre aus dem Paper: Eine semantische Ähnlichkeitssuche darf **vorschlagen**, und ihre
Trefferqualität muss an einer menschlich beurteilten Stichprobe ausgewiesen werden. Sie darf
nie zusammenführen.

**Quellen:** Layer 9 führt Quellen nur über DOI oder arXiv-Kennung zusammen. Gemessen: Zwei
Quellen ohne DOI mit identischem sha256 werden **stillschweigend doppelt** angelegt. Das trifft
genau dieses Paper (ohne DOI) und jede Katalogseite.

### 3.2 Vorbefassung und Abhängigkeit

- **Paper:** Die Agenten waren nicht isoliert. Die Abhängigkeit wurde **nachträglich durch ein
  Modell aus Aufzeichnungen erschlossen**, für 231 von 270 Conjectures. Für 39 fehlt die
  Angabe.
- **Layer 9:** Vorbefassung wird **strukturell aus dem Journal** abgeleitet
  (`rules.check_independence`): Claim-Autor, frühere Prüfungen, Methoden, Gutachten.
  Unabhängigkeit gilt je Prinzipal.
- **[eigene Einschätzung]** Das ist ein echter Entwurfsvorteil, aber nur für das, was im
  Journal steht. Liest ein Agent außerhalb des Journals mit, etwa in einem gemeinsamen Forum
  oder einer geteilten Ablage, sieht Layer 9 das genauso wenig. Dafür gibt es ADR-0012, den
  Tätigkeitsnachweis, und der ist ein Entwurf mit nur synthetischen Daten.
- **F-29** zeigt, dass auch unsere strukturelle Erfassung an erklärten Identitäten hängt.

### 3.3 Blinde Wiederherleitung im Unterschied zur Reproduktion

**Das Paper** nennt „rederivation“ einen Test, ob ein Modell aus denselben Daten ohne Namen und
Literatur zur selben Aussage kommt. **Layer 9** unterscheidet bisher zwei andere Dinge:

- **Reproduktion** (ADR-0009): dieselbe Methode, dieselbe Eingabe, eine andere Identität,
  derselbe Ausgabe-Hash. Sie zeigt nur Reproduzierbarkeit.
- **Unabhängige Herleitung** (ADR-0011): zwei Wege aus verschiedenen Linien, Artefakten und
  Prinzipalen.

Die blinde Wiederherleitung liegt **dazwischen**: dieselben Daten, ein anderer und blinder
Lösungsweg, das Ergebnis vorenthalten. Sie ist weder Reproduktion noch unabhängige Herleitung.

**[eigene Einschätzung]** Vier Grenzen des Tests im Paper, an unseren Regeln gemessen:

1. **Prinzipal:**
   - Ca. 75 % der Conjectures wurden erst nach dem Wechsel zu Model 7 gefunden (S. 5). Die
     höchste Wiederherleitungsquote hatte ebenfalls Model 7, bewertet hat Claude Mythos 5.
   - Das ist im Sinn von ADR-0011 keine unabhängige Herleitung, sondern bestenfalls
     „derselbe Prinzipal kommt aus denselben Daten wieder hin“.
   - Die Kontrolle ohne Daten und der Erinnerungstest prüfen **Gedächtnis**, nicht
     Unabhängigkeit.
2. **Paketbasis:**
   - Die Testdaten wurden **für die bekannte Conjecture** zusammengestellt.
   - Die Auswahl der Loci ist ein Teil der Entdeckung, und sie war damit nicht blind.
   - Gemessen ist also eher „Interpretation bei gegebenem Ort“ als „Entdeckung“.
   - Die Autoren schwächen selbst ab („derive our strongest leads from the underlying data“).
     Ihre Supp. Fig. 8a zeigt auch Stufen mit weniger Evidenz.
3. **Auswahl:** Getestet wurden nur die 270 kuratierten, also die stärksten Leads. Die Quote
   gilt für diese Auswahl.
4. **Richter:** Ein KI-Richter gegen eine Rubrik ist eine Jury-Entscheidung. Er ist nach
   ADR-0009 schwächer als eine deterministische Prüfung, wo es eine gibt. Für biologische
   Deutungen gibt es meist keine.

**Was wir übernehmen sollten:**

- Die **Negativkontrolle ohne Daten** als feste Beigabe zu jeder blinden Wiederherleitung.
- Die **Spezifitätskontrolle** mit ähnlichen, bekannten Fällen.
- Beides haben wir nicht. Für Vorbefassung haben wir nur die Selbsterklärung `prior_exposure`.

### 3.4 Korrekturen, Versionen und Zweifel in abhängigen Zweigen

- **Katalog:**
  - Inhaltsadressierte Dateien, öffentliche Versionen.
  - `minor` wird in der Anzeige mit der vorigen Version zusammengelegt; eine kleine Änderung
    bekommt also keine eigene sichtbare Versionsnummer, ist aber gespeichert.
  - Es gibt `withdrawal`.
  - Das Verengen der Aussagen auf die Belegstärke („claims were narrowed“, S. 31) geschah
    **vor** der Veröffentlichung, in nicht öffentlichen Versionen.
  - Beziehungen sind untypisch (immer genau 4 `related`). Ein `refuted` an einer Conjecture
    erreicht keine abhängige.
- **Layer 9:**
  - Jede Änderung steht im Journal.
  - Eine verengte Aussage ist ein **neuer** Claim (Prämissen unveränderlich).
  - Typisierte Links und Zweifel über den ganzen Zweig (ADR-0013).
  - Diesen Vorteil erkaufen wir mit Kosten, siehe §5.4: ein Hub mit 2.000 Ableitungen,
    quadratischer Aufbau.

### 3.5 Bedeutung, Belegstärke und Validierungsstatus

| | Bedeutung | Belegstärke | Status |
|---|---|---|---|
| Katalog | Rubrik 1–5, **bedingt auf Wahrheit**, Höchstwert aus 2–3 Modellbewertungen | Fließtext, Abbildungen, Akzessionen; „unblinded“ im Text | conjecture / finding / refuted / withdrawn, von Anthropic gesetzt |
| Layer 9 | Feld `impact` (low / normal / high), vom Einreicher gesetzt, ohne Urheber, ohne Bedingung; wirkt auf nichts | Flags und Stufen: claimed < documented < verified < reproduced | aus Regeln abgeleitet, nie gesetzt |

- Die Trennung von Bedeutung und Wahrheit ist im Katalog **ausdrücklicher** als bei uns. Die
  Rubrik bewertet „was wäre, wenn wahr“.
- Bei uns ist `impact` ein Einreicherfeld ohne Herkunft.
- Für beide gilt: **Eine Auswahl für den Katalog ist keine Validierung.** Der Katalog sagt das
  selbst (Lebenszyklus, Hinweis „hasn’t been peer reviewed or confirmed“).
- **[eigene Einschätzung]** Den höheren von zwei bis drei Werten zu behalten, verschiebt die
  Bedeutung systematisch nach oben. Das ist eine bewusste Wahl, zum Ausschöpfen gedacht, keine
  neutrale Messung.

## 4. Wo wer weiter ist

**[eigene Einschätzung]** Mit dem Vorbehalt aus §0 (DESi): Für Layer 9 nenne ich
**Entwurfseigenschaften**. Gemessen ist nichts davon, auch nicht im Vergleich.

**Layer 9 ist im Entwurf strenger bei:**

- Status nur aus Regeln, nie gesetzt; „validated“ verlangt einen unabhängigen Prinzipal.
- Nie automatisch zusammenführen.
- Typisierte Beziehungen, Zweifel im ganzen Zweig.
- Vorbefassung aus dem Journal statt nachträglich erschlossen.
- Vollständige, hashverkettete Historie einschließlich aller Vorstufen.
- Eigene Prüfung der Extraktion: Wird eine Quelle richtig wiedergegeben?

**Der Katalog ist weiter bei:**

- Echten Experimenten (vier Findings).
- Größenordnung: Millionen Leads; wir haben 54 Claims.
- Öffentlichem Feedback und Anreizen für externe Tests.
- Negativ- und Spezifitätskontrollen.
- Gegenprobe der Bewertung durch andere Bewerter.
- Ausdrücklicher Offenlegung unverblindeter Schritte.
- Inhaltsadressierten Dateien.
- Akzessionslisten je Conjecture.
- Einer verankerten Bedeutungsrubrik.

**Gleich schwach:**

- Modellidentität nur über den Namen (F-29).
- KI-Richter als Ersatz für fehlende Referenz.

## 5. Drei mögliche Ergänzungen, an konkreten Lücken gemessen

### E1 Belegzuordnung und Quellen-Dubletten

**Lücke**, gemessen:

- Quellen ohne DOI werden doppelt angelegt, auch bei gleichem sha256.
- Beleg-Knoten haben `locator`, aber kein strukturiertes Feld für Datenverweise (Akzession oder
  Artefakt-Hash) je Einzelaussage.
- Unsere Pakete (Dot, dieses) tragen Hashes nur als freie Felder.

**Vorschlag:**

- Quellen ohne DOI über einen kanonischen sha256 abgleichen, als **Hinweis** wie
  `similarity_key`, nie als Zusammenführung.
- Ein optionales Feld `data_refs: [{accession | sha256}]` am Beleg, damit eine Akzession einer
  Einzelaussage zugeordnet ist und nicht nur einer Datenkategorie.

**Grenze:** Ein Hash belegt die Bytes, nicht die richtige Lesart.

### E2 Blinde Wiederherleitung als eigene Prüfart

**Lücke:** Zwischen Reproduktion und unabhängiger Herleitung gibt es bei uns nichts für „die
Aussage verdeckt, dieselben Daten, anderer Weg“. Negativkontrollen fehlen.

**Vorschlag:** Eine Prüfart `blind_rederivation` mit diesen Pflichtangaben:

- was vorenthalten wurde;
- wer das Paket zusammengestellt hat und ob diese Person das Ergebnis kannte;
- Hash der Rubrik, vor dem Lauf eingefroren (Commit-Reveal ist vorhanden);
- Ergebnis der Kontrolle ohne Daten;
- Prinzipal von Herleitendem und Richter.

**Wirkung nur nach Regeln:**

- Zählt als Unabhängigkeit nur, wenn **beide** Prinzipale von Claim-Autor und Paketersteller
  verschieden sind.
- Stützt nie allein „validated“.
- Eine gescheiterte Wiederherleitung widerlegt nichts.

### E3 Bedeutung getrennt erfassen

**Lücke:** `impact` setzt der Einreicher, ohne Herkunft und ohne Bedingung.

**Vorschlag:** Bewertungsrecords `assess_significance`:

- mit Urheber-Identität;
- ausdrücklich „bedingt auf Wahrheit“;
- mit Rubrik-Version;
- alle Bewertungen bleiben gespeichert, keine wird zu einem Maximum oder Mittel verdichtet.

**Regel:** `rules.derive` liest sie nie. Ein Test sichert ab, dass sich Status und Aufgaben
bei beliebigen Bedeutungswerten nicht ändern.

**Nutzen:** Priorisierung im Arbeitsvorrat ohne Einfluss auf die Wahrheit.

**Bewertung:**

- E1 ist klein und schließt eine gemessene Lücke.
- E2 ist methodisch am wertvollsten, braucht aber ein ADR mit Gegenprüfung.
- E3 ist einfach. Ihr Nutzen hängt davon ab, ob wir überhaupt priorisieren müssen, und bei
  54 Claims müssen wir das nicht.

Keine davon setze ich ohne Auftrag um.

### 5.4 Was bei wachsender Datenmenge zuerst klemmt

Probe: `probe/scale_probe.py`. Sie ist synthetisch, läuft in einem temporären Verzeichnis,
nimmt keine echten Daten und ruft kein Modell auf.

**Messungen auf dieser Maschine, ein Lauf, keine Wiederholungen:**

**Dubletten** (40 Propositionen, je 5 Varianten):

| Variante | als dieselbe erkannt | als Hinweis | nichts |
|---|---|---|---|
| wortgleich | 40 | 0 | 0 |
| typografisch (Groß/Klein, Leerraum) | 0 | 40 | 0 |
| „may“ eingefügt | 0 | 0 | 40 |
| umgestellt | 0 | 0 | 40 |
| Synonym | 0 | 0 | 40 |

**Kosten** (unverbundene Claims, jeder vierte als Kette abgeleitet):

| Claims | Schreiben, Median ms | abgeleitete Aufgaben | Aufgaben ableiten s | Neuaufbau s | Journal KB |
|---|---|---|---|---|---|
| 100 | 0,86 | 400 | 0,01 | 0,04 | 52 |
| 500 | 0,81 | 2.000 | 0,04 | 0,16 | 259 |
| 1.000 | 0,88 | 4.000 | 0,08 | 0,28 | 518 |
| 2.000 | 1,06 | 8.000 | 0,18 | 0,58 | 1.038 |

**Hub mit vielen Ableitungen** (n Claims, alle DERIVED_FROM von einer Wurzel):

| n | Aufbau s | letzter Link ms | Einwand an der Wurzel, s | alle n markiert |
|---|---|---|---|---|
| 100 | 0,6 | 8,7 | 0,02 | ja |
| 300 | 5,0 | 26,9 | 0,04 | ja |
| 1.000 | 53,9 | 104,9 | 0,19 | ja |
| 2.000 | 212,0 | 227,8 | 0,27 | ja |

**Ursache des Hub-Effekts** (Profil, n = 400): Ein neuer Link an die Wurzel bewertet die Wurzel
**und alle ihre Nachkommen** neu, 402 Ableitungen. Das passiert, obwohl sich der eigene Status
der Wurzel nicht ändert. Der Aufbau wächst damit quadratisch.

- **Nachtrag 18.12.2026: umgesetzt** (ADR-0013 §7, `_settle`). Nachkommen werden nur neu
  bewertet, wenn sich über ihnen die Ableitungsstruktur oder der eigene Status eines Vorfahren
  ändert. Die Ergebnisse sind byte-gleich zur bisherigen Form: `data/`, Fixtures, Experimente und
  48 Zufallsjournale.
- 2.000 Ableitungen: 4,0 s statt 212 s Aufbau, letzter Link 2,1 ms
  ([Messung](probe/messung_2026-12-18_nach_settle.txt)).
- Nächste Engstelle ist eine tiefe Kette: Ein Einwand oben kostet O(d²), 11,8 s bei d = 600.
  Sie ist nicht behoben.

**Reihenfolge, in der etwas klemmt** (aus den Messungen):

1. **Inhaltliche Dubletten** werden nicht erkannt, schon ab der ersten Paraphrase.
2. **Hubs:** Ein vielzitierter Claim macht jeden weiteren Link teurer.
3. **Aufgabenzahl:** vier abgeleitete Aufgaben je unbearbeitetem Claim.

**Hochrechnungen, ausdrücklich nicht gemessen**, jeweils unter der Annahme, dass die gemessene
lineare bzw. quadratische Form weiter gilt:

- 2,3 Mio. Leads als Claims ergäben etwa **9 Mio.** abgeleitete Aufgaben.
- Ein Neuaufbau dauerte bei 0,29 ms je Claim etwa **11 min**.
- Ein Hub mit 10.000 Ableitungen bräuchte etwa 1,1 s je weiterem Link und etwa 1,5 h Aufbau.
- Ob SQLite, Speicher oder die Tabellenschemata bei Millionen zuerst nachgeben, sagen diese
  Zahlen **nicht**. Gemessen ist nur bis 2.000.

## 6. Importvorschlag

Datei: `proposal.json`, 45 Operationen.

**Inhalt:**

- **Quellen (2):**
  - das Paper: Preprint, sha256, URL, ohne DOI;
  - der Katalog-Index: web, sha256, revision.
- **Annahmen (6):**
  - 3 allgemeine: Selbstauskunft der Autoren, abgerufene Fassung, Katalogstand;
  - 3 besondere: Modellurteil über die 600 Stichproben, Gedächtniskontrolle, Vergleichbarkeit
    der Perioden.
- **11 Claims**, jeder mit Gültigkeitsbereich, Annahmen und einem Beleg mit Fundstelle:
  - Trichter, Eindeutigkeitsschätzung, Bedeutungsrubrik, Modellwechsel;
  - Wiederherleitung, Bewerter, Wahrscheinlichkeitsgewichtung, Abhängigkeit;
  - vier Findings, Lebenszyklus, offengelegte unverblindete Schritte.
- **3 offene Fragen**, über `MOTIVATES` verknüpft: Einheit der 600 Stichproben, Unabhängigkeit
  der Wiederherleitung, strukturelle Erfassung von Abhängigkeit.
- Alle Claims sind `suggestion`. Es gibt keine `CONTRADICTS`- oder `SUPPORTED_BY`-Links und
  keine Prüfungen.

**Identität (F-29):**

- Registriert wird wortgleich `declared_model` „Claude (hosted model, identity declared)“ wie
  bei I-3 und I-4.
- Probe: Die neue Identität ist **derselbe Prinzipal wie I-3** (`same_principal` = wahr).
- Damit kann keine Claude-Identität diese Claims als unabhängig prüfen. So ist es gewollt.

**Probelauf** (`tools/apply_proposal.py` ohne `--write`, auf `data/` bei Kopf `0ba027f7…`,
285 Operationen):

- Alle 45 Operationen angenommen; 330 Operationen auf der Kopie.
- `verify` und Neuaufbau stimmen überein.
- Kein bestehender Claim ändert Status, Flags oder `status_json`.
- Die neuen Claims C-55 bis C-65 sind `unchecked`. Die Engine meldet keine Dubletten und keine
  fehlenden Annahmen.
- **Zusammen mit Dots beiden Kleinflaschen-Paketen** (erst Pilot, dann Nachtrag, dann dieses)
  laufen alle drei durch; `verify` ist in Ordnung.
- Kennungen verschieben sich mit dem Kopf; der Vorschlag referenziert neue Knoten symbolisch.
- Dot hat inzwischen die Freigabe, seine Pakete zu übernehmen. Vor einer Übernahme dieses
  Pakets also den Kopf neu prüfen.

**Mögliche Gegenbelege und Schwächen meiner Extraktion:**

- Alle Claims sind **Paraphrasen**, keine Zitate. Eine Extraktionsprüfung durch einen anderen
  Prinzipal steht aus.
- „m_validated“ verbindet Paper und Katalogstand. Ändert sich der Katalog, veraltet der Claim.
- Die Nachrechnung in §3.1 hängt an meiner Lesart von „merge“.

## 7. Auftrag an einen unabhängigen Prüfer

1. **Erst die Originalstellen prüfen** (Seitenangaben gedruckt; PDF-Seite = gedruckte + 1),
   dann `proposal.json` abgleichen. Pro Claim festhalten: `treu`, `untreu` oder `nicht
   entscheidbar`, mit kurzer Begründung.
2. **§3.1 nachrechnen:** Gibt es eine Lesart von „merge“, die genau 2,1 Mio. ergibt?
3. **§3.3 prüfen:** Ist meine Einschätzung zur Paketbasis der Wiederherleitung fair? Der Prüfer
   sollte kein Anthropic-Modell sein.
4. **Den Probelauf wiederholen**, nur auf einer Kopie. `scale_probe.py` ebenfalls; die Zahlen
   sind maschinenabhängig, die Formen (linear, quadratisch) sollten sich wiederholen.
5. **Vermerken**, ob der Prüfer Bericht oder Paper vorher kannte.

## 8. Nachvollziehen

```sh
PYTHONPATH=src python tools/apply_proposal.py data research/layer9/literatur/claude-conjectures/proposal.json
PYTHONPATH=src python research/layer9/literatur/claude-conjectures/probe/scale_probe.py dup cost
PYTHONPATH=src python research/layer9/literatur/claude-conjectures/probe/scale_probe.py fan   # ca. 5 min
```
