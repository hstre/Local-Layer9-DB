# ADR-0005 — Selbstbegutachtung, Aufgabenbindung, Commit-Reveal und automatischer Regelbetrieb

Status: **umgesetzt** (Engine-Generation 4). Datum: 2026-12-16.
Auftrag: „Variante A“ nach dem unabhängigen Review von `b23604d`.
Es gelten ADR-0001 bis ADR-0004.

## 1. Keine Selbstbegutachtung, auf jedem Weg (F-6)

Vorher lebte der Ausschluss der Autoren nur in der Aufgabenverwaltung. Über `open_review` und
`submit_review` konnte ein Autor seinen eigenen Claim direkt begutachten.

Regel ab `gen` 4, in der Engine:
- **Autoren** eines Claims sind ausgeschlossen. Autor ist, wer ihn behauptet, mitbehauptet,
  abgezweigt oder verfeinert hat; maßgeblich ist das letzte Glied der Identitätskette
  (`conflicts.claim_authors`). Der Ausschluss gilt an drei Stellen:
  - `open_review` (geplante Gutachter): `self_review`;
  - `submit_review` und `commit_review`: `self_review`. Das fängt auch eine Mitbehauptung,
    die erst nach dem Öffnen der Runde erfolgte;
  - `task_claim` für prüfende Aufgaben: Die Autorenschaft wird beim Übernehmen erneut geprüft,
    nicht nur beim Anlegen der Aufgabe.
- **Vorbefasste** Gutachter werden nicht ausgeschlossen, aber gesondert behandelt. Vorbefasst
  ist, wer vor dem Öffnen der Runde zum Claim etwas beigetragen hat:
  - in einer früheren Runde begutachtet (und damit die anderen Gutachten gesehen);
  - einen Einwand erhoben;
  - evidenzielle Unterstützung geliefert;
  - den Claim angefochten.

  Ihre Erstgutachten werden automatisch als `contaminated` erfasst, mit Begründung in der
  Rückmeldung. Eine Unabhängigkeitserklärung ändert daran nichts. Beiträge zur laufenden Runde
  zählen nicht als Vorbefassung (`conflicts.prior_involvement(…, before_seq)`).
- Folge: Eine Wiederholungsrunde mit denselben Gutachtern validiert nicht mehr. Für eine
  Wiederholung braucht es Gutachter ohne Vorbefassung.

## 2. Aufgabenbindung und Sperrfrist (F-7, F-8)

- **F-7:** Ein Ergebnis muss die Aufgabe betreffen. `task_submit` bestimmt die Ziele der
  Ergebnis-Operation über die gespeicherten Datensätze:
  - Einwände, Links und Runden werden auf ihre Claims aufgelöst;
  - bei Konfliktaufgaben zählen beide Claims;
  - das Ergebnis muss mindestens einen davon treffen (`wrong_target`).

  Aufgaben mit Ziel nehmen keine zielfreien Ergebnisse an (`create`, `claim`). Aufgaben ohne
  Ziel behalten sie.
- **F-8:** Eine gesperrte Aufgabe existiert für niemanden außer ihrem Urheber. Die gemeinsame
  Funktion `tasks.embargoed` gilt für alle Zugangswege:
  - Liste;
  - Einzelabruf `task_pack`, auch über den Aufgabenschlüssel;
  - `l9 task show --reader`;
  - alle Aufgaben-Operationen.

  Die Antwort ist wortgleich mit der für eine unbekannte Aufgabe. So verrät auch eine
  Ablehnung nicht, dass die Aufgabe existiert.

## 3. Commit-Reveal für Erstgutachten

> Nachtrag (ADR-0006): Für den autonomen Forschungslauf ist Commit-Reveal **optional**. Dort
> sind die Teilnehmer kooperativ, aber fehlbar, und die Blindheit ist organisatorisch: Die Modelle
> sehen nur ihre Prompts, und der Wissensspeicher des Laufs wird erst nach dem Lauf
> veröffentlicht.

