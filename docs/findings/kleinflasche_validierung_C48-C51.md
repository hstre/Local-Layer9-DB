# Kleinflasche C-48 bis C-51 · Erste Validierung (Gegenrechnung ChatGPT, Voraussetzungen)

**Nachtrag 2026-12-17:** ADR-0011 ist umgesetzt (Generation 10, rs-3 übernommen, Operation 282).
- C-51 ist in C-53 (Mathematik) und C-54 (physikalische Deutung) aufgeteilt (Operationen 270–280).
- F-16 bis F-18 und der Jury-Zwang sind behoben.
- Die Abschnitte unten beschreiben den Stand davor.
- Die Liste der fehlenden Glieder steht jetzt je Claim in `status_json` (`not validated (deterministic route): …`).

Stand 2026-12-17. Ausführender: Claude (gehostet, Identität nur `declared`). Keine kostenpflichtigen
Modellaufrufe, keine Statusvergabe. Alle vier Claims sind danach weiter `unchecked`.

## 1. Geprüfter Vorschlag

`research/kleinflasche/pilot/chatgpt/` (Commits `4d0e886`, `3c40456`, `bc81092`):

| Datei | Inhalt |
|---|---|
| `count.py` | Skript von ChatGPT; nicht blind, ChatGPT kannte Methoden und Ergebnisse von Claude |
| `count.txt` | Ausgabe des Skripts |
| `proposal.json` | Vorschlag mit 11 Operationen |

### 1.1 Hashes und Lauf

| Datei | sha256 | Befund |
|---|---|---|
| `count.py` | `2642ece1…4b901` | gleich dem Wert in Methode und Prüfungen |
| `count.txt` | `289860b3…6b459b` | gleich |
| neuer Lauf (`python3 -I count.py`) | `289860b3…6b459b` | byte-gleich mit `count.txt` |

Der in der Methode genannte Ort (Commit `3c40456`) enthält das Skript mit diesem Hash.

### 1.2 Was das Skript wirklich rechnet

- **Rechnet:** die Spuren auf $\mathrm{Sym}^2_0 V$ und $\Lambda^3 V$ für diagonale $g$, durch
  vollständiges Aufzählen der Indexpaare und -tripel; dazu die SO(7)-Zählung für C-51.
- **Rechnet nicht:** Gravitino-Spur 0 und 16 Superladungen sind im Code als Konstanten gesetzt.
  Sie stützen sich auf das analytische Argument im Docstring. Für diesen Teil ist die Prüfung eine
  schriftliche Herleitung, keine Rechnung. Der Vorschlag sagt das selbst („Analytic spinor
  argument in script docstring“).

### 1.3 Mathematische Nachprüfung (von Hand, unabhängig vom Skript)

**C-48 / C-50 (Spiegelung, $g=\mathrm{diag}(-1,1^8)$, $\operatorname{tr} g = 7$, $\operatorname{tr} g^2 = 9$, $\operatorname{tr} g^3 = 7$):**
- $\operatorname{tr}_{\mathrm{Sym}^2} g = (49+9)/2 = 29$. Ohne die Spur der Metrik bleibt 28.
- $\operatorname{tr}_{\Lambda^3} g = (343 - 3\cdot 7\cdot 9 + 2\cdot 7)/6 = 28$. Mit ungerader Dreiform
  (Faktor $\det g = -1$) ergibt das −28 (C-48), mit gerader +28 (C-50).

**C-49 (Drehung um π, $g=\mathrm{diag}(-1,-1,1^7)$, $\operatorname{tr} g = 5$):**
- $(25+9)/2 - 1 = 16$;
- $(125 - 135 + 10)/6 = 0$;
- $\det g = +1$, also hängt das Ergebnis nicht von der Parität der Dreiform ab.

**Gravitino-Spur 0:**
- Im reellen 16-dimensionalen Spinor von Cl(9) gilt $\Gamma_1 = -\Gamma_2\Gamma_1\Gamma_2$. Also ist
  $\operatorname{tr}\Gamma_1 = 0$.
- Ebenso antikommutiert $\Gamma_1$ mit $\Gamma_1\Gamma_2$, also ist
  $\operatorname{tr}(\Gamma_1\Gamma_2) = 0$.
