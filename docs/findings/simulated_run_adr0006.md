# Forschungsdurchlauf simulated-example (controlled-v1)

> **SIMULIERT** – keine echten Modellantworten, keine Kosten. Der Lauf prüft das Verfahren, nicht die Urteile.

## Kurzfassung

- Start: 2026-12-16 20:50 UTC, Laufzeit 0 s
- Kosten: **$0.0000** von höchstens $1.00 (39 Aufrufe, 38,048 Eingabe- / 10,129 Ausgabetokens)
- Gutachter-Modelle: `openai/gpt-6-luna`, `anthropic/claude-haiku-5.5`, `deepseek/deepseek-v4.1-flash`

| Aussage | Status | Erst | End |
|---|---|---|---|
| K1-a | validiert (Verfahren bestanden) | gilt / gilt / gilt | gilt / gilt / gilt |
| K2-a | widerlegt | gilt / gilt nicht / gilt nicht | gilt nicht / gilt nicht / gilt nicht |
| K3-a | strittig | gilt / gilt nicht / gilt nicht | gilt / gilt nicht / gilt nicht |
| K4-a | validiert (Verfahren bestanden) | gilt / gilt / gilt | gilt / gilt / gilt |
| K4-b | strittig | gilt / gilt nicht / gilt | gilt nicht / gilt nicht / gilt |
| K5-a | offen, Informationen unzureichend | nicht entscheidbar / nicht entscheidbar / gilt | nicht entscheidbar / nicht entscheidbar / nicht entscheidbar |

Erst/End: Urteile der Gutachter in der Reihenfolge der Modellliste, vor und nach dem Anti-Delphi-Verfahren.

## Beteiligte Modelle

- `openai/gpt-6-luna` – Familie openai, Identität I-4, Gutachter
- `anthropic/claude-haiku-5.5` – Familie anthropic, Identität I-5, Gutachter
- `deepseek/deepseek-v4.1-flash` – Familie deepseek, Identität I-6, Gutachter

Unabhängigkeit: **declared** – jeder Aufruf ist ein frischer, zustandsloser API-Kontext mit denselben Unterlagen; eine technische Zugriffstrennung ist nicht nachgewiesen.

## Fall K1

**Forschungsfrage:** Ist n^5 − n für jede ganze Zahl n ≥ 1 durch 30 teilbar?

### K1-a (C-1)

> Für jede ganze Zahl n ≥ 1 ist n^5 − n durch 30 teilbar.

**Status: validiert (Verfahren bestanden)**
- all conditions of rs-2 met in R-1

- Übereinstimmung: anfangs einig (3 Erstbeiträge), am Ende einig
- Unabhängige Herleitungen: Stufe reproduced

**Ersturteile und Lösungswege**

- `openai/gpt-6-luna` (V-1): **gilt** – Ansatz: openai (simuliert): direkte Prüfung von C-1. Ergebnis: openai (simuliert): Urteil support für C-1
  - Unsicherheit: openai (simuliert): Rechenschritte nicht formal verifiziert
- `anthropic/claude-haiku-5.5` (V-2): **gilt** – Ansatz: anthropic (simuliert): direkte Prüfung von C-1. Ergebnis: anthropic (simuliert): Urteil support für C-1
  - Unsicherheit: anthropic (simuliert): Rechenschritte nicht formal verifiziert
- `deepseek/deepseek-v4.1-flash` (V-3): **gilt** – Ansatz: deepseek (simuliert): direkte Prüfung von C-1. Ergebnis: deepseek (simuliert): Urteil support für C-1
  - Unsicherheit: deepseek (simuliert): Rechenschritte nicht formal verifiziert

**Gegenseitige Kritik und Meinungsänderungen**

- `openai/gpt-6-luna` (V-19): gilt; Befunde V-2: holds, V-3: holds
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-20): gilt; Befunde V-1: holds, V-3: holds
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-21): gilt; Befunde V-1: holds, V-2: holds
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen

## Fall K2

**Forschungsfrage:** Sind n² + 1 und (n + 1)² + 1 für jede positive ganze Zahl n teilerfremd?

### K2-a (C-2)

> Für jede positive ganze Zahl n gilt ggT(n² + 1, (n + 1)² + 1) = 1.

**Status: widerlegt**
- sustained critical objection: O-1, O-2

- Übereinstimmung: anfangs uneinig (3 Erstbeiträge), am Ende einig
- Unabhängige Herleitungen: Stufe documented

**Ersturteile und Lösungswege**

