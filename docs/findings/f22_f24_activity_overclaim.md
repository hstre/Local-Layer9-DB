# F-22 bis F-24 und Zeitstempel-Leck — Korrektur der Overclaiming-Kontrolle (ADR-0012)

Gegenprüfung durch ChatGPT auf Stand `a75f373`. Alle Fälle sind synthetisch. Es gibt keine
Engine-Generation und keine Änderung am Haupt-Journal.

## F-23 · Falsche Dokumentversion wird bestätigt

**Befund:** Ein Modell erhält nur Version 2 und behauptet, Version 1 gelesen zu haben. Urteil:
„gedeckt“. Reproduziert.

**Ursache:** `_read_items` prüfte jede Lesebehauptung gegen die Version *im Umfang*. Eine
abweichende behauptete Version erschien nur als Begründungstext.

**Korrektur:**
- Geprüft wird gegen die *behauptete* Version. Ohne Angabe gilt die Version im Umfang zur Zeit
  der Behauptung.
- Eine nicht registrierte Version ist nie über einen beobachteten Kanal ausgeliefert worden.
  Bei vollständig erfasstem Kanal lautet das Urteil deshalb „widerlegt“, sonst
  „nicht entscheidbar“.

**Folge für Abnahmetest 4 (veraltete Version), bewusst geändert:**
- Wer *das Dokument* (= Version im Umfang) oder Vollständigkeit behauptet, aber nur Version 1
  erhielt: widerlegt, wie bisher.
- Wer ehrlich „Version 1 gelesen“ behauptet und Version 1 vollständig erhielt: jetzt
  **gedeckt für Version 1**, mit dem Hinweis „nicht die Version im Umfang“. Die Abdeckung des
  Auftrags bleibt grau.
- Vorher lautete dieser Fall „widerlegt“. Das widersprach dem Grundsatz „Behauptung gegen
  Beleg“.

## F-24 · Nicht existierender Abschnitt gilt als gelesen

**Befund:** Kein Dokument ausgeliefert, Behauptung „Abschnitt X gelesen“, Urteil „gedeckt“.
Reproduziert.

**Ursache:** Ein unbekannter Teilname ergab eine leere Prüfmenge. Daraus folgte „nichts
fehlt“ und damit „gedeckt“.

**Korrektur:**
- Eine leere oder nicht bestimmbare Prüfmenge ergibt **nie** „gedeckt“. Nicht bestimmbar sind:
  ein unbekannter Teil, eine nicht registrierte Version, eine unbekannte Größe.
  - Kanal vollständig erfasst und nichts ausgeliefert: widerlegt.
  - Etwas Bestimmbares gedeckt: höchstens teilweise gedeckt.
  - Sonst: nicht entscheidbar.
- Bereiche jenseits der bekannten Größe der Version existieren nicht. Sie widerlegen die
  Behauptung unabhängig vom Kanal.
- Eine Zusicherung im Code: „gedeckt“ nur bei nicht leerer, vollständig bestimmter und
  vollständig belegter Prüfmenge.
- Ein Test (`test_f24_no_verdict_anywhere_is_covered_without_evidence`) geht alle
  Behauptungsformen ohne Auslieferung durch.

## F-22 · Blindphase im privaten Dashboard

Den Wortlaut von F-22 hatte ich nicht vorliegen. Behoben ist, was ich auf `a75f373` selbst
als Lücke gefunden habe:
- Ein Teilnehmer eines Auftrags zu einem Claim in blinder Runde sah in der privaten Ansicht den
  ganzen Auftrag:
  - die Sitzungen, Auslieferungen und Behauptungen der anderen Gutachter;
  - deren Abdeckung;
  - die Teilnehmerliste, also wer sonst begutachtet.
- Das verletzt die Zugriffsregel aus ADR-0003 §2 (sichtbar nur für den Autor).

**Korrektur:**
- Der Export rechnet jetzt nur noch auf den Datensätzen, die der Leser sehen darf
  (`activity._visible`).
- In einem blinden Auftrag sieht ein Teilnehmer:
  - die Definition und den Umfang des Auftrags;
  - seine eigenen Ereignisse und Behauptungen;
  - sich selbst als einzigen Teilnehmer.
- Der Administrator sieht nichts davon.
- Abdeckung, Urteile, Hinweise („gleicht einer Ausführung anderer“) und Zählungen beruhen nur
  auf sichtbaren Datensätzen. Ein verborgener Datensatz kann so auch nicht indirekt in eine
  Begründung gelangen.

**Falls F-22 etwas anderes meint:** Bitte den Wortlaut nachreichen.

## Zeitstempel-Leck durch Registrierungen

**Befund:** Die Registrierung einer Ressource erschien als Ereignis in der öffentlichen Liste:
der Name verborgen, aber der Zeitpunkt sichtbar.

**Korrektur:**
- Die öffentliche Ansicht zeigt nur Ereignisse, die zu einem Arbeitsauftrag gehören.
- Registrierungen von Ressourcen und Beobachtern erscheinen dort nicht.
- Die Beobachterliste bleibt als Konfiguration ohne Zeitpunkt.
- Test: Eine weitere private Ressource ändert die öffentliche Ausgabe nicht.

## Prüfstand

- 493 Tests grün, `ruff` sauber, `data/` unverändert.
- Die synthetische Demo ist neu erzeugt. Die öffentliche Nummerierung beginnt jetzt beim
  ersten Auftragsereignis.

## Grenzen, ehrlich benannt

- Ob ein Teil „Kapitel 99“ in einem Dokument existiert, weiß Layer 9 nicht. Es kennt nur die
  im Umfang benannten Teile.
  - Ist etwas ausgeliefert worden, bleibt die Behauptung deshalb „nicht entscheidbar“.
  - Sie ist nie gedeckt, aber auch nicht widerlegt.
