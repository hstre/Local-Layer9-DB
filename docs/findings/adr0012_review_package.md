# Gegenreview-Paket ADR-0012 (Tätigkeitsnachweis, Overclaiming, Dashboard)

Für die unabhängige Gegenprüfung, z. B. durch ChatGPT.
- Es wird nichts freigegeben.
- Es gibt keine produktiven Daten.
- Alles ist synthetisch.

## Was zu prüfen ist

**Repository:** `hstre/Local-Layer9-DB`, Branch `claude/sleepy-galileo-91n3x2`.

**Commits:**

| Commit | Inhalt |
|---|---|
| `35614b9` | ADR-0012 |
| `697a12b` | Tätigkeitsjournal |
| `d9c8ad3` | Dashboard |
| neuester | Dokumentation |

**Dateien:**
- `docs/ADR-0012-activity-evidence.md`: Entscheidung, Grenzen, offene Fragen in §5,
  Umsetzung in §6;
- `src/layer9db/activity.py`: Journal, Schreibrechte, Abdeckung, Urteile, Export;
- `src/layer9db/site.py` mit `site_page.html`: statische Seite;
- `tests/test_activity.py` und `tests/test_site.py`;
- `research/activity_demo/public/index.html`: im Browser öffnen.

**Lokal prüfen:** `pip install -e ".[dev]" && pytest && ruff check .` Erwartet: 488 Tests grün.

## Konkrete Prüffragen

1. **Selbstausstellung.** Kann ein Teilnehmer auf irgendeinem Weg ein `observed`-Ereignis über
   sich selbst erzeugen? Mögliche Wege:
   - über `actor`;
   - über `participant`;
   - über einen eigenen Werkzeug-Handle mit gleicher `cih`;
   - über eine von Hand angehängte Journalzeile.
2. **„Widerlegt“.**
   - Gibt es einen Fall, in dem `widerlegt` entsteht, obwohl die Arbeit über einen
     unbeobachteten Weg erfolgt sein kann?
   - Bedingung: Teilnehmer `observed_only`, Kanal in *allen* seiner Sitzungen vollständig,
     Ereignisse vor der Behauptung.
3. **Doppelzählung.** Sind Überlappungen, Wiederholungen und mehrere Teilnehmer korrekt
   vereinigt? Ist eine Prozentangabe ohne bekannte Größe ausgeschlossen?
4. **Versionen und Ersatzquellen.** Zählen veraltete Versionen, Zusammenfassungen oder
   Suchtreffer irgendwo als Abdeckung?
5. **Leck über die öffentliche Ansicht.**
   - Kann man aus der öffentlichen `data.json` oder `index.html` ableiten, dass es zu einem
     Claim in blinder Runde Tätigkeit gibt? Mögliche Wege: Zählungen, Nummernlücken,
     Zeitstempel, Beobachterliste, Ressourcenliste, Urteilszahlen, „letztes Ereignis“.
   - Test 11 vergleicht byte-genau. Fehlt ein Kanal, den der Test nicht abdeckt?
6. **Positivliste.** Enthält `PUBLIC_FIELDS` ein Feld, das nicht öffentlich sein sollte?
   Teilnehmer-Handles und Modellfamilien sind enthalten, weil sie in `data/` schon öffentlich
   sind.
7. **Selbstkorrektur.** Bleiben das Original und die Korrektur beide erhalten und bewertet?
   Ist eine Korrektur fremder Behauptungen ausgeschlossen?
8. **Kein Score.** Gibt es irgendwo eine Quote, einen Gesamtwert oder eine implizite
   Sanktion?
9. **Determinismus.** Liefert der Rebuild identische Ansichten? Hängen die Urteile von etwas
   anderem ab als von beiden Journalen?
10. **Haupt-Journal unberührt.** Gibt es einen Schreibpfad ins Haupt-Journal, eine
    Statusänderung oder eine Generationsänderung? Erwartet: nein.

## Bekannte Grenzen (nicht als Befund melden, außer sie sind falsch beschrieben)

- Die Identität des Beobachters ist im Vertrauensmodus erklärt, nicht signiert.
- „Bearbeitet“ ist nur über ein Ergebnis belegbar. Es wird nie als vollständig erfasst
  gewertet.
- Die Seite ist periodisch, nicht in Echtzeit.
- Es gibt noch keinen echten Beobachter.

## Zur Entscheidung durch den Projektleiter (ADR-0012 §5)

1. Speicherort produktiver Tätigkeitsdaten. Vorschlag: privates Repo, öffentlich nur der
   Export.
2. Lesart „gelesen = höchstens ausgeliefert“.
3. Wer bestätigt die Vollständigkeit eines Kanals? Vorschlag: ein Mensch bei
   `register_observer`. Der Teilnehmermodus `observed_only` wird im Auftrag erklärt.
4. Öffentliche Felder (`PUBLIC_FIELDS`).
5. Erster echter Beobachter: der Forschungs-Harness und der Reproduktions-Workflow.