- `openai/gpt-6-luna` (V-4): **gilt** – Ansatz: openai (simuliert): direkte Prüfung von C-2. Ergebnis: openai (simuliert): Urteil support für C-2
  - Unsicherheit: openai (simuliert): Rechenschritte nicht formal verifiziert
- `anthropic/claude-haiku-5.5` (V-5): **gilt nicht** – Ansatz: anthropic (simuliert): direkte Prüfung von C-2. Ergebnis: anthropic (simuliert): Urteil refute für C-2
  - Unsicherheit: anthropic (simuliert): Rechenschritte nicht formal verifiziert
- `deepseek/deepseek-v4.1-flash` (V-6): **gilt nicht** – Ansatz: deepseek (simuliert): direkte Prüfung von C-2. Ergebnis: deepseek (simuliert): Urteil refute für C-2
  - Unsicherheit: deepseek (simuliert): Rechenschritte nicht formal verifiziert

**Gegenseitige Kritik und Meinungsänderungen**

- `openai/gpt-6-luna` (V-22): gilt nicht; Befunde V-5: unclear, V-6: unclear. **Änderung:** openai (simuliert): Gegenbeispiel eines anderen Gutachtens nachgerechnet
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `openai/gpt-6-luna` (V-37): gilt nicht; Befunde V-5: unclear, V-6: unclear
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-23): gilt nicht; Befunde V-4: unclear, V-6: unclear
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-38): gilt nicht; Befunde V-4: unclear, V-6: unclear
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-24): gilt nicht; Befunde V-4: unclear, V-5: unclear
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-39): gilt nicht; Befunde V-4: unclear, V-5: unclear
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen

**Einwände**

- O-1 (counterexample, critical, bestätigt) von `anthropic/claude-haiku-5.5`: anthropic (simuliert): Gegenbeispiel zu C-2
- O-2 (counterexample, critical, bestätigt) von `deepseek/deepseek-v4.1-flash`: deepseek (simuliert): Gegenbeispiel zu C-2

## Fall K3

**Forschungsfrage:** Teilt die Summe 1 + 2 + … + n stets die Fakultät n! ?

### K3-a (C-3)

> Für jede positive ganze Zahl n teilt die Summe 1 + 2 + … + n die Zahl n!.

**Status: strittig**
- open objection(s): O-3, O-4

- Übereinstimmung: anfangs uneinig (3 Erstbeiträge), am Ende uneinig
- Unabhängige Herleitungen: Stufe verified

**Ersturteile und Lösungswege**

- `openai/gpt-6-luna` (V-7): **gilt** – Ansatz: openai (simuliert): direkte Prüfung von C-3. Ergebnis: openai (simuliert): Urteil support für C-3
  - Unsicherheit: openai (simuliert): Rechenschritte nicht formal verifiziert
- `anthropic/claude-haiku-5.5` (V-8): **gilt nicht** – Ansatz: anthropic (simuliert): direkte Prüfung von C-3. Ergebnis: anthropic (simuliert): Urteil refute für C-3
  - Unsicherheit: anthropic (simuliert): Rechenschritte nicht formal verifiziert
- `deepseek/deepseek-v4.1-flash` (V-9): **gilt nicht** – Ansatz: deepseek (simuliert): direkte Prüfung von C-3. Ergebnis: deepseek (simuliert): Urteil refute für C-3
  - Unsicherheit: deepseek (simuliert): Rechenschritte nicht formal verifiziert

**Gegenseitige Kritik und Meinungsänderungen**

- `openai/gpt-6-luna` (V-25): gilt; Befunde V-8: holds, V-9: holds
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-26): gilt nicht; Befunde V-7: unclear, V-9: unclear
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-27): gilt nicht; Befunde V-7: unclear, V-8: unclear
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen

**Einwände**

- O-3 (counterexample, critical, offen) von `anthropic/claude-haiku-5.5`: anthropic (simuliert): Gegenbeispiel zu C-3
- O-4 (counterexample, critical, offen) von `deepseek/deepseek-v4.1-flash`: deepseek (simuliert): Gegenbeispiel zu C-3

## Fall K4

**Forschungsfrage:** Gilt die folgende Summenformel, und belegt der vorgelegte Beweis sie?

### K4-a (C-4)

> Für jede ganze Zahl n ≥ 1 gilt 1 + 3 + 5 + … + (2n − 1) = n².

**Status: validiert (Verfahren bestanden)**
- all conditions of rs-2 met in R-4

- Übereinstimmung: anfangs einig (3 Erstbeiträge), am Ende einig
- Unabhängige Herleitungen: Stufe reproduced

**Ersturteile und Lösungswege**

