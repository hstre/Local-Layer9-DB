# F-29 — Dasselbe Modell wird durch eine zweite Registrierung zu einem zweiten Prinzipal

Datum: 2026-12-18.
Gefunden bei der technischen Durchsicht der Kleinflaschen-Literaturvorschläge
(`research/kleinflasche/literatur/`). Durchsicht durch Claude. Die Pakete sind von Dot.
Status: **dokumentiert, keine Regeländerung.** Eine Engine-Änderung wäre eine Regeländerung
und käme zuerst als ADR zur Gegenprüfung.

## Befund

Beide Literaturpakete registrieren Dot jeweils neu:

| Paket | `label` | `declared_model` |
|---|---|---|
| Pilot | `dot · Kleinflaschen-Literaturpilot` | `Hosted Dot; declared, genaue Modellversion nicht attestiert` |
| Nachtrag | `dot · Kleinflaschen-Literatur` | `Hosted Dot; genaue Modellversion nicht attestiert` |

Für gehostete Modelle bildet `mivp.declared_model_hash` den Modell-Hash aus dem **freien Text**
`declared_model`. Daraus folgt:

- Zwei Formulierungen ergeben zwei verschiedene `cih`.
- Nach ADR-0011 ist ein Fingerabdruck ein Prinzipal. Aus einem Modell werden so zwei
  Prinzipale.
- Die Engine gleicht eine Registrierung nur bei gleichem `label` und gleichem `cih` ab und
  verwendet dann die bestehende Identität. Hier unterscheiden sich beide Felder.

## Reproduktion

Ablauf auf einer Kopie von `data/` (Kopf `0ba027f7…`, 285 Operationen):

1. Beide Pakete nacheinander mit `tools/apply_proposal.apply` angewandt.
2. Ergebnis: Dot existiert zweimal, als I-7 (Pilot) und I-8 (Nachtrag), mit verschiedenen
   `cih`. `conflicts.same_principal(I-7, I-8)` ergibt `False`.
3. `check_extraction` auf L-143 (C-59 → Beleg, extrahiert von I-7) mit dem Urteil
   `faithful`, eingereicht über I-8.
4. Die Engine nimmt das an (Operation 331).

Dot könnte also seine eigene Extraktion als unabhängig geprüft verbuchen. Das wäre eine
künstlich erzeugte Unabhängigkeit, also genau das, was ADR-0005 §1 und ADR-0011 ausschließen
sollen. In `data/` ist nichts davon geschehen.

## Einordnung

- Es gab **keine Täuschungsabsicht**. Beide Pakete erklären sich offen als Dot und vermerken,
  dass der Prüfer ein anderer Prinzipal sein muss.
- Die Lücke liegt darin, dass die deklarierte Identität ein freier Text ist. Die Engine
  kann nicht erkennen, dass zwei Texte dasselbe Modell meinen.
- Registrieren darf nur ein Mensch (I-1). Bisher hing es aber an dessen Aufmerksamkeit, ob er
  eine zweite Registrierung desselben Modells bemerkt.
- Die vorhandene Notiz der Engine („configuration differs … new CIH“) greift nur bei
  gleichem `label`. Hier unterschied sich auch das `label`, also kam keine Notiz.
- **Rückblick:**
  - I-3 und I-4 (Claude) haben verschiedene Labels, aber denselben `declared_model`-Text. Sie
    teilen deshalb einen `cih` und sind korrekt ein Prinzipal. Das war Glück der
    Formulierung, keine Regel.
  - I-2 (ChatGPT) und Dot sind beide `openai`. Ob Dot auf demselben Modell läuft wie I-2, ist
    nicht bekannt. Die Familie ist nach Entscheidung des Projektleiters kein
    Ausschlussgrund. Die Frage bleibt offen und sollte vor einer Prüfung durch I-2 an
    Dot-Claims geklärt werden.

## Sofortige Abhilfe ohne Regeländerung

Der Nachtrag verwendet **wortgleich** dieselbe Registrierung wie der Pilot, also dasselbe
`label` und dasselbe `declared_model`. Dann meldet die Engine „identity already registered“
und gibt die bestehende Identität zurück.

Probe auf einer Kopie:

- Pilot, dann der so angepasste Nachtrag: in beiden Paketen ist Dot = I-7.
- Dieselbe `check_extraction` wird abgewiesen: `forbidden: the extraction must be checked by
  a different identity than the extractor (I-7)`.

Für Dot heißt das: Den Nachtrag in diesem einen Punkt anpassen, oder beide Pakete als **ein**
Paket mit einer Registrierung vorlegen. Gilt auch für spätere Pakete.

Für die Übernahme heißt das: Vor jeder `register_identity` eines Modells die vorhandenen
Identitäten derselben Familie ansehen.

## Mögliche Regeländerungen (nicht umgesetzt, nur zur Entscheidung)

1. **Menschliche Gleichsetzung.** Eine Verwaltungsoperation, nur für Menschen und mit
   Begründung, erklärt zwei Identitäten zu einem Prinzipal. Sie kann Unabhängigkeit nur
   entfernen, nie erzeugen, wie `prior_exposure`. Das deckt auch Fälle, die kein Text-
   abgleich findet.
2. **Hinweis bei Registrierung.** Wird ein `llm` derselben Familie unter neuem `cih`
   registriert, meldet die Engine die vorhandenen Identitäten dieser Familie. Das wäre nur
   ein Hinweis, keine Ablehnung, denn die Familie ist kein Ausschlussgrund.
3. **Kanonischer Modellname.** `declared_model` wird vom erläuternden Text getrennt, etwa
   `declared_model: "dot"` und `note: "Version nicht attestiert"`.

Option 1 wäre die einzige, die das Problem grundsätzlich schließt. Sie liegt als Entwurf vor: [ADR-0014](../ADR-0014-human-principal-join.md). Der Entwurf verbindet Option 1 mit dem Hinweis aus Option 2. Jede dieser Optionen ändert
abgeleitete Ausgaben oder Operationen und bräuchte daher eine neue Generation (F-20/F-21).
