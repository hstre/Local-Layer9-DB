# ADR-0006 — Erster autonomer Forschungsdurchlauf (unverschlüsselter Betriebsmodus)

Status: **umgesetzt, simuliert getestet; erster bezahlter Lauf steht aus (wartet auf Freigabe)**.
Datum: 2026-12-16. Auftrag: „Erster autonomer Forschungsdurchlauf mit Layer 9“.
Es gelten ADR-0001 bis ADR-0005. Die Engine wurde nicht geändert (Generation 4); alles hier ist
ein Client des Journals.

## 1. Annahmen und Entscheidung: Verschlüsselung zurückgestellt

Die Teilnehmer gelten als kooperativ, aber fehlbar. Ein Angreifer, der Gutachten vorab liest,
ist für den ersten Lauf nicht das Modell. Deshalb:

- Commit-Reveal (ADR-0005 §3) bleibt im Code und in den Tests, ist aber **optional**. Der
  Forschungslauf nutzt unversiegelte Runden. Kein Schlüsselpaar, kein Codespace, kein
  Schlüsselmanagement durch den Betreiber.
- Blindheit ist **organisatorisch**: Jeder Modellaufruf ist ein frischer, zustandsloser
  API-Kontext. Er enthält nur die Fallunterlagen und das Eingangspaket der Runde. Im
  Erstbeitrag sieht kein Modell ein anderes Gutachten. In der Anti-Delphi-Phase sieht es die
  anderen Gutachten nur unter ihrem Handle (`V-n`), ohne Modellnamen.
- Unabhängigkeit wird als **`declared`** erfasst (Orchestrierungswerkzeug mit `harness: true`
  in der Identitätskette). Sie ist nicht technisch nachgewiesen und wird nirgends als
  `attested` bezeichnet.
- Das Repository ist öffentlich. Der Wissensspeicher eines Laufs wird aber erst nach dessen
  Ende committet. Während des Laufs liegt kein Gutachten öffentlich, und die Modelle haben
  ohnehin nur ihre Prompts, keinen Zugriff auf das Repository.

## 2. Ablauf (`src/layer9db/research/`)

Der Betreiber gibt eine Forschungsfrage ein und startet den Lauf. Ohne Frage werden die
kontrollierten Fälle verwendet. Mit dem Start ermächtigt der Betreiber die üblichen
Verwaltungsschritte dieses Laufs (`accept`, `open_review`). Sie werden unter seiner
menschlichen Identität journalisiert. Das ist eine Freigabe, keine Fachprüfung.

| Phase | Was geschieht | Wer schreibt |
|---|---|---|
| A | Frage, Annahmen, Geltungsbereich, Aussage(n) anlegen; ähnliche frühere Claims und gescheiterte Lösungswege suchen und ins Paket aufnehmen; Runde mit drei Gutachtern öffnen; Aufgaben entstehen | Betreiber; bei freier Frage formuliert ein Modell einer **nicht begutachtenden** Familie die Aussage und ist damit Autor (F-6 schließt es aus) |
| B | Drei Modelle aus drei Familien bearbeiten die Aussage unabhängig: Ansatz, Annahmen, Herleitungsschritte, Ergebnis, Gegenbeispiele, Einwände, Unsicherheiten, verworfene Wege, offene Fragen. Abgabe als Blindgutachten über die Aufgabe `BLIND_REVIEW` | Harness im Auftrag des Modells (`via`) |
| C | Automatische Offenlegung (`auto_advance`), Anti-Delphi: jedes Modell prüft jedes andere Gutachten (Befund + Notiz), sucht Schwächen, nennt Gegenargumente und gemeinsame Fehlerquellen und beantwortet jeden offenen Einwand der anderen. Ein zweiter Durchgang läuft nur für Fälle mit unbeantworteten Einwänden oder Urteilswechsel. Höchstens zwei Durchgänge. Kein Einigungszwang; die Phase läuft auch bei Einigkeit. Schließen per `auto_advance` | Harness / Automationsidentität |
| D | Status nach den bestehenden Regeln (`rules.derive`); getrennt ausgewiesen: Urteilsübereinstimmung, Unabhängigkeitsstufe der Herleitungen, offene Einwände, widerlegte Teilaussagen, gescheiterte Wege, verbleibende Unsicherheiten, neue Fragen | niemand – abgeleitet |
| E | Markdown-Bericht (iPad-tauglich, Tabellen ≤ 4 Spalten) | Runner |

Regeln, die der Orchestrator **nicht** selbst durchsetzt, sondern der Engine überlässt:
Blindheit, keine Selbstbegutachtung, Kreuzprüfung, Antwortpflicht auf Einwände, reguläre
Phasenübergänge. Der Orchestrator entscheidet kein Ergebnis.

Einzelheiten:
- Ein Widerlegungsurteil ohne eigenen Einwand wird mit dem Ergebnistext des Modells als Einwand
  (`other`, `major`) eingereicht. Die Engine verlangt für `refute` eine Begründung.
- Neue Einwände aus der Anti-Delphi-Phase werden **nach** dem jeweiligen Durchgang erhoben. So
  binden sie den nächsten Durchgang, statt Abgaben im selben Durchgang zu blockieren.
- Bei unverändertem Urteil bleibt die frühere Begründung stehen; der neue Text kommt in
  `revision_note`. Bei Urteilswechsel ist `change_reason` Pflicht.
- **Keine erfundenen Inhalte.** Ist eine Modellantwort auch nach einer Korrekturanfrage
  unbrauchbar, fehlt dieser Beitrag. Die Runde bleibt dann offen, und der Bericht führt es unter
  „Probleme und nötige Eingriffe“.
