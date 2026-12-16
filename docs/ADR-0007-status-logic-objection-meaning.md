# ADR-0007 — Statuslogik 2: Bedeutung eines Einwands nach Art, nicht nach Schwere

Status: **umgesetzt** (Regelwerk-Parameter `status_logic = 2`). Datum: 2026-12-16.
Auftrag: „Korrektur der Bewertungslogik und kontrollierter Wirksamkeitstest“, Abschnitte 2 und 3.
Es gelten ADR-0001 bis ADR-0006. Ändert ADR-0001 §5.2 für Runden mit Statuslogik 2.

## 1. Befund

In den Versuchsläufen (ADR-0006) kamen die Modelle bei K5 gemeinsam zum richtigen Urteil
„nicht entscheidbar“. Die Datenbank leitete trotzdem „widerlegt“ (Lauf 2) bzw. „strittig“
(Läufe 3 und 4) ab. Ursache in Statuslogik 1 (ADR-0001 §5.2):

- Ein **bestätigter** Einwand der Schwere `critical` ergibt „widerlegt“, gleich welcher Art. Auch
  eine Informationslücke (`evidence_gap`) oder ein Fehler in einem Beweis (`logical_gap`)
  widerlegt also die Aussage.
- Ein **offener** Einwand ab `major` ergibt „strittig“, auch wenn alle Endurteile
  übereinstimmend „nicht entscheidbar“ lauten und der Einwand genau das sagt.
- Ein technischer Ausfall eines Gutachters hält die Runde unbegrenzt blind.

Reproduktion auf `aac0a80`: `docs/findings/repro_aac0a80.py` / `.out`.

## 2. Bedeutung nach Einwandart (`vocab.OBJECTION_MEANING`)

| Art | Bedeutung | Bestätigt | Offen (≥ major) |
|---|---|---|---|
| `counterexample` | Gegenbeweis gegen die Aussage wie formuliert | widerlegt | strittig |
| `evidence_gap` | nötige Angaben fehlen | offen, Informationen unzureichend; widerlegt **nie** | strittig, außer alle Endurteile stellen die Lücke fest |
| `logical_gap`, `formal_error` | Fehler in einer Herleitung | Lösungsweg gescheitert, Aussage getrennt beurteilt; mit `against` zählt die Herleitung dieses Gutachtens nicht | sperrt die Validierung nur, wenn er sich gegen ein abschließendes Gutachten richtet |
| `shared_dependency`, `extraction` | Verfahren / Herkunft | sperrt die Validierung | sperrt die Validierung |
| `scope`, `external_rejection`, `other` | sachlicher Streit | strittig | strittig |

Die Schwere sagt nur, wie stark ein Einwand wiegt: Ein offener Einwand unter `major` sperrt nichts.
Sie macht aus keiner Art eine andere.

Neu: Ein Einwand kann sich mit `against: V-n` gegen die Herleitung eines einzelnen Gutachtens
richten statt gegen die Aussage („richtige Schlussfolgerung aus unzulässigen Annahmen“).

## 3. Vorrangordnung (Statuslogik 2)

1. Ersetzt / zurückgezogen.
2. **widerlegt**, wenn:
   - (a) ein `counterexample` bestätigt ist. Einstimmige gegenteilige Endurteile heben ihn nicht
     auf; der Widerspruch wird gesondert markiert;
   - (b) oder jedes Endurteil `refute` lautet und ein Einwand gegen die Aussage selbst bestätigt
     ist: ohne `against`, Art Herleitung oder Sachstreit. Fall: „der vorgelegte Beweis ist gültig“
     und die Lücke ist bestätigt. Bei Endurteilen „gilt“ widerlegt derselbe Einwand nichts
     (Test 4).
3. Grundlage entfallen → erneut prüfen.
4. **strittig**: offene `counterexample`-, Sachstreit- oder (ohne gemeinsame Feststellung der
   Lücke) `evidence_gap`-Einwände ab `major`; bestätigter Sachstreit ab `major`;
   Widerspruchs-Links.
5. **in Prüfung**: laufende Runde.
6. **unvollständig geprüft** (`incomplete_review`, neu): Für die letzte Runde ist ein technischer
   Ausfall gemeldet. Die übrigen Endurteile stehen in den Gründen; sie validieren nicht.
7. Endurteile enthalten `refute` ohne bestätigten Gegenbeweis → strittig.
8. Alle Endurteile `insufficient_evidence` → **offen, Informationen unzureichend**.
9. Validierung wie bisher (Gutachten, deren Herleitung bestätigt gescheitert ist, zählen nicht als
   Linie); sonst kreuzgeprüft / vorläufig gestützt / offen.

