# ADR-0011 — Deterministischer Validierungsweg und Unabhängigkeit je Prinzipal

Status: **Entwurf zur Gegenprüfung, nicht umgesetzt.** Datum: 2026-12-17.
Anlass: Auftrag „Erste Validierung der Kleinflaschen-Claims C-48 bis C-51“, Punkte 5 und 6.
Befunde: `docs/findings/kleinflasche_validierung_C48-C51.md`.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

**Gefunden:**
- **ADR-0001:** `validated` heißt „Verfahren bestanden“, nicht „wahr“.
- **ADR-0005 §1:** Vorbefassung macht Gutachten `contaminated`. Das gilt nur für Gutachten,
  Einwände, Belege und Widersprüche, nicht für Prüfungen.
- **ADR-0009:**
  - Regel 1: ein nachgeprüftes Gegenbeispiel widerlegt ohne Jury.
  - P3: FORMALLY_VERIFIED zählt als *eine* Linie, nur unter `status_logic` 3.
  - §10: „Unabhängigkeit ist erklärt.“
  - Tabelle §3, Regel 4: „kein Ort für ‚formal bewiesen‘“.
- **ADR-0010:**
  - Der Planer macht den deterministischen Weg primär.
  - REVIEW_ROUND ist nur ein Angebot.
  - F-11 bis F-15b zeigen: Regeln gehören in eine gemeinsame Funktion, nicht in einen Lesepfad.
- **DESi** (ADR-0009 §1): Die Stabilität einer Jury ist keine Richtigkeit.

**Nicht gefunden:**
- eine frühere Behandlung „mehrere Handles, ein Modell“;
- ein früherer deterministischer Weg zu `validated`.

Die beiden Claude-Identitäten I-3 und I-4 mit gleicher `cih` zeigen, dass der Fall schon real
vorliegt.

## 1. Befunde

**J · Jury-Zwang.**
- `validated` setzt eine abgeschlossene Begutachtungsrunde voraus.
- Ein formal verifizierter, reproduzierter und treu formalisierter Claim kommt ohne Runde nicht
  über `unchecked` hinaus.
- Ein nachgeprüfter Beweis validiert also nicht ohne Jury, ein nachgeprüftes Gegenbeispiel
  widerlegt aber ohne Jury.
- Für C-48 bis C-50 bietet der Planer keine Runde an. Es gibt dort keinen erreichbaren Weg zu
  `validated`.

**F-16 · Unabhängigkeit je Handle.**
- Alle Unabhängigkeitsregeln vergleichen Handles:
  - `_independent_examiner`;
  - `examine_method`;
  - die Reproduktion;
  - `claim_authors`.
- Dasselbe Modell unter neuem Handle gilt als unabhängig.
- Auf Kopien des Journals nachgewiesen:
  - Eine neue ChatGPT-Identität bestätigt die Formalisierung eines Claims, den ChatGPT (I-2)
    extrahiert hat.
  - Claude als I-4 prüft die Methode M-1, die Claude als I-3 geschrieben hat.
- Im öffentlichen Journal ist beides nicht geschehen.

**F-17 · Vorbefassung bei Prüfungen unsichtbar.**
- Eine Prüfung mit erklärter Vorbefassung steht nur als Text im Journal (`limits`,
  `description`).
- Folge 1: Der Planer zählt sie als unabhängige Linie. INDEPENDENT_DERIVATION für C-48 bis C-51
  ist nach U-9 bis U-12 verschwunden.
- Folge 2: `prior_involvement` kennt keine Prüfungen. Ein Prüfungsautor begutachtet später
  „uncontaminated“.

**F-18 · Keine Aufgabe für die Bestätigung einer Formalisierung.**
- `check_formalization` ist für FORMALLY_VERIFIED notwendig.
- Der Arbeitsvorrat leitet dafür aber keine Aufgabe ab.

## 2. Entscheidung (Vorschlag)

### E1 Unabhängigkeit je Prinzipal (Generation 10)

Ein **Prinzipal** ist die Klasse von Identitäten, die nicht als voneinander unabhängig gelten
dürfen:
- Identitäten mit gleicher `cih`;
- Identitäten, die ein Mensch durch die neue Verwaltungsoperation `same_principal` verbindet;
  diese Operation verbindet nur und kann nie trennen.

Es gilt eine gemeinsame Funktion, `conflicts.principal(conn, identity)`. Sie gilt für:
- Ausschluss der Claim-Autoren;
- Methodenprüfung;
- Formalisierungs- und Zeugenprüfung;
- Reproduktion;
- Prüfaufgaben und Begutachtungsrunden.