- Damit ist $\operatorname{tr}_{V\otimes S} = \operatorname{tr}_V\cdot 0 = 0$.
- Die Gamma-Kontraktion $V\otimes S\to S$ ist äquivariant und surjektiv. Ihr Bild trägt die Spur 0,
  auch mit Determinanten-Twist. Also hat der Kern (128) die Spur 0. Das Argument ist korrekt.

**C-51 (invariante Dimensionen):**
- Metrik $(44+28)/2 = 36 = 27 + 7 + 2$ ($g_{\mu\nu}$, $g_{\mu z}$, zwei Skalare);
- Dreiform $(84-28)/2 = 28 = 21 + 7$ ($C_{\mu\nu y}$, $C_{\mu yz}$);
- Bosonen zusammen 64, wie im Skript, über einen anderen Rechenweg als M-1.
- Gravitino $(128+0)/2 = 64 = 48 + 2\cdot 8$.
- Superladungen: $\Gamma_y$ mit $\Gamma_y^2=+1$, spurfrei auf 32 Komponenten, also 16 invariant.
- Die Parität der einzelnen Komponenten habe ich einzeln nachgezählt ($g_{\mu y}$, $g_{yz}$
  ungerade; $C_{\mu\nu y}$, $C_{\mu yz}$ nach dem intrinsischen Minus gerade). Sie stimmt.

**Ergebnis:** Rechnung und Herleitung stimmen. Das ist eine Gegenrechnung, keine unabhängige
Bestätigung:
- ChatGPT kannte die Ergebnisse von Claude.
- Die Paritäts- und Lift-Konventionen sind dieselben wie bei M-1.
- Die Formalisierungstexte von U-9 bis U-12 sind wörtlich die von U-1, U-3, U-5 und U-7, mit
  gleichem Hash.

## 2. Übernahme ins Journal (Operationen 260–269)

Angewandt: `research/kleinflasche/pilot/chatgpt/proposal_as_applied.json`. Ergebnis:
- Methode M-3;
- TESTS-Links L-116 bis L-119;
- Prüfungen U-9 bis U-12;
- Annotation X-1 zu C-51.

**Einzige Abweichung vom Vorschlag:** Er wollte eine neue Identität „ChatGPT · Kleinflasche
Gegenrechnung (vorbefasst)“ registrieren. Ich habe stattdessen die bestehende ChatGPT-Identität
**I-2** handeln lassen.
- **Grund:** I-2 hat C-48 bis C-51 extrahiert und ist ihr Autor (`conflicts.claim_authors`).
  Das Engine prüft Unabhängigkeit je Handle (F-16).
- **Probe auf einer Kopie:** Mit der neuen Identität (I-5) wird `check_formalization U-1 faithful`
  angenommen, mit I-2 abgelehnt (`self_review`). Eine neue Identität hätte also Unabhängigkeit
  künstlich erzeugt.
- **Folge:** So bleibt die Vorbefassung strukturell erhalten, zusätzlich zu den Texten in
  `limits` und `description`.

**Befund nach dem Anwenden (F-17):** Der Arbeitsvorrat verliert die vier
INDEPENDENT_DERIVATION-Aufgaben für C-48 bis C-51.
- **Ursache:** Es gibt jetzt zwei Autoren (I-3, I-2) und drei Methodenlinien.
- **Warum falsch:** Die Vorbefassung steht nur als Text in `limits` und ist für den Planer
  unsichtbar. Die Gegenrechnung von ChatGPT ist ausdrücklich *nicht* unabhängig.
- **Stand:** Der Arbeitsvorrat zeigt die Lücke vorerst zu klein. Das habe ich im Probelauf nicht
  bemerkt, erst nach der Anwendung. Am Journal selbst ist nichts falsch; der Fehler liegt in der
  Ableitung. Korrektur siehe ADR-0011.

## 3. Fehlende Validierungsvoraussetzungen (heutige Regeln)

Regelwerk im Journal: nur `rs-2` (`status_logic` 1). `validated` erreicht ein Claim nur über eine
**abgeschlossene Begutachtungsrunde** (`rules.derive`, Zweig `last is not None`). Prüfungen allein
können einen Claim widerlegen oder auf `needs_rereview` setzen, aber nie validieren.

**Für alle vier Claims fehlt:**