**Gesonderte Kennzeichnung** (`VERDICT_OBJECTION_CONFLICT`, neues Merkmal, Bit 13), wenn:
- ein Gegenbeweis bestätigt ist, aber nicht jedes Endurteil `refute` lautet;
- jemand einen Gegenbeweis aufrechterhält, dessen eigenes Endurteil nicht `refute` ist;
- jemand eine Informationslücke aufrechterhält und selbst `support` urteilt;
- alle Endurteile `refute` lauten, aber kein Gegenbeweis bestätigt ist.

Das Merkmal löst den Widerspruch nicht auf. Es macht ihn sichtbar.

## 4. Technischer Ausfall (`report_review_failure`)

Neue Operation, nur für Menschen und Automationsidentitäten (`policy.AUTOMATION_OPS`). Sie
vermerkt, dass ein geplantes Erstgutachten aus technischen Gründen fehlt: leere Antwort,
Inhaltsfilter des Anbieters, unbrauchbare Antwort nach Korrekturanfrage. Der Vermerk ist Logistik,
kein Gutachten und kein Urteil. Er zählt weder als Zustimmung noch als Dissens.

Gilt nur für Runden mit Statuslogik 2. Sind alle fehlenden Erstgutachten als Ausfall vermerkt
und liegen mindestens `min_reviews` vor, ist die Offenlegung regulär (auch automatisch). Die
Runde gilt dann aber nicht als vollständige Blindbegutachtung.

## 5. Versionierung und Reproduzierbarkeit

- Die Statuslogik ist ein Regelwerk-Parameter (`status_logic`, optional, Vorgabe 1). Er steht
  nicht in `DEFAULT_PARAMS`. Dadurch bleiben `rs-2`, sein Hash und damit jeder journalisierte
  Paket-Hash bytegleich (Test `test_rule_set_hash_of_rs2_is_unchanged`).
- Maßgeblich ist das Regelwerk der jüngsten Runde eines Claims. Alte Journale enthalten nur
  `rs-2`-Runden und werden beim Neuaufbau unverändert abgeleitet. Jeder Test läuft unter beiden
  Logiken.
- Ein neues Regelwerk legt der Mensch mit `set_ruleset` an. Der Forschungslauf macht das beim
  Start selbst (`rs-3`, `status_logic: 2`) als Verwaltungsschritt des Betreibers (ADR-0006 §2).
- Neuauswertung früherer Läufe nur lesend: `rules.derive(…, force_logic=2)` in
  `tools/reevaluate_runs.py`. Die Engine ruft das nie auf; der gespeicherte Status bleibt eine
  Funktion des Journals.

## 6. Neuauswertung der vier bezahlten Läufe (ohne Modellaufrufe)

Ergebnis in `docs/findings/reevaluation_adr0007.md`:

- Lauf 4, K5: strittig → **offen, Informationen unzureichend** (Referenz). Sonst unverändert.
- Läufe 1 und 2, K5: bleiben „widerlegt“, jetzt mit Widerspruchsmarkierung. Dort hatten alle
  anderen Modelle den Gegenbeispielen ausdrücklich zugestimmt. Ein bestätigter Gegenbeweis
  bleibt bestätigt; die Regel kann das falsche Zugeständnis nicht ungeschehen machen.
- Lauf 3, K5: bleibt „strittig“ (offene, bestrittene Gegenbeispiele), jetzt mit Markierung.
- K4-b blieb nur wegen Regel 2(b) „widerlegt“. Ohne sie wäre es „strittig“ geworden. Diese Regel
  wurde nach Sicht auf die Neuauswertung ergänzt; das ist hier offen vermerkt.
- Runden, die damals wegen technischer Ausfälle blind blieben, bleiben „in Prüfung“. Der Ausfall
  wurde damals nicht journalisiert und lässt sich nicht nachträglich unterstellen.

## 7. Grenzen

- Die Engine prüft nicht, ob ein Gegenbeispiel tatsächlich alle Annahmen, Quantoren und den
  Geltungsbereich erfüllt. Das entscheiden die Gutachter mit „concede“ oder „rebut“.
  „Bestätigt“ heißt: Alle anderen Erstgutachter haben zugestimmt.
- Welche Art ein Einwand hat, wählt der Einreicher. Eine falsche Wahl kann die Ableitung in die
  Irre führen. Der Prompt erklärt die Bedeutungen (ADR-0006, `prompts.OBJECTION_HELP`).