Ab Generation 10 lehnt das Engine eine Operation ab, wenn der Prinzipal ausgeschlossen ist.
Ältere Journale laufen unverändert nach.

**Folgen für den heutigen Bestand:**
- I-3 und I-4 sind ein Prinzipal.
- Für I-2 und eine spätere ChatGPT-Identität mit anderer `cih` braucht es `same_principal` durch
  den Menschen. Eine erklärte Identität kann die Modellgleichheit nicht beweisen. Die
  Verbindung ist die vorsichtige Richtung.

### E2 Vorbefassung aus dem Journal, nicht aus der Erklärung

- **Herleitung aus dem Journal:** Eine Prüfung gilt als *nicht unabhängig*, wenn ihr Prinzipal
  vor ihrem Eintrag am Claim beteiligt war. Beteiligt heißt:
  - Autor des Claims;
  - Autor einer früheren Prüfung oder Methode für ihn;
  - Gutachter, Einwender, Belegsteller.
- **Erklärung nur in eine Richtung:** Ein optionales Feld `prior_exposure` (Liste von Handles)
  kann eine Prüfung zusätzlich als vorbefasst markieren. Es kann sie nie unabhängig machen.
- **Begutachtung:** `prior_involvement` nimmt Prüfungs- und Methodenautoren auf. Ihre Gutachten
  gelten dann als `contaminated` (ADR-0005).
- **Planer:** INDEPENDENT_DERIVATION bleibt bestehen, bis eine haltende Prüfung einer
  unabhängigen Prüfung (im Sinn von E2) vorliegt.
- **Wirkung heute:** Die vier Aufgaben für C-48 bis C-51 kehren zurück. I-2 ist Claim-Autor, und
  U-9 bis U-12 kamen nach U-1 bis U-8.

### E3 Aufgabe FORMALIZATION_CHECK

- **Ableitung:** je Primärprüfung mit Formalisierung und ohne `faithful`-Bestätigung.
- **Ergebnis:** RESULT_OPS ist `{check_formalization}`.
- **Ausgeschlossen:** der Prinzipal des Prüfungsautors, des Claim-Autors und des
  Formalisierungstextes. Der letzte ist bei wörtlich übernommenem Text der ursprüngliche Autor;
  das erkennt der Planer am Hash.

### E4 Deterministischer Validierungsweg (`status_logic` 4, neues Regelwerk)

Ein nicht-empirischer Claim ist **ohne Begutachtungsrunde** `validated`, wenn alle folgenden
Bedingungen erfüllt sind. Alle sind regelbasiert aus dem Journal abgeleitet.

**Grundlagen:**
1. Der Claim ist angenommen und hat mindestens eine aktive Annahme.
2. Er ist treu extrahiert: EXTRACTION_VERIFIED, durch einen Prinzipal unabhängig von den
   Claim-Autoren. Dies gilt, wenn der Claim aus einer Quelle stammt.

**Verifizierende Prüfungen:**

3. Mindestens **zwei verifizierende Prüfungen** (FORMALLY_VERIFIED nach ADR-0009/0010). Jede
   davon:
   - ist von formaler Art mit Geltungsbereich `general`;
   - ist durch einen anderen Prinzipal reproduziert;
   - hat eine Methode, deren Eignung ein anderer Prinzipal als der Methodenautor geprüft hat;
   - hat eine Formalisierung, die ein Prinzipal unabhängig von Prüfungs- und Claim-Autor als
     treu bestätigt hat.
4. Die beiden Prüfungen stammen aus **verschiedenen Methodenlinien** und von **verschiedenen
   Prinzipalen**. Mindestens eine ist im Sinn von E2 unabhängig.

**Was „numerische Übereinstimmung allein“ ausschließt** (aus deinem Auftrag):

5. Numerische Prüfungen, Prüfungen mit `bounded` Geltungsbereich, Jurys und Gutachten zählen
   nicht. Was zählt, ist die Kette:
   - Quelle → treue Extraktion → treue Formalisierung;
   - → Methode, die als geeignet *für die allgemeine Aussage* geprüft ist (nicht nur für die
     gedruckten Werte);
   - → reproduzierter Lauf.

   Fest gesetzte Konstanten, wie die Gravitino-Spur in `count.py`, zählen nur, wenn das
   analytische Argument zum geprüften Artefakt gehört. Die Methodenprüfung muss es ausdrücklich
   abdecken.

**Ausschlussgründe:**