Grund: Das Repository ist öffentlich. In einer gewöhnlichen Runde steht ein Erstgutachten im
Klartext im Journal, sobald es eingereicht ist. Die Blindheit war bisher eine Zugriffsregel der
Software, kein Schutz gegen das Lesen des Journals. Versiegelte Runden (`open_review` mit
`sealed: true`) schließen diese Lücke.

### 3.1 Einreichen

`commit_review {round, commitment, ciphertext}`. Andere Felder werden abgewiesen, damit kein
Gutachtentext versehentlich mitgeschickt wird.

- **Commitment:** `sha256` über den kanonischen Datensatz
  `{v: l9-commit-1, claim_version, round, reviewer, packet_hash, review, nonce}`.
  - `nonce`: 256 Bit aus `secrets` (Betriebssystem-Zufall), neu für jedes Gutachten.
- **Ciphertext:** HPKE nach RFC 9180 aus `cryptography` (pyca), Suite X25519 / HKDF-SHA256 /
  ChaCha20-Poly1305, an den öffentlichen Offenlegungsschlüssel.
  - Klartext: `{review, nonce}`, auf 1-KiB-Stufen aufgefüllt.
  - HPKE-`info` bindet denselben Kontext ohne das Gutachten. Ein Ciphertext lässt sich daher
    weder in eine andere Runde übertragen noch einem anderen Gutachter zuschreiben.
- Der Gutachter wird aus der Identitätskette genommen. Er muss geplant sein und darf nicht
  Autor sein. Pro Gutachter gibt es ein Commitment, und es ist unveränderlich.
- In einer versiegelten Runde wird `submit_review` für Erstgutachten abgewiesen
  (`sealed_round`). Die BLIND_REVIEW-Aufgabe nennt als Ergebnis nur `commit_review` und liefert
  den Bindungskontext (`seal_context`) mit.

### 3.2 Offenlegen

`disclose_round {round, reveals: [{reviewer, review, nonce}], failures: [{reviewer, reason}]}`.

- Ausführen dürfen es nur eine rein menschliche Kette oder eine Werkzeug-Identität, die ein
  Mensch mit `automation: true` registriert hat und die allein handelt.
- Die Engine rechnet jedes Commitment nach.
  - Eine Abweichung lehnt die ganze Operation ab (`commitment_mismatch`). Es wird nichts
    journalisiert.
  - Jedes Gutachten durchläuft die normalen Prüfungen von `submit_review` mit der Kette, die
    das Commitment eingereicht hat. Herkunft und Unabhängigkeit kommen also weiterhin nur aus
    der Identitätskette.
  - Ein ungültiges Gutachten führt zu `review_invalid`. Die Meldung nennt nur den Fehlercode,
    nie den Text.
- **Reguläre Offenlegung:** Alle geplanten Gutachter haben ein Commitment, und alle sind
  verifiziert. Dann wird in derselben Operation offengelegt, mit `blind_complete = 1`.
- **Sonst:** Es dürfen nur Fehlschläge eingetragen werden, ohne Klartext. Die Runde bleibt
  versiegelt, und für jeden Fehlschlag entsteht ein Problem `P-n` (`reveal_failed`). Ein Mensch
  entscheidet dann:
  - `advance_review … premature` mit Begründung, wenn die Dropout-Regel das erlaubt. Bei einer
    versiegelten Runde erteilt das nur die Erlaubnis; das Offenlegen macht der
    Offenlegungsprozess.
  - oder `abort_review`.
- **Fehlende oder beschädigte Artefakte führen nie zu einer Validierung.** Ein Fehlschlag ist
  kein Gutachten. Die Runde zählt nicht als vollständige Blindbegutachtung, und
  `BLIND_REVIEW_COMPLETED` fehlt.

### 3.3 Schlüssel

- **Öffentlicher Schlüssel:** `config/reveal_public_key.txt` im Repository oder die Variable
  `L9_REVEAL_PUBLIC_KEY`.
