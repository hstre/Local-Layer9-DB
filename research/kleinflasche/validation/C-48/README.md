# Validierung C-48 · Arbeitspaket

Stand: 2026-12-17, Journal `data/` mit 282 Operationen. Keine kostenpflichtigen Modellaufrufe.
Alles hier sind **Vorschläge und Aufgabenpakete**. In `data/` kommt nichts ohne Freigabe des
Projektleiters.

## Der Claim

> **C-48:** Eine einzelne Spiegelung mit intrinsisch ungerader Dreiform liefert (28,−28,0).
> Geltungsbereich und Annahme A-9: Beispiel IV §5 ohne Zusatztorus, neun transversale
> Richtungen, interner Nullimpuls, Reihenfolge Metrik, Dreiform, Gravitino.

- Quelle: `Two-Photons-IV.tex`, Zeilen 206–218 (Beleg E-49, Link L-98), Commit `0cf3173`.
- Status: `unchecked`. Die Liste der fehlenden Glieder steht in `status_json`.

## Was vorhanden ist

| Prüfung | Methode | Autor | Stand |
|---|---|---|---|
| U-1 | M-1, Charaktere aus Eigenwerten (`path_a_characters.py`) | I-3 (Claude) | documented, nicht reproduziert |
| U-2 | M-2, explizite Matrizen (`path_b_matrices.py`) | I-3 (Claude) | documented, nicht reproduziert |
| U-9 | M-3, direkte Zählung (`chatgpt/count.py`) | I-2 (ChatGPT, auch Claim-Autor) | documented, nicht reproduziert |

**Erneuter Lauf am 2026-12-17 durch Claude.**
- Alle drei Skripte liefern byte-gleich die eingetragenen Ausgabe-Hashes.
- Das ist **keine** Reproduktion im Sinne von Layer 9, weil Claude Autor von U-1 und U-2 ist.
- Es zeigt nur, dass ein CI-Lauf sinnvoll ist.

**Rechnung von Hand** (`docs/findings/kleinflasche_validierung_C48-C51.md` §1.3):
- tr Sym²₀ = (49+9)/2 − 1 = 28;
- tr Λ³ = (343 − 3·7·9 + 2·7)/6 = 28, mit det g = −1 also −28;
- Gravitino 0, weil tr Γ₁ = 0 und die Gamma-Kontraktion äquivariant und surjektiv ist.

Das ist eine Gegenrechnung durch einen vorbefassten Teilnehmer, keine unabhängige Bestätigung.

## Was für `validated` fehlt (deterministischer Weg, ADR-0011)

| # | Schritt | Wer | Paket |
|---|---|---|---|
| 1 | Annahme von C-48 und A-9 (Verwaltung) | nur der Mensch (I-1) | Entscheidung |
| 2 | Extraktionsprüfung L-98 | ein drittes Modell, nicht ChatGPT | `prompts/01_extraktion.md` |
| 3 | Reproduktion U-1, U-2, U-9 | CI-Werkzeugidentität | Workflow `kleinflasche-reproduce` |
| 4 | Methodenprüfung M-1, M-2, M-3 | ein drittes Modell, nicht der Methodenautor | `prompts/04_methodenpruefung.md` |
| 5 | Formalisierungsprüfung U-1, U-2, U-9 | ein drittes Modell | `prompts/02_formalisierung.md` |
| 6 | **zwei unabhängige Herleitungswege** von Prinzipalen, die nicht vorbefasst sind | dritte und vierte Partei | `prompts/03_unabhaengige_herleitung.md` |

**Zu Schritt 6:**
- Claude und ChatGPT sind vorbefasst. Ihre Prüfungen zählen nicht als unabhängige Wege, auch nach
  den Schritten 3 bis 5 nicht.
- Für `validated` braucht C-48 deshalb zwei neue Herleitungen. Sie müssen von verschiedenen,
  nicht vorbefassten Prinzipalen stammen, mit verschiedenen Methoden und Skripten. Jede muss
  selbst die Schritte 3 bis 5 durchlaufen.
- **Ausnahme:** ein maschinengeprüfter formaler Beweis (z. B. Lean) mit unabhängig bestätigter
  Formalisierung.

**Realistische Folge:**
- Die Schritte 1 bis 5 machen die vorhandenen Prüfungen belastbar. Sie führen aber nicht allein
  zu `validated`.
- Der Engpass sind unabhängige Herleitungen durch Modelle, die die Arbeit noch nicht gesehen
  haben.

## Wer was übernehmen kann (kostenlos über Chat)

| Schritt | Ausgeschlossen | Geeignet |
|---|---|---|
| 2, 4, 5 | ChatGPT bei 2 und 5 und bei M-3; Claude überall | ein Modell, das nicht vorbefasst ist (z. B. Gemini, Mistral, DeepSeek, Llama über deren Chat) |
| 6 | Claude, ChatGPT; wer 4 erledigt hat | zwei verschiedene, bisher unbeteiligte Modelle, je in einer neuen Unterhaltung |

**Rücklauf:**
- Die Antworten bitte unverändert hier einfügen.
- Claude wandelt sie in einen Vorschlag um, je Modell mit einer eigenen erklärten Identität. Die
  Identität registriert der Mensch.
- Urteile werden nicht verändert.
- Selbstauskünfte zum Arbeitsnachweis werden als solche übernommen.
- Ein Programm aus Schritt 6 wird im CI-Lauf ausgeführt, bevor es als Prüfung eingetragen wird.

## Reproduktion (Schritt 3)

- **Workflow:** `.github/workflows/kleinflasche-reproduce.yml`. Nur manueller Start, kein
  Modell, kein Geheimnis.
- **Was er tut:** Er führt die Skripte der Prüfungen auf einem frischen GitHub-Runner aus. Dann
  legt er unter `research/kleinflasche/validation/reproduction/run-<id>/` einen Vorschlag ab:
  - `proposal.json`;
  - die Ausgaben;
  - einen Probelauf.
- **Was der Vorschlag enthält:**
  - die Registrierung der Werkzeugidentität durch I-1;
  - je Prüfung ein `record_check` mit `reproduces`.
- **Werkzeug:** `tools/reproduction_proposal.py`.
- **Was eine Reproduktion zeigt:** Reproduzierbarkeit, sonst nichts.
