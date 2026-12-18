# ADR-0015: Datenverweise, blinde Wiederherleitung, Bedeutung getrennt vom Status

**Status:** Entwurf zur Gegenprüfung (18.12.2026, Claude).
- Umgesetzt ist nur E1a: der Hinweis auf gleiche Quelldateien. Er ist keine Regeländerung,
  wird nicht gespeichert und ändert keinen abgeleiteten Zustand.
- E1b, E2 und E3 sind **nicht umgesetzt**.

**Anlass:**
- Steffen am 18.12.2026: „Ja übernehme deine Vorschläge …“. Gemeint sind E1–E3 aus
  `research/layer9/literatur/claude-conjectures/bericht.md` §5.
- Regeländerungen werden zuerst als ADR zur Gegenprüfung vorgelegt (CLAUDE.md).

**Fest bleibt:**
- Keine automatische Zusammenführung, weder von Claims noch von Quellen.
- Ein Hinweis ist kein Merge.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

- **ADR-0003 §1:** Ähnlichkeit (`similarity_key`) darf Dubletten vorschlagen, nie
  zusammenführen. Zwei getrennte Claims sind besser als eine falsche Zusammenführung. E1a
  übernimmt das für Quellen.
- **F-19:** Ein Methodenartefakt mit gleichem sha256 erzeugt einen Hinweis, keinen Fehler. E1a
  folgt diesem Muster.
- **ADR-0002 §5:** Behauptet < dokumentiert < geprüft < reproduziert. Daraus folgt für E1b:
  Ein Datenverweis im Payload ist eine Behauptung und hebt keine Belegstufe.
- **ADR-0009 / ADR-0011:**
  - Reproduktion zeigt nur Reproduzierbarkeit.
  - Unabhängigkeit wird aus dem Journal abgeleitet (`rules.check_independence`).
  - `prior_exposure` kann Unabhängigkeit nur entfernen.
  - E2 muss sich dazwischen einordnen.
- **ADR-0005:** Für die Rubrik von E2 gibt es Commit-Reveal bereits.
- **ADR-0014 (Entwurf):** Plant ebenfalls Generation 13. Die Nummerierung ist abzustimmen
  (Frage Q1).
- **F-20/F-21:** Jede Änderung einer abgeleiteten Ausgabe braucht eine neue Generation. E3 darf
  deshalb auch die Reihenfolge im Arbeitsvorrat nicht ändern, ohne dass das versioniert ist.
- **Claude Conjectures** (Paper S. 31, 36, 37):
  - Die Bedeutung wird bedingt auf Wahrheit bewertet. Das ist die Vorlage für E3.
  - Ihre Wiederherleitung prüfte dieselbe Organisation, das Paket stellte jemand mit Kenntnis
    des Ergebnisses zusammen, der Richter war ein Modell. Das sind die Lücken, die E2 vermeiden
    soll.
- **DESi/Joni:** Nicht erneut durchsucht. Im Vergleichsbericht §0 steht, was dort gefunden wurde.

## 1. E1 Quellen und Datenverweise

**E1a (umgesetzt, `Layer9._note_same_source_file`).**
- Hat eine neue Quelle ohne DOI oder arXiv-Kennung denselben `sha256` (Groß/Klein egal) oder
  dieselbe `url` wie eine vorhandene, gibt die Engine einen Hinweis zurück: „possible duplicate
  source … NOT merged“.
- Der Hinweis wird nicht gespeichert. Journal, Cache und Arbeitsvorrat sind wie vorher, deshalb
  braucht es keine Generation.
- Die Deduplizierung über DOI/arXiv ist unverändert.
- Grenzen:
  - Gleiche Bytes heißen nicht gleiche Lesart.
  - Unter derselben URL kann eine andere Fassung liegen.
  - Deshalb wird nichts zusammengeführt. Verknüpfen oder zurückziehen bleibt Handarbeit.
- Tests: `tests/test_source_file_hint.py`.

**E1b (nicht umgesetzt).**
- **Form:** Ein optionales Feld `data_refs` am Beleg: Liste von Objekten mit genau einem von
  `accession` (Datenbank plus Kennung) oder `sha256`, optional `note`.
- **Heute schon möglich:** Die Engine speichert unbekannte Payload-Felder eines Belegs bereits
  unverändert. Strukturierte Verweise lassen sich also schon jetzt *als Konvention* angeben.
- **Was E1b ändert:**
  - Prüfung der Form: Eine falsche Form wird abgewiesen.
  - Anzeige in `query`/Paketen.
  - Abweisen verändert, was angenommen wird, und braucht deshalb eine Generation.
- **Regel:**
  - Ein Datenverweis ist *behauptet*. Er setzt kein Flag und hebt keine Belegstufe.
  - Erst eine Prüfung (`empirical_data`, `record_check`), die die Bytes gegen den Verweis
    abgleicht, macht ihn *geprüft*.

## 2. E2 Blinde Wiederherleitung (Regeländerung, nicht umgesetzt)

**Lücke:**
- *Reproduktion* heißt: gleiche Methode, gleiche Eingabe, gleiche Ausgabe.
- *Unabhängige Herleitung* heißt: ein anderes Prinzip.
- Dazwischen fehlt: die Aussage verdeckt, dieselben Daten, ein eigener Weg. Gefragt wird, ob
  jemand ohne Kenntnis der Aussage aus den Daten zu ihr kommt.

**Vorschlag:** Neue Prüfart `blind_rederivation`, aufgezeichnet mit `record_check`.

Pflichtangaben:

| Feld | Inhalt |
|---|---|
| `withheld` | Was verdeckt war: Aussage, Namen, Kennungen, Literatur … (Liste, nicht leer) |
| `packager` | Identität, die das Paket zusammengestellt hat |
| `packager_knew_result` | ja/nein, Selbstauskunft des Paketerstellers |
| `rubric_commitment` | Handle eines früheren Records, der den sha256 der Rubrik festhält. Die Rubrik ist vor dem Lauf eingefroren, mit Commit-Reveal oder Annotation. |
| `control` | Ergebnis desselben Auftrags **ohne Daten**: `recovered` / `not_recovered` |
| `judge` | Identität, die das Ergebnis gegen die Rubrik bewertet hat |
| `outcome` | `recovered` / `partial` / `not_recovered`, dazu je Rubrikteil |

Herleitender ist der Autor des Checks. Prinzipale kommen immer aus der Identitätskette, nie aus
dem Payload.

**Wirkung (Regeln, nicht Schätzungen):**

1. **Gültig als blinde Wiederherleitung** ist der Check nur, wenn alle drei Bedingungen gelten:
   - Herleitender und Richter sind jeweils andere Prinzipale als die Claim-Autoren und als der
     Paketersteller.
   - Richter und Herleitender sind verschiedene Prinzipale.
   - `rubric_commitment` liegt im Journal vor dem Check.

   Sonst bleibt der Check gespeichert und wird mit Grund als „nicht blind“ angezeigt.
2. **Kontrolle:** `control: recovered` heißt, die Aussage war ohne Daten erreichbar
   (Gedächtnis, Leck). Der Check zeigt dann nichts über die Daten.
3. **Kenntnis des Paketerstellers:** `packager_knew_result: true` hebt die Gültigkeit nicht auf.
   Es wird angezeigt, weil die Auswahl der Daten das Ergebnis begünstigen kann. Bei Claude
   Conjectures war das so.
4. **Kein Status allein:**
   - Eine gültige blinde Wiederherleitung setzt in dieser Fassung **keinen** Status und kein
     Flag. Sie wird angezeigt und vom Planer als Prüfart angeboten.
   - Ob sie später als eine Ableitungslinie in `rules.deterministic_route` zählt, ist eine
     eigene Entscheidung (Q3).
5. **Misserfolg:** `not_recovered` widerlegt nichts. Ein gescheiterter Weg ist keine Widerlegung.
6. **Kein Gütewert:** Es gibt keine Erfolgsquote über Checks. Zählungen bleiben Zählungen.

**Abgrenzung:**
- Ein Lauf mit gleichem Paket, gleichem Herleitenden und gleichem Ergebnis ist eine
  Reproduktion der Wiederherleitung, keine zweite.
- Eine Jury-Runde ist keine Wiederherleitung, weil sie die Aussage sieht.

## 3. E3 Bedeutung getrennt vom Status (nicht umgesetzt)

**Lücke:** `impact` (low/normal/high) setzt der Einreicher selbst, ohne Herkunft und ohne
Bedingung.

**Vorschlag:** Neue Operation `assess_significance` mit:
- `target` (Claim, versionsgenau);
- `rubric` (Kennung + Version + sha256);
- `value` (Stufe der Rubrik);
- `conditional_on_truth: true` (Pflicht, ausdrücklich);
- `reason`.

Der Urheber kommt aus der Identitätskette. Alle Bewertungen bleiben gespeichert.

**Regeln:**
- `rules.derive`, `tasks.derived_tasks` und Aufgabenschlüssel lesen Bedeutungen **nie**. Ein
  Test setzt beliebige Werte und prüft, dass Status, Flags und Arbeitsvorrat byte-gleich
  bleiben.
- Bewertungen werden **nicht** verdichtet (kein Maximum, kein Mittel, kein Gesamtwert).
  Anzeige je Bewertung mit Urheber.
- Eine Sortierung nach Bedeutung gibt es nur in einer getrennten Ansicht
  (`query significance`). `WORK_QUEUE.md` bleibt unverändert. Eine Sortierung dort wäre eine
  geänderte abgeleitete Ausgabe und bräuchte eine Generation (F-20).
- Selbstbewertung durch Claim-Autoren wird gespeichert und als solche angezeigt. Unabhängig ist
  sie nicht.

## 4. Generation und Übergang

E1b, E2 und E3 ändern, was angenommen wird, und brauchen deshalb eine Generation. Der Übergang
erzeugt keine Neubewertung, weil sich kein bestehender Status ändern kann. Die Gleichheit von
Status und Arbeitsvorrat vor und nach dem ersten Record der neuen Generation wird in `data/`
geprüft, wie beim Übergang auf Generation 12.

## 5. Offene Fragen an Steffen und die Gegenprüfung

- **Q1:** ADR-0014 (`join_principal`) und ADR-0015 beanspruchen beide Generation 13. Bündeln
  oder nacheinander? Vorschlag: nacheinander, in der Reihenfolge der Freigabe.
- **Q2:** E1b: Reicht die Konvention (Feld frei, heute schon speicherbar), oder soll die Form
  geprüft werden?
- **Q3:** E2: Soll eine gültige blinde Wiederherleitung später als Ableitungslinie zählen
  dürfen? Vorschlag: nein, bis eine Gegenprüfung zeigt, dass sich Kontrolle und Rubrik nicht
  aushebeln lassen.
- **Q4:** E3: Wird es gebraucht? Bei 72 Claims ist Priorisierung kein Engpass. Vorschlag:
  zurückstellen, bis der Arbeitsvorrat es verlangt.