- **Privater Schlüssel:** nur als Secret `L9_REVEAL_PRIVATE_KEY` im GitHub-Environment
  `l9-reveal`, später lokal in der Mac-Schlüsselbundverwaltung.
  - Gelesen wird er nur vom Offenlegungsschritt (`l9 auto step`), nur aus der Umgebung und
    nur im Arbeitsspeicher.
  - Gutachter und gewöhnliche Agenten haben ihn nicht. Die Engine braucht ihn nicht: Sie prüft
    nur Hashes, und ein Journal-Rebuild kommt ohne Schlüssel und ohne `cryptography` aus.
- **Erzeugung:** `tools/reveal_keygen.py` in einer privaten, kurzlebigen Umgebung.
- **Prüfung im Workflow:** `tools/reveal_keycheck.py` gibt nur „match“ oder „mismatch“ aus.
  Bei „mismatch“ bricht der Lauf ab.

### 3.4 Abweichung vom Auftrag: Ciphertexte im Journal statt als GitHub-Artefakte

GitHub-Artefakte laufen nach höchstens 90 Tagen ab und können gelöscht werden. Ein Gutachten,
das nur dort läge, könnte vor der Offenlegung verschwinden. Der Ciphertext steht deshalb im
hash-verketteten Journal selbst:
- Er verfällt nicht.
- Jede Veränderung bricht die Kette (`l9 verify`).
- Er ist ohne den privaten Schlüssel nutzlos.

Es werden keine GitHub-Artefakte verwendet. Damit gelten die Anforderungen zu begrenzter
Lebensdauer und möglicher Löschung als erfüllt. Was trotzdem ausfallen kann (falscher Schlüssel,
beschädigte Einreichung), endet als dokumentierter Fehlschlag (§3.2).

### 3.5 Kein Klartext in Logs, Caches oder Zwischenständen

- Vor der Offenlegung stehen im Journal und im SQLite-Cache nur Commitment und Ciphertext.
- Der Offenlegungsschritt entschlüsselt im Speicher. Seine Ausgabe, die Job-Zusammenfassung und
  das Watch-Issue enthalten nur Handles, Zählungen und Fehlschlaggründe.
- Fehlermeldungen geben Schlüssel nie wieder.
- Mit der Offenlegung wird das Gutachten veröffentlicht. Das ist ihr Zweck.

Grenze: Die Länge eines Gutachtens ist nur auf 1-KiB-Stufen verborgen. Wer wann ein Commitment
einreicht, ist sichtbar.

## 4. Automatischer Regelbetrieb

- `auto_advance {round, to}` führt nur reguläre Übergänge aus:
  - Blindphase → Anti-Delphi, wenn bei einer gewöhnlichen Runde alle geplanten Erstgutachten
    vorliegen;
  - Anti-Delphi → abgeschlossen, wenn jeder Erstgutachter revidiert hat.

  Die Engine prüft die Bedingungen selbst. Ausnahmen bleiben menschlich und werden mit
  `needs_human` abgelehnt: vorzeitige Offenlegung, Abschluss mit fehlenden Revisionen, Abbruch.
- `l9 auto status` zeigt, was bereit ist und was einen Menschen braucht. `l9 auto step --actor
  I-n` führt das Bereite einmal aus. Für versiegelte Runden ist dabei ein Schlüssel in der
  Umgebung nötig.
- **Überfälliges** wird gemeldet, nicht entschieden (`automation.attention`,
  `l9 task overdue`):
  - Runden, die länger als 72 h in einer Phase stehen;
  - Aufgaben nach Fristablauf, mit abgelaufener Lease oder blockiert nach drei Versuchen;
  - gescheiterte Offenlegungen.

  Der Zustand der Aufgaben bleibt an die Journalzeit gebunden (ADR-0004). Nur der Bericht darf
  die Uhrzeit des Beobachters verwenden.