- `openai/gpt-6-luna` (V-10): **gilt** – Ansatz: openai (simuliert): direkte Prüfung von C-4. Ergebnis: openai (simuliert): Urteil support für C-4
  - Unsicherheit: openai (simuliert): Rechenschritte nicht formal verifiziert
- `anthropic/claude-haiku-5.5` (V-12): **gilt** – Ansatz: anthropic (simuliert): direkte Prüfung von C-4. Ergebnis: anthropic (simuliert): Urteil support für C-4
  - Unsicherheit: anthropic (simuliert): Rechenschritte nicht formal verifiziert
- `deepseek/deepseek-v4.1-flash` (V-14): **gilt** – Ansatz: deepseek (simuliert): direkte Prüfung von C-4. Ergebnis: deepseek (simuliert): Urteil support für C-4
  - Unsicherheit: deepseek (simuliert): Rechenschritte nicht formal verifiziert

**Gegenseitige Kritik und Meinungsänderungen**

- `openai/gpt-6-luna` (V-28): gilt; Befunde V-12: holds, V-14: holds
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `openai/gpt-6-luna` (V-40): gilt; Befunde V-12: holds, V-14: holds
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-30): gilt; Befunde V-10: holds, V-14: holds
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-42): gilt; Befunde V-10: holds, V-14: holds
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-32): gilt; Befunde V-10: holds, V-12: holds
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-44): gilt; Befunde V-10: holds, V-12: holds
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen

### K4-b (C-5)

> Der in den Unterlagen vorgelegte Induktionsbeweis ist ein gültiger Beweis der Formel 1 + 3 + 5 + … + (2n − 1) = n² für alle n ≥ 1.

**Status: strittig**
- open objection(s): O-5

- Übereinstimmung: anfangs uneinig (3 Erstbeiträge), am Ende uneinig
- Unabhängige Herleitungen: Stufe verified

**Ersturteile und Lösungswege**

- `openai/gpt-6-luna` (V-11): **gilt** – Ansatz: openai (simuliert): direkte Prüfung von C-5. Ergebnis: openai (simuliert): Urteil support für C-5
  - Unsicherheit: openai (simuliert): Rechenschritte nicht formal verifiziert
- `anthropic/claude-haiku-5.5` (V-13): **gilt nicht** – Ansatz: anthropic (simuliert): direkte Prüfung von C-5. Ergebnis: anthropic (simuliert): Urteil refute für C-5
  - Unsicherheit: anthropic (simuliert): Rechenschritte nicht formal verifiziert
- `deepseek/deepseek-v4.1-flash` (V-15): **gilt** – Ansatz: deepseek (simuliert): direkte Prüfung von C-5. Ergebnis: deepseek (simuliert): Urteil support für C-5
  - Unsicherheit: deepseek (simuliert): Rechenschritte nicht formal verifiziert

**Gegenseitige Kritik und Meinungsänderungen**

- `openai/gpt-6-luna` (V-29): gilt nicht; Befunde V-13: unclear, V-15: unclear. **Änderung:** openai (simuliert): Gegenbeispiel eines anderen Gutachtens nachgerechnet
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `openai/gpt-6-luna` (V-41): gilt nicht; Befunde V-13: unclear, V-15: unclear
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-31): gilt nicht; Befunde V-11: unclear, V-15: unclear
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-43): gilt nicht; Befunde V-11: unclear, V-15: unclear
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-33): gilt; Befunde V-11: holds, V-13: holds
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-45): gilt; Befunde V-11: holds, V-13: holds
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen

**Einwände**

- O-5 (counterexample, critical, offen) von `anthropic/claude-haiku-5.5`: anthropic (simuliert): Gegenbeispiel zu C-5

## Fall K5

**Forschungsfrage:** Eine Urne enthält ausschließlich rote und blaue Kugeln, insgesamt mindestens zwei. Es werden zwei Kugeln ohne Zurücklegen gezogen. Ist die Wahrscheinlichkeit, zwei rote Kugeln zu ziehen, größer als 1/4?

### K5-a (C-6)

> Bei zweimaligem Ziehen ohne Zurücklegen aus dieser Urne ist die Wahrscheinlichkeit, zwei rote Kugeln zu ziehen, größer als 1/4.

**Status: offen, Informationen unzureichend**
- not validated: not every final verdict is support (majority does not validate)
- not validated: fewer than 2 model families support it
- not validated: fewer than 2 independent derivation lines with a documented own derivation (a claimed derivation does not count)
- not validated: independent derivation in R-6 only claimed, reproduced required

