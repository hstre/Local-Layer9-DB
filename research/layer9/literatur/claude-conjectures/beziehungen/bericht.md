# Beziehungsabgleich C-62–C-72 (Claude Conjectures) · Prüfprotokoll

**Stand:** 19.12.2026, Claude. Basis `fd13c06`, Journal 380 Operationen, Kopf `b6c47f21…`.

**Auftrag:** Verbindliche Anweisung von Steffen vom 19.12. (Beziehungen prüfen) und Rückstand aus
meinem Import vom 18.12.

**Befangenheit:** Die Claims sind meine eigenen, und das Paper stammt von Anthropic. Die
Gegenprüfung muss eine unabhängige Partei übernehmen, kein Anthropic-Modell. Bis dahin ist der
Abgleich **offen**.

**Keine Wirkung:** Keine Journaländerung, keine Statusentscheidung. Der Vorschlag wurde nur auf
einer isolierten Kopie getestet.

## Ergebnis in Kürze

| Kandidat | Urteil | Vorschlag |
|---|---|---|
| C-65 → C-64 | tragfähig | `DERIVED_FROM` (proposal.json) |
| C-62 → C-63 | Teilabhängigkeit, so nicht verlinkbar | kein Link; Aufteilung von C-62 als Vorbedingung |
| C-67 → C-64 | gleiche Rubrik, aber keine Ableitung | kein Link |
| C-70 ↔ C-71 | verträglich, keine Ableitung | kein Link |
| C-70 ↔ C-72 | Negativkontrolle: kein Widerspruch | kein Link, offener Punkt |
| C-66, C-69 ↔ C-62 (gemeinsame 270) | gleiche Grundmenge, keine Ableitung | kein Link |
| C-62–C-72 ↔ C-1–C-61, C-73 | anderes Gebiet | kein Link |

**Ein** Link wird vorgeschlagen. Es gibt keine Mindestzahl.

## 1. Vorschlag: C-65 DERIVED_FROM C-64

- **Richtung:** C-65 (Vergleich der Perioden Model 4 / Model 7) beruht auf C-64
  (Bewertungsverfahren). Relationstyp laut `vocab.RELATIONS`: `DERIVED_FROM` (Claim → Claim).
- **Belegstellen** (gedruckte Seiten; PDF-Seite = gedruckte + 1):
  - S. 5, „Three months of agentic discovery“: „Using a five-point scale to rate the
    significance of leads (Fig. 2a-b; Methods), … twice as likely to be rated 3 or higher …
    top-rated leads (rated 4-5) rose about tenfold“.
  - S. 31, „Rubric rating of leads“: Definition der Skala und von „top-rated“ (4 oder 5),
    Bewertung durch Model 7, der höhere Wert wird behalten.
  - S. 31, „Time course of leads and conjectures“: „To compare the periods, Model 7 rated a
    stratified sample of 15,368 of the 112,943 flagged leads …“.
- **Begründung:** Beide Zahlen von C-65 sind mit dem Verfahren von C-64 gemessen. Steht das
  Verfahren in Zweifel, stehen auch diese Zahlen in Zweifel.
- **Teilabhängigkeit, begrenzt:** Der Zusatz in C-65, dass sich die Perioden auch in Daten,
  Prompts und Agentenzahl unterschieden, hängt nicht an C-64. Er ist eine Einschränkung, keine
  eigenständige Aussage über das Ergebnis. Dass ein Zweifel an C-64 das ganze C-65 erfasst, halte
  ich deshalb für vertretbar.
- **Zusätzliche Prämissen:** keine über A-18/A-19 hinaus. Beide Claims hängen schon an
  „Selbstauskunft der Autoren“ und „Fassung vom 18.12.“.
- **Geltungsbereich:** Nur die Bewertungszahlen der beobachteten Perioden, nicht die
  kontrollierten Kampagnen (Fig. 4).
- **Vorhandene Links, Dubletten, Zyklen:** Zwischen C-62 und C-72 gab es keine Claim-Links.
  C-64 hat keine DERIVED_FROM-Prämisse, also entsteht kein Zyklus. Keine Dublette.
