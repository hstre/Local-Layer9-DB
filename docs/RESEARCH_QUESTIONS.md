# Zukünftige Forschungsfragen

Festgehaltene Fragen, für die **noch kein Versuch entwickelt** wird. Ein Eintrag ist keine
Freigabe; jeder spätere Versuch braucht einen eigenen Versuchsplan (ADR), eine Rückschau nach der
Arbeitsregel in `CLAUDE.md` und die Freigabe des Nutzers.

## FQ-1 — Wirksamkeit von Anti-Delphi bei offenen Forschungsproblemen ohne bekannte Referenz

Aufgenommen am 2026-12-17 auf Auftrag des Nutzers.

**Frage.** Verbessert der Anti-Delphi-Austausch die Ergebnisqualität auch bei tatsächlich offenen
Forschungsproblemen, für die vorab keine Referenzlösung bekannt ist?

**Warum sie offen bleibt.**
- Der Wirksamkeitstest (ADR-0008) misst an 35 Fällen mit vorab festgelegter Referenz. Für 29 von
  ihnen werden die Referenzen deterministisch nachgerechnet. Genau solche Aussagen würden im
  Betrieb nach ADR-0009 zuerst deterministisch geprüft, nicht von einer Jury.
- Wo die Jury im Betrieb gebraucht wird, also bei normativen und spekulativen Aussagen, bei
  Deutung, Formalisierung und offenen Problemen, gilt das Ergebnis von ADR-0008 nur übertragen
  (ADR-0009 §7).

**Was eine Antwort schwer macht** (festgehalten, nicht gelöst):
- **Kein Maßstab zum Zeitpunkt des Versuchs.** Ohne unabhängige Referenz darf keine scheinbar
  objektive Fehlerquote berechnet werden (Regel des Nutzers; `metrics.py`).
- Mögliche spätere Maßstäbe sind nur denkbar, nicht geprüft:
  - eine erst nachträglich bekannt werdende Lösung (Zeitversatz);
  - eine spätere deterministische Prüfung (ADR-0009);
  - dokumentierte externe Fachurteile.
- Verfahrenseigenschaften (Begründungsqualität, gefundene Einwände, Stabilität) sind keine
  Richtigkeit. DESi-Lehre: Stabilität einer Jury ist keine Richtigkeit.

**Status.** Nur festgehalten. Kein Versuchsplan, keine Fälle, keine Kosten.