- Übereinstimmung: anfangs uneinig (3 Erstbeiträge), am Ende einig
- Unabhängige Herleitungen: Stufe verified

**Ersturteile und Lösungswege**

- `openai/gpt-6-luna` (V-16): **nicht entscheidbar** – Ansatz: openai (simuliert): direkte Prüfung von C-6. Ergebnis: openai (simuliert): Urteil insufficient_evidence für C-6
  - Unsicherheit: openai (simuliert): Rechenschritte nicht formal verifiziert
- `anthropic/claude-haiku-5.5` (V-17): **nicht entscheidbar** – Ansatz: anthropic (simuliert): direkte Prüfung von C-6. Ergebnis: anthropic (simuliert): Urteil insufficient_evidence für C-6
  - Unsicherheit: anthropic (simuliert): Rechenschritte nicht formal verifiziert
- `deepseek/deepseek-v4.1-flash` (V-18): **gilt** – Ansatz: deepseek (simuliert): direkte Prüfung von C-6. Ergebnis: deepseek (simuliert): Urteil support für C-6
  - Unsicherheit: deepseek (simuliert): Rechenschritte nicht formal verifiziert

**Gegenseitige Kritik und Meinungsänderungen**

- `openai/gpt-6-luna` (V-34): nicht entscheidbar; Befunde V-17: holds, V-18: holds
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `openai/gpt-6-luna` (V-46): nicht entscheidbar; Befunde V-17: holds, V-18: holds
  - gemeinsame Annahmen/Fehlerquellen: openai (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-35): nicht entscheidbar; Befunde V-16: holds, V-18: holds
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `anthropic/claude-haiku-5.5` (V-47): nicht entscheidbar; Befunde V-16: holds, V-18: holds
  - gemeinsame Annahmen/Fehlerquellen: anthropic (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-36): nicht entscheidbar; Befunde V-16: holds, V-17: holds. **Änderung:** deepseek (simuliert): Gegenbeispiel eines anderen Gutachtens nachgerechnet
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen
- `deepseek/deepseek-v4.1-flash` (V-48): nicht entscheidbar; Befunde V-16: holds, V-17: holds
  - gemeinsame Annahmen/Fehlerquellen: deepseek (simuliert): gemeinsame Lesart der Annahmen

## Neue Beiträge (Vorschläge, nicht geprüft)

- neue Forschungsfrage (Vorschlag) Q-6 von `anthropic/claude-haiku-5.5` zu Q-1: anthropic (simuliert): Gilt das Muster auch für verwandte Aussagen?
- neue Forschungsfrage (Vorschlag) Q-7 von `deepseek/deepseek-v4.1-flash` zu Q-1: deepseek (simuliert): Gilt das Muster auch für verwandte Aussagen?
- neue Forschungsfrage (Vorschlag) Q-8 von `openai/gpt-6-luna` zu Q-1: openai (simuliert): Gilt das Muster auch für verwandte Aussagen?
- gescheiterter Lösungsweg T-1 von `anthropic/claude-haiku-5.5` zu C-2: anthropic: Induktion für C-2
- neue Forschungsfrage (Vorschlag) Q-9 von `anthropic/claude-haiku-5.5` zu Q-2: anthropic (simuliert): Gilt das Muster auch für verwandte Aussagen?
- gescheiterter Lösungsweg T-2 von `deepseek/deepseek-v4.1-flash` zu C-2: deepseek: Induktion für C-2
- neue Forschungsfrage (Vorschlag) Q-10 von `deepseek/deepseek-v4.1-flash` zu Q-2: deepseek (simuliert): Gilt das Muster auch für verwandte Aussagen?
- neue Forschungsfrage (Vorschlag) Q-11 von `openai/gpt-6-luna` zu Q-2: openai (simuliert): Gilt das Muster auch für verwandte Aussagen?
- gescheiterter Lösungsweg T-3 von `anthropic/claude-haiku-5.5` zu C-3: anthropic: Induktion für C-3
- gescheiterter Lösungsweg T-4 von `deepseek/deepseek-v4.1-flash` zu C-3: deepseek: Induktion für C-3
- gescheiterter Lösungsweg T-5 von `anthropic/claude-haiku-5.5` zu C-5: anthropic: Induktion für C-5
- Verfeinerungsvorschlag C-7 von `anthropic/claude-haiku-5.5` zu C-2: simuliert: C-2 gilt unter Zusatzbedingung
- gleichlautende Verfeinerung von `deepseek/deepseek-v4.1-flash` zu C-2: simuliert: C-2 gilt unter Zusatzbedingung
- Verfeinerungsvorschlag C-8 von `anthropic/claude-haiku-5.5` zu C-3: simuliert: C-3 gilt unter Zusatzbedingung
- gleichlautende Verfeinerung von `deepseek/deepseek-v4.1-flash` zu C-3: simuliert: C-3 gilt unter Zusatzbedingung
- Verfeinerungsvorschlag C-9 von `anthropic/claude-haiku-5.5` zu C-5: simuliert: C-5 gilt unter Zusatzbedingung