- **Workflow `l9-automation.yml`:**
  - Auslösung: manuell oder alle 6 Stunden.
  - Wirksam nur, wenn `vars.L9_AUTOMATION == 'enabled'`.
  - Job `step` läuft im Environment `l9-reveal` mit dem Secret. Er prüft den Schlüssel, führt
    die regulären Schritte aus, prüft das Journal und committet es.
  - Job `watch` schreibt die Zusammenfassung und hält genau ein Issue mit dem Label
    `l9-watch` aktuell.
  - Er ruft keine Modell-API auf und verursacht keine Kosten.
- **Budget:** Nichts im Code erhöht oder erneuert das OpenRouter-Guthaben. Bezahlte Aufrufe
  bleiben manuell, mit Kostengrenze je Lauf (ADR-0004). Zusätzlich wird empfohlen, beim
  OpenRouter-Schlüssel ein Ausgabelimit zu setzen.
- **Daten:** Während der Entwicklungsphase verlassen keine realen Forschungsdaten das
  Repository. Der einzige externe Aufruf ist der Rauchtest mit festem synthetischem Text.

## 5. Synthetischer Gesamtlauf

`layer9db.synthetic` und `tools/synthetic_run.py` laufen ohne API und ohne Kosten. Ein Lauf hat
folgende Stationen:
1. Ein simuliertes Autor-Modell schlägt einen Claim vor. Der Administrator nimmt ihn an und
   öffnet eine versiegelte Runde mit drei Modellfamilien.
2. Daraus entstehen BLIND_REVIEW-Aufgaben. Die simulierten Gutachter übernehmen sie, schreiben
   aus dem Aufgabenpaket, versiegeln und reichen über `task_submit` ein.
3. Die Automatik legt offen.
4. ANTI_DELPHI-Aufgaben folgen, mit Kreuzprüfung, Repliken und Revision.
5. Die Automatik schließt die Runde ab, und der Status wird abgeleitet.

Ergebnisse (`tests/test_sealing.py::test_synthetic_end_to_end`):

| Szenario | Status | Reguläre Offenlegung |
|---|---|---|
| `agree` | validated | ja |
| `dissent` (ein Widerspruch mit Einwand) | contested | ja |
| `corrupt` (Ciphertext beschädigt) | cross_model_checked, nicht validated | nein, menschliche Freigabe nötig |
| `wrong_key` (an fremden Schlüssel verschlüsselt) | cross_model_checked, nicht validated | nein, menschliche Freigabe nötig |

In allen Szenarien gilt:
- vor der Offenlegung kein Klartext im Journal;
- Rebuild identisch;
- Journal verifiziert.

Grenze: Die „Modellantworten“ sind feste Texte. Der Lauf prüft das Verfahren, nicht die
Qualität von Gutachten.

## 6. Portierbarkeit auf den Mac

- Reines Python ≥ 3.11. Einzige Zusatzabhängigkeit für das Versiegeln ist `cryptography`; sie
  gibt es als fertige Wheels für macOS (arm64/x86_64).
- Ablauf auf dem Mac: Repository klonen, dann `pip install -e ".[seal]"`, dann
  `L9_REVEAL_PRIVATE_KEY="$(security find-generic-password -s l9-reveal -w)" l9 auto step
  --actor I-n`.
- Keine GitHub-spezifische Logik in der Engine. Die Workflows sind nur eine Ausführungsumgebung.

## 7. Bekannte Grenzen

- Die automatische Offenlegung vertraut dem Laufzeit-Umfeld von GitHub Actions. Wer
  Schreibrechte auf Workflows hat, kann den Schlüssel missbrauchen. Gegenmittel:
  - das Environment `l9-reveal` auf den Standard-Branch beschränken;
  - später den Offenlegungsprozess auf den eigenen Mac verlegen.
- Fehlschläge stellt der Offenlegungsprozess fest. Die Engine kann einen behaupteten
  Fehlschlag nicht prüfen, da sie keinen Schlüssel hat. Deshalb darf ihn nur die
  Automatik-Identität oder ein Mensch eintragen. Ein Fehlschlag kann ein Gutachten nur
  verhindern, nie erzeugen.