- Verfeinerungen, gescheiterte Wege, neue Fragen und Verfahrenskritik werden als **Vorschläge**
  journalisiert (`refine`, `record_attempt`, `create question`, `annotate`). Höchstens zwei
  neue Fragen je Modell. Es gibt keine automatischen bezahlten Folgeaufgaben. Gleichlautende
  Verfeinerungen zweier Modelle werden nicht zusammengeführt, sondern vermerkt.
- Jeder Lauf schreibt in einen eigenen Wissensspeicher `experiments/<lauf>-<modus>/`. Das
  Haupt-Journal `data/` bleibt unberührt.

## 3. Kosten

- Modelle über OpenRouter (keine Abhängigkeit von einem Anbieter; Liste in
  `research/config.json`): Gutachter `openai/gpt-6-luna`, `anthropic/claude-haiku-5.5`,
  `deepseek/deepseek-v4.1-flash`. Formulierer für freie Fragen: `qwen/qwen3.8-flash`.
- **Budgetwächter** (`models.Budget`): Vor jedem Aufruf wird der schlimmste Fall reserviert:
  geschätzte Eingabe (3 Zeichen je Token, bewusst pessimistisch) plus volles `max_tokens` zum
  Listenpreis. Würde das die Grenze überschreiten, unterbleibt der Aufruf. Verbucht wird der von
  OpenRouter gemeldete tatsächliche Betrag (`usage.cost`). Bei Zeitüberschreitung oder
  Verbindungsabbruch wird vorsorglich der reservierte Höchstbetrag verbucht.
- Grenzen: Budget $1 (Voreinstellung), Höchstwert $2 (größere Eingaben werden abgelehnt);
  `max_tokens` 6000/6000/2000; höchstens zwei Wiederholungen bei technischen Fehlern; höchstens
  eine Korrekturanfrage je Antwort; höchstens zwei Anti-Delphi-Durchgänge.
- Bezahlte Läufe nur über den manuell gestarteten Workflow `l9-research.yml` mit
  `mode=run` und `vars.L9_PAID_APIS == 'enabled'`. Keine automatische Aufladung, keine
  weiteren bezahlten Dienste. Der Schlüssel steht nur im Laufschritt in der Umgebung und wird
  nie ausgegeben.
- Schätzung: `mode=estimate` holt die aktuellen Listenpreise (öffentlich, ohne Schlüssel) und
  rechnet erwartete und schlimmste Kosten aus (`runner.estimate`).

## 4. Kontrollierter Versuch `controlled-v1`

Fünf synthetische, unabhängig prüfbare Fälle mit sechs Aussagen
(`research/cases/controlled-v1.json`):

| Fall | Art |
|---|---|
| K1 | korrekte Behauptung |
| K2 | plausible, aber falsche Behauptung |
| K3 | nur unter Voraussetzungen gültige Behauptung |
| K4 | richtige Hypothese (K4-a) mit fehlerhaftem Beweis (K4-b) |
| K5 | unzureichende Information |

- Die Falltexte verraten das erwartete Ergebnis nicht (ein Test prüft verdächtige Wörter).
- Die Referenzlösungen stehen getrennt in `research/references/`. Nur `evaluate.py` liest sie,
  und zwar erst nach dem Lauf. Ein Test prüft, dass weder Erklärungen noch Fallarten in einen
  Prompt gelangen.
- Abgleich: Einzelurteile vor Anti-Delphi, Einzelurteile danach und Verfahrensergebnis, jeweils
  gegen die Referenz. Bei sechs Aussagen ist das eine **Auszählung, keine Fehlerquote**.
  Prozentwerte werden nicht ausgegeben.

## 5. Grenzen (ehrlich)

- Die Fälle sind Lehrbuchmathematik. Die Modelle kennen solche Aufgaben vermutlich aus dem
  Training. Der Versuch prüft das **Verfahren** auf bekannten Aufgaben, nicht die Fähigkeit,
  Neues zu finden.
- Unabhängigkeit ist nur erklärt. Drei Familien senken das Risiko gemeinsamer Fehler, schließen
  es aber nicht aus (gemeinsame Trainingsdaten).
- Die Nachweisstufe `reproduced` für Herleitungen bedeutet hier: drei getrennt erzeugte
  Herleitungen mit erklärter Unabhängigkeit. Es bedeutet nicht, dass ein Mensch sie geprüft hat.
  Ob diese Stufe ohne menschliche oder attestierte Prüfung so heißen sollte, ist eine offene
  Frage für das Gegen-Review.
- `validated` heißt „Verfahren bestanden“, nicht „wahr“. Kein Modell kann sich eine menschliche
  oder externe Begutachtung bescheinigen.
- Ein negatives Ergebnis ist ausdrücklich zulässig und wird so berichtet.

## 6. Betrieb (iPad)

Actions → **l9-research** → *Run workflow* → Frage eingeben (oder leer lassen für die
kontrollierten Fälle) → Modus (`estimate`, `simulate`, `run`) → Budget → *Run*. Der Bericht
erscheint in der Zusammenfassung des Laufs und unter `reports/`. Der Wissensspeicher des Laufs
liegt unter `experiments/`.

Kommandozeile: `python -m layer9db.research estimate|simulate|run [--question …]
[--budget 1.0] [--report pfad.md] [--references …]`.

Später kann ein Koordinator (z. B. dot) diese Schritte auslösen. Er ist jetzt keine
Voraussetzung.