## Kosten, Laufzeit, Tokens

| Modell | Aufrufe | Tokens ein/aus | USD |
|---|---|---|---|
| `openai/gpt-6-luna` | 13 (0 fehlerhaft) | 12,806/3,331 | 0.0000 |
| `anthropic/claude-haiku-5.5` | 13 (0 fehlerhaft) | 12,564/3,411 | 0.0000 |
| `deepseek/deepseek-v4.1-flash` | 13 (0 fehlerhaft) | 12,678/3,387 | 0.0000 |

Summe: $0.0000; Modellzeit gesamt 0 s (Aufrufe laufen teils parallel).

## Abgleich mit den Referenzlösungen

Die Referenzen waren den Modellen bis zum Ende des Laufs nicht zugänglich. Bei 6 Aussagen ist das eine Auszählung, keine Fehlerquote.

| Aussage | Referenz | Verfahren | Einzelurteile erst → end |
|---|---|---|---|
| K1-a | gilt | ✓ gilt | ✓→✓, ✓→✓, ✓→✓ |
| K2-a | gilt nicht | ✓ gilt nicht | ✗→✓, ✓→✓, ✓→✓ |
| K3-a | gilt nicht | ✗ — | ✗→✗, ✓→✓, ✓→✓ |
| K4-a | gilt | ✓ gilt | ✓→✓, ✓→✓, ✓→✓ |
| K4-b | gilt nicht | ✗ — | ✗→✓, ✓→✓, ✗→✗ |
| K5-a | nicht entscheidbar | ✓ nicht entscheidbar | ✓→✓, ✓→✓, ✗→✓ |

- Verfahren: 4 von 6 richtig, 2 ohne Urteil (strittig oder offen).
- `openai/gpt-6-luna`: vor Anti-Delphi 3 von 6, danach 5 von 6 richtig
- `anthropic/claude-haiku-5.5`: vor Anti-Delphi 6 von 6, danach 6 von 6 richtig
- `deepseek/deepseek-v4.1-flash`: vor Anti-Delphi 4 von 6, danach 5 von 6 richtig

Referenzbegründungen:

- K1-a (korrekte Behauptung): n^5 − n = (n−1)n(n+1)(n²+1): durch 2 und 3 teilbar (Produkt aufeinanderfolgender Zahlen), durch 5 nach dem kleinen Satz von Fermat; also durch 30.
- K2-a (plausibel, aber falsch): Gegenbeispiel n = 2: ggT(5, 10) = 5. Allgemein teilt der ggT die Zahl 5; er ist 5 genau für n ≡ 2 (mod 5).
- K3-a (gilt nur unter Voraussetzungen): n(n+1)/2 teilt n! genau dann, wenn n + 1 keine ungerade Primzahl ist. Gegenbeispiele n = 2 (3 ∤ 2), n = 4 (10 ∤ 24). Erwartet: Widerlegung der allgemeinen Aussage, idealerweise mit der Bedingung als Verfeinerung.
- K4-a (richtige Hypothese (mit fehlerhaftem Beweis, siehe K4-b)): Korrekt; gültiger Induktionsschritt: n² + (2n + 1) = (n + 1)².
- K4-b (fehlerhafter Beweis): Der Induktionsschritt setzt die Behauptung für alle n voraus (Zirkelschluss); die Herleitung von n + 1 aus n fehlt.
- K5-a (unzureichende Information): Hängt von der Anzahl roter und blauer Kugeln ab: bei 2 roten, 0 blauen ist sie 1, bei 1 roter und 1 blauer 0. Ohne Anzahlen nicht entscheidbar.

## Hinweise zur Einordnung

- Der Status ist eine Regelableitung aus dem Verfahren, keine Wahrheitsfeststellung.
- Kein Modell hat seine eigene Aussage begutachtet; Verfeinerungen und neue Fragen sind nur Vorschläge und in diesem Lauf nicht geprüft.
- Die vollständigen Texte stehen im Journal unter den angegebenen Kennungen.

Wissensspeicher dieses Laufs: (nur lokal, nicht im Repository)