- **Probe auf isolierter Kopie** (`tools/apply_proposal.py … --write` auf einer Kopie von `data/`):
  - Der Link entsteht über I-8 als `proposed` (L-196 auf der Kopie). Kein Claim ändert Status
    oder Flags. `verify` ok.
  - Nur zur Folgenabschätzung, nur auf der Kopie: C-64, C-65 und der Link durch I-1 angenommen,
    dann ein synthetischer Einwand an C-64. Ergebnis: C-64 `contested`, C-65 `needs_rereview`;
    C-62, C-63, C-66, C-67 unverändert. Nach Zurückweisen des Einwands ist alles wieder
    `unchecked`.

## 2. Teilabhängigkeit ohne Link: C-62 und C-63

- **Befund:**
  - C-62 nennt „etwa 2,3 Millionen eindeutige Leads“ für alle Kampagnen (S. 2).
  - Genome Gazing „generated the majority of our ~2.3 million distinct leads“ (S. 2).
  - Seine eindeutigen Leads sind die Schätzung aus C-63: 2,1 Mio. (S. 29, letzter Satz).
  - Zusammen mit FLSHclust (~7.600, S. 2) und VIA-align (73.000, S. 3) ergibt das ~2,18 Mio.;
    der Rest stammt aus weiteren Kampagnen. Die Zahl 2,3 Mio. ruht also überwiegend auf der
    Schätzung von C-63.
- **Warum kein Link:**
  - C-62 bündelt fünf Zahlen: 2,3 Mio., 331.000, 60.000, 2.000, 270. Nur die erste hängt an
    C-63.
  - Ein `DERIVED_FROM` würde bei Zweifel an C-63 das ganze C-62 auf `needs_rereview` setzen,
    auch die Trichterzahlen, die nicht davon abhängen. Das wäre eine zu weite Wirkung.
- **Vorschlag zur Entscheidung:** C-62 als neue Version in zwei Claims aufteilen, „Anzahl
  eindeutiger Leads“ und „Auswahltrichter“. Dann erst den ersten Teil mit `DERIVED_FROM C-63`
  verbinden. Das ist ein eigener Schritt und hier nicht vorgeschlagen.
- **Fehlender Relationstyp, gemeldet:** Es gibt keine Relation, die eine Abhängigkeit auf einen
  Bestandteil eines Claims begrenzt. `REFINES` passt nicht, weil es „präzisere Version
  derselben Aussage“ bedeutet (ARCHITECTURE.md). C-63 ist keine Version von C-62.

## 3. Geprüft, kein tragfähiger Link

- **C-67 / C-64.**
  - Die kontrollierten Kampagnen bewerten „as described above“ (S. 36, dritter Absatz),
    verwenden also dieselbe Rubrik.
  - C-67 sagt aber nur, *wer* bewertet hat (Model 7, selbst verglichen; Gegenprobe durch andere
    Modelle). Das folgt nicht aus C-64.
  - Abhängig von C-64 wären die Ergebnisse von Fig. 4. Die sind nicht als Claim im Bestand.
- **C-68 / C-67.** Beide stammen aus den Methoden der kontrollierten Kampagnen (S. 36, vierter
  und fünfter Absatz), beschreiben aber unabhängige Verfahrensschritte (Bewerter, Gewichtung).
  Kein Ergebnis-Claim im Bestand nutzt beide.
- **C-70 / C-71.**
  - C-71 gibt die Bedeutung des Status „finding“ an, C-70 stellt fest, dass vier Einträge ihn
    tragen. Beides ist verträglich.
  - C-70 ist aber eine Beobachtung (Katalogindex, S. 7–9), keine Folgerung aus der Regel. Ein
    `DERIVED_FROM` würde Zweifel an der Katalogregel fälschlich auf die Beobachtung übertragen.
