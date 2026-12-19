# Claude Conjectures – Literaturpaket

Paper: „Scaling agentic discovery reveals anomalous biological phenomena“ (Anthropic, Preprint,
PDF sha256 `ebfa569e18e406e709184356c5f143b25c93129565b8b4c78cdb4bfde1c3a44c`, ohne DOI) und der
Datenindex des Katalogs (revision 1797526935). Vergleich mit Layer 9: [bericht.md](bericht.md).

## Stand

**Als ungeprüftes Literaturpaket in `data/` übernommen (18.12.2026).**

- **Freigabe:** Steffen („CONJECTURES nach Korrektur der Belegstellen als ungeprüftes
  Literaturpaket aufnehmen“).
- **Ausführung:** Claude mit `tools/apply_proposal.py --write`. Operator im Journal ist I-1,
  Extraktion `via` I-8.
- **Keine Prüfung:** Die Übernahme ist keine fachliche Prüfung, keine Annahme und keine
  Jury. Die Belegstellen hat Claude selbst nachgeprüft. Das ist keine unabhängige
  Extraktionsprüfung.

| | |
|---|---|
| Korrektur der Belegstellen | Commit `4516e03` |
| Import | Operationen 331–375, Journal-Kopf `92ad83ff705d92d97f2af06615eda55bb8983c4052208a5ad6bf84e0f221aaae` (Generation 12) |
| Identität | I-8 „Claude · Literatur Claude Conjectures (Prüfvorschlag)“. Gleicher Fingerabdruck wie I-3/I-4, also **ein Prinzipal** (I-3). Kein F-29-Fall. |
| Quellen | S-17 (Paper), S-18 (Katalogindex) |
| Annahmen | A-18 (Selbstauskunft), A-19 (Fassung vom 18.12.), A-20 (Katalogstand), A-21–A-23 (zu einzelnen Claims) |
| Claims | C-62–C-72, alle `proposed / unchecked`, Modalität `suggestion` |
| Belege | E-62–E-72 (je eine Textstelle, Paraphrase) |
| Fragen | Q-6 (Einheit der 600 Stichproben), Q-7 (Unabhängigkeit der Wiederherleitung), Q-8 (strukturelle Abhängigkeitserfassung) |

**Prüfergebnisse beim Import:**
- Journal verifiziert, 375 Operationen.
- Bei den 61 vorhandenen Claims änderten sich weder Status noch Flags.
- Der SQLite-Neuaufbau ergibt dieselben Status und Flags.
- Arbeitsvorrat 232 → 257 Aufgaben: +11 Extraktionsprüfungen, +11 Klassifikationsprüfungen, +3 offene Fragen.
- Alle 232 bisherigen Aufgabenschlüssel blieben erhalten.
- Bei bestehenden Aufgaben, die I-3/I-4 ausschließen, steht jetzt zusätzlich I-8 in der Ausschlussliste. Das ist derselbe Prinzipal, also folgerichtig.

**Dubletten:**
- Das Paper und der Katalog waren noch nicht im Journal.
- Die Engine hat keine Dublettenhinweise gemeldet.
- Es gab keine Zusammenführung, und keine ist vorgesehen.

## Korrektur der Belegstellen vor dem Import

Alle Seitenangaben sind gedruckte Seitenzahlen; PDF-Seite = gedruckte + 1. Jede Stelle ist
gegen den PDF-Text abgeglichen.

| Claim | vorher | korrigiert |
|---|---|---|
| C-62 Trichter | S. 2, Abschnitt | S. 2, Abschnitt, **zweiter Absatz**. Gültigkeitsbereich: Zahlen gelten für **alle Kampagnen**, nicht nur die drei Hauptkampagnen |
| C-63 Eindeutigkeit | S. 29, „letzter Absatz“ | S. 29, Methods „Genome gazing“ (nur ein Absatz), **letzter Satz** |
| C-65 Modellwechsel | S. 5 (Fig. 2d–e) | S. 5, erster Absatz, Verweis auf Fig. 2d–e; **Abbildung selbst S. 6**; S. 31 erster und zweiter Absatz |
| C-66 Wiederherleitung | S. 11 (Fig. 4i–k) | S. 11, Absatz „Finally, we asked …“; **Abbildung S. 12**; S. 37, erster und zweiter Absatz |
| C-67 Bewerter | S. 36 | S. 36, dritter und vierter Absatz; **Supplementary Fig. 7g–i (S. 48)** |
| C-68 Gewichtung | S. 36, **vierter** Absatz | S. 36, **fünfter** Absatz |
| C-69 Abhängigkeit | S. 2; S. 31 | Absätze genannt (S. 2 zweiter, S. 31 erster) |
| C-70 Findings | S. 7–9 (Fig. 3) | S. 7–9, Abschnitt „Conjecture verification by experimentation“; **Abbildung S. 10**; Katalog: 4 × `finding`, 266 × `conjecture` |
| C-71 Lebenszyklus | Statuswerte „dazu ‚being tested‘“ | „Being tested“ ist **kein Status**, sondern die Anzeige für eine Conjecture mit laufender Laborarbeit (`is_work_active`) |
| C-72 Unverblindet | S. 32 („Genetic system benchmark“), S. 34, **S. 39–40** | S. 32 „Genetic system **classification** benchmark“; S. 34, erster Absatz; **S. 40** („Inference of the Wolbachia repeat code“, „Detection of ring swarms“) |

C-64 (Rubrik, S. 31) war richtig. Inhaltlich hat sich keine Aussage geändert; geändert wurden
Fundorte und zwei Gültigkeitsangaben.

## Für die Gegenprüfung

- Ein Anthropic-Modell sollte die Gegenprüfung **nicht** übernehmen (Befangenheit, siehe Bericht).
- I-1, I-3, I-4 und I-8 sind von den Extraktions- und Klassifikationsaufgaben ausgeschlossen.
- **Reihenfolge:**
  1. Erst die Originalstelle lesen und das eigene Urteil festhalten.
  2. Dann mit Claim und Beleg abgleichen.
- Wer den Bericht vorher gelesen hat, vermerkt das.
- **Historischen Vorschlag nicht erneut anwenden.** `proposal.json` ist mit dem Import erledigt. Eine Reproduktion nur auf einer Kopie des Stands bei Operation 330 und ohne `--write`.

## Beziehungsabgleich (19.12.2026)

[Prüfprotokoll und Vorschlag](beziehungen/bericht.md). Ein vorgeschlagener Link (C-65 →
C-64), eine Teilabhängigkeit ohne Link (C-62/C-63), keine Links zum Kleinflaschen-Bestand.
Offen bis zur unabhängigen Gegenprüfung. Nicht im Journal.
