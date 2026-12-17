# F-20: Aufgabenschlüssel über Generationen hinweg

Stand: 2026-12-17. Gefunden von ChatGPT bei der Gegenprüfung von `3731d33` (F-19-Korrektur).
Behoben in Engine-Generation 11.

## Befund

- ChatGPT hat unter `146b0e4` ein synthetisches Journal mit 20 Operationen erzeugt. Darin wird
  eine abgeleitete Aufgabe INDEPENDENT_DERIVATION übernommen.
- Mit dem alten Code ließ es sich neu aufbauen, mit `3731d33` nicht: Der Aufbau brach mit
  `unknown_handle` ab.
- Ursache:
  - Eine abgeleitete Aufgabe wird über ihren Schlüssel übernommen.
  - Der Schlüssel hasht das Aufgabenpaket.
  - F-19 hat dem Paket `avoid_artifacts` hinzugefügt, ohne neue Generation. Damit erzeugt der
    neue Code für dieselbe Lage einen anderen Schlüssel.
  - Beim Nachspielen findet `Layer9._task` die historisch übernommene Aufgabe deshalb nicht mehr.
- `data/` war nicht betroffen: Es enthält keine Übernahme dieser Art.

## Wie weit der Fehler reicht

Die Prüfung beschränkte sich nicht auf den gemeldeten Fall. Für jede Engine-Version seit
Generation 3 habe ich die eigene Testsuite laufen lassen; das sind 12 Stände, `fcfadb3` bis
`3731d33`. Jedes dabei entstandene Journal habe ich dann zweimal neu aufgebaut:
- mit dem Code, der es geschrieben hat;
- mit dem aktuellen Code.

Insgesamt waren es 3 251 Journale. Verglichen wurde der gesamte Cache auf den Spalten, die der
schreibende Code kannte.

**Mit `3731d33`:**
- 4 Abbrüche `unknown_handle`, alle im Test `test_stale_and_independent…`.
- Betroffen sind Journale der Generationen 7, 8, 9 und 10. Seit Generation 7 kann ein Journal
  INDEPENDENT_DERIVATION übernehmen.
- Mit `146b0e4` ließen sich alle neu aufbauen. Der Abbruch kommt also allein von F-19.

**Nach der Korrektur:**
- Kein Abbruch mehr.
- Zwei verbleibende Abweichungen, beide ohne Einfluss auf Status oder Flags:
  1. **Gründe-Text aus `3731d33`:** Vier Journale, die unter `3731d33` geschrieben wurden,
     zeigen wieder den Gründe-Text von `146b0e4`.
     - Der F-19-Wortlaut ist zurückgenommen: Der bisherige Text bleibt Wort für Wort erhalten.
       Nur bei gemeinsamem Artefakt kommt ein eigener Zusatz hinzu.
     - Damit bauen alle Journale der Generation 10 aus `146b0e4` byte-gleich neu auf.
  2. **F-21, bestand schon vorher:** Ab `acc69a6` (ADR-0009 K1) enthält `status_json` in jeder
     Prüfung das Feld `contested_reproductions`. Unter `ff4e424` geschriebene Journale der
     Generation 5 erhalten es beim Neuaufbau zusätzlich.
     - Das Feld ist rein ergänzend; Status, Flags und Gründe bleiben gleich.
     - Nicht behoben: Eine Änderung würde jetzt die Ausgabe aller späteren Journale ändern,
       auch die von `data/`. Das ist zu entscheiden, nicht stillschweigend zu ändern.
     - Nachtrag: behoben mit dokumentierter Grenze, siehe
       `docs/findings/f21_status_output_across_engine_states.md`.
     - `test_replay_history` erfasst nur die Journale unter `experiments/`. Diese enthalten
       keine Prüfungen, deshalb ist F-21 bisher nicht aufgefallen.

## Korrektur

- **Generation 11** (`ENGINE_GENERATION`): Das Paket von INDEPENDENT_DERIVATION enthält
  `avoid_artifacts` erst ab Generation 11 (`tasks.PACK_GEN_ARTIFACTS`).
- **`tasks.derived_tasks(conn, gen)` / `research_tasks(…, gen)`** bauen die Pakete so, wie die
  angegebene Generation sie gebaut hat. Ohne Angabe gilt die aktuelle Form; das betrifft
  Ansichten, `WORK_QUEUE.md` und Aufgabenpakete für Agenten.
- **`Layer9._task`** sucht einen Schlüssel in der Paketform der Generation seines Eintrags
  (`tasks.key_generations`).
  - Generation-10-Einträge wurden sowohl vor als auch nach `3731d33` geschrieben. Dort werden
    beide Formen versucht, zuerst die ältere.
  - Die Schlüssel der beiden Formen unterscheiden sich, eine Verwechslung ist ausgeschlossen.
- **F-19 bleibt unverändert:**
  - Die Statusregel (`rules.shared_derivation`) gilt für alle Generationen.
  - `tasks.result_mismatch(…, gen)` weist ab Generation 11 ein Ergebnis mit gleichem Artefakt
    auch bei einer Aufgabe zurück, deren Paket das Feld noch nicht hat. Die Artefakte werden dann
    aus den zu meidenden Linien gelesen. Das ist dieselbe Menge, weil die Linien die der
    tragenden Prüfungen sind.

## Regressionstest

`tests/test_cross_generation_replay.py` mit `tests/fixtures/cross_generation/`:

**Fixtures:**
- 38 Journale (etwa 380 KiB), geschrieben von den Testsuiten der Generationen 3 bis 10,
  einschließlich `3731d33`.
- Sie sind so ausgewählt, dass jede Generation ihre abgeleiteten Aufgaben über den Schlüssel
  übernimmt. Abgedeckt sind:
  - Blindgutachten, Anti-Delphi;
  - Prüfung, Reproduktion, Klassifikation;
  - unabhängige Herleitung, veraltete Prüfung;
  - Methodenprüfung, Methodenentwicklung, Formalisierung, Extraktion;
  - offene Frage, Geltungsbereich, Belegstelle, Quellenprüfung.
- `expected.json` enthält je Tabelle den Fingerabdruck, den der schreibende Code erzeugt hat,
  auf seinen Spalten.

**Tests:**
- Jedes Journal muss mit dem aktuellen Code denselben Stand ergeben.
- Ein weiterer Test prüft, dass jede Generation von 3 bis 10 vertreten ist.
- `test_f20_a_task_taken_at_generation_10_keeps_its_key_and_f19_still_holds`:
  - Eine unter Generation 10 übernommene Aufgabe behält Paket und Schlüssel.
  - Unter Generation 11 wird dasselbe Skript trotzdem zurückgewiesen.
  - Der Neuaufbau ergibt dasselbe Paket.

**Gegenprobe:**
- Mit dem Code von `3731d33` scheitern die vier Journale der Generationen 7 bis 10.
- Ohne die Doppelsuche für Generation 10 scheitert das unter `3731d33` geschriebene Journal.

## Lehre

Ein Hash über abgeleitete Inhalte ist Teil des Journalvertrags, sobald ein Eintrag ihn nennt.
Jede Änderung eines Aufgabenpakets braucht eine Generation und eine Rekonstruktion der älteren
Form. Der neue Test erkennt das künftig auch für andere Aufgabentypen, aber nur für Lagen, die in
den Fixtures vorkommen. Für FORMALIZATION_CHECK (neu in Generation 10) gibt es noch kein
historisches Journal mit Übernahme.