*Verwaltung* (nur Mensch, I-1):
1. Annahme der Claims; heute sind sie `proposed`.
2. Annahme der Annahme A-9. `_validation_gaps` verlangt eine aktive Annahme.
3. Optional: Annahme der Belege E-49 bis E-52 und der Links.

*Prüfweg* (Flag FORMALLY_VERIFIED, je Prüfung):
4. **Prüfung der Methode** (`examine_method`) für M-1, M-2 und M-3, durch eine andere Identität
   als den Methodenautor. Heute ist keine Methode geprüft.
5. **Reproduktion** jeder Prüfung durch eine andere Identität: gleiche Methode, gleiche Eingabe,
   gleicher Ausgabe-Hash. Heute gibt es keine.
6. **Bestätigung der Formalisierung** (`check_formalization faithful`), unabhängig vom
   Prüfungsautor und vom Claim-Autor. Heute gibt es keine; I-2 ist ausgeschlossen.
7. Unabhängig vom Prüfweg: **Extraktionsprüfung** (EXTRACTION_CHECK) gegen
   `Two-Photons-IV.tex`. Nicht ChatGPT, denn ChatGPT hat extrahiert.

*Begutachtung* (heute zwingend für `validated`):

8. Eine Runde mit mindestens 2 erklärten, nicht vorbefassten Blindgutachten.
   - **Zum Merkmal „nicht vorbefasst“:** Prüfungen machen heute *nicht* vorbefasst
     (`prior_involvement` kennt keine Prüfungen). Claude könnte also trotz U-1 bis U-8 als
     „uncontaminated“ begutachten. Das ist eine Lücke, Teil von F-17.
   - **Ausgeschlossen:** I-2 als Claim-Autor.
9. Eine abgeschlossene Anti-Delphi-Phase.
10. Einstimmig `support` aus mindestens 2 Modellfamilien.
11. Mindestens 2 unabhängige Herleitungslinien auf Stufe `reproduced`.
    - **FORMALLY_VERIFIED zählt höchstens als eine Linie,** und das nur unter `status_logic` 3.
    - **Im Journal gibt es dieses Regelwerk nicht.** Dort zählt FORMALLY_VERIFIED gar nicht.

**Zu C-51 zusätzlich:**
- Fachbegutachtung der physikalischen Deutung (Abschnitt 5).
- Der Arbeitsvorrat bietet dafür eine Runde an: REVIEW_ROUND, Route `expert_review`.

## 4. Zwingt die Statuslogik Mathematik in eine Jury?

**Ja.** Die Belege:

1. **Ohne Runde endet der Status bei `unchecked` oder `provisionally_supported`,** auch mit
   FORMALLY_VERIFIED, Reproduktion und bestätigter Formalisierung. Das zweite gibt es nur über
   Literatur oder `support`-Urteile.
2. **Mit Runde trägt eine formale Verifikation höchstens eine von zwei Linien** (ADR-0009 P3).
   Die zweite Linie und die Familienbedingung müssen aus Gutachten kommen. Gutachten sind in der
   Praxis Modell-Gutachten, also eine Jury.
3. **Asymmetrie:** Ein nachgeprüftes Gegenbeispiel widerlegt *ohne* Jury (ADR-0009 Regel 1). Ein
   nachgeprüfter Beweis validiert nicht ohne Jury.
4. **Widerspruch im Planer:** Für C-48 bis C-50 bietet der Planer keine Runde an. Der
   deterministische Weg ist primär (ADR-0010). Die Statusableitung kennt aber keinen
   deterministischen Weg zu `validated`. Diese drei Claims haben deshalb **keinen erreichbaren
   Weg zu `validated`**, der dem Arbeitsvorrat folgt.

Das widerspricht zwei Vorgaben: „Die Jury bleibt ein ergänzendes Verfahren“ und „Stärkere
geeignete Prüfverfahren haben Vorrang“. Den Vorschlag dazu enthält
`docs/ADR-0011-deterministic-validation.md` (Entwurf). Er ist **nicht umgesetzt**.

## 5. C-51 gesondert

C-51 vermischt zwei Aussagen verschiedener Art:

- **C-51-M (Mathematik).** Unter den formalen Voraussetzungen hat der invariante Unterraum die
  Dimension 64 (Bosonen) und 64 (Gravitino), und die Spiegelung lässt 16 der 32 Superladungen
  übrig.
  - Die Voraussetzungen: Spiegelung $\mathrm{diag}(-1,1^8)$, ungerade Dreiform, Pin-Lift mit
    Quadrat +1, Nullimpuls, periodische Translationen.
  - Das ist deterministisch prüfbar wie C-48 und gleichwertig zur Formalisierung von U-7, U-8
    und U-12.
- **C-51-P (Physik).** Diese invarianten Nullmoden *sind* das masselose Spektrum von M-Theorie auf
  der flachen Kleinflasche.
  - Das Wort „masselos“ trägt die Deutung. Dazu gehört:
    - die Supergravitationsnäherung;
    - generische Moduli, also keine zusätzlichen leichten Zustände an Erweiterungspunkten (X-1);
    - frei wirkende Gleitspiegelung, also keine lokalisierten Zustände;
    - massive gewickelte M2-Zustände;
    - der Vergleich mit der zitierten Literatur.
  - **Plausibilitätsprüfung, kein Beleg:** Die Zahlen passen zu 9D-$\mathcal N{=}1$-Supergravitation
    (56 + 56) mit einem Vektormultiplett (8 + 8).
  - **Prüfweg:** Das ist keine deterministische Prüfung. Zuständig sind eine Fachbegutachtung und
    der Abgleich mit Quellen (SOURCE_CHECK). Modelle können vorbereiten, aber die Fachbegutachtung
    nicht ersetzen.

**Vorschlag:**
- C-51 in eine neue Fassung mit zwei Claims aufteilen. Prämissen sind unveränderlich, deshalb geht
  das nur über neue Claims; C-51-P hängt dann von C-51-M ab (`DERIVED_FROM`).
- Das ändert `data/` und braucht deine Freigabe. Es ist **nicht** vorbereitet.
- Bis dahin kann C-51 höchstens im mathematischen Teil deterministisch gestützt werden.

## 6. Was andere Modelle danach übernehmen können

Kein Auftrag löst einen bezahlten Aufruf aus. Hosted-Chat-Beiträge bleiben `declared`.
Ausgeschlossen bedeutet bei Claude: I-3 und I-4 (gleiche `cih`, F-16). Bei ChatGPT: I-2.

| Aufgabe | Wer kann | Wer nicht |
|---|---|---|
| Reproduktion U-1 bis U-12 (12 × CHECK_REPRODUCTION) | eine Werkzeugidentität in CI (kostenlos, deterministisch) oder ein beliebiges anderes Modell; zeigt nur Reproduzierbarkeit | der jeweilige Prüfungsautor |
| Methodenprüfung M-1, M-2 | Gemini, Llama, Qwen, DeepSeek, Mistral | Claude (I-3/I-4) |
| Methodenprüfung M-3 | wie oben | ChatGPT (I-2); Claude soll es auch nicht, sonst prüften sich die beiden Vorbefassten gegenseitig |
| Bestätigung der Formalisierung U-1 bis U-12 | dritte Modellfamilie; der Text stammt von Claude | Claude (Textautor), ChatGPT (Claim-Autor) |
| Extraktionsprüfung C-48 bis C-51 gegen `Two-Photons-IV.tex` | jede Familie außer ChatGPT, am besten eine dritte | ChatGPT (I-2) |
| Blinde unabhängige Herleitung | dritte Familie, nur mit Claim, Quelle und A-9, ohne Zugriff auf `research/kleinflasche/pilot/` | Claude, ChatGPT (vorbefasst) |
| C-51-P: Literaturabgleich (AKP, Bento–Montero) als SOURCE_CHECK | jedes Modell als Vorarbeit | — |
| C-51-P: Fachbegutachtung | **ein Mensch mit Fachkenntnis**; kein Modell, keine Freigabe durch Verwaltung | alle Modelle |
| Gegenprüfung von ADR-0011 | ChatGPT (Architekturprüfung, keine Begutachtung eines Claims) | — |

Die Tabelle der Prüfungsrechte zeigt die heutigen Regeln. Einige Zeilen („soll nicht“) gehen über
das hinaus, was das Engine heute erzwingt. Siehe F-16 und F-17 in ADR-0011.