- **C-70 / C-72, Negativkontrolle.**
  - C-72 nennt die unverblindete Depletionsanalyse der FRIDGE-Zielstellen (S. 34, erster
    Absatz). C-70 stützt FRIDGE auf den Schnitttest (S. 7–8).
  - Das sind verschiedene Analysen. Kein `CONTRADICTS` oder `PARTIALLY_CONTRADICTS`.
  - **Offener Punkt:** Für den Schnitttest selbst wurde die Schwelle „set after a pilot
    experiment“ (S. 34, zweiter Absatz). Das steht im Vergleichsbericht §2, aber in keinem Claim.
    Ob dafür ein eigener Claim nötig ist, entscheidet die Gegenprüfung.
- **C-66, C-69 / C-62.**
  - Alle drei beziehen sich auf die 270 kuratierten Conjectures. Eine gemeinsame Grundmenge ist
    keine Ableitung.
  - C-66 und C-69 hängen nicht von den Trichterzahlen ab.
- **Fragen:** C-63 → Q-6, C-66 → Q-7, C-69 → Q-8 bestehen als `MOTIVATES`. Geprüft und
  verworfen: C-67 → Q-7 (Q-7 betrifft die Wiederherleitung, nicht die Bewertung der
  kontrollierten Kampagnen).
  - **Offen und nicht angelegt:** eine Frage zu C-68, woher die „unkalibrierte Wahrscheinlichkeit“
    stammt. Der Gültigkeitsbereich von C-68 nennt die Lücke bereits.
- **Bestand C-1–C-61, C-73:**
  - Alle sind Claims der Kategorie MODEL zur Kleinflaschen-/M-Theorie-Reihe und ihrer
    Literatur (Spektren, Kohomologie, Holonomie).
  - C-62–C-72 betreffen Verfahren einer biologischen Agentenstudie. Gemeinsame Begriffe gibt es
    nicht, nur gemeinsame Werkzeuge wie Layer 9 selbst.
  - Kein Link. Geprüft wurden dafür nur die Claim-Texte, nicht die Quellen der Kleinflaschen-Reihe.
    Bei disjunktem Gegenstand halte ich das für ausreichend. Die Gegenprüfung kann es anders sehen.

## 4. Je Claim: was geprüft wurde

| Claim | geprüfte Stellen | Ergebnis | offen |
|---|---|---|---|
| C-62 | S. 2 (zweiter und dritter Absatz), S. 3 oben | Teilabhängigkeit von C-63 (§2) | Aufteilung |
| C-63 | S. 29 (Genome gazing) | Prämisse für Teil von C-62 | Q-6 |
| C-64 | S. 31 Rubric; S. 5; S. 36 „as described above“ | Prämisse von C-65 | — |
| C-65 | S. 5; S. 31 Time course | `DERIVED_FROM C-64` vorgeschlagen | — |
| C-66 | S. 11; S. 37 | kein Link | Q-7 |
| C-67 | S. 36 dritter und vierter Absatz; Supp. Fig. 7g–i | kein Link | — |
| C-68 | S. 36 fünfter Absatz | kein Link | Herkunft der Wahrscheinlichkeit (keine Frage angelegt) |
| C-69 | S. 2; S. 31 | kein Link | Q-8 |
| C-70 | S. 7–9; Katalogindex | kein Link | Schwelle nach Pilot (§3) |
| C-71 | Website-Code | kein Link | — |
| C-72 | S. 32, 34, 40 | kein Link, Negativkontrolle zu C-70 | wie C-70 |

## 5. Für die Gegenprüfung

1. Erst die Originalstellen lesen und das eigene Urteil festhalten, dann mit diesem Protokoll
   abgleichen. Wer das Protokoll vorher gelesen hat, vermerkt das.
2. Prüfen, ob die Wirkung von C-65 → C-64 auf das ganze C-65 vertretbar ist (§1).
3. Prüfen, ob C-62 aufgeteilt werden soll (§2), und ob der fehlende Relationstyp gemeldet
   bleiben oder als ADR verfolgt werden soll.
4. Prüfen, ob fehlende Verbindungen übersehen wurden, besonders zum Bestand.
5. Probe: `PYTHONPATH=src python tools/apply_proposal.py data research/layer9/literatur/claude-conjectures/beziehungen/proposal.json`
   (ohne `--write`, nur auf dem Stand mit 380 Operationen).