6. Kein offener Einwand über `minor` und kein bestätigter Einwand gegen Claim, Prüfung oder
   Methode.
7. Kein CHECK_CONFLICT.
8. Keine laufende Runde.

**Wirkung:**
- **Status:** `validated` mit dem Grund „deterministischer Weg (ADR-0011): U-x, U-y“.
  `validated` behält die Bedeutung „Verfahren bestanden“.
- **Jury:** bleibt möglich, als Ergänzung.
- **Vorrang:**
  - Eine spätere Runde mit begründetem `refute` ohne Gegenbeispiel ergibt `contested`. Der
    Dissens bleibt gespeichert.
  - Ein bestätigtes Gegenbeispiel ergibt `refuted`.
  - Wird eine tragende Prüfung ausgesetzt, ergibt das `needs_rereview` (Regel 6), nie eine
    Umkehr.

**Menschliche Rolle:** nur Verwaltung (Annahme, Regelwerk). Eine menschliche Fachprüfung ist auf
diesem Weg nicht nötig und wird nicht unterstellt.

### E5 Regelwerk ohne Runde

Heute bestimmt das Regelwerk der *letzten Runde* die Logik. Claims ohne Runde laufen deshalb
immer mit Logik 1.

**Vorschlag:**
- Die neue Verwaltungsoperation `adopt_ruleset` (nur Mensch) legt ab ihrer Journalstelle das
  Regelwerk für Claims ohne Runde fest.
- Ohne `adopt_ruleset` bleibt alles wie bisher. Historische Journale laufen byte-gleich nach.

## 3. Verworfene Alternativen

- **FORMALLY_VERIFIED zählt als zwei Linien.** Die Runde bliebe trotzdem Pflicht.
- **Jury nur noch für die Formalisierungsfrage.** Das ist im Kern E3/E4: Die Treue der
  Formalisierung darf eine Jury prüfen, das ist ihre zulässige Rolle nach ADR-0009 §3. Die
  Validierung entsteht aber aus der Kette, nicht aus einem Urteil.
- **Neues Statuswort, etwa `verified`.** Möglich (Frage Q1). Dagegen spricht, dass dann zwei
  Wörter für „Verfahren bestanden“ existieren.

## 4. Was das für C-48 bis C-51 hieße

Für C-48 bis C-50 müsste zusätzlich zur Verwaltung geschehen:
- Extraktionsprüfung durch eine dritte Familie;
- Prüfung der Methoden M-1/M-2 bzw. M-3 durch Prinzipale außer Claude bzw. ChatGPT;
- Reproduktion, z. B. durch eine CI-Werkzeugidentität;
- Bestätigung der Formalisierung durch eine dritte Familie;
- eine **unabhängige** zweite Methodenlinie, z. B. von einer dritten Familie blind erstellt. Die
  Prüfungen von Claude und ChatGPT sind untereinander nicht unabhängig: Sie stehen in derselben
  Konventionskette, und ChatGPT war vorbefasst.

**C-51:**
- Der mathematische Teil (C-51-M) wie C-48.
- Der physikalische Teil (C-51-P) ist nicht deterministisch validierbar. Er braucht eine
  Fachbegutachtung (Mensch) und einen Quellenabgleich.

## 5. Fragen an die Gegenprüfung

- **Q1:** Status `validated` mit Grund, oder ein eigenes Statuswort?
- **Q2:** Reicht `cih` plus `same_principal`, oder soll für Bestätigungen (Formalisierung,
  Methode) schon die gleiche *Modellfamilie* ausschließen? Das wäre strenger und machte mehr
  Familien nötig.
- **Q3:** Mindestens zwei verifizierende Prüfungen, davon eine unabhängige: zu streng oder zu
  schwach? Eine einzige Prüfung mit Beweisassistent (Lean, Coq) könnte genügen, weil dort der
  Prüfkern die Herleitung trägt. Dann müsste die Formalisierung umso strenger geprüft werden.
- **Q4:** Soll `adopt_ruleset` (E5) bestehende Claims ohne Runde sofort neu bewerten? Der
  Vorschlag sagt ja, ab seiner Journalstelle; frühere Ableitungen bleiben im Statusverlauf.

## 6. Umsetzung

Nicht begonnen. Nach Gegenprüfung und Freigabe:
- Generation 10 (E1–E3) und `status_logic` 4 mit `adopt_ruleset` (E4, E5);
- Tests positiv und negativ, jeweils nach Neuaufbau;
- Replay der historischen Journale;
- Probelauf des Kleinflaschen-Journals auf einer Kopie.
